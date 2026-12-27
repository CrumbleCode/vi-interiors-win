"""The ceiling over a living room that goes up higher than that of the other rooms: to a point under the roof, or flat in a frame, as builders of American houses
make them. Only where the building leaves the room for it, so what is over the ceiling is looked at first.

    found = raised.find(over, room, ceiling, wish)        Raised(kind, x0, x1, y0, y1, ceiling, rise, along), or None
    raised.build(home, found, called, name)               after home.shell: a hole in its ceiling, and what is over that
    raised.top(home, x, y)                                how high the ceiling is at a place

It leaves a strip of the usual ceiling along the walls, so walls, curtains and doors stay what they were."""
import math
import random
import re
from typing import NamedTuple

import numpy as np

import rooms as walls

from . import finish

STRIP = 0.32                                             # metres of the usual ceiling along the walls
LEAST_WIDE, LEAST_AREA = 3.0, 13.0                       # metres and square metres of a room that is worth it
PITCH, HIGHEST, LOWEST = 0.36, 0.95, 0.4                 # of a pointed one: how steep it is, and metres that it goes up at most and at least
FLAT_RISES = 0.4, 0.32, 0.25                             # metres that a flat one goes up; not less than the ceiling is thick
OVER_SLOPE, OVER_FLAT = 0.36, 0.16                       # metres that have to be free over the ceiling that one sees
STEP = 0.14                                              # metres from one board of a gable to the next: less than a slope is thick
THIN = 0.3                                               # of the thickness of a wall, for the top of a flat one
SLOPE_ENDS = 0.05                                        # metres that a slope goes on beyond its gables
TRIM_WIDE, TRIM_THICK = 0.09, 0.02
BEAM_WIDE, BEAM_HIGH, BEAMS_APART, BY_FAN = 0.14, 0.17, 1.7, 0.95
UNDER_RIDGE = BEAM_HIGH - 0.03                            # metres that the beam along the ridge hangs below it
CEILING_WHITE = 0                                        # of colours.PAINTS
# What builders give a kind of house: (how often a pointed one, how often a flat one). By the model's name; the others by the ground they take.
LIKED = ((r'trailer|motel', 0.0, 0.0), (r'cabin|shack|slum', 0.6, 0.0), (r'lrghouse|villa|mansion', 0.1, 0.8), (r'stilt|frm|farm|orc_|ranch|rural|cottage', 0.6, 0.1), (r'floating', 0.3, 0.1))
BY_GROUND = ((130, 0.15, 0.0), (290, 0.3, 0.1), (420, 0.3, 0.3), (math.inf, 0.25, 0.5))
WITH_BEAMS = {'lodge', 'cottage', 'panelled'}
ROOMS = 'great', 'living', 'studio'


class Raised(NamedTuple):
    kind: str                                            # 'pointed' or 'flat'
    x0: float
    x1: float
    y0: float
    y1: float
    ceiling: float                                       # of the rest
    rise: float
    along: str                                           # the way that its ridge runs

    def at(self, x, y):
        """How high the ceiling is at a place."""
        if not (self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1):
            return self.ceiling
        if self.kind == 'flat':
            return self.ceiling + self.rise
        low, high, on = (self.y0, self.y1, y) if self.along == 'x' else (self.x0, self.x1, x)
        half = (high - low) / 2
        return self.ceiling + self.rise * (1 - abs(on - (low + high) / 2) / half)


def wish(model, ground):
    """'pointed', 'flat' or None: the same for a house every time."""
    pointed, flat = next(((a, b) for words, a, b in LIKED if re.search(words, model)), None) or next((a, b) for most, a, b in BY_GROUND if ground <= most)
    drawn = random.Random('raised ' + model).random()
    return 'pointed' if drawn < pointed else 'flat' if drawn < pointed + flat else None


def find(over, room, ceiling, wanted):
    """over: (n, 3) of what the building has above the ceiling, from the origin. The highest that fits; a flat one where a pointed one does not."""
    if wanted is None or min(room.wide, room.deep) < LEAST_WIDE or room.area < LEAST_AREA:
        return None
    x0, x1, y0, y1 = room.x0 + STRIP, room.x1 - STRIP, room.y0 + STRIP, room.y1 - STRIP
    along = 'x' if x1 - x0 >= y1 - y0 else 'y'
    near = over[(over[:, 0] > x0 - 0.15) & (over[:, 0] < x1 + 0.15) & (over[:, 1] > y0 - 0.15) & (over[:, 1] < y1 + 0.15) & (over[:, 2] > ceiling - 0.05)] if len(over) else over
    if wanted == 'pointed':
        low, high, on = (y0, y1, near[:, 1]) if along == 'x' else (x0, x1, near[:, 0])
        half = (high - low) / 2
        part = np.clip(1 - np.abs(on - (low + high) / 2) / half, 0, 1)
        rise = round(min(HIGHEST, PITCH * half), 2)
        while rise >= LOWEST:
            if not (near[:, 2] < ceiling + rise * part + OVER_SLOPE).any():
                return Raised('pointed', x0, x1, y0, y1, ceiling, rise, along)
            rise = round(rise - 0.05, 2)
    for rise in FLAT_RISES:
        if not (near[:, 2] < ceiling + rise + OVER_FLAT).any():
            return Raised('flat', x0, x1, y0, y1, ceiling, rise, along)
    return None


def top(home, x, y):
    """How high the ceiling of a home is at a place, from the floor of the storey."""
    found = getattr(home, 'raised', None)
    return found.at(x, y) if found and not home.base else home.ceiling


def highest(home, room):
    """Where a lamp hangs in the middle of a room: its ceiling, or the beam under its ridge."""
    high = top(home, (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2)
    return high - UNDER_RIDGE if getattr(home, 'beams', False) and high > home.ceiling + 0.01 else high


def strips(home, found):
    """The ceiling of the shell once more, with a hole in it."""
    x0, x1, y0, y1 = home.space
    half, z = walls.WALL_THICK / 2, home.interior['origin'][2] + found.ceiling + walls.WALL_THICK / 2
    before = len(home.items)
    home.items[:] = [item for item in home.items if not (item['model'] == walls.WALL and item.get('paper') == walls.CEILING_PAPER and abs(item['position'][2] - z) < 0.02)]
    if len(home.items) == before:
        raise ValueError('the shell has no ceiling to make a hole in')
    level = found.ceiling + half
    # Each starts at the hole with its clean end: the bare one goes into a wall, or lies on the next strip.
    home.sheets(x0 - half, x1 + half, found.y0, y0 - half, level)
    home.sheets(x0 - half, x1 + half, found.y1, y1 + half, level)
    home.sheets(x0 - half, found.x0, found.y0 - 0.05, found.y1 + 0.02, level + 0.012)
    home.sheets(found.x1, x1 + half, found.y0 - 0.05, found.y1 + 0.02, level + 0.012)


def trim(home, found, paint):
    """A flat board round the hole, over the joints of the strips."""
    z, reach = found.ceiling - TRIM_THICK / 2, TRIM_WIDE / 2
    for y, out in ((found.y0, -1), (found.y1, 1)):
        finish.board(home, found.x0 - TRIM_WIDE, y + out * (reach - 0.004), z, (1, 0, 0), (0, 0, 1), found.x1 - found.x0 + 2 * TRIM_WIDE, TRIM_WIDE, TRIM_THICK, paint)
    for x, out in ((found.x0, -1), (found.x1, 1)):
        finish.board(home, x + out * (reach - 0.004), found.y0, z, (0, 1, 0), (0, 0, 1), found.y1 - found.y0, TRIM_WIDE, TRIM_THICK, paint)


def flat(home, found):
    level, thick = found.ceiling + found.rise, 0.02
    home.sheets(found.x0 - 0.05, found.x1 + 0.05, found.y0 - 0.05, found.y1 + 0.05, level + walls.WALL_THICK / 2 * THIN, thin=THIN)
    z, tall = found.ceiling + (found.rise + 0.02) / 2 - 0.01, found.rise + 0.03
    for y, into in ((found.y0, 1), (found.y1, -1)):
        finish.board(home, found.x0, y + into * (thick / 2 - 0.004), z, (1, 0, 0), (0, into, 0), found.x1 - found.x0, tall, thick, CEILING_WHITE)
    for x, into in ((found.x0, 1), (found.x1, -1)):
        finish.board(home, x + into * (thick / 2 - 0.004), found.y0, z, (0, 1, 0), (into, 0, 0), found.y1 - found.y0, tall, thick, CEILING_WHITE)


def pointed(home, found, beams):
    if found.along == 'x':
        start, end, low, high = found.x0, found.x1, found.y0, found.y1
    else:
        start, end, low, high = found.y0, found.y1, found.x0, found.x1
    middle, half = (low + high) / 2, (high - low) / 2
    for foot in (low, high):
        home.slope(found.along, start - SLOPE_ENDS, end + SLOPE_ENDS, foot, middle, found.ceiling, found.ceiling + found.rise)
    # Its gables: boards upright side by side, each into the slope over it.
    count = max(2, math.ceil(found.rise / STEP))
    wide, thick = half / count, 0.02
    facing = (1, 0, 0) if found.along == 'x' else (0, 1, 0)
    for at, into in ((start, 1), (end, -1)):
        for side in (-1, 1):
            for number in range(count):
                on, tall = middle + side * (number + 0.5) * wide, found.rise * (1 - number / count) + 0.02
                x, y = (at + into * thick / 2, on) if found.along == 'x' else (on, at + into * thick / 2)
                finish.board(home, x, y, found.ceiling - 0.01, (0, 0, 1), tuple(into * v for v in facing), tall + 0.01, wide + 0.004, thick, CEILING_WHITE)
    if beams is None:
        return
    way, across = facing, (0, 1, 0) if found.along == 'x' else (1, 0, 0)
    ridge = found.ceiling + found.rise - UNDER_RIDGE + BEAM_HIGH / 2
    x, y = (start, middle) if found.along == 'x' else (middle, start)
    finish.board(home, x, y, ridge, way, (0, 0, 1), end - start, BEAM_WIDE, BEAM_HIGH, beams)
    number = max(1, round((end - start) / BEAMS_APART))
    for i in range(1, number):
        on = start + (end - start) * i / number
        if abs(on - (start + end) / 2) < BY_FAN:         # the blades of the fan
            continue
        x, y = (on, low) if found.along == 'x' else (low, on)
        finish.board(home, x, y, found.ceiling + BEAM_HIGH / 2 - 0.02, across, (0, 0, 1), high - low, BEAM_WIDE, BEAM_HIGH, beams)


def build(home, found, called, name):
    """The hole in the ceiling and what is over it. The room that the game knows goes up along, but for the highest half metre."""
    home.raised, home.beams = found, found.kind == 'pointed' and called in WITH_BEAMS
    paint = random.Random('boards ' + name).choice(finish.style(called)['paints'])      # that of the other boards in the home
    strips(home, found)
    trim(home, found, paint)
    if found.kind == 'flat':
        flat(home, found)
    else:
        pointed(home, found, random.Random('beams ' + name).choice(finish.BROWNS) if home.beams else None)
    room = home.interior['rooms'][0]
    room['high'] = [*room['high'][:2], round(room['high'][2] + min(found.rise, walls.OVER_EAVES), 3)]
