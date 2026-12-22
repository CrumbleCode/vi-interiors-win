"""Checks of a pack built by build_layout_pack.py. usage: test_layout_pack.py NEW LAYOUT.json MODELS.tsv PACK_DIR

The archive goes through the game's own table loader, emulated; then every entity is read back and compared with the
layout, and everything but the entities with the stock map file it was made from.
"""
import json
import os
import struct
import sys

import build_interior_pack as pack
import build_layout_pack as layout_pack
import rpf9_fs
from rpf9_extract import decode_payload
from rpf9_namehash import name_hash
from rpf9_rename import joaat
from rpf9_toc import Table
from rpf9_write import NAME_COLUMN
from test_interior_pack import check, loaded_by_game, MILLIMETRE

SCALE_XY, SCALE_Z, MODEL, PARENT = '0x9ca32637', '0x10fb7c42', '0xc8a7b90a', '0x84799847'
NO_PARENT = -1
CHANGED_ON_PURPOSE = {pack.ENTITIES, *pack.BOXES, 'name', '0x8bfb6095'}      # 0x8bfb6095: the file's own 64-bit name


def close(a, b):
    return len(a) == len(b) and all(abs(x - y) < MILLIMETRE for x, y in zip(a, b))


def main(new, layout_path, models_path, folder):
    layout = layout_pack.read_layout(layout_path)
    models = layout_pack.read_models(models_path, {item['model'] for item in layout})
    with open(os.path.join(folder, 'levels', new + '_metadata.rpf'), 'rb') as f:
        archive = f.read()
    table_bytes = archive[:struct.unpack_from('<I', archive, pack.TOC_END_AT)[0]]
    accepted, after = loaded_by_game(table_bytes)
    ok = check("the game's loader accepts the table", accepted)
    ok &= check('and leaves every byte as written', after == table_bytes)

    table = Table(table_bytes)
    location = table.location(0)
    ok &= check('one member, under the new name', table.header.rows == 1
                and bytes(table.value(0, pack.column_index(table, NAME_COLUMN))) == name_hash(new))
    ok &= check('and nothing else is stored', len(archive) == location.offset + location.stored_size)
    content = decode_payload(archive[location.offset:location.offset + location.stored_size], location.decoded_size)
    ok &= check('its size in the table is its real size', len(content) == location.system_size == location.decoded_size)

    with open(rpf9_fs.PSO_NAMES) as names_file:
        tree = rpf9_fs.decode_json(content, json.load(names_file), location.system_size)
    stock = pack.read_map(rpf9_fs.Browser(), layout_pack.TEMPLATE)[1]
    placed = tree[pack.ENTITIES]
    ok &= check('every item of the layout is placed', len(placed) == len(layout), len(placed))
    for item, entity in zip(layout, placed):
        x, y, z, w = item['rotation']
        ok &= check('%s: right model, place, rotation and size' % item['model'],
                    int(entity[MODEL], 16) == struct.unpack('<Q', name_hash(item['model']))[0]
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
    ok &= check('it names a regional file and a master list for each model that has them',
                all(not files or types & set(files) for m in models.values() for files in m[2:]), len(types))
    ok &= check('stretched models, and only they, have the flag for it',
                all(bool(entity['flags'] & layout_pack.SCALED_FLAG) == (item['scale'] != [1, 1]) for item, entity in zip(layout, placed)))
    in_table = [f for f, in struct.iter_unpack('<f', bytes(table.value(0, pack.column_index(table, pack.MAP_BOX))))]
    ok &= check('the table has the same boxes',
                all(any(abs(v - f) < MILLIMETRE for f in in_table) for box in pack.BOXES for v in tree[box][:3]))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:5]))
