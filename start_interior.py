"""Start an interior in a stock building: writes interiors/ID.json with its place, doorways, cutout, hung
doors, and every window that can be seen through; Rooms.shell keeps those that are in its walls.

usage: start_interior.py [--storeys N] ID MODEL [DOORS [X Y]]      DOORS: numbers from survey_building.py, such as 1,3; 1 if not given
       needs VI_MAPDUMP, and the variables of OpenVI

It prints a box that is probably empty behind the door, for Rooms.shell (rooms.py). try_interior.sh tells whether it is.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import fit_check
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
EDGE = 1.5                                               # metres: a door further in is not on that edge
INSIDE, ABOVE_FLOOR = 1.0, 0.1                           # metres: where one stands inside the door; what is no floor
LOWEST = 2.2                                             # metres: the least height of a room
HIGHEST, HIGHEST_WINDOW, OVER_WINDOW = 2.7, 3.2, 0.1    # metres: a ceiling without windows; what one is raised for
WAY_OUT = {'south': (0, -1), 'east': (1, 0), 'north': (0, 1), 'west': (-1, 0)}


def door_items(opening):
    x, y, z = (np.array(opening['low']) + opening['high']) / 2
    z = opening['low'][2] + rooms.SILL
    facing = rooms.WALL_TURN[opening['side']]
    turn = math.radians(facing)
    hinge = [x + HINGE * math.cos(turn), y + HINGE * math.sin(turn), z]
    # The leaf runs from the hinge back over the doorway: half a turn from the wall's own direction.
    return [{'model': rooms.FRAME, 'position': survey.rounded([x, y, z]), 'rotation': rooms.upright(facing)},
            {'model': DOOR, 'position': survey.rounded(hinge), 'rotation': rooms.upright(facing + 180), 'outside': True, 'door': True}]


def in_door(window, opening):
    """Whether a window is the glass of an old door, which goes with it."""
    middle = (np.array(window['low']) + window['high']) / 2
    return bool((middle > np.array(opening['low']) - OUTER_WALL).all() and (middle < np.array(opening['high']) + OUTER_WALL).all())


def empty_box(start, clear, building, heads, above):
    """((low x, y), (high x, y), ceiling) from the origin: round a spot inside the door, as large as the building leaves it.
    heads: how high its windows reach above the top storey's floor, which is above metres up. The ceiling is from there too."""
    opening = start['openings'][0]
    out, origin = np.array(WAY_OUT[opening['side']]), np.array(start['origin'])
    door = (np.array(opening['low']) + opening['high'])[:2] / 2 - origin[:2]
    under = survey.EYE + clear['up'] - OFF_WALLS - above
    if under < LOWEST:
        raise SystemExit('there is no room for that many storeys: %.1f metres up' % (under + above))
    ceiling = min(max([HIGHEST, *(head + OVER_WINDOW for head in heads if head < HIGHEST_WINDOW)]), under)
    points = room_pack.in_layout(start, fit_check.sampled(building.triangles)[0]) - origin
    walls = points[(points[:, 2] > ABOVE_FLOOR) & (points[:, 2] < above + ceiling)][:, :2]
    low, high = walls.min(axis=0) + OFF_WALLS, walls.max(axis=0) - OFF_WALLS
    low, high = behind_doors(start, low, high)
    spot = door - out * INSIDE
    while True:
        inside = walls[((walls > low) & (walls < high)).all(axis=1)]
        if not len(inside):
            return *behind_doors(start, low, high), ceiling
        low, high = without(low, high, spot, inside[np.linalg.norm(inside - spot, axis=1).argmin()])


def behind_doors(start, low, high):
    """The box with room for our wall behind each outer door that is on its edge."""
    low, high = low.copy(), high.copy()
    for opening in start['openings']:
        if opening.get('window'):
            continue
        out = WAY_OUT[opening['side']]
        through = int(out[1] != 0)
        face = opening['low'][through] - start['origin'][through] - out[through] * OUTER_WALL
        if out[through] < 0 and low[through] < face < low[through] + EDGE:
            low[through] = face
        elif out[through] > 0 and high[through] - EDGE < face < high[through]:
            high[through] = face
    return low, high


def without(low, high, spot, point):
    """The box with the side drawn in that leaves most of it, so that it keeps the spot and clears the point."""
    left = []
    for axis in range(2):
        smaller_low, smaller_high = low.copy(), high.copy()
        if point[axis] < spot[axis]:
            smaller_low[axis] = point[axis] + OFF_WALLS
        else:
            smaller_high[axis] = point[axis] - OFF_WALLS
        if smaller_low[axis] < spot[axis] < smaller_high[axis]:
            left.append((float(np.prod(smaller_high - smaller_low)), axis, smaller_low, smaller_high))
    if not left:
        raise SystemExit('there is no room behind that door')
    return max(left)[2:]


def main(storeys, name, model, numbers='1', *near):
    lists = os.environ['VI_MAPDUMP']
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interiors', name + '.json')
    if os.path.exists(path):
        raise SystemExit('%s is there already: delete it to start again' % path)
    browser = rpf9_fs.Browser()
    building = survey.find_building(browser, model, lists, [float(v) for v in near] or None)
    found = survey.doors_of(browser, building.archive, building.layout, building.low, building.high)
    wanted = [int(number) for number in numbers.split(',')]
    if not all(1 <= number <= len(found) for number in wanted):
        raise SystemExit('%s has %d fake doors' % (model, len(found)))
    first = survey.Door(building, *found[wanted[0] - 1])
    doors = [first, *(survey.Door(building, *found[number - 1], first.layout) for number in wanted[1:])]
    windows = survey.windows_of(building, first.layout)
    floor, above = first.layout['origin'][2], rooms.STOREY * (storeys - 1)
    start = survey.start_of_interior(doors, [w for w in windows if floor < w['low'][2] and w['high'][2] < floor + above + HIGHEST_WINDOW
                                             and not any(in_door(w, door.opening) for door in doors)])
    opening = first.opening
    out = np.array([*WAY_OUT[opening['side']], 0])
    spot = room_pack.turned(start, [*((np.array(opening['low']) + opening['high']) / 2 + out * IN_FRONT)[:2], floor + 1])
    facing_in = math.radians(start['heading'] + rooms.WALL_TURN[opening['side']])
    low, high, ceiling = empty_box(start, first.clear(), building,
                                   [o['high'][2] - floor - above for o in start['openings'] if o.get('window')], above)
    interior = {'name': name, 'author': 'YOUR NAME', 'description': 'SAY WHAT IT IS',
                'outside': [round(v, 2) for v in (*spot, (facing_in + math.pi) % (2 * math.pi) - math.pi)], **start,
                'rooms': [{'low': survey.rounded(np.add(start['origin'], [*low, 0])),
                           'high': survey.rounded(np.add(start['origin'], [*high, above + ceiling]))}],
                'items': [item for door in doors for item in door_items(door.opening)]}
    with open(path, 'w') as f:
        f.write(interior_files.text_of(interior))
    print('%s\nprobably empty: shell(%.2f, %.2f, %.2f, %.2f, ceiling=%.2f%s)    door on the %s side, %d windows' % (
        path, low[0], high[0], low[1], high[1], ceiling, ', storeys=%d' % storeys if storeys > 1 else '', ' and '.join(d.side for d in doors), len(start['openings']) - len(doors)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--storeys', type=int, default=1, choices=(1, 2))
    parser.add_argument('id')
    parser.add_argument('model')
    parser.add_argument('doors', nargs='?', default='1')
    parser.add_argument('near', nargs='*', type=float)
    given = parser.parse_args()
    if len(given.near) not in (0, 2):
        parser.error('near needs both X and Y')
    main(given.storeys, given.id, given.model, given.doors, *given.near)
