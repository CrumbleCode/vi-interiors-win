"""The stairs of a villa: broad, closed, with a turn on a landing against the wall, and a balustrade. The steel ones of the builder are as steep as a ladder in a
high hall. These are blocks that one walks on (doors.sills, from the layout's `flight`) with treads of wood and painted boards over them.

    found = grand.fitting(villa_halls, voids, landings, height, doorways)      the best that the hall has room for, or None
    grand.show(home, found, paint, wood)

In metres in the plan. The top is at the edge of the landing upstairs; the upper flight goes back from there, the lower one comes from the side."""
import functools
import math
from typing import NamedTuple

import rooms as walls

from . import finish
from .stoop import Block

WAYS = {'east': (1, 0), 'west': (-1, 0), 'north': (0, 1), 'south': (0, -1)}
SIDES = {'east': ('north', 'south'), 'west': ('north', 'south'), 'north': ('east', 'west'), 'south': ('east', 'west')}
WIDE = 1.8, 1.65, 1.5, 1.35, 1.2                         # metres, the best first
DEEP, RISE = (0.30, 0.28, 0.26, 0.24), 0.2               # of a tread; how high a step is at most
HEAD = 2.05                                              # metres of air over a step that is under the floor of the next storey
STEP_ON, STEP_OFF, DOOR = 1.0, 1.0, 1.0                  # metres that stay free before the first step, past the last, and before a doorway
AGAINST, PAST, AMPLE = 0.03, 0.85, 1.4                                # nearer than the one it stands against a wall; between the two is a gap that nobody can use
SLIDE = 0.1
TREAD, NOSE, THIN = 0.04, 0.025, 0.018
RAIL_HIGH, RAIL_WIDE, RAIL_THICK, BAR, POST, FOOT_BOARD = 0.95, 0.075, 0.05, 0.032, 0.11, 0.24


class Part(NamedTuple):
    """One flight: its rectangle, the way up, how many treads it has, how high its floor begins, and how deep a tread is."""
    rect: tuple
    up: str
    treads: int
    start: float
    deep: float


class Flight:
    def __init__(self, x, y, up, turn, wide, deep, height, upper):
        """x, y: the middle of the edge at the top; turn: the side that the lower flight comes from, None for one that goes straight; upper: treads after the landing."""
        self.x, self.y, self.up, self.turn, self.wide, self.deep, self.height = x, y, up, turn, wide, deep, height
        steps = math.ceil(height / RISE - 1e-6)
        self.rise = height / steps
        lower = steps - 2 - upper                        # the landing is a tread too, and the last step is the floor upstairs
        back, half = upper * deep, wide / 2
        self.lower, self.level = lower, round((lower + 1) * self.rise, 4)
        self.parts = [Part(self.place(0, back, -half, half), up, upper, self.level, deep)]
        if turn:
            self.landing = self.place(back, back + wide, -half, half)
            self.parts.append(Part(self.place(back, back + wide, half, half + lower * deep), {'east': 'west', 'west': 'east', 'north': 'south', 'south': 'north'}[turn], lower, 0.0, deep))
            self.step_on = self.place(back, back + wide, half + lower * deep, half + lower * deep + STEP_ON)
            self.hole = self.place(0, back + wide, -half, half)
        else:
            self.landing, long = None, back
            self.step_on, self.hole = self.place(long, long + STEP_ON, -half, half), self.place(0, long, -half, half)
        self.step_off = self.place(-STEP_OFF, 0, -half, half)

    def place(self, back, end, first, last):
        """A rectangle: from `back` to `end` metres behind the top, and from first to last to the side of the turn."""
        (ax, ay), (bx, by) = WAYS[self.up], WAYS[self.turn or SIDES[self.up][0]]
        xs, ys = zip(*((self.x - ax * a + bx * b, self.y - ay * a + by * b) for a in (back, end) for b in (first, last)))
        return tuple(round(v, 4) for v in (min(xs), max(xs), min(ys), max(ys)))

    @functools.cached_property
    def blocks(self):
        """[Block] of all treads, from the floor up."""
        out = []
        for part in reversed(self.parts):
            a, b, c, d = part.rect
            for step in range(part.treads):
                low, high = step * part.deep, (step + 1) * part.deep
                rect = {'east': (a + low, a + high, c, d), 'west': (b - high, b - low, c, d), 'north': (a, b, c + low, c + high), 'south': (a, b, d - high, d - low)}[part.up]
                out.append((Block(*(round(v, 4) for v in rect), round(part.start + (step + 1) * self.rise, 4)), part.up))
            if part.start == 0 and self.landing:
                out.append((Block(*self.landing, self.level), self.up))
        return out

    @property
    def taken(self):
        """The rectangles on the floor of the hall that nothing else can stand on, but the hole."""
        return [part.rect for part in self.parts[1:]]

    def foot(self):
        a, b, c, d = self.step_on
        return (a + b) / 2, (c + d) / 2

    def top(self):
        a, b, c, d = self.step_off
        return (a + b) / 2, (c + d) / 2


def over(one, other):
    return one[0] < other[1] - 1e-4 and one[1] > other[0] + 1e-4 and one[2] < other[3] - 1e-4 and one[3] > other[2] + 1e-4


def is_in(rect, rects):
    """Whether rectangles that lie side by side have all of it."""
    left = [rect]
    for a, b, c, d in rects:
        rest = []
        for x0, x1, y0, y1 in left:
            if not over((x0, x1, y0, y1), (a, b, c, d)):
                rest.append((x0, x1, y0, y1))
                continue
            rest += [(x0, min(a, x1), y0, y1)] * (x0 < a - 1e-4) + [(max(b, x0), x1, y0, y1)] * (x1 > b + 1e-4)
            low, high = max(x0, a), min(x1, b)
            rest += [(low, high, y0, c)] * (y0 < c - 1e-4) + [(low, high, d, y1)] * (y1 > d + 1e-4)
        left = rest
    return not left


def beside(rect, side, rooms):
    """Metres from that side of a rectangle to the end of the rooms there: how far one can go on from all of that edge."""
    a, b, c, d = rect
    for far in (AGAINST, PAST, AMPLE):
        strip = {'east': (b, b + far, c, d), 'west': (a - far, a, c, d), 'north': (a, b, d, d + far), 'south': (a, b, c - far, c)}[side]
        if not any(over(strip, room) for room in rooms):
            return 0.0
        if not is_in(strip, rooms):
            return far
    return math.inf


def grown(rect, by):
    return rect[0] - by, rect[1] + by, rect[2] - by, rect[3] + by


def fitting(halls, voids, landings, height, doorways, windows=(), door=None):
    """halls: the rectangles of the hall downstairs; voids: where it goes up through both storeys; landings: for each of those the halls
    upstairs that are open to it; doorways: [(x, y)] in the walls of the
    hall downstairs; windows: [rectangle] just inside those that a flight had better not stand before; door: where one comes in."""
    best = None
    steps = math.ceil(height / RISE - 1e-6)
    for void, open_to in zip(voids, landings):
        for up, (ax, ay) in WAYS.items():
            edge = {'east': void[1], 'west': void[0], 'north': void[3], 'south': void[2]}[up]
            low, high = void[2:] if ax else void[:2]
            for wide in WIDE:
                places = {round(v, 3) for v in (low + wide / 2, high - wide / 2)} | {round(low + wide / 2 + SLIDE * k, 3) for k in range(int((high - low - wide) / SLIDE) + 1)}
                for at in sorted(places):
                    if at - wide / 2 < low - 1e-3 or at + wide / 2 > high + 1e-3:
                        continue
                    x, y = (edge, at) if ax else (at, edge)
                    if not is_in(Flight(x, y, up, SIDES[up][0], wide, DEEP[0], height, 2).step_off, open_to):
                        continue
                    for turn in SIDES[up]:
                        for deep in DEEP:
                            for upper in range(2, steps - 3):
                                one = Flight(x, y, up, turn, wide, deep, height, upper)
                                if not is_in(one.hole, voids) or not is_in(one.hole, halls):
                                    break
                                cost = price(one, halls, voids, doorways, windows, door)
                                if cost is not None and (best is None or cost < best[0]):
                                    best = cost, one
    return best and best[1]


def price(one, halls, voids, doorways, windows, door):
    if not all(is_in(rect, halls) for rect in (*one.taken, one.step_on)):
        return None
    for block, _ in one.blocks:                          # a head's room under the floor of the next storey
        if one.height - 0.25 - block.top < HEAD and not is_in(block[:4], voids):
            return None
    solid = [one.hole, *one.taken]
    if any(over((x - DOOR / 2, x + DOOR / 2, y - DOOR / 2, y + DOOR / 2), rect) for x, y in doorways for rect in (*solid,)):
        return None
    back = {'east': 'west', 'west': 'east', 'north': 'south', 'south': 'north'}
    cost = 8 * (WIDE[0] - one.wide) + 25 * (DEEP[0] - one.deep) + 1.5 * sum(over(window, rect) for window in windows for rect in solid)
    for rect, side in ((one.hole, back[one.turn]), (one.hole, back[one.up]), (one.taken[0], back[one.up]), (one.taken[0], one.up)):
        gap = beside(rect, side, halls)
        if gap == PAST:
            return None
        cost += (2.0 + 6 * (gap == AMPLE)) * (gap != 0) * ((rect, side) != (one.taken[0], one.up))
    x, y = one.foot()
    if door:
        cost += 0.25 * math.dist((x, y), door)
    return cost + 0.05 * abs(one.parts[0].treads - one.lower)


def show(home, one, paint, wood, halls, rail=True):
    """What one sees of it. halls: a side that has more of the hall beside it gets a balustrade, one at a wall does not."""
    up, back = (0, 0, 1), {'east': 'west', 'west': 'east', 'north': 'south', 'south': 'north'}

    def plank(x, y, z, long_way, flat_way, length, wide, thick, colour):
        home.add(finish.PAINTED, x, y, z, walls.turn_of(walls.cross(flat_way, long_way), flat_way, long_way), (wide, thick, length))
        home.items[-1]['tint'] = colour

    for block, way in one.blocks:
        (ax, ay), a, b, c, d = WAYS[way], *block[:4]
        along, long, deep = ((0, 1, 0), d - c, b - a) if ax else ((1, 0, 0), b - a, d - c)
        front = {'east': a, 'west': b, 'north': c, 'south': d}[way]
        mx, my = (a + b) / 2 - ax * NOSE / 2, (c + d) / 2 - ay * NOSE / 2
        plank(*((mx, c) if ax else (a, my)), block.top - TREAD / 2, along, up, long, deep + NOSE, TREAD, wood)
        if block[:4] == one.landing:                     # its front is under the last step of the lower flight, and what is left is closed as the sides are
            way, front = one.parts[1].up, None
            (ax, ay), along, long = WAYS[way], ((0, 1, 0) if WAYS[way][0] else (1, 0, 0)), (d - c if WAYS[way][0] else b - a)
            front = {'east': a, 'west': b, 'north': c, 'south': d}[way]
        x, y = (front + ax * THIN / 2, c) if ax else (a, front + ay * THIN / 2)
        plank(x, y, block.top - TREAD - one.rise / 2 + 0.01, along, (-ax, -ay, 0), long, one.rise, THIN, paint)
    for part in one.parts:                               # the last step, up to the landing or the floor upstairs
        (ax, ay), (a, b, c, d) = WAYS[part.up], part.rect
        if part is one.parts[0]:
            front, top = {'east': b, 'west': a, 'north': d, 'south': c}[part.up], one.height
            plank(*((front - ax * THIN / 2, c) if ax else (a, front - ay * THIN / 2)), top - one.rise / 2 - 0.02, (0, 1, 0) if ax else (1, 0, 0), (-ax, -ay, 0), d - c if ax else b - a, one.rise + 0.02, THIN, paint)
    for block, way in one.blocks:                        # closed down to the floor at every side that is not at a wall
        a, b, c, d = block[:4]
        is_landing = block[:4] == one.landing
        for side in ((back[one.turn], back[one.up]) if is_landing else SIDES[way]):
            if beside(block[:4], side, halls) == 0:
                continue
            if not is_landing and any(other is not block and other.top >= block.top and over(outside(block, side), other[:4]) for other, _ in one.blocks):
                continue
            sx, sy = WAYS[side]
            at = {'east': b, 'west': a, 'north': d, 'south': c}[side]
            plank(*((at - sx * THIN / 2, (c + d) / 2) if sx else ((a + b) / 2, at - sy * THIN / 2)), 0.0, up, (sx, sy, 0), block.top - TREAD + 0.002, (d - c) if sx else (b - a), THIN, paint)
    return balustrade(home, one, paint, wood, halls, plank) if rail else []


def outside(block, side, by=0.05):
    a, b, c, d = block[:4]
    return {'east': (b, b + by, c, d), 'west': (a - by, a, c, d), 'north': (a, b, d, d + by), 'south': (a, b, c - by, c)}[side]


def balustrade(home, one, paint, wood, halls, plank):
    """A rail with bars along the open sides, and posts where it begins and turns. Gives the thin boxes that keep somebody from walking through: [Block]."""
    solid, posts = [], {}
    for part in one.parts:
        (ax, ay), (a, b, c, d) = WAYS[part.up], part.rect
        for side in SIDES[part.up]:
            if beside(part.rect, side, halls) == 0:
                continue
            sx, sy = WAYS[side]
            edge = {'east': b, 'west': a, 'north': d, 'south': c}[side] - (sx + sy) * RAIL_WIDE / 2
            begin, end = {'east': (a, b), 'west': (b, a), 'north': (c, d), 'south': (d, c)}[part.up]
            spot = (lambda v: (v, edge)) if ax else (lambda v: (edge, v))
            slope, sign = one.rise / part.deep, ax + ay
            level = lambda v: part.start + (abs(v - begin) + part.deep) * slope      # of the line over the fronts of the treads
            start, stop = begin + sign * 0.02, end - sign * 0.02
            long = abs(stop - start)
            way = (ax / math.hypot(1, slope), ay / math.hypot(1, slope), slope / math.hypot(1, slope))
            square = (-ax * way[2], -ay * way[2], 1 / math.hypot(1, slope))
            plank(*spot(start), level(start) + RAIL_HIGH - RAIL_THICK / 2, way, square, long * math.hypot(1, slope), RAIL_WIDE, RAIL_THICK, wood)
            for step in range(part.treads):              # two bars on every tread
                for share in (0.28, 0.78):
                    v = begin + sign * (step + share) * part.deep
                    top = part.start + (step + 1) * one.rise
                    plank(*spot(v), top - 0.005, (0, 0, 1), (sx, sy, 0), level(v) + RAIL_HIGH - RAIL_THICK - top, BAR, BAR, paint)
                low, high = sorted((begin + sign * step * part.deep, begin + sign * (step + 1) * part.deep))
                rect = (low, high, edge - 0.03, edge + 0.03) if ax else (edge - 0.03, edge + 0.03, low, high)
                solid.append(Block(*(round(v, 4) for v in rect), round(part.start + (step + 1) * one.rise + RAIL_HIGH - 0.05, 4)))
            for v, foot in ((start + sign * POST / 2, part.start + (one.rise if part.start == 0 else 0)), (stop - sign * POST / 2, part.start + part.treads * one.rise)):
                posts[tuple(round(p, 2) for p in spot(v))] = foot, level(v) + RAIL_HIGH + 0.07
    if one.landing:                                      # the sides of the landing that are not at a wall
        a, b, c, d = one.landing
        for side in ('east', 'west', 'north', 'south'):
            if side in (one.turn, one.up) or beside(one.landing, side, halls) == 0:
                continue
            sx, sy = WAYS[side]
            at = {'east': b, 'west': a, 'north': d, 'south': c}[side] - (sx + sy) * RAIL_WIDE / 2
            low, high = (c, d) if sx else (a, b)
            x, y = (at, low) if sx else (low, at)
            plank(x, y, one.level + RAIL_HIGH - RAIL_THICK / 2, (0, 1, 0) if sx else (1, 0, 0), (0, 0, 1), high - low, RAIL_WIDE, RAIL_THICK, wood)
            for k in range(1, round((high - low) / 0.14)):
                v = low + (high - low) * k / round((high - low) / 0.14)
                plank(*((at, v) if sx else (v, at)), one.level - 0.005, (0, 0, 1), (sx, sy, 0), RAIL_HIGH - RAIL_THICK, BAR, BAR, paint)
            for v in (low + POST / 2, high - POST / 2):
                posts[tuple(round(p, 2) for p in ((at, v) if sx else (v, at)))] = one.level, one.level + RAIL_HIGH + 0.07
            rect = (at - 0.03, at + 0.03, c, d) if sx else (a, b, at - 0.03, at + 0.03)
            solid.append(Block(*(round(v, 4) for v in rect), round(one.level + RAIL_HIGH - 0.05, 4)))
    for (x, y), (foot, top) in posts.items():
        plank(x, y, foot - 0.005, (0, 0, 1), (1, 0, 0), top - foot, POST, POST, paint)
        plank(x - (POST + 0.03) / 2, y, top + 0.005, (1, 0, 0), (0, 0, 1), POST + 0.03, POST + 0.03, 0.03, wood)
    return solid
