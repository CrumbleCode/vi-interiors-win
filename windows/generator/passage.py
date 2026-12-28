"""The last look at a home or a shop: can one walk from the front door to every part of its floor? What stands in the way of that is taken away, as little as
possible and the least of it first: litter and a basket before a chair, a chair before a chest of drawers, and never a wall, a bed or a kitchen.

    gone = passage.clear(layout, shapes)         the layout without what was in the way; the models that went
    left = passage.shut_off(layout, shapes)      what one still cannot walk to: [(square metres, x, y)]
"""
import heapq
import math
import re

import numpy as np

from . import people
from .people import check

LEAST = 1.6                                              # square metres: a smaller corner behind a table or a desk is no part of a room
ROUNDS = 12
FIXED = re.compile(r'mattress_queen|pillow_|fridge|freezer|cooker|oven|toilet|bath|shower|sink|door|bed_|bunk|stair|ladder_fix|counter|kitchen|curtain|win_|window|light_|railing|column|partition|'
                   r'boat|kayak|pool_table|till|stove|hob|lift_|vehicle|safe|atm|coldroom|socket|switch')
CHEAP = ((re.compile(r'rub_|litter|debris|newspaper|bottle|shoe|slipper|toy_|cloth|magazine|cushion|mat_|ball'), 0.3),
         (re.compile(r'chair_arm|sofa_.*_1s'), 2.0),
         (re.compile(r'chair|stool|basket|bucket|binbag|bin_|box_|_box|crate|cardboard|plant|veg_|fan_|bag|vacuum|broom|mop|guitar|skateboard|coolbox|suitcase|stock_|pack_|canister|cone'), 1.0),
         (re.compile(r'table_small|table_side|side_table|drawers|table_console|shelf_book|speaker|cabinet_filing|clotheshorse|clothes_horse|gmt_rail|leaflets|stand'), 3.0))
HEAVY = 9.0


def weight(model):
    """What it costs to take something away; None for what stays."""
    if not model.startswith(('prop_am_', 'veg_', 'mint_rub', 'gmt_')) or FIXED.search(model):
        return None
    return next((cost for words, cost in CHEAP if words.search(model)), HEAVY)


def items_of(layout):
    """What stands in the rooms themselves: not outside, nor in a room without a door to them."""
    origin = np.array(layout['origin'], dtype=float)
    apart = [(np.array(room['low']) - origin - 0.2, np.array(room['high']) - origin + 0.2) for room in layout['rooms'][1:] if 'low' in room and not people.joined(layout, room)]
    return [i for i in layout['items'] if not i.get('outside') and not any((low <= at).all() and (at <= high).all() for low, high in apart for at in [np.array(i['position']) - origin])]


def levels(layout):
    """Of each storey how high its floor is, the ground floor first."""
    base = layout['origin'][2]
    out = [0.0]
    for one in sorted({round(i['position'][2] - base, 1) for i in items_of(layout) if check.is_floor(i['model'])}):
        if one - out[-1] > 2.0:
            out.append(one)
    return out


def doors(layout, floor, level):
    """The free places just inside the outer doors of a storey."""
    origin, out = np.array(layout['origin'], dtype=float), []
    for one in layout['openings']:
        if one.get('window') or 'to' in one or abs(one['low'][2] - origin[2] - level) > 0.5:
            continue
        x, y = ((np.array(one['low']) + one['high']) / 2 - origin)[:2]
        dx, dy = {'west': (1, 0), 'east': (-1, 0), 'south': (0, 1), 'north': (0, -1)}[one['side']]
        if cell := floor.nearest(x + dx * people.INSIDE, y + dy * people.INSIDE, most=0.8):
            out.append(cell)
    return out


def parts(layout, shapes, level):
    """(the floor, the part that one is in, [the others that are large enough])."""
    floor = people.Floor(shapes, items_of(layout), np.array(layout['origin'], dtype=float), level)
    known, found = set(), []
    for y, x in zip(*np.nonzero(floor.free)):
        if (int(x), int(y)) not in known:
            part = floor.region((int(x), int(y)))
            known |= part
            found.append(part)
    if not found:
        return floor, set(), []
    entered = [part for cell in doors(layout, floor, level) for part in found if cell in part]
    # With one door the largest part is the home, and the piece of floor before that door is what is shut off.
    main = max(found, key=len)
    small = LEAST / people.CELL ** 2
    return floor, main, [part for part in found if part is not main and (len(part) >= small or any(part is one for one in entered))]


def shut_off(layout, shapes):
    out = []
    for level in levels(layout):
        floor, _, others = parts(layout, shapes, level)
        for part in others:
            out.append((round(len(part) * people.CELL ** 2, 1), *(round(float(np.mean([floor.middle(c)[a] for c in part])), 1) for a in (0, 1)), level))
    return out


def in_the_way(floor, items, start, goals):
    """The items to take away for the cheapest way from a part of the floor to the other, or None if there is no such way."""
    wide, long = floor.size
    cost = np.where(floor.free, 0.02, np.inf)
    solid, owner = np.zeros((long, wide), bool), {}
    for item in items:
        triangles = floor.triangles.get(id(item))
        if triangles is None or people.INNER_DOOR.match(item['model']) or people.is_board(item) or check.is_floor(item['model']) or people.lies_flat(item['model'], triangles):
            continue
        points = people.points_over(triangles)
        x, y = ((points[(points[:, 2] > people.LOW) & (points[:, 2] < people.HIGH), :2] - floor.low) / people.CELL).astype(int).T
        good = (x >= 0) & (x < wide) & (y >= 0) & (y < long)
        if not good.any():
            continue
        raster = np.zeros((long, wide), bool)
        raster[y[good], x[good]] = True
        raster = floor.around(raster, people.WALKER)
        price = weight(item['model'])
        if price is None:
            solid |= raster
            continue
        for b, a in zip(*np.nonzero(raster)):
            owner.setdefault((int(a), int(b)), []).append((price, item))
    for (a, b), those in owner.items():
        if not floor.free[b, a]:
            cost[b, a] = sum(price for price, _ in those)
    cost[solid] = np.inf
    best, before, todo = dict.fromkeys(start, 0.0), {}, [(0.0, cell) for cell in start]
    heapq.heapify(todo)
    while todo:
        far, cell = heapq.heappop(todo)
        if far > best[cell]:
            continue
        if cell in goals:
            way = [cell]
            while way[-1] in before:
                way.append(before[way[-1]])
            out = {id(item): item for one in way if not floor.free[one[1], one[0]] for _, item in owner.get(one, ())}
            return list(out.values())
        for a, b in ((cell[0] + 1, cell[1]), (cell[0] - 1, cell[1]), (cell[0], cell[1] + 1), (cell[0], cell[1] - 1)):
            if 0 <= a < wide and 0 <= b < long and math.isfinite(cost[b, a]) and far + cost[b, a] < best.get((a, b), math.inf):
                best[a, b], before[a, b] = far + cost[b, a], cell
                heapq.heappush(todo, (far + cost[b, a], (a, b)))
    return None


def with_what_is_on(floor, items, gone):
    """The items to take away, and what stands on them."""
    out = {id(item) for item in gone}
    for item in gone:
        box = floor.triangles[id(item)]
        low, high = box.min(axis=(0, 1)), box.max(axis=(0, 1))
        for other in items:
            its = floor.triangles.get(id(other))
            if id(other) in out or its is None or weight(other['model']) is None and not re.search(r'light_table|light_stand', other['model']):
                continue
            (x, y), under = (its.min(axis=(0, 1)) + its.max(axis=(0, 1)))[:2] / 2, its[..., 2].min()
            if low[0] - 0.02 < x < high[0] + 0.02 and low[1] - 0.02 < y < high[1] + 0.02 and low[2] + 0.1 < under < high[2] + 0.08:
                out.add(id(other))
    return out


def clear(layout, shapes):
    gone = []
    for level in levels(layout):
        given_up = []
        for _ in range(ROUNDS):
            floor, main, others = parts(layout, shapes, level)
            others = [part for part in others if not any(part & one for one in given_up)]
            if not others:
                break
            part, items = max(others, key=len), items_of(layout)
            away = in_the_way(floor, items, part, main)
            if not away:
                given_up.append(part)
                continue
            those = with_what_is_on(floor, items, away)
            gone += [item['model'] for item in layout['items'] if id(item) in those]
            layout['items'] = [item for item in layout['items'] if id(item) not in those]
    return gone
