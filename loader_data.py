"""Write what the loader mod needs to know of an interior: its pack, and how to open the stock building it is in.

usage: loader_data.py ID INTERIOR.json MEMBERS.tsv OUT.json

Nothing about the building has to be looked up by hand. Its collision files are those in its own archive that have pieces
in the doorway; its occluders, the shapes that hide what is behind them, all those of the whole map that reach into the rooms. The mod compares every byte named here with the game's before it changes anything.
"""
import itertools
import json
import os
import struct
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_interior_pack as pack
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import doorway_panels
import room_collision
import rpf9_bounds
import rpf9_fs
import rpf9_model
from pres_decode import ParsedResource
from rpf9_namehash import name_hash

MAP_VERSION, COLLISION_VERSION = 73, 6
MAP_BOX_AT = 48                                          # in a map file's box value: the box of what is in it
# Every map file with occluders in it, from tools/occluders.c: archive, place of its table, name, blocks of boxes, blocks of
# shapes, and the box of what is in it, to a decimetre.
# The sheets under the ground are in a table of their own; the game knows them by other names, so the mod cannot find them.
GROUND_TABLE = 0xCE1847000
OCCLUDER_FILES, LIST_STEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'occluder_files.tsv'), 0.1
# A shape: where its points are, the number of a block from 1 and the offset in it, then how many bytes of points there are,
# and how many triangles come after them.
SHAPE_TYPE, SHAPE_BYTES, SHAPE_DATA_AT, BLOCK_BITS = 0xA36C4EAD, 64, 40, 20
POINT_BYTES, TRIANGLE_BYTES = 12, 3                      # three floats; the numbers of three points
# The other kind, used in the city: boxes. Each is its low and high corner and three axes, four floats each; the corners are
# measured along the box's own axes, not the map's.
BOX_TYPE, BOX_BYTES = 0x3A282E1D, 80


def rows_reaching(table, version, column, box_at, low, high):
    """Rows of a table for files of a version whose box, two points in a column, reaches into low to high."""
    if column not in [c.name_hash for c in table.columns]:
        return
    at = pack.column_index(table, column)
    for row in range(table.header.rows):
        value = table.value(row, at)
        if value is None or table.location(row).resource_version != version:
            continue
        box = np.array(struct.unpack_from('<6f', value, box_at)).reshape(2, 3)
        if (box[0] <= high).all() and (box[1] >= low).all():
            yield row


def name_of(table, row):
    return bytes(table.value(row, pack.column_index(table, pack.NAME_COLUMN)))


def world_box(layout, box):
    corners = [room_pack.turned(layout, corner) for corner in itertools.product(*zip(box['low'], box['high']))]
    return np.min(corners, axis=0), np.max(corners, axis=0)


def collision_files(browser, layout, archive):
    """(name, resource) of every collision file of the building's archive that reaches the old doorways or the rooms."""
    table = pack.stock_table(browser, archive)
    boxes = [*layout['doorways'], *room_pack.spaces(layout)]
    everything = {'low': np.min([box['low'] for box in boxes], axis=0), 'high': np.max([box['high'] for box in boxes], axis=0)}
    for row in rows_reaching(table, COLLISION_VERSION, room_collision.BOX_COLUMN, 0, *world_box(layout, everything)):
        yield name_of(table, row).hex(), rpf9_model.Resource(pack.row_content(browser, archive, table, row), table.location(row).system_size)


def collision_panels(browser, layout, archive):
    """What is in the old doorways and in the rooms."""
    found = []
    for name, resource in collision_files(browser, layout, archive):
        for part, shift, corners in doorway_panels.panels(layout, resource):
            found.append({'file': name, 'part': list(part), 'shift': shift,
                          'corners': [[corner, *place] for corner, place in corners.items()]})
    return found


def reaches_rooms(layout, triangles):
    """Whether any of the triangles is in a room, seen square to the house. A shape can be of several houses, or of the ground."""
    corners = room_pack.in_layout(layout, triangles.reshape(-1, 3)).reshape(-1, 3, 3)
    rooms = room_pack.spaces(layout)
    low, high = np.min([room['low'] for room in rooms], axis=0), np.max([room['high'] for room in rooms], axis=0)
    corners = corners[((corners.min(axis=1) <= high) & (corners.max(axis=1) >= low)).all(axis=1)]
    if not len(corners):
        return False
    for room in rooms:
        near = (corners.min(axis=1) <= room['high']).all(axis=1) & (corners.max(axis=1) >= room['low']).all(axis=1)
        if any(doorway_panels.cuts_box(triangle, room['low'], room['high']) for triangle in corners[near]):
            return True
    return False


def files_with_occluders(browser, low, high):
    """[(name, content, blocks, whether it is of the ground)] of every map file of the game that holds occluders and reaches into a box."""
    wanted, found = {}, []
    with open(OCCLUDER_FILES) as lines:
        for line in lines:
            archive, table_at, name, _, _, *box = line.split('\t')
            box = np.array(box, dtype=float).reshape(2, 3)
            if (box[0] <= high + LIST_STEP).all() and (box[1] >= low - LIST_STEP).all():
                wanted.setdefault((archive, int(table_at, 16)), set()).add(name)
    for (archive, table_at), names in wanted.items():
        table = pack.table_at(browser, archive, table_at)
        for row in rows_reaching(table, MAP_VERSION, pack.MAP_BOX, MAP_BOX_AT, low, high):
            name = name_of(table, row).hex()
            if name in names:
                content = pack.content_at(browser, archive, table_at, table, row)
                found.append((name, content, ParsedResource(content, system_size=table.location(row).system_size).blocks, table_at == GROUND_TABLE))
    return found


def occluder_shapes(layout, name, content, blocks):
    """The shapes of a map file that reach into the rooms."""
    found = []
    for shape in structs_of(content, blocks, SHAPE_TYPE, SHAPE_BYTES):
        reference, point_bytes, triangle_count = struct.unpack_from('<QHH', shape, SHAPE_DATA_AT)
        number, at, points = (reference & (1 << BLOCK_BITS) - 1) - 1, reference >> BLOCK_BITS, point_bytes // POINT_BYTES
        data = content[blocks[number]['pos'] + at:][:point_bytes + triangle_count * TRIANGLE_BYTES]
        triangles = data[point_bytes:]
        places = np.frombuffer(data, '<f4', points * 3).reshape(-1, 3)
        if reaches_rooms(layout, places[np.frombuffer(triangles, 'u1').reshape(-1, 3)]):
            found.append({'file': name, 'block': number, 'at': at, 'points': points,
                          'first_point': list(struct.unpack_from('<3I', data)), 'triangles': list(triangles)})
    return found


def structs_of(content, blocks, kind, size):
    """The bytes of every struct of a type in a parsed file."""
    return [content[at:at + size] for block in blocks if block['type'] == kind
            for at in range(block['pos'], block['pos'] + block['size'] - size + 1, size)]


def box_corners(box):
    """The corners of an occluder box on the map. box: its floats, five rows of four."""
    return np.array([np.array(corner) @ box[2:, :3] for corner in itertools.product(*zip(box[0, :3], box[1, :3]))])


def occluder_boxes(layout, name, content, blocks):
    """The boxes of a map file that reach into the rooms."""
    found = []
    for number, block in enumerate(blocks):
        if block['type'] != BOX_TYPE:
            continue
        for at in range(0, block['size'] - BOX_BYTES + 1, BOX_BYTES):
            data = content[block['pos'] + at:][:BOX_BYTES]
            corners = room_pack.in_layout(layout, box_corners(np.frombuffer(data, '<f4').reshape(5, 4)))
            low, high = corners.min(axis=0), corners.max(axis=0)
            if any((low <= room['high']).all() and (high >= room['low']).all() for room in room_pack.spaces(layout)):
                found.append({'file': name, 'block': number, 'at': at, 'stored': list(struct.unpack('<20I', data))})
    return found


def building_archive(layout, members_path):
    """The archive that holds the building's model, and its collision."""
    return layout_pack.read_members(members_path, {(layout['cutout']['model'], layout_pack.MODEL_VERSION)}).popitem()[1].rpartition('/')[0]


def model_name(model):
    """The hex of a model's table name; one whose name nobody knows is given as # and its number."""
    return bytes.fromhex(model[1:])[::-1].hex() if model.startswith('#') else name_hash(model).hex()


def building(browser, new, layout, members_path):
    cut, archive = layout['cutout'], building_archive(layout, members_path)
    panels = collision_panels(browser, layout, archive)
    if not panels:
        raise ValueError('nothing solid of %s is in the doorway: is its box right?' % cut['model'])
    ends = [world_box(layout, room) for room in room_pack.spaces(layout)]
    files = files_with_occluders(browser, np.min([low for low, _ in ends], axis=0), np.max([high for _, high in ends], axis=0))
    shapes = []
    for *file, is_ground in files:
        reaching = occluder_shapes(layout, *file)
        if reaching and is_ground:
            raise ValueError('a room is below the ground, which would hide it from outside: raise its floor')
        shapes += reaching
    also = [{'position': part['position'], 'model': name_hash(part['model']).hex(), 'cutout': name_hash(room_pack.cutout_name(new, number)).hex()}
            for number, part in enumerate(room_pack.cutouts(layout)) if number]
    return {**({'also': also} if also else {}), 'position': cut['position'], 'model': name_hash(cut['model']).hex(),
            'cutout': name_hash(room_pack.cutout_name(new)).hex(), 'panels': panels,
            'hidden': [{'position': prop['position'], 'model': model_name(prop['model'])} for prop in layout.get('hidden', [])],
            'occluders': shapes, 'occluder_boxes': [box for file in files for box in occluder_boxes(layout, *file[:3])]}


def loader_data(browser, new, layout, members_path):
    room = layout['rooms'][0]
    middle = [(a + b) / 2 for a, b in zip(room['low'], room['high'])]
    return {'pack': new, 'map_file': name_hash(new).hex(), 'inside': [round(v, 3) for v in room_pack.turned(layout, middle)],
            'building': building(browser, new, layout, members_path) if 'cutout' in layout else None}


def main(new, layout_path, members_path, out_path):
    data = loader_data(rpf9_fs.Browser(), new, room_pack.read_room_layout(layout_path), members_path)
    with open(out_path, 'w') as out:
        json.dump(data, out, separators=(',', ':'))
    made = data['building']
    print('%s: %s' % (new, 'stands alone' if made is None else '%d collision files, %d corners of the old doorway and filling moved, %d occluders, %d occluder boxes' % (
        len({p['file'] for p in made['panels']}), sum(len(p['corners']) for p in made['panels']), len(made['occluders']), len(made['occluder_boxes']))))


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:5])
