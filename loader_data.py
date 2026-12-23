"""Write what the loader mod needs to know of an interior: its pack, and how to open the stock building it is in.

usage: loader_data.py ID INTERIOR.json MEMBERS.tsv OUT.json

Nothing about the building has to be looked up by hand. Its collision files are those in its own archive that have pieces
in the doorway; its occluders, the shapes that hide what is behind them, those in the map files beside that archive that
reach into the rooms. The mod compares every byte named here with the game's before it changes anything.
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
# The archives of an area's map files, beside that of its models. In the city the occluders have archives of their own.
METADATA = ('_metadata', '_occl_metadata', '_occl_2_metadata', '_occl2_metadata')
OCCLUDERS, OCCLUDER_LOW, OCCLUDER_HIGH = '0x7f1998dd', '0x78e9a1bf', '0xbff5efeb'
OCCLUDER_SHAPE = '0x72ea9ef'                             # its bytes: points of three floats, then triangles of three numbers
POINT_BYTES, TRIANGLE_BYTES = 12, 3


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


def collision_panels(browser, layout, archive):
    """What is in the old doorways and in the rooms, in every collision file of the building's archive."""
    table, found = pack.stock_table(browser, archive), []
    boxes = [*layout['doorways'], *layout['rooms']]
    everything = {'low': np.min([box['low'] for box in boxes], axis=0), 'high': np.max([box['high'] for box in boxes], axis=0)}
    for row in rows_reaching(table, COLLISION_VERSION, room_collision.BOX_COLUMN, 0, *world_box(layout, everything)):
        resource = rpf9_model.Resource(pack.row_content(browser, archive, table, row), table.location(row).system_size)
        for part, shift, corners in doorway_panels.panels(layout, resource):
            found.append({'file': name_of(table, row).hex(), 'part': list(part), 'shift': shift,
                          'corners': [[corner, *place] for corner, place in corners.items()]})
    return found


def occluders(browser, layout, archive):
    """The occluders in an archive of map files that reach into the rooms."""
    boxes = [world_box(layout, room) for room in layout['rooms']]
    low, high = np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)
    table, found = pack.stock_table(browser, archive), []
    with open(rpf9_fs.PSO_NAMES) as names_file:
        names = json.load(names_file)
    for row in rows_reaching(table, MAP_VERSION, pack.MAP_BOX, MAP_BOX_AT, low, high):
        content = pack.row_content(browser, archive, table, row)
        blocks = ParsedResource(content, system_size=table.location(row).system_size).blocks
        for shape in rpf9_fs.decode_json(content, names, table.location(row).system_size).get(OCCLUDERS) or []:
            if (np.array(shape[OCCLUDER_LOW][:3]) > high).any() or (np.array(shape[OCCLUDER_HIGH][:3]) < low).any():
                continue
            data = bytes.fromhex(shape[OCCLUDER_SHAPE]['bytes'])
            points = shape[OCCLUDER_SHAPE]['a'] // POINT_BYTES
            triangles = data[points * POINT_BYTES:][:shape[OCCLUDER_SHAPE]['b'] * TRIANGLE_BYTES]
            if content.count(data) != 1:
                raise ValueError('an occluder of %s is not in one place in its file' % name_of(table, row).hex())
            at = content.index(data)
            number = next(i for i, block in enumerate(blocks) if block['pos'] <= at < block['pos'] + block['size'])
            found.append({'file': name_of(table, row).hex(), 'block': number, 'at': at - blocks[number]['pos'], 'points': points,
                          'first_point': list(struct.unpack_from('<3I', data)), 'triangles': list(triangles)})
    return found


def exists(browser, path):
    try:
        browser.resolve(path)
    except LookupError:
        return False
    return True


def building_archive(layout, members_path):
    """The archive that holds the building's model, and its collision."""
    return layout_pack.read_members(members_path, {(layout['cutout']['model'], layout_pack.MODEL_VERSION)}).popitem()[1].rpartition('/')[0]


def building(browser, new, layout, members_path):
    cut, archive = layout['cutout'], building_archive(layout, members_path)
    area = os.path.dirname(archive) + '/' + os.path.basename(archive).removesuffix('_merged')
    maps = [area + kind for kind in METADATA if exists(browser, area + kind)]
    panels = collision_panels(browser, layout, archive)
    if not panels:
        raise ValueError('nothing solid of %s is in the doorway: is its box right?' % cut['model'])
    return {'position': cut['position'], 'model': name_hash(cut['model']).hex(),
            'cutout': name_hash(room_pack.cutout_name(new)).hex(), 'panels': panels, 'occluders': [shape for folder in maps for shape in occluders(browser, layout, folder)]}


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
    print('%s: %s' % (new, 'stands alone' if made is None else '%d collision files, %d corners of the old doorway and filling moved, %d occluders' % (
        len({p['file'] for p in made['panels']}), sum(len(p['corners']) for p in made['panels']), len(made['occluders']))))


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:5])
