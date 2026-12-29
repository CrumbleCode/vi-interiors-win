"""Steps outside an outer door that hangs over the ground: the wooden step box of the game, one before the door, or a flight of them.

The ground is what the game said (doorsteps.json, made by a test in the game): the copies of its files do not have the bare ground, so nothing here can look for it.
    {building: {"side x y" of the door in the plan: [how high the ground is against the threshold, at each of FAR metres before the door, or null]}}"""
import json
import math
from pathlib import Path

import rooms

FILE = Path(__file__).with_name('doorsteps.json')
FAR = 0.35, 0.7, 1.05, 1.4, 1.9, 2.4                     # metres from the door
BOX, WIDE, DEEP, HIGH = 'prop_am_box_wood_step_01a', 1.016, 0.428, 0.254
EASY = 0.3                                               # metres that one steps up without noticing
OVER_EDGE = 1.6                                          # a fall as deep as this is the edge of a balcony, not a step
MOST = 4                                                 # steps; what is higher needs real stairs
OUT = {'north': (0, 1), 'south': (0, -1), 'west': (-1, 0), 'east': (1, 0)}


def outer(layout):
    """The openings that are outer doors."""
    return [one for one in layout['openings'] if not one.get('window') and 'to' not in one]


def key(layout, opening):
    middle = [(a + b) / 2 - o for a, b, o in zip(opening['low'], opening['high'], layout['origin'])]
    return '%s %.1f %.1f' % (opening['side'], middle[0], middle[1])


def measured(layout, opening, known):
    """What was measured before a door, also when the plan moved a little since."""
    side, x, y = key(layout, opening).split()
    near = [(math.dist((float(x), float(y)), tuple(map(float, one.split()[1:]))), heights) for one, heights in known.items() if one.split()[0] == side]
    away, heights = min(near, key=lambda one: one[0], default=(9, None))
    return heights if away < 0.4 else None


def too_high(heights):
    """How high the highest step up to the door is, if it is more than an easy one; else 0."""
    known = [0.0, *(v for v in heights if v is not None)]
    steps = [a - b for a, b in zip(known, known[1:]) if b > -OVER_EDGE]
    return max(steps, default=0.0) if max(steps, default=0.0) > EASY else 0.0


def ground_at(heights, far):
    known = [(at, v) for at, v in zip(FAR, heights) if v is not None and v > -OVER_EDGE]
    return min(known, key=lambda one: abs(one[0] - far))[1]


def flight(heights):
    """[(metres from the door, height against the threshold)] of the boxes, those that stand on others as well; [] if there are none to be placed."""
    if not too_high(heights) or heights[0] is None or -heights[0] <= EASY:
        return []                                        # it is easy, or the high step is further on: the building's own edge of a porch
    count = math.ceil((-heights[0] - EASY + 0.01) / HIGH)
    if count > MOST:
        return []
    out = []
    for row in range(count):
        far = 0.02 + DEEP * (row + 0.5)
        out += [(far, ground_at(heights, far) + HIGH * up) for up in range(count - row)]
    return out


def add(layout, name, known=None):
    """Puts the steps before the doors of a layout, in place of those it had. Gives how many boxes."""
    if known is None:
        known = json.loads(FILE.read_text(encoding='utf-8')) if FILE.exists() else {}
    layout['items'] = [item for item in layout['items'] if not (item['model'] == BOX and item.get('outside'))]
    before = len(layout['items'])
    for opening in outer(layout):
        heights = measured(layout, opening, known.get(name, {}))
        if not heights:
            continue
        way = OUT[opening['side']]
        along, across = (0, 1) if way[0] == 0 else (1, 0)
        face = opening['high' if sum(way) > 0 else 'low'][across]
        wide = opening['high'][along] - opening['low'][along]
        abreast = 2 if wide > 1.6 else 1
        for far, up in flight(heights):
            for number in range(abreast):
                at = [0.0, 0.0, round(opening['low'][2] + up, 4)]
                at[across] = round(face + sum(way) * far, 4)
                at[along] = round((opening['low'][along] + opening['high'][along]) / 2 + (number - (abreast - 1) / 2) * WIDE, 4)
                layout['items'].append({'model': BOX, 'position': at, 'rotation': rooms.upright(0.0 if along == 0 else math.pi / 2), 'outside': True})
    return len(layout['items']) - before
