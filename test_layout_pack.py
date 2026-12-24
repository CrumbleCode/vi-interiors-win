"""Checks of a pack built by build_layout_pack.py. usage: test_layout_pack.py NEW LAYOUT.json MODELS.tsv MEMBERS.tsv PACK_DIR

Every archive goes through the game's own table loader, emulated; then every entity is read back and compared with the
layout, and everything but the entities with the stock map file it was made from.
"""
import json
import os
import struct
import sys

import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
import solid_copy
import wall_paper
import rpf9_fs
from pres_decode import ParsedResource
import rpf9_model
from rpf9_extract import decode_payload
from rpf9_namehash import name_hash
from rpf9_rename import joaat
from rpf9_toc import Table
from rpf9_write import NAME_COLUMN
from test_interior_pack import check, loaded_by_game, MILLIMETRE
from test_solid_copy import collision_corners, mesh_box

SCALE_XY, SCALE_Z, MODEL, PARENT = '0x9ca32637', '0x10fb7c42', '0xc8a7b90a', '0x84799847'
NO_PARENT = -1
MODEL_NAME = '0x8bfb6095'
NEAR = 0.01                                    # metres: the stock mesh, collision and definition differ by this much
CHANGED_ON_PURPOSE = {pack.ENTITIES, *pack.BOXES, 'name', '0x8bfb6095'}      # 0x8bfb6095: the file's own 64-bit name


def close(a, b):
    return len(a) == len(b) and all(abs(x - y) < MILLIMETRE for x, y in zip(a, b))


PARSED_VERSIONS = (11, 73, 74)                           # shells, maps, definitions


def read_archive(folder, name, kind=None):
    """(table bytes, table, {64-bit name: (content, system size, row)}) of an archive of the pack.
    kind: the resource version to keep, for one whose files share a name."""
    with open(os.path.join(folder, 'levels', name), 'rb') as f:
        archive = f.read()
    table_bytes = archive[:struct.unpack_from('<I', archive, pack.TOC_END_AT)[0]]
    table, members = Table(table_bytes), {}
    for row in range(table.header.rows):
        at = table.location(row)
        if kind not in (None, at.resource_version):
            continue
        content = decode_payload(archive[at.offset:at.offset + at.stored_size], at.decoded_size)
        members[bytes(table.value(row, pack.column_index(table, NAME_COLUMN)))] = content, at.system_size, row
    return table_bytes, table, members


def lists_astray(table):
    """[(row, list)] of those that are not in the part of the table that their value is in: the game can load the two parts apart."""
    found = []
    for column, name in ((i, c.name_hash) for i, c in enumerate(table.columns) if c.name_hash in pack.LISTS):
        form = pack.LISTS[name]
        for row in range(table.header.rows):
            value = table.value(row, column)
            if value is None or not struct.unpack_from(form.count_format, bytes(value), form.count_at)[0]:
                continue
            if (pack.target(table, row, column) >= table.header.trailing_start) != pack.in_trailing_part(table, column):
                found.append((row, hex(name)))
    return found


def check_archive(folder, name, expected_names):
    table_bytes, table, members = read_archive(folder, name)
    accepted, after = loaded_by_game(table_bytes)
    ok = check("%s: the game's loader accepts the table" % name, accepted)
    ok &= check('and leaves every byte as written', after == table_bytes)
    ok &= check('it holds what it should', set(members) == {name_hash(n) for n in expected_names}, expected_names)
    ok &= check('every list is in the same part of the table as its value', not lists_astray(table), lists_astray(table)[:4])
    crossing = [block for content, size, row in members.values() if table.location(row).resource_version in PARSED_VERSIONS
                for block in layout_pack.crossing_blocks(ParsedResource(content, system_size=size), size)]
    ok &= check('and nothing in it lies across the last page', not crossing, crossing)
    return ok


def own_list(table, row, name):
    """A row's list, or None when it has none."""
    column = pack.column_index(table, name)
    return None if table.value(row, column) is None else pack.list_bytes(table, row, column)


def has_collision(data, system_size):
    return rpf9_model.Resource(data, system_size).deref(solid_copy.COLLISION_AT) is not None


def check_copies(folder, copies, models, paths, types_file, types_member):
    """The solid copies: their archives, their lists, and that model, collision and definition have one size."""
    if not copies:
        return True
    browser = rpf9_fs.Browser()
    names = json.load(open(rpf9_fs.PSO_NAMES))
    content, system_size, row = read_archive(folder, types_file)[2][name_hash(types_member)]
    definitions = {int(a[MODEL_NAME], 16): a for a in rpf9_fs.decode_json(content, names, system_size)['Archetypes']}
    ok = check('the definition file defines every copy',
                set(definitions) >= {struct.unpack('<Q', name_hash(n))[0] for n in copies.values()})
    model_files = sorted(f for f in os.listdir(os.path.join(folder, 'levels')) if '_models' in f)
    archives = {file: read_archive(folder, file) for file in model_files}
    for file, (_, _, members) in archives.items():
        ok &= check_archive(folder, file, [n for n in copies.values() if name_hash(n) in members])
    for (model, stretch, paper, *_), name in copies.items():
        file = next(f for f in archives if name_hash(name) in archives[f][2])
        table_bytes, table, members = archives[file]
        content, system_size, row = members[name_hash(name)]
        path = paths[model, layout_pack.MODEL_VERSION]
        stock_table, stock_row = pack.stock_row(browser, path.rpartition('/')[0], name_hash(model), pack.MODEL_SHADERS)
        same_lists = all(own_list(table, row, c) == own_list(stock_table, stock_row, c) for c in (pack.MODEL_SHADERS, pack.MODEL_TEXTURES))
        if paper:
            donor = browser.resolve(paths[paper, layout_pack.MODEL_VERSION])
            looks = [wall_paper.look_of(data, size_of) for data, size_of in ((content, system_size), (donor.archive.read(donor.entry), donor.entry.system_size))]
            ok &= check('%s has the textures of %s' % (name, paper), looks[0] == looks[1], looks[0])
            sizes = wall_paper.tile_sizes(content, system_size)
            ok &= check('its paper is nowhere stretched', all(min(abs(size - tile) for tile in (wall_paper.TILE, wall_paper.FLAT_TILE)) < NEAR for size in sizes),
                        '%.3f to %.3f metres a tile' % (min(sizes, default=0), max(sizes, default=0)))
        else:
            ok &= check('%s has the shader and texture lists of its model' % name, same_lists)
        size = np.array([models[model].low, models[model].high]) * stretch
        definition = definitions[struct.unpack('<Q', name_hash(name))[0]]
        defined = np.array([definition['0xd9ef8236'], definition['0xe78aa618']])
        more = np.maximum(1, stretch)                    # the list has sizes to a millimetre, which stretching makes more
        ok &= check('its definition has the stretched size', (np.abs(defined - size) < 2 * MILLIMETRE * more).all(), size.tolist())
        stock = browser.resolve(path)
        stock_content, stock_size = stock.archive.read(stock.entry), stock.entry.system_size
        # What the stock mesh has further out than the list says stays as far out: solid_copy.lifted_off.
        stock_off = np.abs(mesh_box(stock_content, stock_size) - [models[model].low, models[model].high])
        off = np.abs(mesh_box(content, system_size) - size)
        ok &= check('so has its mesh', (off < stock_off + NEAR * more).all(), '%.1f mm off' % (1000 * off.max()))
        solids = [has_collision(data, size_of) for data, size_of in ((content, system_size), (stock_content, stock_size))]
        if solids == [False, False]:
            continue                                     # only seen, as a floor's covering
        solid = collision_corners(content, system_size).reshape(-1, 3)
        stock_solid = collision_corners(stock.archive.read(stock.entry), stock.entry.system_size).reshape(-1, 3) * stretch
        ok &= check('and its collision', np.allclose([solid.min(axis=0), solid.max(axis=0)],
                                                     [stock_solid.min(axis=0), stock_solid.max(axis=0)], atol=NEAR))
    return ok


def main(new, layout_path, models_path, members_path, folder):
    layout = layout_pack.read_layout(layout_path)
    models = layout_pack.read_models(models_path, {item['model'] for item in layout})
    copies = layout_pack.copies_of(new, layout)
    paths = layout_pack.read_members(members_path, {(name, layout_pack.MODEL_VERSION) for copy in copies for name in (copy.model, copy.paper) if name})
    types_file, types_member = layout_pack.types_name(new) + '.rpf', layout_pack.types_name(new)
    ok = check_copies(folder, copies, models, paths, types_file, types_member)
    if copies:
        ok &= check_archive(folder, types_file, [types_member])
    map_name = pack.map_archive_name(new)
    ok &= check_archive(folder, map_name, [new])
    table_bytes, table, members = read_archive(folder, map_name)
    content, system_size, _ = members[name_hash(new)]
    ok &= check('its size in the table is its real size', len(content) == system_size == table.location(0).decoded_size)
    with open(os.path.join(folder, 'changesets', 'ccs_%s_vehicle.meta' % new)) as f:
        mounts = f.read()
    ok &= check('the pack mounts every archive, the map last',
                all('/levels/%s<' % a in mounts for a in os.listdir(os.path.join(folder, 'levels')))
                and mounts.rindex('/levels/') == mounts.index('/levels/%s<' % map_name))

    with open(rpf9_fs.PSO_NAMES) as names_file:
        tree = rpf9_fs.decode_json(content, json.load(names_file), system_size)
    stock = pack.read_map(rpf9_fs.Browser(), layout_pack.TEMPLATE)[1]
    placed = tree[pack.ENTITIES]
    ok &= check('every item of the layout is placed', len(placed) == len(layout), len(placed))
    for item, entity in zip(layout, placed):
        x, y, z, w = item['rotation']
        model = copies.get(layout_pack.copy_for(item), item['model'])
        ok &= check('%s: right model, place, rotation and scale' % model,
                    int(entity[MODEL], 16) == struct.unpack('<Q', name_hash(model))[0]
                    and close(entity['position'], item['position']) and close(entity['Rotation'], [-x, -y, -z, w])
                    and close([entity[SCALE_XY], entity[SCALE_Z]], item['scale']), item['scale'])
    ok &= check('every entity has an id of its own', len({e['id'] for e in placed}) == len(placed)
                and not {e['id'] for e in placed} & {e['id'] for e in stock[pack.ENTITIES]})
    ok &= check('none is tied to a stand-in', all(e[PARENT] == NO_PARENT for e in placed))
    ok &= check('the rest of the map file is stock',
                all(tree[k] == stock[k] for k in stock if k not in CHANGED_ON_PURPOSE))

    low, high = tree[pack.BOXES[2]][:3], tree[pack.BOXES[3]][:3]
    points = [corner for item in layout for corner in layout_pack.corners(item, models)]
    ok &= check('the box holds every scaled model',
                all(l - MILLIMETRE <= v <= h + MILLIMETRE for p in points for l, v, h in zip(low, p, high)), [low, high])
    types_slot = pack._value_slot(table, 0, pack.column_index(table, pack.MAP_TYPES))[1]
    _, types_at, count = struct.unpack_from('<III', table_bytes, types_slot)
    types = set(struct.unpack_from('<%dI' % count, table_bytes, types_slot + types_at))
    stock_models = [models[item['model']] for item in layout if not layout_pack.is_copied(item)]
    ok &= check('it names a regional file and a master list for each stock model that has them',
                all(not files or types & set(files) for m in stock_models for files in (m.regional, m.masters)), len(types))
    ok &= check('and our own definitions if it has copies', (joaat(layout_pack.types_name(new)) in types) == bool(copies))
    ok &= check('scaled models, and only they, have the flag for it',
                all(bool(entity['flags'] & layout_pack.SCALED_FLAG) == (item['scale'] != [1, 1]) for item, entity in zip(layout, placed)))
    in_table = [f for f, in struct.iter_unpack('<f', bytes(table.value(0, pack.column_index(table, pack.MAP_BOX))))]
    ok &= check('the table has the same boxes',
                all(any(abs(v - f) < MILLIMETRE for f in in_table) for box in pack.BOXES for v in tree[box][:3]))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:6]))
