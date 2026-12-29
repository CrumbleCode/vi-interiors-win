"""Divides the measured shape of a villa (shape.py) over rooms: a draft for homes/villas.py, that somebody looks at before it is used.

    drafts = mansion.design(lower, upper, doors, panes, gates, rng)      [(cost, Draft)], the best first

First the hall behind the front door, with the void over it and the stairs along one of its walls; then the corridor upstairs that these lead to; what is left of each
storey is cut into rooms by chance, thousands of times, and the names go round until they cost the least. lower, upper: Planes, within the walls."""
import math
from typing import NamedTuple

import numpy as np

from . import plans, shape, stoop, storeys, villa

# square metres at least and at most, metres across at least, what it costs without a window
ROOMS = {'hall': (18, 60, 3.0, 0), 'living': (34, 95, 4.6, 14), 'dining': (17, 42, 3.4, 9), 'kitchen': (17, 45, 3.4, 7), 'den': (18, 48, 3.6, 5), 'study': (11, 30, 2.8, 6),
         'bath': (5, 13, 1.9, 0), 'laundry': (5, 16, 1.9, 0), 'garage': (30, 90, 5.0, 0), 'bed': (22, 52, 4.0, 14), 'bed2': (14, 36, 3.3, 12), 'bed3': (13, 34, 3.2, 12), 'closet': (6, 18, 2.0, 0),
         'bath2': (5, 14, 1.9, 0)}
plans.known(ROOMS)
LOWER = ['living', 'kitchen', 'dining', 'bath', 'den', 'study', 'laundry']
UPPER = ['bed', 'bath', 'bed2', 'closet', 'bath2', 'bed3', 'study', 'laundry', 'den']
FLAT = ['living', 'kitchen', 'bath', 'bed', 'dining', 'bed2', 'closet', 'bath2', 'study', 'den', 'bed3', 'laundry']       # all on one floor
GUESTS_UP = (230, ['bed4', 'bath3']), (300, ['bed5', 'closet2', 'bath4'])
GUESTS = (310, ['bed3', 'bath2']), (400, ['bed2', 'closet']), (480, ['den2', 'bath3', 'study2']), (560, ['den3', 'bed4']), (640, ['den4', 'bath4', 'bed5'])                                # a floor of so many square metres has rooms for guests too
WISHES = {('living', 'kitchen'): 6, ('living', 'hall'): 4, ('dining', 'kitchen'): 5, ('bed', 'closet'): 5}      # that they are next to each other, else it costs this
OPEN = {('hall', 'living'): 3.2, ('living', 'kitchen'): 2.6, ('living', 'dining'): 3.0}                        # pairs that are one to a guest, when they share so many metres
LANDING = 8, 24, 1.5, 0                                  # the hall upstairs
NARROW, SMALL = 2.3, 6.0                                 # metres, square metres: of a piece that only goes on from the room beside it
FLIGHT = storeys.LONG                                    # metres of floor that the stairs take
BEFORE, HALF_WIDE = 1.1, 0.78                            # metres before their foot; and from their middle to the wall they stand against
CORRIDOR = 1.5, 2.7
ARM, ARM_LONG = (1.45, 1.8), 4.0                        # metres that a corridor into a wing is wide; and long at least
BESIDE = 0.8                                             # metres of the hall at least to each side of the middle of the front door
GALLERY, NARROWEST_VOID = 1.7, 2.6
NOT_REACHED = 80
FORGOTTEN, WITHOUT = 0.5, {'bath': 60, 'bed': 60, 'kitchen': 60}      # for a square metre that is no room; for a house without one
SERVING = 'bath', 'bath2', 'closet', 'laundry'           # that stay bare when they are too large: a bathroom of 40 square metres is a hall with a bath in it
SAME_WALL = 0.12                                         # metres
DEEP = 4                                                 # of the halls with their stairs, how many are worked out


class Draft(NamedTuple):
    below: villa.Storey
    above: villa.Storey
    stairs: tuple
    said: str


class Table:
    """How many cells of a rectangle are in a plane, at once."""

    def __init__(self, plane):
        self.plane, self.sums = plane, np.pad(plane.mask.astype(int).cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))

    def full(self, rect, least=0.985):
        a, b, c, d = self.cells(rect)
        if b <= a or d <= c or a < 0 or c < 0 or b >= self.sums.shape[0] or d >= self.sums.shape[1]:
            return False
        return self.sums[b, d] - self.sums[a, d] - self.sums[b, c] + self.sums[a, c] >= least * (b - a) * (d - c)

    def cells(self, rect):
        return (int(round((rect[0] - self.plane.x0) / shape.CELL)), int(round((rect[1] - self.plane.x0) / shape.CELL)),
                int(round((rect[2] - self.plane.y0) / shape.CELL)), int(round((rect[3] - self.plane.y0) / shape.CELL)))

    def snapped(self, rect):
        """The rectangle on the squares of the plane, so that what is beside it touches it."""
        a, b, c, d = self.cells(rect)
        return tuple(round(v, 3) for v in (self.plane.x0 + a * shape.CELL, self.plane.x0 + b * shape.CELL, self.plane.y0 + c * shape.CELL, self.plane.y0 + d * shape.CELL))

    def without(self, *rects):
        mask = self.plane.mask.copy()
        for rect in rects:
            a, b, c, d = self.cells(rect)
            mask[a:b, c:d] = False
        return self.plane._replace(mask=mask)


def size(rect):
    return (rect[1] - rect[0]) * (rect[3] - rect[2])


def halls(table, door, rng, count=8000, keep=8, sizes=(20, 62), wish=36):
    """Rectangles behind the front door, (side, middle, where its wall is), that are all floor: different ones, the best shaped first."""
    side, middle, at = door
    found = {}
    way = villa.WAY[side]
    for _ in range(count):
        least = 4.2 if sizes[0] >= 20 else 3.0           # those with stairs in them have to be wide
        wide, deep = rng.uniform(least, 8.0), rng.uniform(least, 9.0)
        first = middle - rng.uniform(BESIDE, wide - BESIDE)
        inner = at - sum(way) * rng.choice((0.2, 0.3, 0.4, 0.5))
        rect = [first, first + wide, inner, inner + deep] if way == (0, -1) else [first, first + wide, inner - deep, inner] if way == (0, 1) \
            else [inner, inner + deep, first, first + wide] if way == (-1, 0) else [inner - deep, inner, first, first + wide]
        rect = table.snapped(rect)
        if sizes[0] <= size(rect) <= sizes[1] and table.full(rect):
            found.setdefault(tuple(round(v * 1.2) for v in rect), rect)
    return sorted(found.values(), key=lambda rect: abs(size(rect) - wish) + rng.random() * 12)[:keep]


def flights(hall, door, upper, rng, steps=None):
    """[(void, stairs, corridor)]: where the stairs can go up in the hall, and where one gets off them. steps: the rectangle of the steps behind a high front door (stoop.py)."""
    out, (side, middle, at) = [], door
    for up, way in villa.WAY.items():
        flat = way[0] != 0                               # they go up along x
        low, high = (hall[0], hall[1]) if flat else (hall[2], hall[3])
        begin, stop = (hall[2], hall[3]) if flat else (hall[0], hall[1])
        for cut in (0.0, 0.7, 1.4, 2.0):                 # the void need not go as far as the hall does
            end = (high - cut) if sum(way) > 0 else (low + cut)
            if abs(end - (low if sum(way) > 0 else high)) < FLIGHT + BEFORE:
                continue
            for wall in (begin, stop):
                across = wall + (HALF_WIDE if wall == begin else -HALF_WIDE)
                against = {(True, True): 'south', (True, False): 'north', (False, True): 'west', (False, False): 'east'}[flat, wall == begin]
                foot = end - sum(way) * (FLIGHT + BEFORE)
                if against == side and min(foot, end) - 0.6 < middle < max(foot, end) + 0.6:
                    continue                             # before the front door
                run = sorted((foot - sum(way) * 0.2, end))
                taken = (*run, across - HALF_WIDE, across + HALF_WIDE) if flat else (across - HALF_WIDE, across + HALF_WIDE, *run)
                if steps and all(taken[k] < steps[k + 1] and steps[k] < taken[k + 1] for k in (0, 2)):
                    continue
                back = low if sum(way) > 0 else high
                void = (*sorted((back, end)), begin, stop) if flat else (begin, stop, *sorted((back, end)))
                if not upper.full(void, 0.97):           # the roof is over a part of the hall: a void of only so wide as there is room for
                    for less in (0.5, 1.0, 1.6, 2.2, 3.0):
                        void_ = shorter(void, flat, wall == begin, less, sum(way) > 0)
                        if min(void_[1] - void_[0], void_[3] - void_[2]) > 1.6 and upper.full(void_, 0.97) and (void_[1] - void_[0] if flat else void_[3] - void_[2]) > FLIGHT:
                            void = void_
                            break
                    else:
                        continue
                stairs = (round(end - 0.05 * sum(way), 2), round(across, 2), up) if flat else (round(across, 2), round(end - 0.05 * sum(way), 2), up)
                across_void = void[3] - void[2] if flat else void[1] - void[0]
                for turn in range(24):
                    if turn == 12:                       # half of them with a gallery along the void, to what is on its other side
                        if across_void - GALLERY < NARROWEST_VOID:
                            break
                        void = shorter(void, flat, wall == begin, GALLERY, sum(way) > 0)
                    wide = rng.uniform(*CORRIDOR)
                    first, last = across - rng.uniform(0.9, 9.0), across + rng.uniform(0.9, 9.0)
                    near, far = end, end + sum(way) * wide
                    corridor = (*sorted((near, far)), first, last) if flat else (first, last, *sorted((near, far)))
                    corridor, void = upper.snapped(corridor), upper.snapped(void)
                    if upper.full(corridor):
                        out.append((void, stairs, corridor))
    return out


def arms(upper, corridor, void, rng):
    """Corridors that go on from the one at the stairs into the wings: along a wall, or with rooms to both sides. None, one or two of them."""
    out = []
    for _ in range(rng.choice((0, 1, 1, 2))):
        for _ in range(12):
            begin, side, wide = rng.choice([corridor, *out]), rng.choice(sorted(villa.WAY)), rng.uniform(*ARM)
            flat, way = villa.WAY[side][0] != 0, sum(villa.WAY[side])
            low, high = villa.along(begin, side)
            if high - low < wide:
                continue
            first = rng.choice((low, high - wide, rng.uniform(low, high - wide)))
            at, long = villa.face(begin, side), 0.0
            place = lambda much: upper.snapped((*sorted((at, at + way * much)), first, first + wide) if flat else (first, first + wide, *sorted((at, at + way * much))))
            while long < 30 and upper.full(place(long + 1.0)):
                long += 1.0
            long -= rng.choice((0.0, 0.0, 3.0, 5.0))     # there can be a room at its end
            if long < ARM_LONG:
                continue
            arm = place(long)
            if any(min(arm[1], r[1]) - max(arm[0], r[0]) > 0.05 and min(arm[3], r[3]) - max(arm[2], r[2]) > 0.05 for r in (corridor, void, *out)):
                continue
            out.append(arm)
            break
    return out


def shorter(void, flat, keeps_first, less, up):
    """The void with less of the side away from the stairs, and of the end where they start."""
    a, b, c, d = void
    if flat:
        return (a, b, c, d - less) if keeps_first else (a, b, c + less, d)
    return (a, b - less, c, d) if keeps_first else (a + less, b, c, d)


def cut(rect, most, rng, lines):
    """A rectangle in pieces, by walls right through it. lines: {'x': places where a wall may not end, as there is a window}."""
    wide, deep = rect[1] - rect[0], rect[3] - rect[2]
    area = wide * deep
    if area < 11 or max(wide, deep) < 4.4 or (area < most and rng.random() < 0.55):
        return [rect]
    flat = rng.random() < wide ** 2 / (wide ** 2 + deep ** 2)
    low, high = (rect[0], rect[1]) if flat else (rect[2], rect[3])
    if high - low < 4.2:
        flat = not flat
        low, high = (rect[0], rect[1]) if flat else (rect[2], rect[3])
    ends = rect[2:] if flat else rect[:2]
    taken = [(a, b) for a, b, wall in lines['x' if flat else 'y'] if min(abs(wall - end) for end in ends) < 0.9]       # windows in the walls that it would end in
    for _ in range(14):
        at = round(rng.uniform(low + 2.0, high - 2.0), 2)
        if not any(a - 0.12 < at < b + 0.12 for a, b in taken):
            break
    else:
        return [rect]
    one, two = ((rect[0], at, *rect[2:]), (at, *rect[1:])) if flat else ((*rect[:3], at), (*rect[:2], at, rect[3]))
    return cut(one, most, rng, lines) + cut(two, most, rng, lines)


def beside(one, other):
    """(side, first, last) of the wall that two rectangles share, or None."""
    for side in villa.WAY:
        shared = villa.touching(one, other, side)
        if shared:
            return side, *shared
    return None


def largest_first(rects):
    """The same floor in other rectangles: the largest that fits, then the largest in what is left. Furniture stands within one of them, so that a room of strips
    stays bare."""
    if len(rects) < 2:
        return rects
    xs, ys = ([], [])
    for k, ends in ((0, xs), (2, ys)):                   # two walls that are hardly apart are one
        for v in sorted({round(float(v), 3) for rect in rects for v in rect[k:k + 2]}):
            if not ends or v - ends[-1] > SAME_WALL:
                ends.append(v)
    full = np.array([[any(r[0] - 1e-6 <= (a + b) / 2 <= r[1] + 1e-6 and r[2] - 1e-6 <= (c + d) / 2 <= r[3] + 1e-6 for r in rects) for c, d in zip(ys, ys[1:])] for a, b in zip(xs, xs[1:])])
    out = []
    while full.any():
        best = None
        for i in range(len(xs) - 1):
            for k in range(len(ys) - 1):
                last = len(ys) - 1
                for j in range(i, len(xs) - 1):
                    run = k
                    while run < last and full[j, run]:
                        run += 1
                    last = run
                    if last <= k:
                        break
                    wide, deep = xs[j + 1] - xs[i], ys[last] - ys[k]
                    worth = wide * deep * min(1, min(wide, deep) / 2.0)          # a long strip is worth less
                    if best is None or worth > best[0]:
                        best = worth, i, j + 1, k, last
        _, i, j, k, last = best
        full[i:j, k:last] = False
        out.append((xs[i], xs[j], ys[k], ys[last]))
    return out if len(out) <= len(rects) + 2 else rects


class Cells:
    """The pieces of one storey: which is beside which, and what openings each has. The fixed ones, with their names, come first."""

    def __init__(self, fixed, pieces, openings, gates, taken=(), most=None, rng=None):
        self.names = [name for name, *_ in fixed]
        whole = [rect for _, rect, *_ in fixed] + [rect for rect in pieces if min(rect[1] - rect[0], rect[3] - rect[2]) >= NARROW and size(rect) >= SMALL]
        self.parts = [[rect] for rect in whole]
        for parts, (_, _, *arms) in zip(self.parts, fixed):
            parts += arms
        small = [rect for rect in pieces if rect not in whole]
        for _ in range(3):
            for rect in list(small):
                near = [(shared[2] - shared[1], n) for n, parts in enumerate(self.parts) if not (n < len(fixed) and fixed[n][0] == villa.VOID) for part in parts if (shared := beside(rect, part))]
                if near and max(near)[0] > 1.0:
                    self.parts[max(near)[1]].append(rect)
                    small.remove(rect)
        self.join(len(fixed), most, rng)
        self.parts = [parts if n < len(fixed) else largest_first(parts) for n, parts in enumerate(self.parts)]
        self.apart()
        self.lost = sum(map(size, small))
        self.area = [sum(map(size, parts)) for parts in self.parts]
        self.ways = {}
        for i, one in enumerate(self.parts):
            for k, other in enumerate(self.parts):
                best = None
                for number, a in enumerate(one):
                    for number_, b in enumerate(other):
                        shared = beside(a, b) if i != k else None
                        if shared:
                            side, first, last = shared
                            for low, high in villa.without(first, last, [(t[1], t[2]) for t in taken if t[0] == side and i == t[3] or t[0] == plans.OPPOSITE[side] and k == t[3]]):
                                if best is None or high - low > best[3] - best[2]:
                                    best = number, number_, low, high
                if best and best[3] - best[2] >= plans.DOOR + 2 * plans.BESIDE_DOOR + 0.2:
                    self.ways[i, k] = best
        self.doors, self.light, self.gates = [[] for _ in self.parts], [0.0] * len(self.parts), [0] * len(self.parts)
        for kind, side, first, last, at in openings:
            home = self.at(side, (first + last) / 2, at)
            if home is None:
                continue
            if kind == 'door':
                self.doors[home].append((side, (first + last) / 2, last - first))
            elif kind == 'gate':
                self.gates[home] += 1
            else:
                self.light[home] += last - first

    def apart(self):
        """Draws in what goes a hand's breadth into another room, as walls that hardly differ were made one."""
        for n, parts in enumerate(self.parts):
            for k, rect in enumerate(parts):
                rect = list(rect)
                for m, others in enumerate(self.parts):
                    for other in others if m != n else ():
                        over = min(rect[1], other[1]) - max(rect[0], other[0]), min(rect[3], other[3]) - max(rect[2], other[2])
                        if min(over) < 1e-6:
                            continue
                        axis = 0 if over[0] < over[1] else 2
                        if rect[axis] < other[axis]:
                            rect[axis + 1] = min(rect[axis + 1], other[axis])
                        else:
                            rect[axis] = max(rect[axis], other[axis + 1])
                parts[k] = tuple(rect)

    def join(self, fixed, most, rng):
        """Makes one room of a small piece and what it is beside, until there are no more than most: there is a name for each."""
        while most and len(self.parts) - fixed > most:
            order = sorted(range(fixed, len(self.parts)), key=lambda n: sum(map(size, self.parts[n])))
            for one in ([rng.choice(order[:3])] if rng else []) + order:
                near = [(shared[2] - shared[1], n) for n in range(fixed, len(self.parts)) if n != one for a in self.parts[one] for b in self.parts[n] if (shared := beside(a, b))]
                if near and max(near)[0] > 1.4:
                    self.parts[max(near)[1]] += self.parts[one]
                    del self.parts[one]
                    break
            else:
                return

    def at(self, side, middle, wall):
        for n, parts in enumerate(self.parts):
            for rect in parts:
                low, high = villa.along(rect, side)
                if low < middle < high and -0.3 < (wall - villa.face(rect, side)) * sum(villa.WAY[side]) < 1.1:
                    return n
        return None

    def cost(self, names):
        total = 1.5 * self.lost
        for n, name in enumerate(names):
            if name == villa.VOID:
                continue
            low, high, across, dark = ROOMS[name] if name != 'hall' or villa.VOID not in names else LANDING
            if name == 'hall':
                high += sum(map(size, self.parts[n][1:]))    # its arms are not what makes it too large
            total += 2.2 * (len(self.parts[n]) - 1)      # a room of many corners is no room
            rect = self.parts[n][0]
            short, long = sorted((rect[1] - rect[0], rect[3] - rect[2]))
            total += 12 * max(0, math.log(low / self.area[n])) + (80 if plans.like(name) in SERVING else 26) * max(0, math.log(self.area[n] / high))
            total += 9 * max(0, across - short) + (5 * max(0, long / short - 2.1) if name != 'hall' else 0) + (dark if self.light[n] < 0.5 else 0)
            total += 0.6 * self.light[n] if name in ('bath', 'bath2', 'closet', 'laundry', 'garage') else 0
            total += sum(plans.BACK_DOOR.get(name, 25) for _ in self.doors[n]) if n else 0
            total += -25 * self.gates[n] if name == 'garage' else 60 * self.gates[n]
        where = {name: n for n, name in enumerate(names)}
        for (one, other), price in WISHES.items():
            if one in where and other in where and (where[one], where[other]) not in self.ways:
                total += price
        links, price = self.links(names)
        return total + price

    def links(self, names):
        begin = names.index('hall')
        reached, links, price = {begin}, [], 0.0
        while True:
            best = None
            for one, other in self.ways:
                if one in reached and other not in reached and names[one] != villa.VOID and names[other] != villa.VOID and not plans.KINDS[names[one]].ends:
                    here = plans.LINKS.get((names[one], names[other]), 12)
                    if best is None or here < best[0]:
                        best = here, one, other
            if best is None:
                break
            price += best[0]
            links.append(best[1:])
            reached.add(best[2])
        return links, price + NOT_REACHED * sum(n not in reached and name != villa.VOID for n, name in enumerate(names))

    def named(self, wanted, rng):
        """(cost, names) with the names where they cost the least."""
        count = len(self.parts) - len(self.names)
        if not 3 <= count <= len(wanted):
            return None
        some = wanted[:count]
        free = sorted(range(len(self.names), len(self.parts)), key=lambda n: -self.area[n])
        names = self.names + [None] * count
        for n, name in zip(free, sorted(some, key=lambda one: -ROOMS[one][1])):
            names[n] = name
        best, better = self.cost(names), True
        while better:
            better = False
            for i in range(len(self.names), len(names)):
                for k in range(i + 1, len(names)):
                    names[i], names[k] = names[k], names[i]
                    here = self.cost(names)
                    if here < best - 1e-9:
                        best, better = here, True
                    else:
                        names[i], names[k] = names[k], names[i]
        return best, names

    def storey(self, names, open_pairs=OPEN):
        rooms = {name: parts for name, parts in zip(names, self.parts)}
        where, opened, ways = {name: n for n, name in enumerate(names)}, [], []
        tell = lambda n, number: villa.part_name(names[n], number)
        for (one, other), least in open_pairs.items():
            way = self.ways.get((where.get(one), where.get(other)))
            if way and way[3] - way[2] >= least:
                opened.append((tell(where[one], way[0]), tell(where[other], way[1])))
        if villa.VOID in where:
            void = rooms[villa.VOID][0]                  # a gallery along it is a part of the hall that is open to it too
            opened += [(villa.VOID, villa.part_name('hall', k)) for k, part in enumerate(rooms['hall']) if not k or beside(part, void)]
        there = {frozenset(map(villa.base, pair)) for pair in opened}
        links, _ = self.links(names)
        for one, other in links:
            if frozenset((names[one], names[other])) not in there:
                way = self.ways[one, other]
                ways.append((tell(one, way[0]), tell(other, way[1]), round((way[2] + way[3]) / 2, 2)))
        if 'bed' in where and 'bath' in where and (where['bed'], where['bath']) in self.ways and not any({'bed', 'bath'} == {villa.base(a), villa.base(b)} for a, b, _ in ways):
            way = self.ways[where['bed'], where['bath']]
            ways.append((tell(where['bed'], way[0]), tell(where['bath'], way[1]), round((way[2] + way[3]) / 2, 2)))
        return villa.Storey(rooms=rooms, ways=ways, open=opened)


def best_of(fixed, tiles, openings, wanted, rng, tries, most, taken=(), best=None):
    """best: what it gave before, to go on with."""
    lines = {way: [(first, last, at) for _, side, first, last, at in openings if (side in ('north', 'south')) == (way == 'x')] for way in 'xy'}
    going = best is not None
    for number in range(tries):
        size_ = rng.uniform(0.6, 1.3) * most
        # First by chance, and then the best so far with one of its rectangles cut in another way.
        one = rng.randrange(len(tiles)) if best and (going or number > tries * 0.4) and tiles else None
        ready = [cut(tile, size_, rng, lines) if one is None or n == one else best[3][n] for n, tile in enumerate(tiles)]
        cells = Cells(fixed, [piece for pieces in ready for piece in pieces], openings, None, taken, rng.randint(max(3, len(wanted) - 3), len(wanted)), rng)
        found = cells.named(wanted, rng)
        if found and (best is None or found[0] < best[0]):
            best = found[0], found[1], cells, ready
    return best


def joined(begin, tiles):
    """The pieces of floor that one can get to from the first ones; what lies apart, as over a garage of its own, is no part of the house."""
    reached, left = list(begin), list(tiles)
    while True:
        more = [tile for tile in left if any((shared := beside(tile, one)) and shared[2] - shared[1] > 1.1 for one in reached)]
        if not more:
            return [tile for tile in tiles if tile not in left]
        reached += more
        left = [tile for tile in left if tile not in more]


def unused(plane, begin, tiles):
    """What it costs that a part of the floor is no room, as it lies apart."""
    return FORGOTTEN * max(0.0, plane.area - sum(map(size, (*begin, *tiles))) - 0.12 * plane.area)


def flat(plane, front, openings, rng, tries=120, halls_=6):
    """As design, of a villa with one floor: no stairs, and the rooms to sleep in beside the others."""
    down, begun, out = Table(plane), [], []
    for hall in halls(down, front, rng, keep=halls_, sizes=(12, 40), wish=20):
        tiles = joined([hall], shape.rectangles(down.without(hall), least=1.2))
        how = dict(openings=openings, wanted=FLAT, rng=rng, most=36)
        if first := best_of([('hall', hall)], tiles, tries=max(20, tries // 3), **how):
            begun.append((first[0] + unused(plane, [hall], tiles), len(begun), first, hall, tiles, how))
    for _, _, first, hall, tiles, how in sorted(begun, key=lambda one: one[:2])[:DEEP]:
        found = best_of([('hall', hall)], tiles, tries=3 * tries, best=first, **how)
        price = found[0] + unused(plane, [hall], tiles) + sum(cost for name, cost in WITHOUT.items() if name not in found[1])
        out.append((price, Draft(found[2].storey(found[1]), villa.Storey({}, [], []), None, '%.0f, one floor' % price)))
    return sorted(out, key=lambda one: one[0])


def design(lower, upper, front, below, above, garage, rng, tries=120, halls_=6, foot=0.0, wide=1.2):
    """front: (side, middle, wall) of the front door. below, above: [(kind, side, first, last, at)] of the doors, windows and garage doors of each storey.
    foot, wide: how high the threshold of the front door is over the floor, and how wide it is."""
    down, up, out, begun = Table(lower), Table(upper), [], []
    for hall in halls(down, front, rng, keep=halls_):
        wall = {'north': hall[3], 'south': hall[2], 'west': hall[0], 'east': hall[1]}[front[0]]
        steps = stoop.ground(stoop.blocks(front[0], front[1], wall, wide, foot, hall)) if stoop.is_high(foot, 3.4) else None
        options = flights(hall, front, up, rng, steps)
        if not options:
            continue
        tiles = joined([hall], shape.rectangles(down.without(hall), least=1.2))
        some = {}
        for void, stairs, corridor in options:           # the best of each place of the stairs
            some.setdefault(stairs, []).append((void, corridor))
        for stairs, ones in rng.sample(sorted(some.items()), min(3, len(some))):
            flat = stairs[2] in ('east', 'west')
            wall = {(True, True): 'south', (True, False): 'north', (False, True): 'west', (False, False): 'east'}[flat, (stairs[1] < (hall[2] + hall[3]) / 2) if flat else (stairs[0] < (hall[0] + hall[1]) / 2)]
            end = stairs[0] if flat else stairs[1]
            back = end - sum(villa.WAY[stairs[2]]) * FLIGHT
            wanted = LOWER[:2] + (['garage'] if garage else []) + LOWER[2:] + [name for least, names in GUESTS for name in names if lower.area > least]
            how = dict(openings=below, wanted=wanted, rng=rng, most=36, taken=[(wall, *sorted((back, end)), 0)])
            first = best_of([('hall', hall)], tiles, tries=max(20, tries // 3), **how)
            if first:
                begun.append((first[0] + unused(lower, [hall], tiles), len(begun), first, [('hall', hall)], tiles, how, ones, stairs))
    for _, _, first, fixed, tiles, how, ones, stairs in sorted(begun, key=lambda one: one[:2])[:DEEP]:       # the best of them again, longer
        first, tops = best_of(fixed, tiles, tries=2 * tries, best=first, **how), []
        apart = unused(lower, [fixed[0][1]], tiles)
        for void, corridor in rng.choices(ones, k=28):
            on = arms(up, corridor, void, rng)
            up_ = [('hall', corridor, *on), (villa.VOID, void)], joined([corridor, *on], shape.rectangles(up.without(void, corridor, *on), least=1.2)), above, UPPER + [name for least, names in GUESTS_UP for name in names if upper.area > least], rng
            found = best_of(*up_, max(8, tries // 6), 26)
            if found:
                tops.append((found[0] + unused(upper, [corridor, void, *on], up_[1]), len(tops), found, up_))
        for _, _, found, up_ in sorted(tops, key=lambda one: one[:2])[:3]:
            second = best_of(*up_, tries, 26, best=found)
            above_ = second[0] + unused(upper, [rect for _, *rects in up_[0] for rect in rects], up_[1]) + (60 if 'bath' not in second[1] else 0)
            out.append((first[0] + apart + above_, Draft(first[2].storey(first[1]), second[2].storey(second[1], {}), stairs, '%.0f below, %.0f above' % (first[0] + apart, above_))))
    return sorted(out, key=lambda one: one[0])
