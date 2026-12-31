"""Homes of two storeys: the rooms where one lives below, those where one sleeps above round a landing, and stairs that fit in both.

Upstream's rooms.py has stairs that climb 3.31 metres. Buildings of the game have storeys of 3 to 4.3 metres, so the stairs are made higher or lower.
"""
import contextlib
import dataclasses

import numpy as np

import check
import rooms as walls
import start_interior
from windows.generator import lamps, plans
from windows.homes import home as homes

CLIMB, STAIRS_THICK = walls.STOREY, walls.WALL_THICK + 0.03       # as upstream has it; between the ceiling below and the floor above
HEIGHTS = 2.95, 4.35                                      # metres that a storey can be
LEAST_FLOOR, LEAST_CEILING, LEAST_WINDOWS = 36, 2.3, 2    # square metres of each storey; metres; windows upstairs
LANDING = 2.2, 2.6                                        # metres across: the hole of the stairs, its low wall and the way past it
LOOSE = 6                                                # what it costs when stairs stand free in a room
STEP_OFF, STEP_ON = 1.05, 0.95                            # metres to walk on before the top step and before the first one
LONG, WIDE = walls.STAIRS_LONG + walls.STAIRS_END, 2 * walls.STAIRS_HALF
UPSTAIRS = [(0, ('bed', 'bath', 'hall')), (48, ('bed', 'bed2', 'bath', 'hall'), ('bed', 'study', 'bath', 'hall'), ('bed', 'bath', 'closet', 'hall')),
            (74, ('bed', 'bed2', 'bed3', 'bath', 'hall'), ('bed', 'bed2', 'bath', 'bath2', 'hall'), ('bed', 'bed2', 'bath', 'closet', 'hall')),
            (100, ('bed', 'bed2', 'bed3', 'bath', 'bath2', 'hall'), ('bed', 'bed2', 'bath', 'bath2', 'closet', 'study', 'hall'), ('bed', 'bed2', 'den', 'bath', 'bath2', 'hall')),
            (125, ('bed', 'bed2', 'bed3', 'bath', 'bath2', 'study', 'hall'), ('bed', 'bed2', 'bed3', 'bath', 'bath2', 'closet', 'hall'))]
DOWNSTAIRS = [(0, ('great',)), (42, ('great', 'bath', 'laundry'), ('living', 'kitchen')), (60, ('living', 'kitchen', 'bath', 'laundry'), ('great', 'bath', 'study'), ('living', 'kitchen', 'dining')),
              (85, ('living', 'kitchen', 'dining', 'bath', 'laundry'), ('great', 'den', 'bath', 'laundry'), ('living', 'kitchen', 'study', 'bath')),
              (108, ('living', 'kitchen', 'dining', 'den', 'bath', 'laundry'), ('living', 'kitchen', 'study', 'dining', 'bath', 'laundry'), ('great', 'dining', 'den', 'bath', 'laundry'))]
HOLDS_STAIRS = {'garage': 3, 'living': 0, 'great': 0, 'hall': 1, 'dining': 4, 'den': 5, 'study': 8}    # what stairs cost in a room downstairs
PLANS, ABOVE, BELOW = 10, 5000, 6000                     # plans of the upper storey that are tried, and how often one is looked for there and below
WAYS = {'east': (1, 0), 'west': (-1, 0), 'north': (0, 1), 'south': (0, -1)}


def set_height(height):
    """How high upstream's builder makes a storey, from now on."""
    walls.STOREY = homes.STOREY = check.STOREY = height
    walls.BETWEEN = height - STAIRS_THICK


def fitting(windows, floor, height, ceiling):
    """(those that are whole on the lower storey, those on the upper one)."""
    below = [w for w in windows if floor < w['low'][2] and w['high'][2] < floor + height - STAIRS_THICK - 0.03]
    above = [w for w in windows if floor + height < w['low'][2] and w['high'][2] < floor + height + ceiling]
    return below, above


def heights_of(windows, levels, floor, up):
    """How high the storey can be, the best first. levels: of the building's fake doors; up: metres that are free above the floor."""
    out = []
    for height in np.arange(HEIGHTS[0], HEIGHTS[1] + 0.01, 0.05):
        if up - height < LEAST_CEILING + 0.05:
            continue
        below, above = fitting(windows, floor, height, 3.4)
        if len(above) < LEAST_WINDOWS:
            continue
        near = min((abs(level - floor - height) for level in levels), default=1)
        sills = [w['low'][2] - floor - height for w in above]
        out.append((-1.0 * len(below) - 1.0 * len(above) - 4 * (near < 0.1) + 1.5 * max(0, 0.45 - min(sills)) + abs(height - CLIMB) * 0.8, float(round(height, 2))))
    return [height for _, height in sorted(out)]


class Stairs:
    """Stairs that end at x, y, going up to a side."""

    def __init__(self, x, y, up):
        self.x, self.y, self.up = x, y, up
        ahead = WAYS[up]
        self.ahead, aside = ahead, (abs(ahead[1]), abs(ahead[0]))

        def part(start, end, half):
            xs = sorted((x + ahead[0] * start, x + ahead[0] * end))
            ys = sorted((y + ahead[1] * start, y + ahead[1] * end))
            return xs[0] - aside[0] * half, xs[1] + aside[0] * half, ys[0] - aside[1] * half, ys[1] + aside[1] * half
        self.hole = part(-walls.STAIRS_LONG, walls.STAIRS_END, walls.STAIRS_HALF)
        self.step_on = part(-walls.STAIRS_LONG - STEP_ON, -walls.STAIRS_LONG, walls.STAIRS_HALF)
        self.step_off = part(walls.STAIRS_END, walls.STAIRS_END + STEP_OFF, walls.STAIRS_HALF)

    def foot(self):
        """Where one stands before the first step."""
        a, b, c, d = self.step_on
        return (a + b) / 2, (c + d) / 2

    def top(self):
        a, b, c, d = self.step_off
        return (a + b) / 2, (c + d) / 2


def stairs_in(hall, box):
    """The stairs that a landing has room for, along one of its long walls."""
    out = []
    long_x = hall.wide >= hall.deep
    if min(hall.wide, hall.deep) < LANDING[0] or max(hall.wide, hall.deep) < LONG + STEP_OFF:
        return out
    for up in ('east', 'west') if long_x else ('north', 'south'):
        way = WAYS[up][0 if long_x else 1]
        low, high, edge = (hall.x0, hall.x1, (box.x0, box.x1)) if long_x else (hall.y0, hall.y1, (box.y0, box.y1))
        back = low if way > 0 else high
        # The first step is at the end of the landing, or so far from an outer wall that one can get to it.
        for start in {round(back, 4), round(max(back, edge[0] + STEP_ON) if way > 0 else min(back, edge[1] - STEP_ON), 4)}:
            if not edge[0] + STEP_ON - 0.01 <= start <= edge[1] - STEP_ON + 0.01:
                continue
            top = start + way * walls.STAIRS_LONG
            if (high - top if way > 0 else top - low) < walls.STAIRS_END + STEP_OFF:
                continue
            for beside in ((hall.y0 + walls.STAIRS_HALF, hall.y1 - walls.STAIRS_HALF) if long_x else (hall.x0 + walls.STAIRS_HALF, hall.x1 - walls.STAIRS_HALF)):
                out.append(Stairs(top, beside, up) if long_x else Stairs(beside, top, up))
    return out


def within(rect, room, over=0.01):
    return rect[0] >= room.x0 - over and rect[1] <= room.x1 + over and rect[2] >= room.y0 - over and rect[3] <= room.y1 + over


def meets(a, b):
    return a[0] < b[1] - 1e-6 and a[1] > b[0] + 1e-6 and a[2] < b[3] - 1e-6 and a[3] > b[2] + 1e-6


def before(box, opening, deep, more=0.05):
    """The floor inside an opening in the outer wall."""
    a, b = opening.start - more, opening.end + more
    return {'west': (box.x0, box.x0 + deep, a, b), 'east': (box.x1 - deep, box.x1, a, b), 'south': (a, b, box.y0, box.y0 + deep), 'north': (a, b, box.y1 - deep, box.y1)}[opening.side]


def shut_off(room, rect):
    """The parts of a room's walls that a rectangle on its floor stands before: [(side, start, end)]: no door can be there."""
    out = []
    for side in WAYS:
        away = {'west': rect[0] - room.x0, 'east': room.x1 - rect[1], 'south': rect[2] - room.y0, 'north': room.y1 - rect[3]}[side]
        if away < 0.85:
            out.append((side, *(rect[2:] if side in ('west', 'east') else rect[:2])))
    return out


def all_open(rooms, stairs):
    """Whether every room upstairs has wall enough on the landing for a door that the stairs are not before."""
    shut = shut_off(rooms['hall'], stairs.hole)
    through = rooms['den'] if 'den' in rooms and not plans.KINDS['den'].ends else None
    for name, room in rooms.items():
        if name in ('hall', 'bath2'):
            continue
        wall = plans.shared(rooms['hall'], room)
        if through and name != 'den' and plans.shared(through, room):
            continue
        if wall is None:
            return False
        side, low, high = wall
        parts = [(low, high)]
        for face, a, b in shut:
            if face == side:
                parts = [part for x, y in parts for part in ((x, min(y, a)), (max(x, b), y)) if part[1] > part[0]]
        if max((b - a for a, b in parts), default=0) < plans.DOOR + 0.3:
            return False
    return True


def by_wall(room, stairs):
    """Whether the stairs go up along a wall of the room, as they do in nearly every house."""
    a, b, c, d = stairs.hole
    gaps = (c - room.y0, room.y1 - d) if stairs.ahead[0] else (a - room.x0, room.x1 - b)
    return min(gaps) < 0.12


def beside(stairs):
    """Where a wall would be right beside the stairs, as plans.Box.lines has it."""
    a, b, c, d = stairs.hole
    half = plans.THICK / 2 + 0.01
    return [('x', c - half), ('x', d + half)] if stairs.ahead[0] else [('y', a - half), ('y', b + half)]


WORK = 1, 1800                                           # as plans.WORK, for each of the many plans that are looked at here


LONG_HOUSE = 1.9                                         # times as long as wide: there the landing would go on for the whole length
FROM_DEN = {('den', 'bed'): 0.6, ('den', 'bed2'): 0.4, ('den', 'bed3'): 0.4, ('den', 'study'): 0.2, ('den', 'bath'): 0.8, ('den', 'laundry'): 0.8}


@contextlib.contextmanager
def through_den(on):
    """A room to sit in upstairs, from which one goes on to the bedrooms, as large houses have it."""
    kinds, links = plans.KINDS['den'], dict(plans.LINKS)
    if on:
        plans.KINDS['den'] = dataclasses.replace(kinds, ends=False, most=42)
        plans.LINKS.update(FROM_DEN)
    try:
        yield
    finally:
        plans.KINDS['den'] = kinds
        plans.LINKS.clear()
        plans.LINKS.update(links)


def two_plans(below, above, rng):
    wide, deep = above.x1 - above.x0, above.y1 - above.y0
    with through_den(max(wide, deep) > LONG_HOUSE * min(wide, deep) and rng.random() < 0.5):
        return both_plans(below, above, rng)


def both_plans(below, above, rng):
    """(cost, plan of the lower storey, that of the upper one, the stairs) for two boxes that lie over each other, or None."""
    found = []
    above.hall_width = LANDING
    names = plans.program(above.area, rng, UPSTAIRS)
    downstairs = plans.program(below.area, rng, DOWNSTAIRS)
    if not plans.KINDS['den'].ends:                      # upstairs it is, and the one below is a study
        if 'den' not in names:
            names = tuple('den' if name == 'study' else name for name in names) if 'study' in names else (*names, 'den')
        downstairs = tuple('study' if name == 'den' else name for name in downstairs if name != 'den' or 'study' not in downstairs)
    if 'den' in names and 'den' in downstairs:           # one is enough
        names = tuple('study' if name == 'den' and 'study' not in names else name for name in names if name != 'den' or 'study' not in names)
    if below.gates:
        downstairs += ('garage',)

    def landing(rooms):
        """High, and not impossible, where there are no stairs or a room is not at the landing, so that a plan can become a good one by way of such."""
        found = stairs_in(rooms['hall'], above)
        if any(all_open(rooms, stairs) for stairs in found):
            return 0
        apart = sum(name not in ('hall', 'bath2') and plans.shared(rooms['hall'], room) is None for name, room in rooms.items())
        return 100 + 25 * apart + (0 if found else 60 + 10 * max(0.0, LONG + STEP_OFF - max(rooms['hall'].wide, rooms['hall'].deep)))
    for _ in range(PLANS):
        cut = plans.best_plan(above, rng, names, ABOVE, entry='hall', fits=landing, shut=plans.KEEP, work=WORK)
        for stairs in stairs_in(cut[1]['hall'], above) if cut else ():
            if all_open(cut[1], stairs):
                found.append((cut[0], len(found), stairs, cut))
    best = None
    for cost, _, stairs, cut in sorted(found, key=lambda one: (one[0] + (0 if by_wall(above, one[2]) else 2), one[1]))[:PLANS + 2]:
        if any(meets(before(below, door, 1.25), part) for door in below.doors for part in (stairs.hole, stairs.step_on)):
            continue
        if any(meets(before(above, door, 1.1), part) for door in above.doors for part in (stairs.hole, stairs.step_off)):
            continue
        cost += sum(2.5 for w in below.windows if meets(before(below, w, 0.5, 0), stairs.hole))
        rooms = {name: plans.Room(name, r.x0, r.x1, r.y0, r.y1, list(r.doors), list(r.windows)) for name, r in cut[1].items()}      # doors_in adds doors to them
        upper = plans.doors_in(above, (cut[0], rooms, *cut[2:]), rng, {'hall': shut_off(cut[1]['hall'], stairs.hole)})
        if upper is None:
            continue

        def room_for(rooms, stairs=stairs):
            name = next((n for n, room in rooms.items() if n in HOLDS_STAIRS and within(stairs.hole, room) and within(stairs.step_on, room)), None)
            return None if name is None else HOLDS_STAIRS[name] + (0 if by_wall(rooms[name], stairs) else LOOSE)
        below.lines = beside(stairs)
        lower = plans.best_plan(below, rng, downstairs, BELOW, fits=room_for, work=WORK,
                                shut=lambda rooms, stairs=stairs: {n: shut_off(room, stairs.hole) for n, room in rooms.items() if within(stairs.hole, room)})
        if lower and (best is None or cost + lower.cost < best[0]):
            best = cost + lower.cost, lower, upper, stairs
    return best


def stretched(home, height):
    """Makes the stairs as high as the storey is."""
    for item in home.items:
        if item['model'] == walls.STAIRS and abs(height - CLIMB) > 0.005:
            item['stretch'] = [1, 1, round(height / CLIMB, 5)]


def without_lamps(home, rect, height):
    """Takes away the lamps of the lower ceiling where there is none, in a hall of two storeys: they hung in the air."""
    a, b, c, d = rect
    inside = lambda item: (lambda x, y, z: a < x < b and c < y < d and z < height)(*np.subtract(item['position'], home.interior['origin']))
    home.items[:] = [item for item in home.items if not (lamps.CEILING.match(item['model']) and inside(item))]


def without_lights(home, stairs):
    """Moves the lights of the ceiling below from the hole of the stairs."""
    a, b, c, d = stairs.hole
    for item in home.items:
        x, y, z = np.subtract(item['position'], home.interior['origin'])
        off = 0.8 if 'light_fan' in item['model'] else 0.25
        if lamps.CEILING.match(item['model']) and z < walls.STOREY and a - off < x < b + off and c - off < y < d + off:
            item['gone'] = True
    home.items[:] = [item for item in home.items if not item.pop('gone', False)]
