"""Put what was placed with Kerosene's Spooner (Save as Interior) into a layout, for build_room_pack.py.

usage: add_to_layout.py SAVED.txt LAYOUT.json OUT.json

What an earlier save put there is taken out first, so the same furniture can be saved again and again. Objects outside
the rooms are an error: they would be drawn only from inside.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import numpy as np
import doorway_panels
import interior_files

FIELDS = 9                                     # name|0xKEY|x|y|z|qx|qy|qz|qw
FROM_SPOONER = 'spooner'                       # marks the items that came this way
WALL_MARGIN = 0.5                              # metres an object's origin may be outside the rooms, as for a thing on a wall


def turned_back(layout, rotation):
    """A world rotation as it is in the layout, whose own turn comes off it."""
    back = {**layout, 'heading': -layout['heading']}
    return room_pack.turned_item(back, {'position': layout['origin'], 'rotation': rotation})['rotation']


def saved_items(path, layout):
    items = []
    with open(path) as saved:
        for number, line in enumerate(saved, 1):
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('|')
            if len(fields) != FIELDS:
                raise ValueError('line %d has %d fields, not %d' % (number, len(fields), FIELDS))
            if fields[0].startswith('0x'):
                raise ValueError('line %d: the object has no name, only the key %s' % (number, fields[1]))
            values = [float(v) for v in fields[2:]]
            position = doorway_panels.in_layout(layout, np.array(values[:3])).tolist()
            items.append({'model': fields[0], 'position': [round(v, 4) for v in position],
                          'rotation': [round(v, 8) for v in turned_back(layout, values[3:])], FROM_SPOONER: True})
    return items


def is_inside(layout, item):
    return any(all(low - WALL_MARGIN <= v <= high + WALL_MARGIN for low, v, high in zip(room['low'], item['position'], room['high']))
               for room in layout['rooms'])


def main(saved_path, layout_path, out_path):
    with open(layout_path) as f:
        layout = json.load(f)
    layout.setdefault('heading', 0)
    items = saved_items(saved_path, layout)
    stray = [item['model'] for item in items if not is_inside(layout, item)]
    if stray:
        raise ValueError('outside the rooms: %s' % ', '.join(stray))
    layout_pack.checked_items(json.loads(json.dumps(items)))
    layout['items'] = [item for item in layout['items'] if not item.get(FROM_SPOONER)] + items
    with open(out_path, 'w') as out:
        out.write(interior_files.text_of(layout))
    print('%d objects from the Spooner, %d in all' % (len(items), len(layout['items'])))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
