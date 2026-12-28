"""Steps inside an outer door that is higher than the floor behind it: many villas stand on a slope, and their front door is half a metre over the rest of the house.

    blocks = stoop.blocks(side, middle, wall, wide, foot)     what one walks on: a landing as high as the threshold, and steps down from it
    stoop.show(home, blocks, side, paint, wood)               and what one sees of it

In metres in the plan. side: which wall the door is in; wall: where that wall's face is; foot: how high the threshold is over the floor."""
import math
from typing import NamedTuple

import rooms as walls

from . import finish

LEAST, MOST = 0.22, 1.3                                  # a door that is less high over the floor is stepped over; one that is higher needs a flight of stairs
RISE, DEEP, LANDING, ASIDE = 0.2, 0.32, 1.1, 0.35        # of a step at most; of a step; of the landing; past the opening on both sides
TREAD, NOSE = 0.035, 0.02
IN = {'north': (0, -1), 'south': (0, 1), 'west': (1, 0), 'east': (-1, 0)}


class Block(NamedTuple):
    x0: float
    x1: float
    y0: float
    y1: float
    top: float


def is_high(foot, storey):
    """Whether there are steps behind a door with its threshold so high. storey: how high the next floor is."""
    return LEAST <= foot <= min(MOST, storey - 1.0)


def blocks(side, middle, wall, wide, foot, room=None):
    """room: (x0, x1, y0, y1) that they stay in."""
    count = math.ceil(foot / RISE - 1e-6)
    way, half, out, start = IN[side], wide / 2 + ASIDE, [], 0.0
    first, last = middle - half, middle + half
    if room:
        low, high = room[:2] if way[1] else room[2:]
        first, last = max(first, low), min(last, high)
    for step in range(count):                            # the first is the landing; what is left after the last is the floor
        end = start + (DEEP if step else LANDING)
        across = sorted(wall + sum(way) * v for v in (start, end))
        rect = (first, last, *across) if way[1] else (*across, first, last)
        out.append(Block(*(round(v, 4) for v in rect), round(foot * (count - step) / count, 4)))
        start = end
    return out


def ground(made):
    """The rectangle that all of it stands on, and one steps down to: nothing else may stand there."""
    return min(b.x0 for b in made), max(b.x1 for b in made), min(b.y0 for b in made), max(b.y1 for b in made)


def show(home, made, side, paint, wood):
    """Planks of wood to walk on, over painted boards."""
    way = IN[side]
    along = (1, 0, 0) if way[1] else (0, 1, 0)

    def plank(x, y, z, long_way, flat_way, length, wide, thick, colour):
        home.add(finish.PAINTED, x, y, z, walls.turn_of(walls.cross(flat_way, long_way), flat_way, long_way), (wide, thick, length))
        home.items[-1]['tint'] = colour

    for block in made:
        x, y = (block.x0, (block.y0 + block.y1) / 2) if way[1] else ((block.x0 + block.x1) / 2, block.y0)
        long, deep = (block.x1 - block.x0, block.y1 - block.y0) if way[1] else (block.y1 - block.y0, block.x1 - block.x0)
        plank(x + way[0] * NOSE / 2, y + way[1] * NOSE / 2, block.top - TREAD / 2, along, (0, 0, 1), long, deep + NOSE, TREAD, wood)
        front = max((block.x0, block.x1) if way[0] else (block.y0, block.y1), key=lambda v: v * sum(way))
        x, y = (block.x0, front - sum(way) * 0.01) if way[1] else (front - sum(way) * 0.01, block.y0)
        plank(x, y, (block.top - TREAD) / 2, along, (way[0], way[1], 0), long, block.top - TREAD, 0.016, paint)
        for end in ((block.x0, block.x1) if way[1] else (block.y0, block.y1)):       # and closed at its ends
            middle = (block.y0 + block.y1) / 2 if way[1] else (block.x0 + block.x1) / 2
            inner = end + (0.01 if end == (block.x0 if way[1] else block.y0) else -0.01)
            x, y = (inner, middle) if way[1] else (middle, inner)
            plank(x, y, 0.0, (0, 0, 1), along, block.top - TREAD, deep, 0.016, paint)


def of_doors(doors, storey):
    """The doors of a villa (homes/villas.py) that have steps behind them."""
    return [door for door in doors if is_high(door[3], storey)]


def before(rooms, door):
    """(name, x0, x1, y0, y1) of the part of a room that a door of a villa opens to. rooms: {name: rectangle}."""
    side, middle, wall = door[:3]
    way = IN[side]

    def far(rect):
        face = {'north': rect[3], 'south': rect[2], 'west': rect[0], 'east': rect[1]}[side]
        low, high = rect[:2] if way[1] else rect[2:]
        return abs(face - wall) + 10 * max(low - middle, middle - high, 0)
    name = min(rooms, key=lambda one: far(rooms[one]))
    return (name, *rooms[name])
