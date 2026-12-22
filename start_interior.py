"""Start an interior in a stock building: writes interiors/ID.json with its place, doorway, cutout and a hung door.

usage: start_interior.py ID MODEL [DOOR [X Y]]       DOOR: its number from survey_building.py, 1 if not given
       needs VI_MAPDUMP, and the variables of OpenVI

It prints a box that is probably empty behind the door, for Rooms.shell (rooms.py). try_interior.sh tells whether it is.
"""
import json
import math
import os
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import interior_files
import rpf9_fs
import survey_building as survey
import build_room_pack as room_pack
import rooms

DOOR = 'prop_am_door_res_07a_l'
HINGE = 0.55                                             # metres from the middle of the doorway to the hinge
IN_FRONT = 2.5                                           # metres from the door to the spot outside
OUTER_WALL = 0.32                                        # metres from the door to the inner face of our wall
OFF_WALLS = 0.35                                         # metres kept from the building's walls, for ours
HIGHEST = 2.7
WAY_OUT = {'south': (0, -1), 'east': (1, 0), 'north': (0, 1), 'west': (-1, 0)}


def door_items(start):
    opening = start['openings'][0]
    x, y, z = (np.array(opening['low']) + opening['high']) / 2
    z = opening['low'][2] + rooms.SILL
    facing = rooms.WALL_TURN[opening['side']]
    turn = math.radians(facing)
    hinge = [x + HINGE * math.cos(turn), y + HINGE * math.sin(turn), z]
    # The leaf runs from the hinge back over the doorway: half a turn from the wall's own direction.
    return [{'model': rooms.FRAME, 'position': survey.rounded([x, y, z]), 'rotation': rooms.upright(facing)},
            {'model': DOOR, 'position': survey.rounded(hinge), 'rotation': rooms.upright(facing + 180), 'outside': True, 'door': True}]


def empty_box(start, clear, building):
    """(low, high) from the origin: as far as the way was clear, and never out of the building."""
    opening = start['openings'][0]
    out = np.array(WAY_OUT[opening['side']])
    through = int(out[1] != 0)
    door = (np.array(opening['low']) + opening['high'])[:2] / 2 - start['origin'][:2]
    corners = survey.doorway_panels.in_layout(start, building.triangles.reshape(-1, 3))[:, :2] - start['origin'][:2]
    low, high = corners.min(axis=0) + OFF_WALLS, corners.max(axis=0) - OFF_WALLS
    along = 1 - through
    low[along] = max(low[along], door[along] - clear['to the other'] + OFF_WALLS)
    high[along] = min(high[along], door[along] + clear['to one side'] - OFF_WALLS)
    near, far = door[through] - out[through] * OUTER_WALL, door[through] - out[through] * (1 + clear['in'] - OFF_WALLS)
    low[through], high[through] = max(low[through], min(near, far)), min(high[through], max(near, far))
    return low, high, min(HIGHEST, survey.EYE + clear['up'] - OFF_WALLS)


def main(name, model, number='1', *near):
    lists = os.environ['VI_MAPDUMP']
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interiors', name + '.json')
    if os.path.exists(path):
        raise SystemExit('%s is there already' % path)
    browser = rpf9_fs.Browser()
    building = survey.Building(browser, model, lists + '/levels.placements.tsv', lists + '/members.tsv', [float(v) for v in near] or None)
    doors = survey.doors_of(browser, building.archive, building.layout, building.low, building.high)
    if not 1 <= int(number) <= len(doors):
        raise SystemExit('%s has %d fake doors' % (model, len(doors)))
    start, clear = survey.start_of_interior(building, *doors[int(number) - 1])
    opening = start['openings'][0]
    out = np.array([*WAY_OUT[opening['side']], 0])
    spot = room_pack.turned(start, [*((np.array(opening['low']) + opening['high']) / 2 + out * IN_FRONT)[:2], start['origin'][2] + 1])
    facing_in = math.radians(start['heading'] + rooms.WALL_TURN[opening['side']])
    low, high, ceiling = empty_box(start, clear, building)
    interior = {'name': name, 'author': 'YOUR NAME', 'description': 'SAY WHAT IT IS',
                'outside': [round(v, 2) for v in (*spot, (facing_in + math.pi) % (2 * math.pi) - math.pi)], **start,
                'rooms': [{'low': survey.rounded(np.add(start['origin'], [*low, 0])),
                           'high': survey.rounded(np.add(start['origin'], [*high, ceiling]))}],
                'items': door_items(start)}
    with open(path, 'w') as f:
        f.write(interior_files.text_of(interior))
    print('%s\nprobably empty: shell(%.2f, %.2f, %.2f, %.2f, ceiling=%.2f)    the door is on the %s side' % (
        path, low[0], high[0], low[1], high[1], ceiling, opening['side']))


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4, 6):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
