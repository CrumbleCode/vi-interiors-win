"""Doors of two leaves. The survey finds single doors by the size of their collision; the ones here are measured, in the axes of the building's model and
from its zero, as a large front door is often one shape with the wall round it: a few by hand, those of shops by find_pairs.py, from the building's shape."""
import json
import math
import random
from pathlib import Path

import numpy as np

import rooms
import start_interior
import survey_building as survey

WIDE = 1.6                                               # metres; a doorway that is wider has two leaves
BESIDE = 0.035                                           # metres between the end of the doorway and the hinge
LEAVES = {2.8: 'prop_am_door_res_10a', 2.2: 'prop_am_door_res_08a'}     # by how high they are; each leaf is a metre wide
# The middle of the foot of the doorway, what it measures along the wall and through it, and how high its leaves are.
MEASURED = {
    'tw5_14_lrghouse_03': [((-6.52, 0.80, -4.56), (0.10, 2.08), 2.8)],
    'ky_24_sea_dragon_str': [((7.84, -2.99, -2.843), (0.10, 1.9), 2.2)],    # on the terrace, between the panes
    'ky_23_outfitters_01': [((1.054, -6.627, -3.033), (1.11, 0.08), 2.2), ((2.404, -6.627, -3.033), (1.11, 0.08), 2.2)],    # two in a niche
    'ky_49_construction': [((-3.35, 8.38, -2.80), (1.88, 0.10), 2.1)],      # under the arch; the one beside it is for employees only
    'ky_24_vet001': [((-2.79, 7.845, -2.723), (1.1, 0.08), 2.2)],           # under the name
    'ky_24_nautic_store': [((-5.525, 9.687, -4.274), (1.9, 0.10), 2.2)],    # the red ones under Come aboard
    'ky_49_pizza': [((-4.255, 7.357, -3.994), (1.88, 0.10), 2.2)],           # under the awning; the doors above are those of the staff
}


FOUND = Path(__file__).with_name('pairs.json')           # the same, by find_pairs.py
# The frames that the game has for two leaves, the widest first: half of it, from its middle to a hinge as the game itself hangs them, frame, leaves.
FRAMES = ((1.36, 1.3, 'mint_doorframe_2m6_01a', 'prop_am_door_res_12b'), (1.06, 1.0, 'mint_doorframe_2m_01a', 'prop_am_door_res_08a'),
          (0.89, 0.83, 'mint_doorframe_1m65_01a', 'prop_am_door_res_13a'))
FRAME_FITS, FRAME_HIGH = 0.05, 2.66                      # metres that a frame can be wider than the old doorway; a higher one has leaves without a frame
FRAME_WIDER, FRAME_GAP = 0.2, 0.08                       # and how much wider when the next one would leave more than this open beside it: the rest of it goes into the wall
# Those of a villa, that has a doorway of its own size and no frame of ours: how wide a leaf is, how high, and what it is called.
STATELY = ((0.827, 2.5, 'prop_am_door_ws_villa_01'), (0.827, 2.2, 'prop_am_door_res_13a'), (1.005, 2.8, 'prop_am_door_res_10a'), (1.0, 2.2, 'prop_am_door_res_08a'),
           (1.31, 2.2, 'prop_am_door_res_12b'))
INTO_LINTEL = 0.25                                       # metres that a leaf can be higher than its doorway: its top is in the wall over it then
FRAME_TOP = 2.26                                         # metres: how high all of these frames are


def measured(building, model):
    """Those by hand."""
    return [(np.array(building.layout['origin']) + foot + [0, 0, high / 2], np.array([*across, high])) for foot, across, high in MEASURED.get(model, ())]


def doors_of(building, model):
    """[(middle, size)] as the survey gives them."""
    origin = np.array(building.layout['origin'])
    found = json.loads(FOUND.read_text(encoding='utf-8')) if FOUND.exists() else {}
    return [(origin + foot + [0, 0, high / 2], np.array([*across, high])) for foot, across, high in (*MEASURED.get(model, ()), *found.get(model, ()))]


GLASS, APART = (0.79, 0.865), (0.96, 1.04)              # how wide the survey finds each leaf of a glass shop door, and metres between their middles

HIGH = 2.3                                               # metres: only the glass is found, not the frame round it and over it
SINGLE = 0.97                                            # the glass door of a small shop is no wider


def of_glass(doors):
    """[(middle, size)] of the glass double doors of shops. The survey takes each leaf for a door of its own; the two are next to each other, without a
    post between them. Those of a home that slide are wider."""
    out = []
    for i, (at, size) in enumerate(doors):
        for other, its in doors[i + 1:]:
            axis = int(size[1] > size[0])
            if axis != int(its[1] > its[0]) or not all(GLASS[0] < max(one[:2]) < GLASS[1] for one in (size, its)):
                continue
            step = np.abs(np.subtract(other, at))
            if APART[0] < step[axis] < APART[1] and step[1 - axis] < 0.05 and step[2] < 0.06:
                across = [0.08, 0.08]
                across[axis] = 2.12
                foot = (np.array(at, float) + other) / 2 - (0, 0, size[2] / 2)
                out.append((foot + (0, 0, HIGH / 2), np.array([*across, HIGH])))
    return out



WIDE_GLASS = 0.95, 1.0                                   # that of a door by itself which has hardly any frame, with a window next to it
FRAMED = 1.11, 2.27, 0.17                                # a glass door with the frame round its glass: how wide, how high, and how far the glass is above its foot


SLIDES, SLID, TRACKS = (0.865, 0.95), (1.8, 2.1), (0.02, 0.09)   # how wide and how high each glass panel of a sliding door is, and metres between the two one behind the other


def sliding(doors):
    """The doors with one in place of the two panels of a sliding door, as of a balcony: each by itself is too narrow to be a door, so that they stayed shut."""
    out, done = [], set()
    for i, (at, size) in enumerate(doors):
        if i in done:
            continue
        axis = int(size[1] > size[0])
        for k in range(i + 1, len(doors)):
            other, its = doors[k]
            step = np.abs(np.subtract(other, at))
            if (k not in done and axis == int(its[1] > its[0]) and all(SLIDES[0] < max(one[:2]) < SLIDES[1] and SLID[0] < one[2] < SLID[1] for one in (size, its))
                    and APART[0] < step[axis] < APART[1] and TRACKS[0] < step[1 - axis] < TRACKS[1] and step[2] < 0.06):
                across = [0.08, 0.08]
                across[axis] = 2.12
                high = max(size[2], its[2]) + 0.12
                out.append(((np.array(at, float) + other) / 2 + (0, 0, 0.03), np.array([*across, high])))
                done |= {i, k}
                break
        else:
            out.append((at, size))
    return out


def whole(doors):
    """The doors of a building, with the whole door for each of which only the glass was found: that of a small shop, by itself in its frame."""
    out, doors = [], sliding(doors)
    for at, size in doors:
        axis = int(size[1] > size[0])
        beside = [other for other, its in doors if 0.5 < abs(other[axis] - at[axis]) < APART[1] + 0.05 and abs(other[1 - axis] - at[1 - axis]) < 0.08 and abs(other[2] - at[2]) < 0.3]
        if any(low < max(size[:2]) < high for low, high in (GLASS, WIDE_GLASS)) and 1.75 < size[2] < 2.1 and not beside:
            across = [0.08, 0.08]
            across[axis] = FRAMED[0]
            out.append((np.array(at, float) + (0, 0, FRAMED[1] / 2 - size[2] / 2 - FRAMED[2]), np.array([*across, FRAMED[1]])))
        else:
            out.append((at, size))
    return out


def stately(opening):
    """The one of STATELY for a doorway of a villa: leaves of another width go through each other, or leave a gap."""
    wide = max(opening['high'][k] - opening['low'][k] for k in (0, 1))
    high = opening['high'][2] - opening['low'][2]
    return min(STATELY, key=lambda one: 3 * abs(2 * one[0] - wide) + abs(one[1] - high) + 9 * (one[1] > high + INTO_LINTEL))


def frame_of(opening):
    """The one of FRAMES for a doorway of two leaves, or None when it has no frame."""
    if not opening.get('pair') or opening.get('villa'):
        return None
    wide = max(opening['high'][k] - opening['low'][k] for k in (0, 1))
    if opening['high'][2] - opening['low'][2] > FRAME_HIGH:
        return None
    fits = next((one for one in FRAMES if 2 * one[0] < wide + FRAME_FITS), None)
    if fits and wide - 2 * fits[0] > FRAME_GAP:
        return next((one for one in reversed(FRAMES) if 0 < 2 * one[0] - wide < FRAME_WIDER), fits)
    return fits


def left_open(opening, floor):
    """[(first, last, low, high)] of what a frame leaves open of its doorway: over it, and beside it."""
    framed, axis, over = frame_of(opening), 0 if opening['side'] in ('north', 'south') else 1, FRAME_TOP
    if not framed and opening.get('villa') and opening.get('pair'):
        half, over, _ = stately(opening)
        framed = (half,)
    if not framed:
        return []
    first, last = sorted((opening['low'][axis], opening['high'][axis]))
    middle, foot, top = (first + last) / 2, min(opening['low'][2], floor), floor + rooms.SILL + over - 0.01
    out = [(first, last, top, opening['high'][2])] if opening['high'][2] - top > 0.015 else []
    if (last - first) / 2 - framed[0] > 0.01:
        out += [(first, middle - framed[0] + 0.01, foot, min(top, opening['high'][2])), (middle + framed[0] - 0.01, last, foot, min(top, opening['high'][2]))]
    return out


class Door(survey.Door):
    """As upstream's; knows when it has two leaves."""

    def __init__(self, building, at, size, layout=None):
        super().__init__(building, at, size, layout)
        wide = max(size[:2])
        if wide > WIDE:
            self.opening['pair'] = True
            self.doorway['aside'] = [round(math.copysign(wide + 0.6, v), 4) if v else 0.0 for v in self.doorway['aside']]


survey.Door = Door


def split(opening):
    """The openings of a doorway in an interior file: one for each leaf."""
    if not opening.get('pair'):
        return [opening]
    axis = 0 if opening['side'] in ('north', 'south') else 1
    middle = round((opening['low'][axis] + opening['high'][axis]) / 2, 4)
    first, last = {**opening, 'high': list(opening['high'])}, {**opening, 'low': list(opening['low'])}
    first['high'][axis] = last['low'][axis] = middle
    return [first, last]


def joined(openings):
    """[(opening, both ends)]: with the two of a pair as one doorway again."""
    out = []
    for opening in openings:
        if opening.get('pair') and out and out[-1].get('pair') and out[-1]['side'] == opening['side'] and np.allclose(np.array(out[-1]['high'])[:2], np.array(opening['low'])[:2], atol=0.01):
            out[-1] = {**out[-1], 'high': opening['high']}
        else:
            out.append(opening)
    return out


# Front doors, all with the same hinge and 1.1 m wide, by the look of a home; and those of people who have or make something of their own.
FRONT = {'havana': '06a 12a', 'modern': '06a 01a', 'patio': '12a 01a', 'family': '01a 06a', 'lodge': '12a 04a', 'cottage': '01a 04a', 'grandma': '01a 06a',
         'riviera': '12a 06a', 'gallery': '06a 01a', 'panelled': '04a 02a', 'faded': '02a 04a', 'worn': '07a 02a'}
OWN = {'artist': 'willie_01a', 'surfers': 'willie_01a'}
RUN_DOWN = '07a 17a', '16a'                              # in a bad state; and where squatters live


def front_doors(items, called, state, household, name):
    """Other models for the outer doors of a home than the one door that every home had: the same for all of its single doors."""
    rng = random.Random('front door ' + name)
    kinds = (RUN_DOWN[state - 2] if state > 1 else FRONT.get(called, '07a')).split()
    kind = OWN[household] if household in OWN and rng.random() < 0.6 and state < 2 else rng.choice(kinds)
    for item in items:
        if item.get('door') and item['model'] == start_interior.DOOR:
            item['model'] = 'prop_am_door_res_%s_l' % kind


def items(opening, floor):
    """The leaves of a doorway, or the one door with its frame. floor: how high the rooms' is. The old door can have hung up to 15 cm from that, but the
    frame is on it, and the new door has to be in the frame."""
    if not opening.get('pair'):
        items = start_interior.door_items(opening)
        for item in items:
            item['position'][2] = round(floor + rooms.SILL, 4)
        return items
    middle, low = (np.array(opening['low']) + opening['high']) / 2, opening['low'][2]
    framed = frame_of(opening)
    if framed:
        _, hinge, frame, model = framed
        facing = rooms.WALL_TURN[opening['side']]
        way, z = np.array([math.cos(math.radians(facing)), math.sin(math.radians(facing))]), floor + rooms.SILL
        return [{'model': frame, 'position': survey.rounded([*middle[:2], z]), 'rotation': rooms.upright(facing)}] + [
            {'model': model + leaf, 'position': survey.rounded([*(middle[:2] + way * sign * hinge), z]), 'rotation': rooms.upright(facing), 'outside': True, 'door': True}
            for leaf, sign in (('_l', -1), ('_r', 1))]
    axis = 0 if opening['side'] in ('north', 'south') else 1
    high = opening['high'][2] - low
    half, _, model = stately(opening) if opening.get('villa') else ((opening['high'][axis] - opening['low'][axis]) / 2 - BESIDE, 0, LEAVES[min(LEAVES, key=lambda one: abs(one - high))])
    facing = rooms.WALL_TURN[opening['side']]
    way = np.array([math.cos(math.radians(facing)), math.sin(math.radians(facing)), 0])
    return [{'model': model + leaf, 'position': survey.rounded([*(middle + way * sign * half)[:2], low + rooms.SILL]), 'rotation': rooms.upright(facing), 'outside': True, 'door': True}
            for leaf, sign in (('_l', -1), ('_r', 1))]


def floor_at(ground, opening, height=0):
    """The floor that a door is on. height: of a storey, when that is known; else the door's own foot says it for one that is not on the ground floor."""
    if opening.get('raised'):                            # with steps behind it (stoop.py)
        return round(ground + opening['raised'], 4)
    up = opening['low'][2] - ground
    if abs(up) < 0.8:
        return ground
    return ground + round(up / height) * height if height else opening['low'][2]


def cover(interior):
    """Makes the openings of single doors as large as the new door and its frame. The game draws a door only within its opening, for somebody inside, and
    the old door could be smaller or hang lower: there was light over the new one. Gives how many changed. After the walls: they go by the old size."""
    changed, ground = 0, interior['origin'][2]
    for opening in interior['openings']:
        if opening.get('window') or opening.get('pair') or 'to' in opening:
            continue
        axis = 0 if opening['side'] in ('north', 'south') else 1
        middle, half = (opening['low'][axis] + opening['high'][axis]) / 2, rooms.DOOR_WIDE / 2
        before = [*opening['low'], *opening['high']]
        floor = floor_at(ground, opening)
        opening['low'][axis], opening['high'][axis] = round(min(opening['low'][axis], middle - half), 4), round(max(opening['high'][axis], middle + half), 4)
        opening['low'][2], opening['high'][2] = round(min(opening['low'][2], floor), 4), round(max(opening['high'][2], floor + rooms.SILL + rooms.DOOR_HIGH - 0.02), 4)
        changed += before != [*opening['low'], *opening['high']]
    return changed
