"""Furniture for the rooms of a plan: every piece where one would put it, with room to use it and to walk past.

    furnish(home, plan, style, rng)

The distances are those of the kitchen and bath trade's planning guidelines (NKBA) and of interior designers:
  42 inches before a kitchen counter, 36 for a way through a room, 32 from a table to the wall and 24 behind a chair, 24 beside a bed and 36 before
  a door that opens, 21 before a toilet, a basin and a bath, 18 between a sofa and its table.
"""
import math
import re

import numpy as np

import rooms as walls

from windows.homes.home import BACK_TO, RUG

from . import bathrooms, dens, garage, kitchens, lamps, luxury, plans, squat, touches
from .plans import OPPOSITE

INCH = 0.0254
AISLE, WAY, TABLE_TO_WALL, BY_BED, BY_DOOR, BY_FIXTURE, SOFA_TO_TABLE = (round(n * INCH, 2) for n in (42, 36, 32, 24, 36, 21, 17))
BY_SHUT = 0.75                                           # metres of floor that stay free before a door that is never opened
STEP = 0.05
PAST_BED = 0.8                                           # metres to walk through between its foot and the wall
BESIDE_TOILET = 0.2                                      # metres of room at each side of it
OFF = 0.02                                               # metres between furniture and the wall
# And how much more people leave: nobody pushes a sofa against the wall when there is room, nor puts two things exactly as far from it.
EASE = ((re.compile(r'sofa|chair_arm|armchair|chair_rocking'), (0.07, 0.17), (0.02, 0.05)), (re.compile(r'wardrobe|drawers|shelf_book|table_console|table_side|desk_|sideboard'), (0.0, 0.025), (0.0, 0.01)))
EASY = 13.0                                              # square metres of a room in which there is room for that
OFF_CORNER = 0.22                                        # metres from the end of a sofa to the wall beside it, at least
CEILING_LIGHT, WITHOUT_WINDOW = 14.0, 7.0                # square metres for each light, and in a room that gets no daylight
SOFA_TO_SCREEN = 2.2, 3.4
WALKER = 0.28                                            # half the width of somebody who walks


BY_RAIL = 0.3                                            # metres before a rail that nothing stands

class Space:
    """A room that is being furnished: what of its floor is taken."""

    def __init__(self, home, room, rng):
        self.home, self.room, self.rng = home, room, rng
        self.taken, self.clear, self.on_wall = [], [], []            # rectangles: furniture; kept free; [(side, start, end)] of what hangs
        self.before_wall, self.hung = [], []                         # [(side, start, end, how high)] of what stands there; [(side, start, end, from what height)]
        self.eased = {}
        self.goals = []                                              # rectangles where one must be able to come: before a cooker
        self.lacks = {}                                              # {what a room of its kind must have and this one has not: how bad that is}
        for door in room.doors:
            self.clear.append(self.strip(door.side, door.start - 0.05, door.end + 0.05, BY_DOOR))
        for door in getattr(room, 'shut', ()):
            self.clear.append(self.strip(door.side, door.start - 0.05, door.end + 0.05, BY_SHUT))
            self.on_wall.append((door.side, door.start - 0.15, door.end + 0.15))
        for storey, side, first, last, at in getattr(home, 'void_edges', ()):        # a rail along the void of a hall is no wall: pictures hung in the air over it
            low, high = room.along(side)
            if abs(home.base - storey * walls.STOREY) < 0.1 and abs(room.wall(side) - at) < 0.25 and first < high and last > low:
                self.on_wall.append((side, max(first, low), min(last, high)))
                self.clear.append(self.strip(side, max(first, low), min(last, high), BY_RAIL))

    def strip(self, side, start, end, depth, off=0.0):
        """The rectangle along a wall, so deep."""
        room = self.room
        if side in ('west', 'east'):
            near = room.x0 + off if side == 'west' else room.x1 - off
            far = near + depth if side == 'west' else near - depth
            return min(near, far), max(near, far), start, end
        near = room.y0 + off if side == 'south' else room.y1 - off
        far = near + depth if side == 'south' else near - depth
        return start, end, min(near, far), max(near, far)

    def inside(self, rect):
        room = self.room
        return rect[0] >= room.x0 - 1e-6 and rect[1] <= room.x1 + 1e-6 and rect[2] >= room.y0 - 1e-6 and rect[3] <= room.y1 + 1e-6

    def is_free(self, rect, front=None):
        """Whether furniture can be there. front: the floor before it that one needs to use it, which other furniture must not take."""
        if not self.inside(rect) or any(meets(rect, other) for other in (*self.taken, *self.clear)):
            return False
        return front is None or not any(meets(front, other) for other in self.taken)

    def take(self, rect, front=None):
        self.taken.append(rect)
        if front:
            self.clear.append(front)

    def size(self, model):
        low, high = self.home.box_of(model)
        return high[0] - low[0], high[1] - low[1], high[2]

    def ease(self, model):
        """How far from the wall it stands in this room, on top of OFF."""
        if model not in self.eased:
            far = next((large if self.room.wide * self.room.deep > EASY else small for words, large, small in EASE if words.search(model)), (0.0, 0.0))
            self.eased[model] = self.rng.uniform(*far) if far[1] else 0.0
        return self.eased[model]

    def windows(self, side, start, end):
        return [w for w in self.room.windows if w.side == side and w.start < end and w.end > start]

    def places(self, wide, deep, high, front, sides=OPPOSITE, beside=0.0):
        """[(side, middle along it)] where a thing of that size can stand with its back to a wall."""
        for side in sides:
            low, top = self.room.along(side)
            count = int((top - low - wide) / STEP)
            for i in range(count + 1) if top - low >= wide else ():
                middle = low + wide / 2 + (top - low - wide) * (i / count if count > 0 else 0.5)
                start, end = middle - wide / 2, middle + wide / 2
                if any(w.low < high for w in self.windows(side, start, end)) or any(s == side and a < end and b > start and under < high for s, a, b, under in self.hung):
                    continue
                if self.is_free(self.strip(side, start - beside, end + beside, deep, OFF), self.strip(side, start, end, front, deep + OFF) if front else None):
                    yield side, middle

    def back_to_wall(self, model, side, middle, front=0.0, backwards=False, ease=0.0):
        """Puts a model there and takes its place. ease: how much further from the wall."""
        backwards = backwards or self.home.is_reversed(model)
        wide, deep, _ = self.size(model)
        deep += ease
        self.take(self.strip(side, middle - wide / 2, middle + wide / 2, deep, OFF), self.strip(side, middle - wide / 2, middle + wide / 2, front, deep + OFF) if front else None)
        self.before_wall.append((side, middle - wide / 2, middle + wide / 2, self.size(model)[2]))
        return self.home.stand(side, self.room.wall(side) + (ease if side in ('west', 'south') else -ease), middle - self.off_middle(model, side, backwards), model, backwards)

    def lengthwise(self, model, front=0.35):
        """Puts what is long, as a bicycle, with its side along a wall. The place, or None."""
        across, long, high = self.size(model)
        places = list(self.places(long, across + 0.03, high, front))
        if not places:
            return None
        side, middle = min(places, key=lambda at: self.corner(*at, long) + self.rng.random() * 0.05)
        low, top = self.home.box_of(model)
        turned = side in ('north', 'south')              # its length is along its own y
        a, b, c, d = self.strip(side, middle - long / 2, middle + long / 2, across, OFF + 0.03)
        x, y = (low[0] + top[0]) / 2, (low[1] + top[1]) / 2
        x, y = (-y, x) if turned else (x, y)
        self.take(self.strip(side, middle - long / 2, middle + long / 2, across + 0.03, OFF), self.strip(side, middle - long / 2, middle + long / 2, front, across + 0.03 + OFF))
        self.before_wall.append((side, middle - long / 2, middle + long / 2, high))
        self.home.put(model, (a + b) / 2 - x, (c + d) / 2 - y, 0, 90 if turned else 0)
        return side, middle

    def off_middle(self, model, side, backwards=False):
        """How far the middle of a model is from its origin, along a wall that it stands against."""
        low, high = self.home.box_of(model)
        turn = math.radians(BACK_TO[side] + 180 * backwards)
        x, y = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
        return x * math.cos(turn) - y * math.sin(turn) if side in ('north', 'south') else x * math.sin(turn) + y * math.cos(turn)

    def corner(self, side, middle, wide):
        """How far a place along a wall is from the nearest corner."""
        low, high = self.room.along(side)
        return min(middle - wide / 2 - low, high - middle - wide / 2)

    def add(self, models, front, price=None, backwards=False, sides=OPPOSITE, beside=0.0):
        """The first of the models that fits, at its cheapest place against a wall."""
        for model in models:
            wide, deep, high = self.size(model)
            ease = self.ease(model)
            deep += ease
            places = list(self.places(wide, deep, high, front, sides, beside))
            if places:
                places.sort(key=lambda at: (price(*at, wide) if price else self.corner(*at, wide)) + self.rng.random() * 0.05)
                for side, middle in places[::max(1, len(places) // 40)][:12]:
                    use = [self.strip(side, middle - wide / 2, middle + wide / 2, front, deep + OFF)] if front >= 0.5 else []
                    if kitchens.leaves_a_way(self, [self.strip(side, middle - wide / 2, middle + wide / 2, deep, OFF)], use):
                        self.goals += use
                        return self.back_to_wall(model, side, middle, front, backwards, ease), side, middle
        return None

    def hang(self, models, side, middle, height, wide=None, free=True):
        """Hangs the first of the models that fits there on the wall, but not before a window or a door. One that this home has already comes last."""
        there = {item['model'] for item in self.home.items}
        for model in sorted(models, key=lambda name: name in there):
            low, high = self.home.box_of(model)
            size = max(high[0] - low[0], high[1] - low[1])
            start, end = middle - size / 2, middle + size / 2
            low, top = self.room.along(side)
            others = [*((d.side, d.start - 0.1, d.end + 0.1) for d in self.room.doors), *((w.side, w.start - 0.1, w.end + 0.1) for w in self.room.windows), *self.on_wall]
            under = height - (high[2] - self.home.box_of(model)[0][2]) / 2
            if start < low + 0.1 or end > top - 0.1 or (wide and size > wide) or any(s == side and a < end and b > start for s, a, b in others):
                continue
            if any(s == side and a < end and b > start and up > under + 0.02 for s, a, b, up in self.before_wall):        # not behind a wardrobe, nor in a cupboard
                continue
            self.on_wall.append((side, start, end))
            self.hung.append((side, start, end, under))
            return self.home.hang(side, self.room.wall(side), middle, model, height)
        return None

    def bare_wall(self, models, height, count=1, least=1.0):
        """Hangs things on the longest pieces of wall that have nothing before them higher than a table."""
        for _ in range(count):
            best = None
            for side in OPPOSITE:
                low, high = self.room.along(side)
                busy = [(d.start, d.end) for d in (*self.room.doors, *self.room.windows) if d.side == side] + [(a, b) for s, a, b in self.on_wall if s == side] + [(a, b) for s, a, b, up in self.before_wall if s == side and up > height - 0.35]
                edges = sorted([low, *(v for pair in busy for v in pair), high])
                for a, b in zip(edges, edges[1:]):
                    if b - a > least and not any(x < (a + b) / 2 < y for x, y in busy) and (best is None or b - a > best[0]):
                        best = b - a, side, (a + b) / 2
            if best is None:
                return
            there = {item['model'] for item in self.home.items}
            model = self.rng.choice([name for name in models if name not in there] or list(models))
            if not self.hang([model], best[1], best[2], height):
                self.on_wall.append((best[1], best[2] - 0.2, best[2] + 0.2))

    def lights(self):
        room, home = self.room, self.home
        if is_niche(self):                               # the lamp of the room is enough
            return
        across, along = (max(1, round(room.wide / 3.6)), max(1, round(room.deep / 3.6)))
        across, along = (across, along) if room.windows else (max(1, round(room.wide / 2.6)), max(1, round(room.deep / 2.6)))
        while across * along * (CEILING_LIGHT if room.windows else WITHOUT_WINDOW) > room.area * 2 and across * along > 1:
            across, along = (across - 1, along) if across >= along else (across, along - 1)
        for i in range(across):
            for k in range(along):
                home.light(room.x0 + room.wide * (i + 0.5) / across, room.y0 + room.deep * (k + 0.5) / along)


def meets(a, b):
    return a[0] < b[1] - 1e-6 and a[1] > b[0] + 1e-6 and a[2] < b[3] - 1e-6 and a[3] > b[2] + 1e-6


def pick(space, style, kind):
    """The models of a kind in this style, in an order of chance."""
    models = list(style.get(kind, ()))
    space.rng.shuffle(models)
    return models


# ---- what is in each kind of room

def sitting(space, style):
    """A television with a sofa before it, and what goes with them."""
    home, room, rng = space.home, space.room, space.rng
    best = None
    for stand in pick(space, style, 'tv_stand')[:2]:
        for sofa in pick(space, style, 'sofa')[:3]:
            (stand_wide, stand_deep, stand_high), (sofa_wide, sofa_deep, _) = space.size(stand), space.size(sofa)
            for side in OPPOSITE:
                length = room.deep if side in ('north', 'south') else room.wide
                low, high = room.along(side)
                far = length - stand_deep - sofa_deep - 2 * OFF
                ease = space.ease(sofa)
                for apart in sorted({min(far - ease, SOFA_TO_SCREEN[1]), 2.6, SOFA_TO_SCREEN[0]}):
                    behind = far - apart
                    if apart < SOFA_TO_SCREEN[0] or apart > SOFA_TO_SCREEN[1] or behind < 0 or ease + 0.06 < behind < WAY:
                        continue
                    at_wall = behind <= ease + 0.06
                    for i in range(int((high - low - sofa_wide) / 0.1) + 1):
                        middle = low + sofa_wide / 2 + i * 0.1
                        tv = space.strip(side, middle - stand_wide / 2, middle + stand_wide / 2, stand_deep, OFF)
                        seat = space.strip(side, middle - sofa_wide / 2, middle + sofa_wide / 2, sofa_deep, OFF + stand_deep + apart)
                        between = space.strip(side, middle - 0.75, middle + 0.75, apart, OFF + stand_deep)
                        if not (space.is_free(tv) and space.is_free(seat)) or any(meets(between, other) for other in (*space.taken, *space.clear)):
                            continue
                        if any(w.low < stand_high for w in space.windows(side, middle - stand_wide / 2, middle + stand_wide / 2)):
                            continue
                        glare = len(space.windows(side, middle - 0.8, middle + 0.8))
                        edge = min(middle - sofa_wide / 2 - low, high - middle - sofa_wide / 2)
                        cost = abs(apart - 2.8) + 1.5 * (not at_wall) + 1.2 * glare + (0.6 if edge < OFF_CORNER else 0) + rng.random() * 0.3
                        if best is None or cost < best[0]:
                            best = cost, side, middle, apart, stand, sofa, seat, between, at_wall
    if best is None:                                     # no wall for a television: a sofa and a table
        found = space.add(pick(space, style, 'sofa_small') or pick(space, style, 'sofa'), 0.9, lambda s, m, w: abs(space.corner(s, m, w) - 0.7))
        if found:
            space.hang(pick(space, style, 'painting'), found[1], found[2], 1.75)
            beside_sofa(space, style, found[1], found[2])
        return
    _, side, middle, apart, stand, sofa, seat, between, at_wall = best
    deep = space.size(stand)[1]
    screen = space.back_to_wall(stand, side, middle)
    screen.on(next(tv for tv in pick(space, style, 'tv')), 0, 0)
    opposite = OPPOSITE[side]
    away = OFF + deep + apart                            # of the sofa's front, from the television's wall
    sign = 1 if side in ('west', 'south') else -1
    face = room.wall(side) + sign * (away + space.size(sofa)[1] + OFF)               # as if there were a wall at its back
    couch = home.stand(opposite, face, middle - space.off_middle(sofa, opposite), sofa)
    space.take(seat)
    cushions = pick(space, style, 'cushion')
    for right, cushion in zip((-0.75, 0.75), cushions):
        couch.on(cushion, right * (space.size(sofa)[0] / 2 - 0.2), 0.05, z=0.56)
    for model in pick(space, style, 'coffee_table'):
        wide, depth, _ = space.size(model)
        if depth > wide:
            continue
        if apart - depth - SOFA_TO_TABLE < 0.6:
            continue
        centre = away - SOFA_TO_TABLE - depth / 2
        x, y = at_side(room, side, centre, middle)
        table = home.set(model, *origin(space, model, x, y, BACK_TO[opposite]), facing=BACK_TO[opposite])
        space.take(space.strip(side, middle - wide / 2, middle + wide / 2, depth, centre - depth / 2))
        for right, kind in ((-0.28, 'magazine'), (0.05, 'table_thing'), (0.3, 'mug')):
            things = pick(space, style, kind)
            if things:
                table.on(things[0], right * wide / 1.2, rng.uniform(-0.06, 0.06), rng.choice((0, 15, 40, 70)))
        break
    space.clear.append(between)
    rug = next((r for r in pick(space, style, 'rug') if min(space.size(r)[:2]) < apart + 0.8), None)
    if rug:
        wide, depth, _ = space.size(rug)
        turn = 90 if (wide < depth) else 0
        x, y = at_side(room, side, away - 0.75 * SOFA_TO_TABLE - 0.45, middle)
        half = (min(wide, depth) / 2, max(wide, depth) / 2)
        sideways = side in ('west', 'east')
        x = min(max(x, room.x0 + half[not sideways] + 0.05), room.x1 - half[not sideways] - 0.05) if room.wide > 2 * half[not sideways] + 0.1 else (room.x0 + room.x1) / 2
        y = min(max(y, room.y0 + half[sideways] + 0.05), room.y1 - half[sideways] - 0.05) if room.deep > 2 * half[sideways] + 0.1 else (room.y0 + room.y1) / 2
        home.set(rug, *origin(space, rug, x, y, BACK_TO[side] + turn), RUG, BACK_TO[side] + turn)
    # Beside the sofa: a table with a lamp; an armchair turned to the middle.
    for way in rng.sample((-1, 1), 2):
        for model in pick(space, style, 'side_table')[:3]:
            wide, depth, _ = space.size(model)
            along = middle + way * (space.size(sofa)[0] / 2 + wide / 2 + 0.06)
            rect = space.strip(side, along - wide / 2, along + wide / 2, depth, away + 0.25)
            if space.is_free(rect):
                x, y = at_side(room, side, away + 0.25 + depth / 2, along)
                spot = home.set(model, *origin(space, model, x, y, BACK_TO[opposite]), facing=BACK_TO[opposite])
                space.take(rect)
                spot.on(pick(space, style, 'table_lamp')[0])
                break
        else:
            continue
        break
    for way in rng.sample((-1, 1), 2):
        chairs = pick(space, style, 'armchair')
        if not chairs:
            break
        wide, depth, _ = space.size(chairs[0])
        along = middle + way * (0.95 + depth / 2)
        centre = away - SOFA_TO_TABLE - 0.35
        rect = space.strip(side, along - depth / 2, along + depth / 2, wide, centre - wide / 2)
        before = [c for c in space.clear if c != between]
        if space.inside(rect) and not any(meets(rect, other) for other in (*space.taken, *before)):
            faces = {('west', 1): 'south', ('west', -1): 'north', ('east', 1): 'south', ('east', -1): 'north',
                     ('south', 1): 'west', ('south', -1): 'east', ('north', 1): 'west', ('north', -1): 'east'}[side, way]      # which way it looks
            facing = BACK_TO[OPPOSITE[faces]]
            home.set(chairs[0], *origin(space, chairs[0], *at_side(room, side, centre, along), facing), facing=facing)
            space.take(rect)
            break
    if at_wall:
        space.hang(pick(space, style, 'painting'), opposite, middle, 1.75)


ROUND_GROUP, TO_TABLE = 0.75, 0.36                        # metres to walk round seats in the middle of a room, and from a seat to its low table


def gather(space, style):
    """Seats round a low table on a rug, in the middle of what is still free of a large room: a sofa and two armchairs, or four of those. Whether there was room."""
    home, room, rng = space.home, space.room, space.rng
    chairs, tables = pick(space, style, 'armchair'), [t for t in pick(space, style, 'coffee_table') if space.size(t)[1] <= space.size(t)[0]]
    if not chairs or not tables:
        return False
    chair, table = chairs[0], tables[0]
    two = 2 * space.size(chair)[0] + 0.12
    sofas = [s for s in pick(space, style, 'sofa_small') or pick(space, style, 'sofa') if space.size(s)[0] < 2.3]
    for first in (*sofas[:1], None, 'pair'):
        wide = max(space.size(first)[0] if first in sofas else 0, two, space.size(table)[0]) if first != 'pair' else two
        backs = space.size(first)[1] if first in sofas else space.size(chair)[1]
        deep = backs + 2 * TO_TABLE + space.size(table)[1] + space.size(chair)[1] if first != 'pair' else space.size(chair)[1] + TO_TABLE + space.size(table)[1] + 0.1
        best = None
        for side in ('north', 'west', 'south', 'east'):
            half_x, half_y = (wide / 2, deep / 2) if side in ('north', 'south') else (deep / 2, wide / 2)
            for x in np.arange(room.x0 + half_x + ROUND_GROUP, room.x1 - half_x - ROUND_GROUP + 1e-6, 0.15):
                for y in np.arange(room.y0 + half_y + ROUND_GROUP, room.y1 - half_y - ROUND_GROUP + 1e-6, 0.15):
                    rect = x - half_x, x + half_x, y - half_y, y + half_y
                    if any(meets(rect, other) for other in space.clear):
                        continue
                    near = min([rect[0] - room.x0, room.x1 - rect[1], rect[2] - room.y0, room.y1 - rect[3],
                                *(math.hypot(max(a - rect[1], rect[0] - b, 0), max(c - rect[3], rect[2] - d, 0)) for a, b, c, d in space.taken)])
                    if near >= ROUND_GROUP and (best is None or min(near, 1.4) + rng.random() * 0.02 > best[0]):
                        best = min(near, 1.4), side, float(x), float(y), rect
        if best and kitchens.leaves_a_way(space, [best[4]], []):
            break
    else:
        return False
    _, side, x, y, rect = best
    away = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0)}[side]     # to where the backs of the first are
    aside = (-away[1], away[0])

    def put(model, back, along, facing):
        facing += 180 * home.is_reversed(model)
        return home.set(model, *origin(space, model, x + away[0] * back + aside[0] * along, y + away[1] * back + aside[1] * along, facing), facing=facing)
    rug = next((r for r in pick(space, style, 'rug') if max(space.size(r)[:2]) < max(wide, deep) + 0.9), None)
    middle = deep / 2 - backs - TO_TABLE - space.size(table)[1] / 2
    if rug:
        size = space.size(rug)
        turn = BACK_TO[side] + (90 if (size[0] < size[1]) != (wide < deep) else 0)
        home.set(rug, *origin(space, rug, x + away[0] * middle, y + away[1] * middle, turn), RUG, turn)
    low = put(table, middle, 0, BACK_TO[side])
    for right, kind in ((-0.26, 'magazine'), (0.05, 'table_thing'), (0.3, 'mug')):
        if things := pick(space, style, kind):
            low.on(things[0], right * space.size(table)[0] / 1.2, rng.uniform(-0.05, 0.05), rng.choice((0, 15, 40, 70)))
    spread, at = two / 4 + 0.03, space.size(chair)[1] / 2
    if first in sofas:
        couch = put(first, deep / 2 - backs / 2, 0, BACK_TO[side])
        for right, cushion in zip((-0.6, 0.6), pick(space, style, 'cushion')):
            couch.on(cushion, right * (space.size(first)[0] / 2 - 0.2), 0.05, z=0.56)
    else:
        for way in (-1, 1):
            put(chair, deep / 2 - at, way * spread, BACK_TO[side] + rng.uniform(-9, 9))
    if first != 'pair':
        for way in (-1, 1):
            put(chair, at - deep / 2, way * spread, BACK_TO[OPPOSITE[side]] + rng.uniform(-9, 9))
    space.take(rect)
    return True


def at_side(room, side, away, along):
    """x, y of a place so far from a wall."""
    sign = 1 if side in ('west', 'south') else -1
    return (room.wall(side) + sign * away, along) if side in ('west', 'east') else (along, room.wall(side) + sign * away)


def origin(space, model, x, y, facing):
    """Where to put a model so that its middle is at x, y."""
    low, high = space.home.box_of(model)
    turn, a, b = math.radians(facing), (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
    return x - a * math.cos(turn) + b * math.sin(turn), y - a * math.sin(turn) - b * math.cos(turn)


BUILT_IN = {('cooker', 'beach_house')}                  # its oven and hob are part of the cabinets


def cooking(space, style):
    """One of the game's own kitchens; or a kitchen in one piece with a cooker and a fridge beside it; or else one of loose pieces."""
    cooker, fridge = (pick(space, style, kind)[0] for kind in ('cooker', 'fridge'))
    sets = style.get('sets') or {}
    named = kitchens.place(space, sets, style.get('kitchens', ()))
    if named:
        cabinets = space.taken[-len(sets[named].base):]
        for kind, model in (('cooker', cooker), ('fridge', fridge)):
            if kind not in sets[named].has and (kind, named) not in BUILT_IN and not space.add([model], AISLE, lambda side, middle, wide: to(space.strip(side, middle - wide / 2, middle + wide / 2, 0.7), cabinets)):
                space.lacks[kind] = 6
        for side in OPPOSITE:
            if space.hang(pick(space, style, 'calendar'), side, sum(space.room.along(side)) / 2, 1.6):
                break
        return named
    for block in style.get('kitchen', ()):
        for row in ((fridge, block, cooker), (fridge, cooker, block), *(((fridge, block), (block, cooker), (block,)) if style.get('villa') else ())):
            spots = [spot for parts in (row, row[::-1]) for spot in in_a_row(space, parts)]
            if not spots:
                continue
            _, side, at, parts = min(spots)
            for model in parts:
                wide = space.size(model)[0]
                spot = space.back_to_wall(model, side, at + wide / 2, AISLE)
                if model == cooker:
                    spot.on(pick(space, style, 'pan')[0], 0.13, 0.08, z=0.92)
                at += wide + 0.02
            space.kitchen_side = side
            for kind, model in (('cooker', cooker), ('fridge', fridge)):
                if model not in parts and not space.add([model], AISLE):
                    space.lacks[kind] = 6
            if not style.get('villa'):
                space.hang(pick(space, style, 'calendar'), OPPOSITE[side], sum(space.room.along(OPPOSITE[side])) / 2, 1.6)
            return True
    return loose_kitchen(space, style)


def to(rect, others):
    """How far a rectangle is from the nearest of the others."""
    return min(max(rect[0] - o[1], o[0] - rect[1], 0) + max(rect[2] - o[3], o[2] - rect[3], 0) for o in others)


def in_a_row(space, parts):
    """[(cost, side, start, parts)] where these can stand beside each other along a wall, best in a corner."""
    wide, out = sum(space.size(m)[0] for m in parts) + 0.02 * (len(parts) - 1), []
    for side in OPPOSITE:
        low, high = space.room.along(side)
        for i in range(int((high - low - wide) / STEP) + 1 if high - low >= wide else 0):
            start = at = low + i * STEP
            for model in parts:
                w, d, h = space.size(model)
                if any(v.low < h for v in space.windows(side, at, at + w)) or not space.is_free(space.strip(side, at, at + w, d, OFF), space.strip(side, at, at + w, AISLE, d + OFF)):
                    break
                at += w + 0.02
            else:
                out.append((min(start - low, high - start - wide) + space.rng.random() * 0.1, side, start, parts))
    return out


SMALL_SINK = 'prop_am_kitchen_cupboard_ky35_sink_01a'        # where the usual one leaves no room for a cooker


def loose_kitchen(space, style):
    """A row of counters: the sink under a window if it can, the cooker beside a counter, the fridge at an end."""
    room, rng = space.room, space.rng
    unit, sink, cooker, fridge = (pick(space, style, kind)[0] for kind in ('counter', 'sink', 'cooker', 'fridge'))
    size = space.size
    best = None
    rows = [(fridge, sink, unit, cooker, unit), (fridge, unit, sink, cooker, unit), (fridge, unit, cooker, sink), (fridge, sink, cooker, unit), (fridge, sink, cooker), (sink, cooker, fridge),
            (fridge, SMALL_SINK, cooker), (SMALL_SINK, cooker), (fridge, sink), (sink,)]
    for number, row in enumerate(rows):
        for parts in (row, row[::-1]):
            wide = sum(size(m)[0] for m in parts) + 0.02 * (len(parts) - 1)
            for side in OPPOSITE:
                low, high = room.along(side)
                for i in range(int((high - low - wide) / STEP) + 1 if high - low >= wide else 0):
                    start, fits, under = low + i * STEP, True, 0
                    at = start
                    for model in parts:
                        w, d, h = size(model)
                        seen = space.windows(side, at, at + w)
                        tall = 0.92 if model != fridge else h
                        if any(v.low < tall for v in seen) or not space.is_free(space.strip(side, at, at + w, d, OFF), space.strip(side, at, at + w, AISLE, d + OFF)):
                            fits = False
                            break
                        under += bool(seen) and model == sink
                        at += w + 0.02
                    if fits:
                        gap = min(start - low, high - start - wide)
                        cost = number * 1.0 - 0.8 * under + (0 if gap < 0.03 else 0.5) + (0.4 if gap > 0.03 and (start - low if parts[0] == fridge else high - start - wide) > 0.03 else 0) + rng.random() * 0.1
                        if best is None or cost < best[0]:
                            best = cost, side, start, parts
        if best:
            break
    if best is None:
        return False
    _, side, at, parts = best
    low_first = side in ('north', 'east')                # whether it runs to the right for somebody who looks at it
    for model in parts:
        wide = size(model)[0]
        spot = space.back_to_wall(model, side, at + wide / 2, AISLE, backwards=model in style['backwards'])
        if model == cooker:
            spot.on(pick(space, style, 'pan')[0], 0.13, 0.08, z=0.92)
        elif model == unit:
            things = pick(space, style, 'counter_thing')
            for right, thing in zip((-0.45, 0.02, 0.45), rng.sample(things, min(len(things), rng.randint(2, 3)))):
                turned = -1 if model in style['backwards'] else 1
                back = -0.08 if turned == 1 else 0.08
                spot.on(thing, right * turned, back, 180 if turned == -1 else 0, z=0.9)
        at += wide + 0.02
    del low_first
    space.kitchen_side = side
    space.hang(pick(space, style, 'calendar'), OPPOSITE[side], sum(room.along(OPPOSITE[side])) / 2, 1.6)
    return True


TIGHT = 0.9                                              # what it costs that the chairs have little room behind them: less than two chairs more are worth


def eating(space, style, small=False):
    """A table with chairs in the middle of the free floor; for two where there is no room for more."""
    home, room, rng = space.home, space.room, space.rng
    found = []
    tables = [(table, behind, beside, tight) for table in pick(space, style, 'dining_table') for behind, beside, tight in ((0.35, 0.3, 0), (0.12, 0.1, TIGHT))]
    if small:
        tables = [(table, 0.15, 0.1, 0) for table in SMALL_TABLES]
    for table, behind, beside, tight in tables:
        wide, deep, _ = space.size(table)
        chair = style['dining_chair'][style['dining_table'].index(table) % len(style['dining_chair']) if not small else 0]
        depth = space.size(chair)[1]
        seats_long = max(1, int(wide / 0.72))
        along = tuple((i + 0.5) / seats_long * wide - wide / 2 for i in range(seats_long))
        for facing in (0, 90):
            for sides, ends in ((along, (-1, 1)), (along, ()), ((), (-1, 1))):
                half = [wide / 2 + (depth - 0.18 + behind if ends else beside), deep / 2 + (depth - 0.18 + behind if sides else 0.05)]
                solid = [wide / 2 + (depth - 0.18 if ends else 0), deep / 2 + (depth - 0.18 if sides else 0)]             # the table with its chairs
                if facing:
                    half, solid = half[::-1], solid[::-1]
                if room.wide < 2 * half[0] or room.deep < 2 * half[1]:
                    continue
                for i in range(13):
                    for k in range(13):
                        x = room.x0 + half[0] + (room.wide - 2 * half[0]) * i / 12
                        y = room.y0 + half[1] + (room.deep - 2 * half[1]) * k / 12
                        rect = (x - half[0], x + half[0], y - half[1], y + half[1])
                        if any(meets(rect, other) for other in space.taken) or any(meets(shrunk(rect, 0.3), other) for other in space.clear):
                            continue
                        seats = 2 * len(sides) + len(ends)
                        near = min((math.hypot(x - w[0], y - w[1]) for w in (((v.middle, room.wall(v.side)) if v.side in ('north', 'south') else (room.wall(v.side), v.middle)) for v in room.windows)), default=3)
                        cost = -0.6 * min(seats, 6) + 0.25 * near + rng.random() * 0.2 + tight
                        found.append((cost, len(found), table, chair, x, y, facing, sides, ends, (x - solid[0], x + solid[0], y - solid[1], y + solid[1])))
    found.sort()
    best = next((one for one in (*found[:60], *found[60::max(1, len(found) // 60)]) if kitchens.leaves_a_way(space, [one[-1]])), None)
    if best is None:
        return not small and eating(space, style, True)
    _, _, table, chair, x, y, facing, sides, ends, rect = best
    place = origin(space, table, x, y, facing)
    spot = home.dining(*place, table, chair, ends=ends, sides=sides, facing=facing, plates=pick(space, style, 'plate')[0] if rng.random() < 0.5 else None)
    spot.on(pick(space, style, 'centrepiece')[0], 0, 0)
    space.take(rect)
    if 'called' in style:
        lamps.over_table(space, style, x, y)
    return True


def shrunk(rect, by):
    return rect[0] + by, rect[1] - by, rect[2] + by, rect[3] - by


def sleeping(space, style, name):
    """A bed with tables, then what else there is room for."""
    home, room, rng = space.home, space.room, space.rng
    story = style.get('story')
    children = name in ('bed2', 'bed3') and (story.household.children if story else rng.random() < 0.55)
    small = name == 'studio' and room.area < 20          # a narrow bed, and nothing more, or there is no room for a kitchen
    beds = () if small else pick(space, style, 'bed_child' if children else 'bed')
    best = None
    for order, bed in enumerate((*beds, *pick(space, style, 'bed_child'))):
        (wide, deep, high), table = space.size(bed), pick(space, style, 'bedside')[0]
        for tables in (1, 0) if small else (2, 1, 0):
            for side, middle in space.places(wide, deep, min(high, 1.0), 0.6):
                extra = space.size(table)[0] + 0.05
                sides = [way for way in (-1, 1) if space.is_free(space.strip(side, *sorted((middle + way * (wide / 2 + 0.02), middle + way * (wide / 2 + extra))), 0.6, OFF))
                         and not space.windows(side, *sorted((middle + way * wide / 2, middle + way * (wide / 2 + extra))))]
                if len(sides) < tables:
                    continue
                free = [space.is_free(space.strip(side, *sorted((middle + way * wide / 2, middle + way * (wide / 2 + BY_BED))), deep - 0.7, 0.7)) for way in (-1, 1)]
                if not any(free):
                    continue
                faces_door = any(d.side == OPPOSITE[side] and d.start < middle < d.end for d in room.doors)
                cost = order * 0.15 + 9 * (bool(style.get('villa')) and not children and order >= len(beds)) + (2 - tables) * 1.0 + (2 - sum(free)) * 0.4 + 0.8 * bool(space.windows(side, middle - wide / 2, middle + wide / 2)) + 0.4 * faces_door + rng.random() * 0.2
                cost += 0.3 * min(space.corner(side, middle, wide), 1) if tables < 2 else 0
                past = (room.deep if side in ('north', 'south') else room.wide) - deep
                if past < PAST_BED:                      # it would cut the room in two: with its head to a short wall, or a smaller one
                    cost += 1.5 + 2.5 * (PAST_BED - past)
                if best is None or cost < best[0]:
                    best = cost, bed, side, middle, table, sides[:tables]
    if best is None:
        return False
    _, bed, side, middle, table, sides = best
    wide = space.size(bed)[0]
    spot = space.back_to_wall(bed, side, middle)
    lamp = pick(space, style, 'bedside_lamp')[0]
    for way in sides:
        at = middle + way * (wide / 2 + space.size(table)[0] / 2 + 0.04)
        one = space.back_to_wall(table, side, at)
        one.on(lamp, 0, -0.06)
        if way == sides[0]:
            one.on(rng.choice(style['bedside_thing']), 0.17, 0.13, rng.choice((0, 10, -10)))
    if small:
        return True
    for way in (-1, 1):
        space.clear.append(space.strip(side, *sorted((middle + way * wide / 2, middle + way * (wide / 2 + 0.55))), space.size(bed)[1] - 0.7, 0.7))
    if children:
        spot.on(rng.choice(style['toy']), 0.1, -0.3, 10, z=0.55)
    else:
        space.hang(pick(space, style, 'painting'), side, middle, 1.75)
    rug = next((r for r in pick(space, style, 'rug') if min(space.size(r)[:2]) < 2.0), None)
    if rug:
        x, y = at_side(room, side, min(1.7, (room.wide if side in ('west', 'east') else room.deep) - 0.95), middle)
        turn = BACK_TO[side] + (90 if space.size(rug)[1] > space.size(rug)[0] else 0)
        half = [v / 2 for v in sorted(space.size(rug)[:2])]
        reach = (half[0], half[1]) if side in ('west', 'east') else (half[1], half[0])
        if room.x0 < x - reach[0] and x + reach[0] < room.x1 and room.y0 < y - reach[1] and y + reach[1] < room.y1:
            home.set(rug, *origin(space, rug, x, y, turn), RUG, turn)
    space.add(pick(space, style, 'wardrobe'), 0.75)
    chest = space.add(pick(space, style, 'drawers'), 0.75)
    if chest:
        spot, side, middle = chest
        spot.on(rng.choice(style['chest_thing']), -0.25, 0, rng.choice((0, 10)))
        space.hang(pick(space, style, 'mirror'), side, middle, 1.7)
    working(space, style)
    if children:
        space.add(style['toy_large'], 0)
    return True


def working(space, style):
    found = space.add(pick(space, style, 'desk'), 0.9, lambda s, m, w: 0.4 * space.corner(s, m, w) - 0.8 * bool(space.windows(s, m - w / 2, m + w / 2)))
    if not found:
        return False
    desk, side, middle = found
    desk.on(space.rng.choice(style['desk_lamp']), -space.size(style['desk'][0])[0] / 2 + 0.3, -0.1)
    desk.on(space.rng.choice(style['desk_thing']), 0.05, 0.05)
    chair = pick(space, style, 'desk_chair')[0]
    deep = space.size(style['desk'][0])[1]
    facing = BACK_TO[side] + 180
    space.home.set(chair, *origin(space, chair, *at_side(space.room, side, deep + 0.3, middle), facing), facing=facing)
    return True


def bathing(space, style, tub=True):
    """A bath, a toilet and a basin; without the first where nobody lives. A small room has only a few ways to hold all three, so several are tried."""
    home, best = space.home, None
    before = len(home.items), list(space.taken), list(space.clear), list(space.on_wall), list(space.goals)
    for bath_first, freedom in ((True, 0), (True, 1), (True, 2), (False, 0), (True, 3), (False, 1), (False, 2), (False, 3), *(((True, 5), (False, 5)) * 6 if tub else ()),
                                *((first, far) for far in (6, 7, 8, 9, 10, 11) * 3 for first in (True, False) if tub and 'called' in style)):
        found = fixtures(space, style, bath_first, freedom % 6, tub, stand=freedom > 5)
        worth = 4 * bool(found['toilet']) + 3 * bool(found['basin']) + 2 * bool(found.get('bath'))
        if best is None or worth > best[0]:
            best = worth, found, home.items[before[0]:], space.taken, space.clear, space.on_wall, space.goals
        del home.items[before[0]:]
        space.taken, space.clear, space.on_wall, space.goals = (list(part) for part in before[1:])
        if worth == (9 if tub else 7):
            break
    _, found, items, space.taken, space.clear, space.on_wall, space.goals = best
    home.items.extend(items)
    space.lacks.update({what: 10 for what in ('toilet', 'basin') if not found[what]})
    if tub:
        space.lacks.update({} if found['bath'] else {'bath': 16})
        space.add(style['laundry_basket'], 0)
    return bool(found['toilet'] and found['basin'])


def fixtures(space, style, bath_first, freedom, tub=True, stand=False):
    """One way to put them. freedom: how far from its best place each may be. stand: a shower, also where a bath by itself would fit."""
    rng, found = space.rng, {}
    free = lambda: freedom * 0.6 * rng.random()

    def bath():
        if style.get('villa') and not stand and freedom < 3 and luxury.whirlpool(space, freedom):
            found['bath'] = found['corner'] = True
            return
        found['bath'] = bathrooms.shower(space, freedom > 2) if stand else space.add(pick(space, style, 'bath'), BY_FIXTURE, lambda s, m, w: space.corner(s, m, w) + 0.3 * bool(space.windows(s, m - w / 2, m + w / 2)) + free()) or space.add(style['shower'], BY_FIXTURE) or (bathrooms.shower(space) if 'called' in style else None)

    if bath_first and tub:
        bath()
    toilet = found['toilet'] = space.add(pick(space, style, 'toilet'), BY_FIXTURE, lambda s, m, w: abs(space.corner(s, m, w) - 0.25) + free(), beside=0.18)
    if toilet:
        _, side, middle = toilet
        wide, deep, _ = space.size(space.home.items[-1]['model'])
        space.clear.append(space.strip(side, middle - wide / 2 - BESIDE_TOILET, middle + wide / 2 + BESIDE_TOILET, deep, OFF))        # nobody sits against a wall or a basin
        space.home.set(style['toilet_brush'][0], *at_side(space.room, side, 0.15, middle + 0.33 * rng.choice((-1, 1))), 0.02)
    basin = found['basin'] = space.add([*pick(space, style, 'basin'), *style.get('basin_small', ())], BY_FIXTURE, lambda s, m, w: 2.0 * bool(space.windows(s, m - w / 2, m + w / 2)) + 0.3 * abs(space.corner(s, m, w) - 0.3) + free(), beside=0.1)
    if basin:
        if space.hang(pick(space, style, 'bath_mirror'), basin[1], basin[2], 1.62) and 'called' in style:
            lamps.over_mirror(space, style, basin[1], basin[2])
    if tub and not bath_first:
        bath()
    if found.get('bath') and not found.get('corner'):
        _, side, middle = found['bath']
        x, y = at_side(space.room, side, space.size('mint_bath_01a')[1] + 0.42, middle)
        turn = BACK_TO[side]
        if space.inside((x - 0.35, x + 0.35, y - 0.35, y + 0.35)):
            space.home.set(style['bath_mat'][0], *origin(space, style['bath_mat'][0], x, y, turn), RUG, turn)
    return found


def washing(space, style):
    if not space.add(pick(space, style, 'washer'), 0.7):
        space.lacks['washer'] = 10
    space.add(pick(space, style, 'dryer'), 0.7)
    space.add(style['laundry_basket'], 0)
    if style.get('villa'):                               # a room of its own, with a cupboard for the linen
        for kind in ('wardrobe', 'drawers', 'plant'):
            space.add(pick(space, style, kind), 0.55 if kind != 'plant' else 0)


def closet(space, style):
    """To walk into: wardrobes, chests of drawers and a basket along its walls. Of a villa: what hangs there is to be seen."""
    if style.get('villa'):
        luxury.dressing(space, pick(space, style, 'wardrobe'), pick(space, style, 'drawers'))
        space.add(pick(space, style, 'laundry_basket'), 0)
        return
    for kind in ('wardrobe', 'drawers', 'wardrobe', 'laundry_basket'):
        space.add(pick(space, style, kind), 0.55 if kind != 'laundry_basket' else 0)


def passing(space, style):
    """A hall: narrow, so mostly things on the walls."""
    if min(space.room.wide, space.room.deep) > 1.9:
        board(space, style)
    space.bare_wall(style['painting_small'], 1.65, count=gallery(space, style), least=1.3)


def gallery(space, style):
    """How many pictures a hall gets: a villa has halls of twenty metres, and two of them left those bare."""
    return max(2, min(6, round(max(space.room.wide, space.room.deep) / 3))) if style.get('villa') else 2


def sitting_out(space, style):
    """The part that sticks out, where one comes in: hooks and a cabinet, and if it is large enough somewhere to sit at its windows."""
    board(space, style)
    if space.room.area > 7 and not (space.room.area > MIDDLE and gather(space, style)):
        space.add(pick(space, style, 'armchair'), 0.6)
    if space.room.area > 14:
        space.add(pick(space, style, 'armchair'), 0.6)
        space.add(pick(space, style, 'bookcase'), 0.6)
    space.add(pick(space, style, 'plant'), 0)
    space.bare_wall(style['painting_small'], 1.65, count=2, least=1.3)


MIDDLE = 14.0                                            # square metres from which on a room is not furnished along its walls only


def is_niche(space):
    """Whether it is only where a room goes on to a window in a thick wall."""
    return space.room.name.startswith('annex') and min(space.room.wide, space.room.deep) < 1.1


def side_room(space, style):
    """The part that sticks out, without a door outside: a corner that is open to the living room, with something to do in it."""
    if is_niche(space):
        if max(space.room.wide, space.room.deep) > 1.8 and min(space.room.wide, space.room.deep) > 0.45:
            space.add(pick(space, style, 'plant'), 0)
        return
    if space.room.area > 8 and style.get('story') and dens.furnish(space, style, pick, without=('guests', 'store')):
        space.bare_wall(style['painting_small'], 1.65)
    else:
        if not (space.room.area > MIDDLE and gather(space, style)):
            space.add(pick(space, style, 'armchair'), 0.6)
        space.add(pick(space, style, 'bookcase'), 0.6)
        space.add(pick(space, style, 'floor_lamp'), 0)
        space.bare_wall(style['painting_small'], 1.65, count=2)
    fill(space, style, 'side', SMALL_SIDE)


def board(space, style):
    found = space.add(pick(space, style, 'console'), WAY, lambda s, m, w: 0.2 * space.corner(s, m, w))
    if found:
        spot, side, middle = found
        spot.on(pick(space, style, 'table_lamp')[0], -0.4, 0)
        spot.on(space.rng.choice(style['chest_thing']), 0.35, 0, 8)
        space.hang(pick(space, style, 'painting'), side, middle, 1.75)


def entrance(space, style, door):
    """A mat inside the outer door, and hooks beside it."""
    x, y = at_side(space.room, door.side, 0.42, door.middle)
    mat = space.rng.choice(style['door_mat'])
    turn = BACK_TO[door.side] + 180
    if style.get('villa') and not space.room.name.startswith('hall'):
        return                                           # not one at each of ten doors to the garden
    space.home.set(mat, *origin(space, mat, x, y, turn), RUG, turn)
    for way in (1, -1):
        if space.hang(style['coat_hooks'], door.side, door.middle + way * (door.end - door.start + 0.55) / 2 + way * 0.25, 1.7):
            break


SMALL_TABLES = 'prop_am_table_dining_10a', 'prop_am_table_dining_06a'
SEEN = 0.8, 4.5                                           # metres from the front of a sofa at which a television beside it can be watched


def beside_sofa(space, style, side, middle):
    """A television for a sofa that has no wall straight before it: against another wall, before the sofa and not behind who sits there."""
    room = space.room
    x, y = at_side(room, side, 0.9, middle)
    out = {'west': (1, 0), 'east': (-1, 0), 'south': (0, 1), 'north': (0, -1)}[side]

    def price(at, along, wide):
        u, v = at_side(room, at, 0.3, along)
        ahead, aside = (u - x) * out[0] + (v - y) * out[1], abs((u - x) * out[1] + (v - y) * out[0])
        return 100 if not SEEN[0] < ahead < SEEN[1] or aside > 1.6 * ahead else 0.4 * aside + abs(ahead - 2.4)
    for stand in pick(space, style, 'tv_stand'):
        wide, deep, high = space.size(stand)
        places = sorted((price(at, along, wide), at, along) for at, along in space.places(wide, deep, high, 0.5) if at != side)
        for cost, at, along in places[:12]:
            if cost < 100 and kitchens.leaves_a_way(space, [space.strip(at, along - wide / 2, along + wide / 2, deep, OFF)], []):
                space.back_to_wall(stand, at, along, 0.5).on(pick(space, style, 'tv')[0], 0, 0)
                return True
    return False


def lounge(space, style):
    """Where they sit, and whether there is a television to sit before."""
    before = len(space.home.items)
    sitting(space, style)
    if not any(item['model'] in style['tv'] for item in space.home.items[before:]):
        space.lacks['television'] = 5


def table_elsewhere(spaces, style):
    """A table where they sit, in a home whose kitchen has no room for one."""
    without = [space for space in spaces.values() if 'table' in space.lacks]
    if without and any(eating(spaces[name], style, small) for name in ('living', 'great', 'study') if name in spaces for small in (False, True)):
        for space in without:
            del space.lacks['table']


def furnish(home, plan, style, rng, stairs=None, kept=None, more=()):
    """Furnishes all rooms. Gives {name: Space}. stairs: {name of the room they are in: (their floor, that where one steps on or off, the walls behind them)}. more: rectangles
    that something stands on already, whatever room that is in."""
    spaces = {name: Space(home, room, rng) for name, room in plan.rooms.items()}
    state = style['story'].state if style.get('story') else 0
    for name, (floor, step, behind) in (stairs or {}).items():
        spaces[name].taken.append(floor)
        spaces[name].clear.append(step)
        spaces[name].goals.append(step)
        spaces[name].on_wall += behind
    for space in spaces.values():
        room = space.room
        for a, b, c, d in more:
            part = max(a, room.x0), min(b, room.x1), max(c, room.y0), min(d, room.y1)
            if part[1] - part[0] > 0.02 and part[3] - part[2] > 0.02:
                space.taken.append(part)
    for name, places in (kept or {}).items():            # steps behind a door (stoop.py)
        spaces[name].clear += [rect for _, _, rect in places]
    for name, space in spaces.items():
        lamps.hang(space, style, plans.like(name), state)
        for door in space.room.doors:
            if any(side == door.side and door.start < middle < door.end for side, middle, _ in (kept or {}).get(name, ())):
                continue
            if getattr(door, 'outer', False) and state < 3:
                entrance(space, style, door)
        if state == 3 and squat.furnish(space, style, name):
            continue
        if style.get('villa') and (part := PART.fullmatch(name)):
            part_of(space, style, part.group(1), state)
            continue
        name = plans.like(name)
        if name == 'studio' and not sleeping(space, style, name):      # first: it is the largest thing
            space.lacks['bed'] = 25
        if name in ('great', 'kitchen', 'studio') and cooking(space, style) is False:
            space.lacks['kitchen'] = 25
        has_island = bool(style.get('villa')) and state < 2 and luxury_in(space, name)
        if name == 'studio':
            eating(space, style)
        if name == 'great':
            lounge(space, style)
            if 'dining' not in plan.rooms:               # a home has one table to eat at
                eating(space, style)
        if name == 'kitchen' and state == 3:
            pass
        elif name == 'kitchen' and has_island and 'dining' in plan.rooms:
            if space.room.area > 45:                     # one eats at the island, or in the dining room; so large a kitchen has a breakfast table too
                eating(space, style)
        elif name == 'kitchen' and ('dining' not in plan.rooms or space.room.area > 20) and not eating(space, style) and 'dining' not in plan.rooms:
            space.lacks['table'] = 4
        if name == 'living':
            lounge(space, style)
            if style.get('villa') and state < 2 and space.room.area > 34:
                luxury.piano(space)                      # after the sofas, that need a wall for the television
        if name in ('bed', 'bed2', 'bed3'):
            if not sleeping(space, style, name):
                space.lacks['bed'] = 25
        if name == 'study':
            working(space, style)
            space.add(pick(space, style, 'armchair'), 0.7)
        if name in ('bath', 'bath2'):
            bathing(space, style)
            if 'called' in style:
                bathrooms.dress(space, name)
            if style.get('villa') and space.room.area > 10:         # half of it was a bare floor
                for kind in ('drawers', 'plant', 'armchair', 'plant'):
                    if bare(space) > EMPTY_VILLA:
                        space.add(pick(space, style, kind), 0.6 if kind != 'plant' else 0)
        if state == 3 and name in ('kitchen', 'bath', 'bath2'):
            squat.rubbish(space, name)
        if name == 'laundry':
            washing(space, style)
        if name == 'garage':
            garage.furnish(space, style)
        if name == 'dining':
            if not eating(space, style):
                space.lacks['table'] = 4
            board(space, style)
            space.add(pick(space, style, 'plant'), 0)
            space.bare_wall(style['painting'], 1.65, count=2)
        if name == 'den':                                # a home has one place to sit round a television
            home.dens = getattr(home, 'dens', ())        # a villa has a few of them, each for something else
            home.den = dens.furnish(space, style, pick, home.dens)
            home.dens = (*home.dens, home.den)
            if home.den != 'store' and space.room.area > MIDDLE and bare(space) > EMPTY:
                gather(space, style)
            if home.den in ('library', 'guests', 'hobby'):
                space.bare_wall(style['painting_small'], 1.65)
        if name == 'closet':
            closet(space, style)
        if name == 'hall':
            passing(space, style)
        if name.startswith('annex'):
            sitting_out(space, style) if any(getattr(door, 'outer', False) for door in space.room.doors) else side_room(space, style)
        if name in ('living', 'great', 'study'):
            shelf = space.add(pick(space, style, 'bookcase'), 0.6)
            if shelf:
                home.books(shelf[0], (0.42, 0.72))
                shelf[0].on(rng.choice(style['chest_thing']), 0, 0)
        if name in ('living', 'great'):
            board(space, style)
            space.add(pick(space, style, 'floor_lamp'), 0)
            space.add(pick(space, style, 'plant'), 0)
            space.bare_wall(style['painting_small'], 1.7, count=2)
            if state < 2 and space.room.area > 34 and bare(space) > EMPTY:
                gather(space, style)
        if name in ('bed', 'bed2', 'bed3', 'studio'):
            space.bare_wall(style['painting_small'], 1.65)
        if style.get('villa') and name in ('bed', 'bed2', 'bed3', 'study') and state < 2 and space.room.area > SITS_TOO and bare(space) > EMPTY:
            gather(space, style)                         # somewhere to sit at the end of the bed, or away from the desk
        if name in LIVED_IN and state < 2:
            fill(space, style, name)
    if state < 3:
        table_elsewhere(spaces, style)
    if style.get('story') and state < 3:
        touches.bring_in(spaces, style['story'].yard, style['story'].signs, rng)
    mess = style['story'].mess if style.get('story') and state < 3 else 0
    if mess >= squat.SOME:
        squat.lived_in(spaces, mess, style['story'].yard, rng)
    return spaces


SITS_TOO = 21.0                                          # square metres of a bedroom, a study or a bay of a villa that hold seats round a low table too
PART = re.compile(r'(\w+)_\d')                            # of a room of a villa that is more than one rectangle


def part_of(space, style, name, state):
    """A bay or the short end of a room with a corner in it: it stays open to the rest, and gets something of its own to look at or to sit in."""
    if name in ('bath', 'bath2', 'bath3', 'bath4', 'closet', 'closet2', 'laundry', 'garage', 'void') or state == 3:
        return
    small = min(space.room.wide, space.room.deep)
    if small < 0.6:
        return
    if space.room.area < SMALL_SIDE or small < 1.9:      # somebody walks through it, or it is a corner
        if not (small > 1.0 and space.rng.random() < 0.5 and state < 2 and luxury.art(space)):
            space.add(pick(space, style, 'plant'), 0)
        space.bare_wall(style['painting_small'], 1.65, count=gallery(space, style) if name == 'hall' and space.room.area > SMALL_SIDE else 1)
        return
    if name == 'kitchen' and space.room.area > 8 and eating(space, style):
        space.add(pick(space, style, 'plant'), 0)
        return
    if not (space.room.area > SITS_TOO and state < 2 and gather(space, style)):
        space.add(pick(space, style, 'armchair'), 0.6)
    space.add(pick(space, style, 'floor_lamp'), 0)
    fill(space, style, 'side', SMALL_SIDE)
    space.bare_wall(style['painting_small'], 1.65, count=2)


def luxury_in(space, name):
    """The large free-standing things of a villa, before the ordinary furniture takes the floor. Gives whether there is a kitchen island."""
    if name == 'kitchen':
        return luxury.island(space)
    if name == 'den':
        luxury.bar(space)
    if name == 'hall' and space.room.area > 14 and any(getattr(door, 'outer', False) for door in space.room.doors):
        luxury.entrance(space)
    if name in ('hall', 'living', 'great'):
        luxury.art(space, 2 if space.room.area > 30 else 1)
    return False


LIVED_IN = {'den', 'living', 'great', 'study', 'bed', 'bed2', 'bed3', 'dining', 'hall', 'kitchen'}
EMPTY, LARGE = 0.68, 13.0                                # what part of a floor may be bare; and the square metres from which on that is looked at
MORE = {'living': 'armchair bookcase drawers plant armchair bookcase', 'den': 'armchair bookcase plant', 'study': 'bookcase armchair drawers plant bookcase',
        'dining': 'drawers plant bookcase', 'hall': 'drawers plant', 'kitchen': 'plant drawers'}
MORE['great'] = MORE['living']
IN_A_VILLA = {'hall': 'console plant armchair drawers plant armchair console', 'living': 'console plant armchair bookcase plant drawers armchair', 'den': 'console armchair plant bookcase plant',
              'dining': 'console plant drawers plant', 'kitchen': 'plant console plant', 'bed': 'armchair drawers plant bookcase armchair console', 'bed2': 'armchair drawers plant bookcase',
              'bed3': 'armchair drawers plant bookcase', 'study': 'bookcase armchair plant bookcase console plant'}
EMPTY_VILLA = 0.6
MORE['side'] = 'plant armchair bookcase armchair plant drawers'
SMALL_SIDE = 5.0                                         # square metres of a part that sticks out
MORE.update(dict.fromkeys(('bed', 'bed2', 'bed3'), 'armchair drawers bookcase plant'))


def bare(space):
    """What part of the floor has nothing on it."""
    room = space.room
    x, y = np.meshgrid(np.arange(room.x0 + 0.05, room.x1, 0.1), np.arange(room.y0 + 0.05, room.y1, 0.1))
    free = np.ones(x.shape, dtype=bool)
    for a, b, c, d in space.taken:
        free &= ~((x > a) & (x < b) & (y > c) & (y < d))
    return free.mean()


def fill(space, style, name, least=LARGE):
    """More along the walls of a large room that looks empty, one thing after another, for as long as there is a way left."""
    if space.room.area < least:
        return
    villa = bool(style.get('villa'))
    for kind in (IN_A_VILLA.get(name, MORE[name]) if villa else MORE[name]).split():
        if bare(space) < (EMPTY_VILLA if villa else EMPTY):
            return
        found = space.add(pick(space, style, kind), 0.6 if kind == 'armchair' else 0.3)
        if not found:
            continue
        if kind == 'bookcase':
            space.home.books(found[0], (0.42, 0.72))
        if kind in ('bookcase', 'drawers', 'console'):
            found[0].on(space.rng.choice(style['chest_thing']), 0, 0)
            if kind in ('drawers', 'console'):
                space.hang(pick(space, style, 'painting_small'), found[1], found[2], 1.7)


def cannot_reach(plan, spaces, start, goal=None):
    """The rooms that somebody who comes in cannot walk to: past the furniture, from the outer door. goal: the foot of the stairs, if there are any."""
    cell = 0.1
    x0, y0 = min(r.x0 for r in plan.rooms.values()), min(r.y0 for r in plan.rooms.values())
    x1, y1 = max(r.x1 for r in plan.rooms.values()), max(r.y1 for r in plan.rooms.values())
    wide, long = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    free = [[False] * wide for _ in range(long)]
    ways = []
    for along, _, _, at, middles in plan.walls:
        for middle in middles:
            across, half = plans.THICK / 2 + WALKER + 0.05, 0.61 - WALKER
            ways.append((middle - half, middle + half, at - across, at + across) if along == 'x' else (at - across, at + across, middle - half, middle + half))
    for along, at, first, last in plan.open:             # between parts of a shop without a door
        across = at - plans.THICK / 2 - WALKER - 0.05, at + plans.THICK / 2 + WALKER + 0.05
        ways.append((first + WALKER, last - WALKER, *across) if along == 'x' else (*across, first + WALKER, last - WALKER))
    for (along, near, first, last), (_, far, _, _) in zip(plan.passages[::2], plan.passages[1::2]):          # to the part that sticks out
        across = min(near, far) - WALKER - 0.05, max(near, far) + WALKER + 0.05
        ways.append((first + WALKER, last - WALKER, *across) if along == 'x' else (*across, first + WALKER, last - WALKER))
    for k in range(long):
        for i in range(wide):
            x, y = x0 + (i + 0.5) * cell, y0 + (k + 0.5) * cell
            for space in spaces.values():
                room = space.room
                if room.x0 + WALKER <= x <= room.x1 - WALKER and room.y0 + WALKER <= y <= room.y1 - WALKER:
                    free[k][i] = not any(a - WALKER < x < b + WALKER and c - WALKER < y < d + WALKER for a, b, c, d in space.taken)
            if any(a <= x <= b and c <= y <= d for a, b, c, d in ways):
                free[k][i] = True
    todo, seen = [(int((start[0] - x0) / cell), int((start[1] - y0) / cell))], set()
    while todo:
        i, k = todo.pop()
        if (i, k) in seen or not (0 <= i < wide and 0 <= k < long) or not free[k][i]:
            continue
        seen.add((i, k))
        todo += [(i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)]
    out = [] if goal is None or (int((goal[0] - x0) / cell), int((goal[1] - y0) / cell)) in seen else ['the stairs']
    for name, space in spaces.items():
        room = space.room
        here = sum(room.x0 <= x0 + (i + 0.5) * cell <= room.x1 and room.y0 <= y0 + (k + 0.5) * cell <= room.y1 for i, k in seen)
        if here * cell ** 2 < (0.12 if name != 'hall' else 0.2) * room.area:
            out.append(name)
    return out
