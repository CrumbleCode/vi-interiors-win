"""The part of a house that sticks out: a second rectangle against the first, open to it over its whole width, so that the rooms follow the shape of the building and
the front door, which is often in that part, can open.

    found = annex.find(walls, box, opening, largest)      Annex(side, first, last, length, area), or None

All in metres from the origin, square to the walls. box: (x0, x1, y0, y1) of the first rectangle. walls: (n, 2) of all that is in the way at the height of the rooms."""
from typing import NamedTuple

import numpy as np

from start_interior import INSIDE, OUTER_WALL, WAY_OUT
from rooms import THROUGH

NARROW, SHORT, LEAST, LONGEST = 1.4, 1.1, 3.0, 9.0       # metres that it is wide, and long, at least; square metres; and metres that it is long at most
CELL, CORNER = 0.1, 0.08                                  # metres; the second: of wall that stays beside the way in
AT_DOOR = 0.6                                            # metres between its edge and a door that is still in it


class Annex(NamedTuple):
    side: str                                            # of the first rectangle
    first: float                                         # where it starts along that side
    last: float
    length: float                                        # how far it goes on from there

    @property
    def area(self):
        return (self.last - self.first) * self.length

    def box(self, box):
        """(x0, x1, y0, y1) of its own floor."""
        axis, out = (0 if self.side in ('west', 'east') else 1), sum(WAY_OUT[self.side])
        near = box[2 * axis + (out > 0)] + out * THROUGH
        low, high = sorted((near, near + out * self.length))
        return (low, high, self.first, self.last) if axis == 0 else (self.first, self.last, low, high)


def free_stretch(blocked, low, high, at):
    """The longest stretch from low to high round a place, or if that is not free the longest of all, without what is blocked: (first, last)."""
    count = max(1, int((high - low) / CELL))
    free = np.ones(count, bool)
    cells = np.floor((blocked - low) / CELL).astype(int)
    free[cells[(cells >= 0) & (cells < count)]] = False
    edges = np.flatnonzero(np.diff(np.r_[0, free.astype(int), 0])).reshape(-1, 2)
    if not len(edges):
        return None
    here = [(a, b) for a, b in edges if low + a * CELL <= at <= low + b * CELL]
    a, b = max(here or [tuple(edge) for edge in edges], key=lambda edge: edge[1] - edge[0])
    return low + a * CELL, low + b * CELL


def on_its_edge(opening, x0, x1, y0, y1):
    """Whether a door, (its middle, its side, how wide), is in the wall of that rectangle."""
    middle, side, wide = opening
    axis = 1 if side in ('north', 'south') else 0
    edge = {'west': x0, 'east': x1, 'south': y0, 'north': y1}[side]
    low, high = (x0, x1) if axis == 1 else (y0, y1)
    return abs(middle[axis] - edge) < AT_DOOR and low + 0.02 < middle[1 - axis] - wide / 2 and middle[1 - axis] + wide / 2 < high - 0.02


def find(walls, box, opening, largest):
    """opening: (middle, side, how wide) of the door that should be in it. largest: finds the largest empty rectangle round a place."""
    middle, side_of_door, _ = opening
    spot = np.array(middle, float) - np.array(WAY_OUT[side_of_door], float) * INSIDE
    best = None
    for side, way in WAY_OUT.items():
        axis, out = (0 if way[0] else 1), sum(way)
        edge = box[2 * axis + (out > 0)]
        near = edge + out * THROUGH
        if not (spot[axis] - near) * out > 0.1:
            continue
        low, high = walls.min(axis=0) + 0.1, walls.max(axis=0) - 0.1
        (low if out > 0 else high)[axis] = near
        other = 1 - axis
        if not (low < spot).all() or not (high > spot).all():
            continue
        # The way in is as wide as the part itself, so nothing may be between the two over that stretch.
        between = walls[((walls[:, axis] - edge) * out > -0.25) & ((near - walls[:, axis]) * out > -0.1)][:, other]
        stretch = free_stretch(between, max(low[other], box[2 * other] + CORNER), min(high[other], box[2 * other + 1] - CORNER), spot[other])
        if stretch is None or stretch[1] - stretch[0] < NARROW or not stretch[0] < spot[other] < stretch[1]:
            continue
        low[other], high[other] = stretch
        found = largest(low, high, spot, walls)
        if found is None:
            continue
        low, high = (np.array(end, float) for end in found)
        door_axis, door_out = (1, sum(WAY_OUT[side_of_door])) if side_of_door in ('north', 'south') else (0, sum(WAY_OUT[side_of_door]))
        face = middle[door_axis] - door_out * OUTER_WALL
        if door_out > 0 and high[door_axis] > face - 0.5:
            high[door_axis] = face
        elif door_out < 0 and low[door_axis] < face + 0.5:
            low[door_axis] = face
        if abs((low if out > 0 else high)[axis] - near) > 0.03:                  # something is between it and the first rectangle
            continue
        length = min(high[axis] - low[axis], LONGEST)
        one = Annex(side, round(float(low[other]), 3), round(float(high[other]), 3), round(float(length), 3))
        if one.last - one.first >= NARROW and length >= SHORT and one.area >= LEAST and on_its_edge(opening, *one.box(box)) and (best is None or one.area > best.area):
            best = one
    return best
