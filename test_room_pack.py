"""Checks of a pack built by build_room_pack.py. usage: test_room_pack.py NEW LAYOUT.json MODELS.tsv MEMBERS.tsv PACK_DIR

Every archive goes through the game's own table loader, emulated. Then the interior is read back: its parts must stand
where the layout puts them, and its rooms and openings follow the rules seen in the stock interiors.
"""
import itertools
import json
import math
import os
import struct
import sys

import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import building_cut
import lift_file
import room_collision
import rpf9_fs
import rpf9_model
from rpf9_namehash import name_hash
from rpf9_rename import joaat
from test_interior_pack import check, MILLIMETRE
from test_room_collision import boxes_of, solid_at
from test_room_shell import is_inside
from test_layout_pack import check_archive, check_copies, read_archive

STOCK_INTERIOR = 'levels/levels/americas/interiors/instanced/int_trl_interiors_metadata/int_trl_5'
PARTS, ROOMS, PORTALS, CORNERS, HELD = '0xccab9307', '0xcd20d7a8', '0x89f7e992', '0x4f42aeb3', '0x8e05312c'
LOW, HIGH, MODEL, NAME, OPENING_COUNT = '0xd9ef8236', '0xe78aa618', '0xc8a7b90a', '0x8bfb6095', '0x1f837fb7'
FROM, TO = '0xf470d2fd', '0x9b649621'
COLLISION_VERSION, SHELL_VERSION = 6, 11
LAYER, GROUP, INDOOR_TAGS = '0xffec781a', '0x7850bf1a', (0, -1)      # the tags of nearly every part of a stock interior
LIFTS, STOPS, STOP_PLACE, STOP_DOORS, LIFT_CAB = '0xe4b6e788', '0xd1dd65aa', '0xc928991', ('0x250c04d5', '0x6e2522fa'), '0xabd56717'
OPENING_LIST = '0x4578d050'                    # of an instance: the ids of the openings its doors are in


def number(name):
    return struct.unpack('<Q', name_hash(name))[0]


def looks_inward(portal, room):
    """Whether the corners' normal points into the room."""
    corners = np.array([c[:3] for c in portal[CORNERS]])
    normal = np.cross(corners[1] - corners[0], corners[2] - corners[1])
    centre = (np.array(room[LOW][:3]) + np.array(room[HIGH][:3])) / 2
    return float(np.dot(normal, centre - corners.mean(axis=0))) > 0


def member_tree(folder, file_name, member, kind=None):
    content, system_size, _ = read_archive(folder, file_name, kind)[2][name_hash(member)]
    with open(rpf9_fs.PSO_NAMES) as names_file:
        return rpf9_fs.decode_json(content, json.load(names_file), system_size)


def table_rotations(folder, new):
    """The interior's rotation as the table has it: in its interior value, and in its first packed record, z and w only."""
    _, table, _ = read_archive(folder, pack.map_archive_name(new))
    in_value = struct.unpack_from('<4f', table.value(0, pack.column_index(table, pack.INTERIOR)), room_pack.TABLE_ROTATION_AT)
    column = pack.column_index(table, pack.MAP_RECORDS)
    slot = pack._value_slot(table, 0, column)[1]
    first_record = slot + struct.unpack_from('<I', table.buf, pack.target(table, 0, column) + 4)[0]
    return in_value, (0, 0, *struct.unpack_from('<2f', table.buf, first_record + room_pack.RECORD_TURN_AT))


def solid_triangles(data, system_size):
    """The corners of every triangle that has an area."""
    meshes = [mesh for _, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(data, system_size))]
    corners = np.concatenate([np.asarray(m.positions)[:, :3][np.asarray(m.triangles)] for m in meshes])
    return corners[(corners[:, 0] != corners[:, 1]).any(axis=1) | (corners[:, 0] != corners[:, 2]).any(axis=1)]


def check_cutout(folder, new, layout, models, members_path):
    """The copy of the building has a hole where the door was, and is otherwise the building."""
    cut, name = layout['cutout'], room_pack.cutout_name(new)
    ok = check_archive(folder, name + '.rpf', [name])
    path = layout_pack.read_members(members_path, {(cut['model'], layout_pack.MODEL_VERSION)}).popitem()[1]
    node = rpf9_fs.Browser().resolve(path)
    before = solid_triangles(node.archive.read(node.entry), node.entry.system_size)
    content, system_size, _ = read_archive(folder, name + '.rpf')[2][name_hash(name)]
    after = solid_triangles(content, system_size)
    left = {triangle.tobytes() for triangle in after}
    gone = np.array([triangle for triangle in before if triangle.tobytes() not in left])
    gone = building_cut.placed(cut, gone.reshape(-1, 3)).reshape(-1, 3, 3)
    places = room_pack.in_layout(layout, gone.reshape(-1, 3)).reshape(-1, 3, 3)
    held = [((places >= np.array(low) - MILLIMETRE) & (places <= np.array(high) + MILLIMETRE)).all(axis=(1, 2))
            for low, high, _ in room_pack.cut_boxes(layout)]
    ok &= check('the building lost triangles in every doorway and window, and nowhere else', np.any(held, axis=0).all() and np.any(held, axis=1).all(),
                '%d of %d' % (len(gone), len(before)))
    before, after = (building_cut.placed(cut, corners.reshape(-1, 3)).reshape(-1, 3, 3) for corners in (before, after))
    for opening in layout['openings']:
        if opening.get('window') or 'to' in opening:
            continue
        middle, out = (np.array(opening['low']) + opening['high']) / 2, np.zeros(3)
        out[room_pack.WAY_OUT[opening['side']][0]] = 1
        across = [np.array(room_pack.turned(layout, middle + metres * out)) for metres in (-1, 1)]
        ok &= check('nothing of it is left across the doorway, where the stock one has its door', crossings(before, *across)
                    and not crossings(after, *across), across[0].round(2).tolist())
    return ok


def check_lifts(folder, layout, interior, instance, portals, doors):
    """doors: which of the interior's parts are landing doors."""
    in_openings = {i: portal for portal in portals for i in portal[HELD]}
    ok = check('each door of a lift is held by an opening between two rooms, that is where it is', sorted(in_openings) == doors and all(
        portal[TO] and math.dist(np.mean(portal[CORNERS], axis=0)[:2], interior[PARTS][i]['position'][:2]) < room_pack.DOOR_REACH
        for i, portal in in_openings.items()), len(doors))
    files = [open(os.path.join(folder, 'levels', name), 'rb').read() for name in lift_file.FILE_NAMES]
    with open(rpf9_fs.PSO_NAMES) as names:
        lifts = rpf9_fs.decode_json(files[0], json.load(names), None)[LIFTS]
    own_id = struct.pack('<q', instance['id'])
    expected = {lift_file.object_id(struct.pack('<q', interior[PARTS][i]['id']), own_id): room_pack.turned(
        layout, np.add(layout['origin'], interior[PARTS][i]['position'])) for i in doors}
    stops = {stop[key] & lift_file.MASK: stop[STOP_PLACE][:3] for lift in lifts for stop in lift[STOPS] for key in STOP_DOORS}
    ok &= check('the lift file has a stop at each of these doors, with its id', stops.keys() == expected.keys()
                and all(np.allclose(stops[door], expected[door], atol=2 * MILLIMETRE) for door in expected), len(stops))
    ok &= check('each lift has the game make its cab, and goes up from stop to stop', all(
        lift[LIFT_CAB] == 0 and [s[STOP_PLACE][2] for s in lift[STOPS]] == sorted(s[STOP_PLACE][2] for s in lift[STOPS]) for lift in lifts), len(lifts))
    with open(os.path.join(folder, 'changesets', 'ccs_%s_vehicle.meta' % os.path.basename(folder))) as changeset:
        ok &= check('the pack names the file as a lift file', '<fileType>%s</fileType>' % pack.LIFT_FILE_TYPE in changeset.read() and len(set(files)) == 1)
    return ok


def crossings(triangles, start, end):
    """How many triangles a line from start to end goes through."""
    way, a = end - start, triangles[:, 0]
    e1, e2 = triangles[:, 1] - a, triangles[:, 2] - a
    p = np.cross(way, e2)
    size = (e1 * p).sum(axis=1)
    flat = np.abs(size) < 1e-9
    size[flat] = 1
    s = start - a
    q = np.cross(s, e1)
    u, v, t = (s * p).sum(axis=1) / size, q @ way / size, (e2 * q).sum(axis=1) / size
    return int((~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).sum())


def main(new, layout_path, models_path, members_path, folder):
    layout = room_pack.read_room_layout(layout_path)
    items = layout['items']
    cut = layout.get('cutout')
    models = layout_pack.read_models(models_path, {item['model'] for item in items} | ({cut['model']} if cut else set()))
    copies = layout_pack.copies_of(new, items)
    paths = layout_pack.read_members(members_path, {(needed, layout_pack.MODEL_VERSION) for copy in copies for needed in (copy.model, copy.paper) if needed})
    name = room_pack.interior_name(new)
    ok = check_copies(folder, copies, models, paths, name + '_metadata.rpf', room_pack.definition_name(new))
    ok &= check_archive(folder, name + '_metadata.rpf', [room_pack.definition_name(new)])
    ok &= check_archive(folder, name + '.rpf', [name])
    ok &= check_archive(folder, pack.map_archive_name(new), [new])
    definitions = member_tree(folder, name + '_metadata.rpf', room_pack.definition_name(new))['Archetypes']
    defined = {int(d[NAME], 16) for d in definitions}
    made = {*(number(n) for n in copies.values()), *([number(room_pack.cutout_name(new))] if cut else [])}
    known = {number(item['model']): item['model'] for item in items}
    ok &= check('the definition file defines our interior, the models made for it and other models in it',
                int(definitions[-1][NAME], 16) == number(name) and made <= defined
                and defined <= {number(name), *made, *known}, '%d models' % (len(defined) - 1))
    interior = definitions[-1]
    tree = member_tree(folder, pack.map_archive_name(new), new)
    instance, outside = tree[pack.ENTITIES][0], tree[pack.ENTITIES][1:]
    door_items = [item for item in items if item.get('door')]
    doors = outside[:len(door_items)]
    ok &= check('the map file places it at the origin', int(instance[MODEL], 16) == number(name)
                and np.allclose(instance['position'], layout['origin'], atol=MILLIMETRE), instance['position'])

    ok &= check('turned by the heading, in the map file and both places of the table', all(
        np.allclose(rotation, room_pack.rotation_of(layout), atol=MILLIMETRE) for rotation in (instance['Rotation'], *table_rotations(folder, new))),
        '%.2f degrees' % layout['heading'])
    if cut:
        ok &= check_cutout(folder, new, layout, models, members_path)

    placed = [room_pack.turned_item(layout, item) if item.get('outside') else item for item in layout_pack.placed_items(items, copies)]
    for label, expected, found, origin in (
            ('parts', [p for p in placed if not p.get('outside')], interior[PARTS], np.array(instance['position'])),
            ('door and outer walls', sorted((p for p in placed if p.get('outside')), key=lambda p: not p.get('door')), outside, np.zeros(3))):
        same = len(expected) == len(found) and all(
            int(f[MODEL], 16) == number(e['model']) and np.allclose(origin + f['position'], e['position'], atol=2 * MILLIMETRE)
            and np.allclose(f['Rotation'], [-e['rotation'][0], -e['rotation'][1], -e['rotation'][2], e['rotation'][3]], atol=MILLIMETRE)
            for e, f in zip(expected, found))
        ok &= check('its %s stand where the layout puts them' % label, same, len(found))
    tags = [{(p[LAYER], p[GROUP]) for p in group} for group in (interior[PARTS], outside)]
    ok &= check('its parts are tagged as indoors, the outside as outdoors', tags[0] == {INDOOR_TAGS} and not tags[0] & tags[1], tags)
    everything = interior[PARTS] + tree[pack.ENTITIES]
    ok &= check('every entity has an id of its own', len({e['id'] for e in everything}) == len(everything))

    rooms, portals = interior[ROOMS], interior[PORTALS]
    held = [i for room in rooms for i in room[HELD]]
    lift_doors = [i for i, part in enumerate(p for p in placed if not p.get('outside')) if 'lift' in part]
    ok &= check('there is the outside and a room for each in the layout', len(rooms) == 1 + len(layout['rooms']))
    ok &= check('every part but the doors of a lift is in one room, none in the outside',
                sorted(held + lift_doors) == list(range(len(interior[PARTS])))
                and not rooms[0][HELD], len(held))
    boxes = np.array([[room[LOW][:3], room[HIGH][:3]] for room in rooms])
    together = [boxes[1:, 0].min(axis=0), boxes[1:, 1].max(axis=0)]
    ok &= check('the interior covers all its rooms together, as every stock one does', np.allclose(boxes[0], together, atol=MILLIMETRE)
                and (boxes[0, 1] > boxes[0, 0]).all(), boxes[0].round(2).tolist())
    if lift_doors:
        ok &= check_lifts(folder, layout, interior, instance, portals, lift_doors)
    in_room = all((np.array(corner[:3]) >= boxes[p[FROM], 0] - MILLIMETRE).all() and (np.array(corner[:3]) <= boxes[p[FROM], 1] + MILLIMETRE).all()
                  for p in portals for corner in p[CORNERS])
    ok &= check('and each room holds its openings', in_room)
    ok &= check('each opening leads from its room to the outside, or to the other room',
                [(p[FROM], p[TO]) for p in portals] == [(o['room'] + 1, o['to'] + 1 if 'to' in o else 0) for o in layout['openings']])
    corners = np.array([[c[:3] for c in p[CORNERS]] for p in portals]) + instance['position']
    boxes = np.array([[o['low'], o['high']] for o in layout['openings']])
    ok &= check('and lies where the layout puts it', np.allclose(corners.min(axis=1), boxes[:, 0], atol=2 * MILLIMETRE)
                and np.allclose(corners.max(axis=1), boxes[:, 1], atol=2 * MILLIMETRE))
    stock = next(a for a in member_tree_of(STOCK_INTERIOR) if a['_type'] == hex(room_pack.INTERIOR_TYPE))
    stock_ways = {looks_inward(p, stock[ROOMS][p[FROM]]) for p in stock[PORTALS] if p[TO] == 0}
    ok &= check("its corners turn the way of the stock trailer's",
                len(stock_ways) == 1 and {looks_inward(p, rooms[p[FROM]]) for p in portals} == stock_ways, stock_ways)

    shells = member_tree(folder, name + '.rpf', name, SHELL_VERSION)[ROOMS]
    inside = [[is_inside(shell, np.array(part['position']) + (0, 0, 0.5)) for shell in shells] for part in interior[PARTS]
              if part[MODEL] == hex(number('prop_am_sofa_36a_2s'))]
    ok &= check('it has a shell for each room, and the sofa is inside', len(shells) == len(layout['rooms'])
                and all(any(row) for row in inside), len(inside))

    _, files_table, collisions = read_archive(folder, name + '.rpf', COLLISION_VERSION)
    collision, _, collision_row = collisions[name_hash(name)]
    ok &= check('nothing of the collision lies across its last whole page', len(collision) <= pack.PAGE or not len(collision) % pack.PAGE, '%d bytes' % len(collision))
    shell_row = read_archive(folder, name + '.rpf', SHELL_VERSION)[2][name_hash(name)][2]
    ok &= check('the table links the shell to the collision', files_table.header.rows == 2 and name_hash(name) == pack.list_bytes(
        files_table, shell_row, pack.column_index(files_table, pack.SHELL_COLLISION)))
    boxes = [(low + instance['position'], high + instance['position'], material) for low, high, material in boxes_of(collision)]
    room = room_pack.spaces(layout)[0]
    middle = (np.array(room['low']) + room['high']) / 2
    ways = {kind: [(np.array(o['low']) + o['high']) / 2 for o in layout['openings'] if bool(o.get('window')) == kind] for kind in (False, True)}
    ok &= check('its collision has a floor, and leaves the room and the doorways open',
                solid_at(boxes, np.array([*middle[:2], room['low'][2] - 0.05])) and not solid_at(boxes, middle)
                and not any(solid_at(boxes, way) for way in ways[False]), '%d boxes' % len(boxes))
    in_table = struct.unpack('<6fI', files_table.value(collision_row, pack.column_index(files_table, room_collision.BOX_COLUMN)))
    ok &= check('and the table has its box', np.allclose(in_table[:3], np.min([b[0] for b in boxes], axis=0) - instance['position'], atol=MILLIMETRE)
                and np.allclose(in_table[3:6], np.max([b[1] for b in boxes], axis=0) - instance['position'], atol=MILLIMETRE))

    ids = [p['id'] for p in portals]
    ok &= check('the instance knows its openings, and which one each outer door is in', instance[OPENING_COUNT] == len(portals)
                and instance[OPENING_LIST]['id'] == [ids[room_pack.opening_of(layout, item)] for item in door_items], ids)
    table_bytes, table, _ = read_archive(folder, pack.map_archive_name(new))
    door_ids = b''.join(struct.pack('<q', door['id']) for door in doors)
    ok &= check('the table links it to its outer doors, in both places',
                pack.list_bytes(table, 0, pack.column_index(table, pack.INTERIOR)) == door_ids
                and door_ids in pack.list_bytes(table, 0, pack.column_index(table, pack.MAP_RECORDS)), len(doors))
    value = table.value(0, pack.column_index(table, pack.INTERIOR))
    ok &= check('the table calls it furnished', struct.unpack_from('<I', value, room_pack.TABLE_EMPTY_AT)[0] == room_pack.FURNISHED)
    donor = pack.split_donor(room_pack.SIMPLE_MAP)[1]
    ok &= check('nothing names the stock interior', donor not in table_bytes
                and not any(old in table_bytes for old in STOCK_NAMES))
    slot = pack._value_slot(table, 0, pack.column_index(table, pack.MAP_TYPES))[1]
    _, at, count = struct.unpack_from('<III', table_bytes, slot)
    needs = set(struct.unpack_from('<%dI' % count, table_bytes, slot + at))
    stock_models = [models[i['model']] for i in items if not layout_pack.is_copied(i) and number(i['model']) not in defined]
    ok &= check('every other definition is in a file the map file has the game load', joaat(room_pack.definition_name(new)) in needs
                and all(not files or needs & set(files) for m in stock_models for files in (m.regional, m.masters))
                and joaat(layout_pack.types_name(new)) not in needs, count)
    order = open(os.path.join(folder, 'changesets', 'ccs_%s_vehicle.meta' % new)).read()
    ok &= check('the pack mounts the map file last', order.rindex('/levels/') == order.index('/levels/%s<' % pack.map_archive_name(new)))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


STOCK_NAMES = (bytes.fromhex('50d17e1157c95681'),)      # the simplest stock interior's own name


def member_tree_of(path):
    return pack.read_map(rpf9_fs.Browser(), path)[1]['Archetypes']


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:6]))
