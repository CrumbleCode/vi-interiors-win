"""Nothing in a room that is used stands exactly square. In the shops of the game itself half of the tables, three quarters of the plants and seven chairs in
ten are turned a little or a lot; what stands in a row or with its back to a wall is not. So, when all has its place, what stands loose is turned as people
leave it, with what is on it, as far as there is room; and a table that is so near a wall that nobody can sit behind it comes off that wall.

    turned, moved = loosen.loosen(layout, shapes, rng)       how many things
"""
import math
import re

import numpy as np

from . import passage, people
from .people import check

SQUARE = 0.6                                             # degrees: what is turned more than this was meant to be
CELL, HIGH = 0.05, 0.12
# What it is, how far it is turned as a rule (the spread, in degrees), and how many of ten may stand anyhow.
# The boards round a window, skirting and walls: a plant that stands against them does not take them along when it is turned.
OF_THE_HOUSE = re.compile(r'^(int_con|prefab_am_wall)|socket|lightswitch|skirting')
STAY = re.compile(r'door|fishing_buoys|window|win_|curtain|blind|bed_|bunk|sofa_(?!.*_1s)|fridge|freezer|cooker|oven|toilet|bath|shower|sink|counter|kitchen|bar_|shelf|shelving|cabinet|wardrobe|'
                  r'closet|locker|coldstorage|chiller|vending|atm|safe|stair|lift_|light_(?!table|floor)|railing|piano|pool_table|rug|mat_|decal|stain|poster|art_|frame_photo_wall|'
                  r'clock_wall|switch|socket|skirt|board_|sign_|rod_rack|barrier|vehicle|car_|boat|kayak|slat|console|tv_|monitor|keyboard|reception|gym_|weight_|machine|garment|gmt_(?!rail)|garage_clutter|clutter_workshop')
LOOSE = ((re.compile(r'veg_|plant|pot_|barrel|ball|bucket|buoy'), 180, 0),
         (re.compile(r'chair_office'), 24, 3),
         (re.compile(r'stool'), 4, 0),       # those at a bar have a back, and somebody sits on them
         (re.compile(r'chair_arm|sofa_.*_1s|chair_modern'), 7, 1),
         (re.compile(r'chair_wood|chair_metal|chair_plastic|chair_dining|chair_'), 8, 2),
         (re.compile(r'basket|box_|_box|crate|cardboard|bag_|_bag|coolbox|toolbox|bin_|_bin|canister|cone|suitcase|pack_|stock_'), 7, 1),
         (re.compile(r'gmt_rail_stand|postcard_rack|display|leaflets|stand_|_stand|trolley|speaker|guitar|fan_|lamp|heater'), 6, 1),
         (re.compile(r'table_(?!light)'), 3, 0),
         (re.compile(r'cup_|mug|bottle|glass_|jar|vase|bowl|candle|orn_|phone|book|magazine|newspaper|leaflet|folder|clutter|till|food_|toy_|radio|ashtray|remote|plate|tray|tin_|can_'), 9, 2))
SEAT, TABLE = re.compile(r'chair_|stool_|sofa_.*_1s'), re.compile(r'table_(?!light|clutter|console|side)')
IN_WALL = 0.03                                           # metres that something may touch an outer wall
BEHIND = 0.62                                            # metres between a table and the wall that somebody who sits there needs


def yaw(q):
    return math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))


def off_square(item):
    a = math.degrees(yaw(item['rotation'])) % 90
    return min(a, 90 - a)


def much(model):
    """How far such a thing is turned, and how many of ten stand anyhow; None for what stays as it is."""
    if STAY.search(model) and not SEAT.search(model) and not re.search(r'gmt_rail_stand|postcard_rack|table_', model) or not model.startswith(('prop_am_', 'veg_', 'mint_', 'gmt_')):
        return None
    return next(((spread, wild) for words, spread, wild in LOOSE if words.search(model)), None)


def spread(triangles):
    """Points on a thing, close enough together that no cell between two of them is missed, of any height."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    counts = np.minimum((np.max([np.abs(b - a).max(axis=1), np.abs(c - a).max(axis=1), np.abs(c - b).max(axis=1)], axis=0) / (CELL * 0.9)).astype(int) + 2, 120)
    out = [np.zeros((0, 3))]
    for count in np.unique(counts):
        u, v = np.meshgrid(np.linspace(0, 1, count), np.linspace(0, 1, count))
        u, v = u[u + v <= 1 + 1e-9], v[u + v <= 1 + 1e-9]
        those = counts == count
        out.append((a[those][:, None] + u[None, :, None] * (b - a)[those][:, None] + v[None, :, None] * (c - a)[those][:, None]).reshape(-1, 3))
    return np.concatenate(out)


class Room:
    """What fills which part of the air: how many things there are in every cell."""

    def __init__(self, shapes, items, origin):
        self.origin, self.items, self.points, self.own, self.boxes, those = origin, items, {}, {}, [], []
        for item in items:
            triangles = shapes.placed(item, origin)
            if triangles is None or check.is_floor(item['model']):
                continue
            points = spread(triangles)
            _, first = np.unique(np.floor(points / (CELL / 2)).astype(np.int64) @ np.array([1 << 40, 1 << 20, 1]), return_index=True)
            if len(first):
                self.points[id(item)] = points[first]
        whole = [self.points[key] for key in self.points]
        self.low = np.min([p.min(axis=0) for p in whole], axis=0) - 1.5 if whole else np.zeros(3)
        self.size = np.ceil(((np.max([p.max(axis=0) for p in whole], axis=0) if whole else np.ones(3)) + 1.5 - self.low) / (CELL, CELL, HIGH)).astype(int)
        self.count = np.zeros(int(self.size.prod()), np.int16)
        for key, points in self.points.items():
            self.own[key] = self.cells(points)
            self.count[self.own[key]] += 1

    def cells(self, points):
        at = np.floor((points - self.low) / (CELL, CELL, HIGH)).astype(np.int64)
        at = at[((at >= 0) & (at < self.size)).all(axis=1)]
        return np.unique((at[:, 0] * self.size[1] + at[:, 1]) * self.size[2] + at[:, 2])

    def sticks_out(self, points):
        """How many metres a thing goes out of the rooms."""
        if not self.boxes:
            return 0.0
        places = points[:, None, :2]
        low, high = (np.array([box[end][:2] for box in self.boxes]) - self.origin[:2] for end in ('low', 'high'))
        return float(np.maximum(low - places, places - high).max(axis=2).min(axis=1).max())

    def group(self, base):
        """A thing with all that stands on it, or on that."""
        out = [base]
        box = self.points[id(base)]
        low, high = box.min(axis=0), box.max(axis=0)
        if high[2] - low[2] < 0.12:
            return out
        for item in self.items:
            its = self.points.get(id(item))
            if item is base or its is None or OF_THE_HOUSE.search(item['model']) or 'stretch' in item or item['model'].startswith('mint_') and STAY.search(item['model']):
                continue
            under, (x, y) = its[:, 2].min(), (its.min(axis=0) + its.max(axis=0))[:2] / 2
            if low[0] - 0.01 < x < high[0] + 0.01 and low[1] - 0.01 < y < high[1] + 0.01 and low[2] + 0.1 < under < high[2] + 0.05:
                out.append(item)
        return out

    def put(self, those, about, angle, dx=0.0, dy=0.0, spare=6):
        """Turns and moves a group, if that puts it in nothing that it was not in before."""
        c, s = math.cos(angle), math.sin(angle)
        keys = [id(i) for i in those if id(i) in self.points]
        after = {key: (self.points[key] - (*about, 0)) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + (about[0] + dx, about[1] + dy, 0) for key in keys}
        if any(self.sticks_out(after[key]) > max(IN_WALL, self.sticks_out(self.points[key]) + 0.01) for key in keys):
            return False                                 # a chair may go into the opening of a window, but not through the wall under it
        cells = {key: self.cells(points) for key, points in after.items()}
        for key in keys:
            self.count[self.own[key]] -= 1
        if any((self.count[cells[key]] > 0).sum() > (self.count[self.own[key]] > 0).sum() + spare for key in keys):
            for key in keys:
                self.count[self.own[key]] += 1
            return False
        for item in those:
            x, y = item['position'][0] - self.origin[0] - about[0], item['position'][1] - self.origin[1] - about[1]
            item['position'] = [round(float(v), 4) for v in (x * c - y * s + about[0] + dx + self.origin[0], x * s + y * c + about[1] + dy + self.origin[1], item['position'][2])]
            qx, qy, qz, qw = item['rotation']
            h, k = math.sin(angle / 2), math.cos(angle / 2)
            item['rotation'] = [round(float(v), 6) for v in (k * qx - h * qy, k * qy + h * qx, k * qz + h * qw, k * qw - h * qz)]
        for key in keys:
            self.points[key], self.own[key] = after[key], cells[key]
            self.count[cells[key]] += 1
        return True


def place(item, origin):
    return np.array(item['position'], dtype=float)[:2] - origin[:2]


def off_the_wall(room, layout):
    """A table with somebody's chair between it and a wall, and no room to sit down there, comes off that wall with all round it."""
    moved, origin = 0, room.origin
    solid = {(int(x), int(y)) for key in room.wall if key in room.points for p in [room.points[key]] for x, y in np.unique(np.floor(p[(p[:, 2] > 0.4) & (p[:, 2] < 1.5), :2] / CELL).astype(int), axis=0)}
    for table in [i for i in room.items if TABLE.search(i['model']) and id(i) in room.points and not re.search('pool|tennis', i['model'])]:
        box, at = room.points[id(table)], place(table, origin)
        low, high = box.min(axis=0), box.max(axis=0)
        seats = [i for i in room.items if SEAT.search(i['model']) and id(i) in room.points and abs(i['position'][2] - table['position'][2]) < 0.3
                 and max(low[0] - place(i, origin)[0], place(i, origin)[0] - high[0], low[1] - place(i, origin)[1], place(i, origin)[1] - high[1]) < 0.6]
        for seat in seats:
            away = place(seat, origin) - at
            axis = 0 if abs(away[0]) > abs(away[1]) else 1
            sign, edge = math.copysign(1, away[axis]), (high if away[axis] > 0 else low)[axis]
            line = [int((at[1 - axis] + shift) // CELL) for shift in (-0.2, 0, 0.2)]
            gap = next((k * CELL for k in range(int(BEHIND / CELL) + 1) for other in line
                        if ((int((edge + sign * k * CELL) // CELL), other) if axis == 0 else (other, int((edge + sign * k * CELL) // CELL))) in solid), None)
            if gap is None or gap >= BEHIND - CELL:
                continue
            those = {id(i): i for one in (table, *seats) for i in room.group(one)}
            for part in (1.0, 0.7):
                step = [0.0, 0.0]
                step[axis] = -sign * (BEHIND + 0.06 - gap) * part
                if room.put(list(those.values()), at, 0.0, *step):
                    # the one who sits there gets the room, not the space behind the back
                    moved += 1
                    break
            break
    return moved


def loosen(layout, shapes, rng):
    origin = np.array(layout['origin'], dtype=float)
    items = passage.items_of(layout)
    room = Room(shapes, items, origin)
    room.boxes = [box for one in layout.get('rooms', ()) for box in one.get('boxes', [one])]
    room.wall = {id(i) for i in items if re.search(r'wall_|_wall|plaster|partition', i['model']) and not i['model'].startswith('prop_')}
    moved, turned, done = off_the_wall(room, layout), 0, set()
    base = [i for i in items if id(i) in room.points and not any(k in i for k in ('door', 'at_door', 'stretch', 'laid', 'outside', 'holes'))]
    # What bears something goes first, so that what is on it is turned with it, and then by itself.
    for item in sorted(base, key=lambda i: room.points[id(i)][:, 2].min()):
        how = much(item['model'])
        if how is None or id(item) in done or abs(item['rotation'][0]) + abs(item['rotation'][1]) > 0.02 or off_square(item) > SQUARE and how[0] < 100:
            continue
        spread, wild = how
        those, at = room.group(item), place(item, origin)
        if spread < 100 and 'table_' in item['model'] and len(those) > 14:
            spread = 1.5
        alike = sum(o is not item and o['model'] == item['model'] and np.hypot(*(place(o, origin) - at)) < 0.45 and abs(o['position'][2] - item['position'][2]) < 0.03 for o in base)
        if alike >= 2 and spread < 100:                  # goods in a row: straight, as somebody put them there, but not to a hair
            spread, wild = 2.2, 0
        angle = rng.uniform(-180, 180) if spread >= 100 else rng.uniform(-3.2, 3.2) * spread if rng.random() < wild / 10 else rng.gauss(0, spread)
        if abs(angle) < 1.0:
            angle = math.copysign(1.0, angle)
        for part in (1.0, 0.6, 0.3, -0.5, 0.12):
            if room.put(those, at, math.radians(angle * part)):
                turned += 1
                break
        done.add(id(item))
    return turned, moved


def apart(P, Q):
    """How far two convex shapes go into each other, in metres; less than nought when they are apart."""
    best = math.inf
    for shape in (P, Q):
        for (a, b), (c, d) in zip(shape, [*shape[1:], shape[0]]):
            long = math.hypot(c - a, d - b) or 1
            out = (b - d) / long, (c - a) / long
            p, q = ([x * out[0] + y * out[1] for x, y in one] for one in (P, Q))
            best = min(best, min(max(p), max(q)) - max(min(p), min(q)))
    return best


def one_rug(layout, box_of):
    """Takes the smaller of two rugs away that lie over each other. Gives how many."""
    rugs = []
    for item in layout['items']:
        if not re.search(r'_rug_', item['model']):
            continue
        (x0, y0, _), (x1, y1, _) = box_of(item['model'])
        wide, long = (item.get('stretch') or (1, 1))[:2]
        turn = 2 * math.atan2(item['rotation'][2], item['rotation'][3])
        rugs.append(([(item['position'][0] + u * wide * math.cos(turn) - v * long * math.sin(turn), item['position'][1] + u * wide * math.sin(turn) + v * long * math.cos(turn))
                      for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], abs((x1 - x0) * (y1 - y0) * wide * long), item))
    gone = []
    for corners, area, item in sorted(rugs, key=lambda one: one[1]):
        if any(other is not item and other not in gone and abs(other['position'][2] - item['position'][2]) < 0.5 and apart(corners, there) > 0.02 for there, _, other in rugs):
            gone.append(item)
    layout['items'][:] = [item for item in layout['items'] if not any(item is one for one in gone)]
    return len(gone)
