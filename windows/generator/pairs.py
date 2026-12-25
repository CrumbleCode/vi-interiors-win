"""Doors of two leaves. The survey finds single doors by the size of their collision; the ones here are measured by hand, in the axes of the building's
model and from its zero, as a large front door is often one shape with the wall round it."""
import math

import numpy as np

import rooms
import start_interior
import survey_building as survey

WIDE = 1.6                                               # metres; a doorway that is wider has two leaves
BESIDE = 0.03                                            # metres between the end of the doorway and the hinge
LEAVES = {2.8: 'prop_am_door_res_10a', 2.2: 'prop_am_door_res_08a'}     # by how high they are; each leaf is a metre wide
# The middle of the foot of the doorway, what it measures along the wall and through it, and how high its leaves are.
MEASURED = {
    'tw5_14_lrghouse_03': [((-6.52, 0.80, -4.56), (0.10, 2.08), 2.8)],
}


def doors_of(building, model):
    """[(middle, size)] as the survey gives them."""
    origin = np.array(building.layout['origin'])
    return [(origin + foot + [0, 0, high / 2], np.array([*across, high])) for foot, across, high in MEASURED.get(model, ())]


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


def items(opening):
    """The leaves of a doorway, or the one door with its frame."""
    if not opening.get('pair'):
        return start_interior.door_items(opening)
    middle, low = (np.array(opening['low']) + opening['high']) / 2, opening['low'][2]
    axis = 0 if opening['side'] in ('north', 'south') else 1
    high = opening['high'][2] - low
    model = LEAVES[min(LEAVES, key=lambda one: abs(one - high))]
    facing = rooms.WALL_TURN[opening['side']]
    way = np.array([math.cos(math.radians(facing)), math.sin(math.radians(facing)), 0])
    half = (opening['high'][axis] - opening['low'][axis]) / 2 - BESIDE
    return [{'model': model + leaf, 'position': survey.rounded([*(middle + way * sign * half)[:2], low + rooms.SILL]), 'rotation': rooms.upright(facing), 'outside': True, 'door': True}
            for leaf, sign in (('_l', -1), ('_r', 1))]
