"""Checks of add_to_layout.py. usage: test_add_to_layout.py LAYOUT.json

Items of a layout are written as the Spooner saves them, where they stand in the world, and read back.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import build_room_pack as room_pack
import numpy as np
from rpf9_namehash import name_hash
from test_interior_pack import check

TOLERANCE = 1e-3                                # metres, and parts of a unit quaternion


def spooner_line(layout, item):
    placed = room_pack.turned_item(layout, item)
    key = int.from_bytes(name_hash(item['model']), 'little')
    return '|'.join([item['model'], '0x%016X' % key] + ['%.4f' % v for v in placed['position']] + ['%.7f' % v for v in placed['rotation']])


def run(saved, layout_path, out):
    return subprocess.run([sys.executable, '-W', 'ignore', os.path.join(HERE, 'add_to_layout.py'), saved, layout_path, out],
                          capture_output=True, text=True)


def main(layout_path):
    layout = room_pack.read_room_layout(layout_path)
    items = [item for item in layout['items'] if not item.get('outside') and item['stretch'] == [1, 1, 1]]
    with tempfile.TemporaryDirectory() as folder:
        saved, once, twice = (os.path.join(folder, name) for name in ('saved.txt', 'once.json', 'twice.json'))
        with open(saved, 'w') as f:
            f.write('# Kerosene Spooner interior\n' + '\n'.join(spooner_line(layout, item) for item in items) + '\n')
        ok = check('a save is read', run(saved, layout_path, once).returncode == 0)
        found = [item for item in json.load(open(once))['items'] if item.get('spooner')]
        ok &= check('every object is there', [i['model'] for i in found] == [i['model'] for i in items], len(found))
        ok &= check('where it stood', np.allclose([i['position'] for i in found], [i['position'] for i in items], atol=TOLERANCE))
        turns = [abs(np.dot(a['rotation'], b['rotation'])) for a, b in zip(found, items)]
        ok &= check('and turned as it was', np.allclose(turns, 1, atol=TOLERANCE), 'layout turned %.2f degrees' % layout['heading'])
        run(saved, once, twice)
        ok &= check('a second save takes the place of the first', len(json.load(open(twice))['items']) == len(json.load(open(once))['items']))
        far = {**items[0], 'position': [v + 50 for v in items[0]['position']]}
        with open(saved, 'w') as f:
            f.write(spooner_line(layout, far) + '\n')
        ok &= check('an object outside the rooms is refused', 'outside the rooms' in run(saved, layout_path, twice).stderr)
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
