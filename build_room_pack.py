"""Build an add-on pack with an interior of our own: rooms, openings and stock models, loaded as the game loads its own.

LAYOUT.json, all in world coordinates (metres):
  {"origin": [x, y, z],
   "heading":  degrees the finished interior is turned by, counterclockwise about its origin; 0 when left out,
   "rooms":    [{"low": [x, y, z], "high": [x, y, z]}],
   "openings": [{"room": index, "side": "north" | "south" | "east" | "west", "low": [x, y, z], "high": [x, y, z]}],
   "items":    [as in build_layout_pack.py, and "outside": true for what belongs to the open map, "door": true with it
                for the outer door],
   "cutout":   {"model": name, "position": [x, y, z], "boxes": [{"low": [x, y, z], "high": [x, y, z]}]} and
   "doorway":  {"low": [x, y, z], "high": [x, y, z], "aside": [x, y, z]}, for one in a stock building}
All but the origin and the cutout's position are written as if the heading were 0.
A room is a box, from wall to wall and from floor to ceiling. An opening is where a room can be entered or seen into from outside; its box is flat, and side is the
way out through it. 
A cutout is a copy of the building's model, NEW_cutout, without the triangles in the boxes: the fake door and threshold.
The doorway is where the building's collision is cleared, and how far aside its pieces go (doorway_panels.py). The pack only
defines it. The loader mod has the game show it in place of the building, and opens the building's collision.
The game draws an interior's own parts from inside, and from outside only through its openings. What shows from outside,
the outer walls and the roof, belongs to the open map, and is not drawn from inside. So a building needs both.

It gets the files every furnished stock interior has under its own name: a shell (room_shell.py) and collision
(room_collision.py). The definition is added to a stock definition file that has every type it needs. The map file is that of the simplest
stock interior: one instance, one outer door.

usage: build_room_pack.py NEW LAYOUT.json MODELS.tsv MEMBERS.tsv OUT      writes OUT/pack/NEW
"""
import itertools
import json
import math
import struct
import sys

import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
from build_layout_pack import ENTITY_TYPE, field_offsets
import rpf9_fs
from pres_decode import ParsedResource
from rpf9_namehash import name_hash
from rpf9_rename import joaat
import building_cut
import room_collision
import room_shell

PORT = 'levels/levels/americas/map/environment/island_01/city/port/po_metadata/#'
SIMPLE_MAP, SIMPLE_DEFINITION = PORT + '19f45357d0fa831c', PORT + '439bcd0e31a9634d'
DEFINITION_HOST = 'levels/levels/americas/interiors/instanced/int_brm_interiors_metadata/int_brm_2'

INTERIOR_TYPE, ROOM_TYPE, PORTAL_TYPE, INSTANCE_TYPE = 0x10506455, 0x0B1811F1, 0x995072CA, 0x09CC28BE
POINTERS, NUMBERS, VECTORS = 0x07, 0x15, 0x33                      # block types of plain values

PARTS, ROOMS, PORTALS = 0xCCAB9307, 0xCD20D7A8, 0x89F7E992         # lists of an interior
LOW, HIGH, LOD_DISTANCE = 0xD9EF8236, 0xE78AA618, 0xBF74DFA7
MODEL_SHORT_NAME = 0x66D9CB52
LOD_RADII = 4                                                      # stock: 3 to 4 times the interior's radius
ROOM_NAME, ROOM_LIGHT, ROOM_LIGHT_2 = 0xE6E17F14, 0xA261E0A9, 0xC208509C
ROOM_OPENINGS, ROOM_PARTS = 0x41E225B3, 0x8E05312C
INDOOR_LIGHT, INDOOR_LIGHT_2 = 0xB94808FA, 0xEFC59B0E              # as in int_trl_5's room
OPENING_ID, OPENING_FROM, OPENING_TO, CORNERS = 0x1B60404D, 0xF470D2FD, 0x9B649621, 0x4F42AEB3
INSTANCE_OPENINGS = 0x1F837FB7
WAY_OUT = {'north': (1, True), 'south': (1, False), 'east': (0, True), 'west': (0, False)}
WALL_ROOM = 0.3                                                    # metres outside a room for its walls
MAP_LAYER, MAP_GROUP = 0xFFEC781A, 0x7850BF1A                      # tags of a placement: on every one of the open map;
INDOORS, NO_GROUP = 0, -1                                          # a part tagged as outdoors vanishes from inside
OUTSIDE = 0                                                        # every interior's room 0
MOST_DEFINITION_FILES = 31                                         # the game keeps their count in five bits
DOOR_OPENING = 2                                                   # which of the simple interior's three is its door's

TABLE_OPENINGS_AT, RECORD_OPENINGS_AT = 16, 52                     # byte offsets of the opening count
TABLE_ROTATION_AT = 68                                             # as in the map file: not inverted, unlike a placement's
RECORD_TURN_AT = 56                                                # its z and w only; the collision is placed by this one
TABLE_EMPTY_AT, RECORD_EMPTY_AT, FURNISHED = 92, 0, 0              # 1 on exactly the interiors without collision
# Seen from inside, an opening's corners start at its top right and go down first. The right-hand end by side:
RIGHT_END = {'north': (0, 'high'), 'south': (0, 'low'), 'east': (1, 'low'), 'west': (1, 'high')}


def read_room_layout(path):
    with open(path) as f:
        layout = json.load(f)
    layout['items'] = layout_pack.checked_items(layout['items'])
    if not math.isfinite(layout.setdefault('heading', 0)):
        raise ValueError('bad heading %r' % layout['heading'])
    boxes = layout['rooms'] + layout['openings'] + [*layout.get('cutout', {}).get('boxes', []), *(layout[k] for k in ('doorway',) if k in layout)]
    if not layout['rooms'] or len(layout['openings']) != 1:
        raise ValueError('a layout needs a room and, for now, exactly one opening')
    for box in boxes:
        if not all(math.isfinite(v) for v in box['low'] + box['high']) or any(a > b for a, b in zip(box['low'], box['high'])):
            raise ValueError('bad box %r' % box)
    for opening in layout['openings']:
        if opening['side'] not in RIGHT_END or not 0 <= opening['room'] < len(layout['rooms']):
            raise ValueError('bad opening %r' % opening)
    return layout


def interior_name(new):
    return new + '_interior'


def definition_name(new):
    return new + '_definition'


def local(point, origin):
    return [a - b for a, b in zip(point, origin)]


def opening_corners(opening, origin):
    axis, right = RIGHT_END[opening['side']]
    low, high = local(opening['low'], origin), local(opening['high'], origin)
    ends = {'low': low[axis], 'high': high[axis]}
    left = 'low' if right == 'high' else 'high'
    corners = []
    for end, z in ((right, high[2]), (right, low[2]), (left, low[2]), (left, high[2])):
        corner = [(a + b) / 2 for a, b in zip(low, high)]
        corner[axis], corner[2] = ends[end], z
        corners.append(corner + [0.0])
    return corners


def rotation_of(layout):
    half = math.radians(layout['heading']) / 2
    return [0.0, 0.0, math.sin(half), math.cos(half)]


def turned(layout, point):
    """Where a point of the layout is in the world."""
    return [o + v for o, v in zip(layout['origin'], layout_pack.rotated(rotation_of(layout), local(point, layout['origin'])))]


def turned_item(layout, item):
    (ax, ay, az, aw), (bx, by, bz, bw) = rotation_of(layout), item['rotation']
    rotation = [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]
    return {**item, 'position': turned(layout, item['position']), 'rotation': rotation}


def room_of(item, rooms):
    """1-based room that holds the item's origin; the nearest when none does, as for a wall between two."""
    def distance(room):
        return math.dist(item['position'], [min(max(v, a), b) for v, a, b in zip(item['position'], room['low'], room['high'])])
    return 1 + min(range(len(rooms)), key=lambda i: distance(rooms[i]))


class Record:
    """A copy of a stock record, with fields set by their hashes."""

    def __init__(self, resource, content, record_type, index=0):
        definition = resource.structs[record_type]
        block = next(b for b in resource.blocks if b['type'] == record_type)
        start = block['pos'] + index * definition['size']
        self.data, self.offsets = bytearray(content[start:start + definition['size']]), field_offsets(definition)

    def put(self, field, layout, *values):
        struct.pack_into(layout, self.data, self.offsets[field], *values)

    def put_list(self, field, reference, count):
        self.put(field, '<QHH', reference, count, count)


def outer_box(layout):
    """Round every room and its walls."""
    return [[pick(room[end][k] for room in layout['rooms']) + margin for k in range(3)]
            for end, pick, margin in (('low', min, -WALL_ROOM), ('high', max, WALL_ROOM))]


def openings_of(layout, room_index):
    """[(axis, whether towards its high end, low, high)] of a room's openings, in the interior's own coordinates."""
    origin = layout['origin']
    return [(*WAY_OUT[o['side']], np.array(local(o['low'], origin)), np.array(local(o['high'], origin)))
            for o in layout['openings'] if o['room'] == room_index]


def room_boxes(layout, room_index):
    """The boxes that make up the inside of a room: itself, and each doorway as far as its opening."""
    room = layout['rooms'][room_index]
    low, high = (np.array(local(room[end], layout['origin'])) for end in ('low', 'high'))
    boxes = [(low, high)]
    for axis, top, opening_low, opening_high in openings_of(layout, room_index):
        doorway_low, doorway_high = opening_low.copy(), opening_high.copy()
        doorway_low[axis], doorway_high[axis] = ((high[axis], opening_high[axis]) if top else
                                                 (opening_low[axis], low[axis]))
        boxes.append((doorway_low, doorway_high))
    return boxes


def room_bounds(layout, room_index):
    """The box of a room and its doorways."""
    boxes = room_boxes(layout, room_index)
    return np.min([low for low, _ in boxes], axis=0), np.max([high for _, high in boxes], axis=0)


def definition_file(browser, new, layout, parts, definitions):
    """The definition file: a stock one that now defines only our interior and, as stock ones do, the models in it.
    definitions: their records. Records with an id go in the places of the stock ones, since the file has a table made
    for exactly those."""
    simple, _, simple_size = pack.read_map(browser, SIMPLE_DEFINITION)
    source = ParsedResource(simple, system_size=simple_size)
    host, _, host_size = pack.read_map(browser, DEFINITION_HOST)
    writer = layout_pack.BlockWriter(host, host_size)
    for record_type in (INTERIOR_TYPE, ROOM_TYPE, PORTAL_TYPE):
        if writer.resource.structs[record_type]['members'] != source.structs[record_type]['members']:
            raise ValueError('the two stock files lay out %#x differently' % record_type)
    pointer_block, number_block = writer.block_of(POINTERS), writer.block_of(NUMBERS)
    origin = layout['origin']

    entity_type = writer.resource.structs[ENTITY_TYPE]
    entity = plain_entity(browser)
    entity.put(MAP_LAYER, '<i', INDOORS)
    entity.put(MAP_GROUP, '<i', NO_GROUP)
    entity = bytes(entity.data)
    local_parts = [{**part, 'position': local(part['position'], origin)} for part in parts]
    part_references = [writer.overwrite(writer.block_of(ENTITY_TYPE), i, layout_pack.entity_record(
        entity, field_offsets(entity_type), interior_name(new), i, part)) for i, part in enumerate(local_parts)]

    rooms = [Record(source, simple, ROOM_TYPE, OUTSIDE)]
    for number, box in enumerate(layout['rooms'], 1):
        room = Record(source, simple, ROOM_TYPE, 1)
        held = [i for i, part in enumerate(parts) if room_of(part, layout['rooms']) == number]
        low, high = room_bounds(layout, number - 1)
        room.put(ROOM_NAME, '<I', joaat('%s_room%d' % (new, number)))
        room.put(LOW, '<4f', *low, low[0])
        room.put(HIGH, '<4f', *high, high[0])
        room.put(ROOM_LIGHT, '<I', INDOOR_LIGHT)
        room.put(ROOM_LIGHT_2, '<I', INDOOR_LIGHT_2)
        room.put(ROOM_OPENINGS, '<I', sum(o['room'] == number - 1 for o in layout['openings']))
        room.put_list(ROOM_PARTS, writer.add(number_block, struct.pack('<%dI' % len(held), *held)), len(held))
        rooms.append(room)
    # The box of the room called outside is where the interior is: all its rooms together, in every furnished stock one.
    # With an empty box the game never takes the camera to be inside.
    bounds = [room_bounds(layout, i) for i in range(len(layout['rooms']))]
    low, high = np.min([b[0] for b in bounds], axis=0), np.max([b[1] for b in bounds], axis=0)
    rooms[OUTSIDE].put(LOW, '<4f', *low, low[0])
    rooms[OUTSIDE].put(HIGH, '<4f', *high, high[0])
    rooms[OUTSIDE].put(ROOM_OPENINGS, '<I', len(layout['openings']))

    portals = []
    for i, opening in enumerate(layout['openings']):
        portal = Record(source, simple, PORTAL_TYPE, DOOR_OPENING)
        corners = opening_corners(opening, origin)
        portal.put(OPENING_ID, '8s', opening_id(new, i))
        portal.put(OPENING_FROM, '<I', opening['room'] + 1)
        portal.put(OPENING_TO, '<I', OUTSIDE)
        portal.put_list(CORNERS, writer.add(writer.block_of(VECTORS), b''.join(struct.pack('<4f', *c) for c in corners)), 4)
        portals.append(portal)

    interior = Record(source, simple, INTERIOR_TYPE)
    interior.data[:] = pack.replaced(interior.data, interior_names(interior, new))
    low, high = (local(point, origin) for point in outer_box(layout))
    interior.put(LOW, '<3f', *low)
    interior.put(HIGH, '<3f', *high)
    interior.put(LOD_DISTANCE, '<f', LOD_RADII * math.dist(low, high) / 2)
    for field in layout_pack.UNIQUE_IDS:
        interior.put(field, '8s', name_hash(interior_name(new) + '/definition'))
    interior.put_list(PARTS, writer.add_pointers(pointer_block, part_references), len(part_references))
    interior.put_list(ROOMS, writer.add(writer.block_of(ROOM_TYPE), b''.join(room.data for room in rooms)), len(rooms))
    openings = [writer.overwrite(writer.block_of(PORTAL_TYPE), i, bytes(portal.data)) for i, portal in enumerate(portals)]
    interior.put_list(PORTALS, openings[0], len(openings))
    references = [writer.overwrite(writer.block_of(layout_pack.MODEL_TYPE), i, record) for i, record in enumerate(definitions)]
    references.append(writer.overwrite(writer.block_of(INTERIOR_TYPE), 0, bytes(interior.data)))
    return writer.finish({layout_pack.TYPES_LIST: (writer.add_pointers(pointer_block, references), len(references))})


def opening_id(new, index):
    return name_hash('%s/opening%d' % (interior_name(new), index))


def interior_names(interior, new):
    """[(stock name bytes, ours)] of the simple interior, 64 and 32 bits."""
    old_name = bytes(interior.data[interior.offsets[layout_pack.MODEL_NAME]:][:8])
    old_short = bytes(interior.data[interior.offsets[MODEL_SHORT_NAME]:][:4])
    return [(old_name, name_hash(interior_name(new))), (old_short, struct.pack('<I', joaat(interior_name(new))))]



def plain_entity(browser):
    """A stock placement with nothing special about it."""
    content, _, system_size = pack.read_map(browser, layout_pack.TEMPLATE)
    return Record(ParsedResource(content, system_size=system_size), content, ENTITY_TYPE)


def definition_archive(browser, new, layout, parts, definitions):
    made = definition_file(browser, new, layout, parts, definitions)
    folder, name = pack.split_donor(layout_pack.TYPES_TEMPLATE)
    table, row = pack.stock_row(browser, folder, name, pack.JOAAT_COLUMN)
    return pack.archive(table, [pack.member(table, row, definition_name(new), made, len(made),
                                            [(name, name_hash(definition_name(new)))])])


def room_files_archive(browser, new, layout):
    """The archive of the interior's collision and shell, both under the interior's own name. The shell's table row names
    the collision; without that the game never loads it."""
    table, row, donor = room_collision.donor_file(browser)
    pairs = [(room_collision.DONOR, name_hash(interior_name(new)))]
    rooms = [(*room_boxes(layout, i)[0], openings_of(layout, i)) for i in range(len(layout['rooms']))]
    made, low, high = room_collision.collision_file(donor, rooms)
    collision = pack.member(table, row, interior_name(new), made, len(made), pairs)
    collision.values[pack.column_index(table, room_collision.BOX_COLUMN)] = struct.pack('<6fI', *low, *high, 0)
    shell = room_shell.shell_file(browser, [room_boxes(layout, i) for i in range(len(layout['rooms']))])
    _, shell_row = pack.stock_row(browser, room_collision.DONOR_FOLDER, room_collision.DONOR, pack.SHELL_COLLISION)
    return pack.archive(table, [collision, pack.member(table, shell_row, interior_name(new), shell, len(shell), pairs)])


def map_archive(browser, new, layout, outside, models, needs):
    """The archive of the map file: the instance, its outer door and the outside of the building.
    outside: the placed items, the door first."""
    folder, stock_name = pack.split_donor(SIMPLE_MAP)
    content, tree, system_size = pack.read_map(browser, SIMPLE_MAP)
    simple, _, simple_size = pack.read_map(browser, SIMPLE_DEFINITION)
    simple_resource = ParsedResource(simple, system_size=simple_size)
    stock_instance = pack.instance_of(tree)
    stock_door, = (e for e in tree[pack.ENTITIES] if e is not stock_instance)
    stock_opening = Record(simple_resource, simple, PORTAL_TYPE, DOOR_OPENING)

    points = [*(turned(layout, corner) for corner in itertools.product(*zip(*outer_box(layout)))), *(c for item in outside for c in layout_pack.corners(item, models))]
    low, high = np.min(points, axis=0).tolist(), np.max(points, axis=0).tolist()
    boxes = ([v - layout_pack.STREAM_MARGIN for v in low], [v + layout_pack.STREAM_MARGIN for v in high], low, high)
    pairs = [(stock_name, name_hash(new)), (struct.pack('<I', int(tree['name'], 16)), struct.pack('<I', joaat(new))),
             (struct.pack('<q', stock_instance['id']), name_hash(new + '/instance')),
             (struct.pack('<q', stock_door['id']), layout_pack.entity_id(new, 0)),
             (bytes(stock_opening.data[stock_opening.offsets[OPENING_ID]:][:8]), opening_id(new, 0))]
    pairs += interior_names(Record(simple_resource, simple, INTERIOR_TYPE), new)
    moves = [(stock_instance['position'], layout['origin'])] + [(tree[f][:3], box) for f, box in zip(pack.BOXES, boxes)]
    for old, target in moves:
        at = pack.find_vector(content, old)
        pairs += [(content[at + 4 * k:at + 4 * k + 4], struct.pack('<f', target[k])) for k in range(3)]
    if len({old for old, _ in pairs}) != len(pairs):
        raise ValueError('the stock interior has one value in two places')

    changed = pack.replaced(content, pairs)
    writer = layout_pack.BlockWriter(changed, system_size)
    instance = Record(writer.resource, changed, INSTANCE_TYPE)
    instance.put(INSTANCE_OPENINGS, '<I', len(layout['openings']))
    instance.put(layout_pack.ROTATION, '<4f', *rotation_of(layout))
    offsets = field_offsets(writer.resource.structs[ENTITY_TYPE])
    entity = bytes(plain_entity(browser).data)
    for number in (writer.block_of(INSTANCE_TYPE), writer.block_of(ENTITY_TYPE)):
        writer.clear(number)
    references = [writer.add(writer.block_of(INSTANCE_TYPE), bytes(instance.data))]
    references += [writer.add(writer.block_of(ENTITY_TYPE), layout_pack.entity_record(entity, offsets, new, i, item))
                   for i, item in enumerate(outside)]
    pointers = writer.add_pointers(writer.block_of(POINTERS), references)
    made = writer.finish({pack.ENTITIES: (pointers, len(references))})

    table, row = pack.stock_row(browser, folder, stock_name)
    member = pack.member(table, row, new, made, len(made), pairs, needs)
    set_table_record(member, table, len(layout['openings']), rotation_of(layout))
    return pack.archive(table, [member])


def set_table_record(member, table, count, rotation):
    """What the table says of the interior, in its interior value and in the first packed record: its turn, how many
    openings it has, and that it is a furnished one, with collision of its own."""
    column = pack.column_index(table, pack.INTERIOR)
    value = bytearray(member.values[column])
    struct.pack_into('<I', value, TABLE_OPENINGS_AT, count)
    struct.pack_into('<I', value, TABLE_EMPTY_AT, FURNISHED)
    struct.pack_into('<4f', value, TABLE_ROTATION_AT, *rotation)
    member.values[column] = bytes(value)
    records = bytearray(member.lists[pack.MAP_RECORDS])
    first_record = struct.unpack_from('<I', records, 4)[0] - member.record_shift
    struct.pack_into('<I', records, first_record + RECORD_OPENINGS_AT, count)
    struct.pack_into('<I', records, first_record + RECORD_EMPTY_AT, FURNISHED)
    struct.pack_into('<2f', records, first_record + RECORD_TURN_AT, *rotation[2:])
    member.lists[pack.MAP_RECORDS] = bytes(records)


def own_definitions(browser, stock_parts, models, paths):
    """{model: its stock definition}, for the interior's file to define as stock ones do. Models with extensions, such as
    lamps, are left to the stock files: their definitions lead on to other records."""
    own = {}
    for model in sorted(stock_parts):
        path = paths['#' + models[model].definition, layout_pack.TYPES_VERSION]
        record, _, extended = layout_pack.stock_definition(browser, path, model)
        if not extended:
            own[model] = record
    return own


def cutout_name(new):
    return new + '_cutout'


def cutout(browser, new, layout, models, members_path):
    """(archive, definition) of the copy of the building without its fake door."""
    cut, name = layout['cutout'], cutout_name(new)
    model = cut['model']
    turn = np.array([turned({**layout, 'origin': [0, 0, 0]}, axis) for axis in np.eye(3)])

    def in_box(points, box):
        in_layout = (points + cut['position'] - layout['origin']) @ turn.T + layout['origin']
        return ((in_layout >= box['low']) & (in_layout <= box['high'])).all(axis=1)

    def change(data, system_size):
        for box in cut['boxes']:
            data, removed = building_cut.without_box(data, system_size, lambda points, box=box: in_box(points, box))
            if not removed:
                raise ValueError('nothing of %s is in %r' % (model, box))
        return data

    paths = layout_pack.copy_paths({(model, None): name}, models, members_path)
    folder, _, _ = paths[model, layout_pack.MODEL_VERSION].rpartition('/')
    table, member = layout_pack.copied_model(browser, folder, model, name, change)
    path = paths['#' + models[model].definition, layout_pack.TYPES_VERSION]
    return pack.archive(table, [member]), layout_pack.definition_record(browser, path, model, layout_pack.NO_STRETCH, name, True)


def build(browser, new, layout, models, members_path):
    """{file name: archive}; what a file needs is mounted before it."""
    items = layout['items']
    copies = layout_pack.copies_of(new, items)
    if any(item.get('outside') and item['stretch'] != layout_pack.NO_STRETCH for item in items):
        raise ValueError('a stretched model cannot be outside yet: its definition is the interior\'s own')
    placed = layout_pack.placed_items(items, copies)
    parts = [p for p in placed if not p.get('outside')]
    outside = sorted((turned_item(layout, p) for p in placed if p.get('outside')), key=lambda p: not p.get('door'))
    if sum(bool(p.get('door')) for p in outside) != 1:
        raise ValueError('an interior needs, for now, exactly one outer door')
    stock_parts = {item['model'] for item in items if not item.get('outside') and item['stretch'] == layout_pack.NO_STRETCH
                   and models[item['model']].definition}          # one only in a master list is left to that file
    paths = layout_pack.copy_paths(copies, models, members_path, stock_parts)
    own = own_definitions(browser, stock_parts, models, paths)
    needs = layout_pack.stock_types([item for item in items if item['model'] not in own], models) + [joaat(definition_name(new))]
    if len(needs) > MOST_DEFINITION_FILES:
        raise ValueError('the models need %d definition files; a map file can load %d' % (len(needs), MOST_DEFINITION_FILES))
    records = [*own.values(), *layout_pack.copy_definitions(browser, copies, models, paths)]
    archives = layout_pack.copy_archives(browser, new, copies, paths)
    if 'cutout' in layout:
        archives[cutout_name(new) + '.rpf'], record = cutout(browser, new, layout, models, members_path)
        records.append(record)
    archives[interior_name(new) + '.rpf'] = room_files_archive(browser, new, layout)
    archives[interior_name(new) + '_metadata.rpf'] = definition_archive(browser, new, layout, parts, records)
    archives[pack.map_archive_name(new)] = map_archive(browser, new, layout, outside, models, needs)
    return archives


def main(new, layout_path, models_path, members_path, out):
    layout = read_room_layout(layout_path)
    wanted = {item['model'] for item in layout['items']} | {layout[k]['model'] for k in ('cutout',) if k in layout}
    models = layout_pack.read_models(models_path, wanted)
    pack.write_pack(new, build(rpf9_fs.Browser(), new, layout, models, members_path), out)


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    main(*sys.argv[1:6])
