"""Whole kitchens as the game has them in its own homes: cabinets with a sink in one piece, in a corner or along a wall, and round it the cooker, the hood, the
fridge and what lies on the worktop, all where the game put them.

    sets = kitchens.read(lists, shapes)
    kitchens.place(space, sets, names)                   # the first of the names that fits in the room

What is read from the game's map is kept in work/, which is not given out."""
import json
import math
import re
from collections import namedtuple
from pathlib import Path

import numpy as np

import check
import rooms as walls

from . import dressing
from .blocks import spun, times

HERE = Path(__file__).resolve().parents[1]
# The cabinets, what else belongs to them, and the walls they stand against, in the frame that the game has them in.
KITCHENS = {
    'oak': ('tw10_05_trl_1_gfa_kitchen_cabinets_1', (), 'north west'),
    'green': ('ky35_hse1b_kitchen', (), 'south east'),
    'lilac': ('ky34_hse_1_kitchen_fittings_1', (), 'south east'),
    'pink': ('tw2_06_hse_kitchen_shelf_01', (), 'north east'),
    'white': ('ss27_con_1_gfa_kitchen_cabinet', ('ss27_con_1_gfa_kitchen_counter',), 'west'),
    'white_small': ('tw2_05_con_1_gfa_kitchen_cabinet', ('tw2_05_con_1_gfa_kitchen_counter',), 'west'),
    'bar': ('sn37_con1b_floor_cabinets_2', ('sn37_con1b_counter_2', 'sn37_con1b_wall_cabinets_2', 'sn37_con1b_wall_cabinets_3'), 'west'),
    'trailer': ('ma_mar05_trl_1_gfa_kitchen_cabinets_1', ('ma_mar05_trl_1_gfa_kitchen_fittings_1',), 'north west'),
    'wood': ('tw3_08_trl_1_trailer_kt_counter', (), 'south west'),
    'grey': ('fh_shl05_trl1b_inhabited_kitchen_01', (), 'south west'),
    'motel_green': ('ma_mar02_mot1b_motelroom_kitchen_01', (), 'west north'),
    'oak_row': ('tr_mari03_str_2_kitchen_unit_motel001', (), 'south'),
    'cabin_row': ('ma_mar03_cab1b_kitchen_1', (), 'west'),
    'mansion': ('int_man_7_kitchen', ('int_man_7_kithen_top_01',), 'south'),
    'mansion_white': ('int_man_7_kitchen_03', ('int_man_7_kitchen_03_details', 'int_man_7_kithen_top_03'), 'south'),
    'motel_row': ('lo_int101_mot1_gfd_kitchen', (), 'west'),
}
BACKS = {'white': 'south', 'white_small': 'south', 'bar': 'south', 'green': 'north', 'pink': 'west'}             # open at the back there: a low wall behind it
SINK = re.compile(r'mint_sink_(?!unit)')
AROUND = 1.0                                             # metres round the cabinets where things belong to them
APPLIANCES = {'cooker': re.compile(r'prop_am_cooker_0\d\w$'), 'hood': re.compile(r'prop_am_cooker_hood_'), 'fridge': re.compile(r'prop_am_fridge_0\d\w(_ky35_\w+)?$'), 'microwave': re.compile(r'prop_am_microwave_')}
NEVER = re.compile(dressing.NEVER.pattern.replace('kitchen|', 'kitchen_cupboard|') + r'|chair|table|debris|_rub_|mess|dead|blood|broken|poster|calendar|sign|curtain|blind|door|guncase|gloves|clutter|pencil|petfood|cup_paper|light|fridge|cooker|microwave|washing')
LOW_WALL = 0.95                                          # metres: just over the worktop
CELL, COUNTER = 0.1, 1.2                                 # metres: of the grid that the footprint is taken on; higher than this hangs on the wall
WALKER, TRIES = 0.3, 12                                  # half the width of somebody who walks; places to look at
UPPER = 1.35                                             # metres above the floor that wall cabinets begin, about
KNEE, OVER_DOOR = 0.6, 0.4                               # metres: lower than any worktop; how far from a wall with a door no cabinet hangs over it
FRONT, MOST, OFF = 0.85, 9, 0.02                         # metres before a cooker or a fridge; things on the worktop; metres off the wall
FLUE = {'wood': 2.32}                                    # what is higher is a pipe through the roof
THROUGH = 0.3                                            # square metres of units inside a cooker or a fridge: it does not belong there
SPREAD = np.array([[a, b, 11 - a - b] for a in range(12) for b in range(12 - a)]) / 11      # points all over a triangle
TURNED = {'north': 'west', 'west': 'south', 'south': 'east', 'east': 'north'}            # a quarter to the left

Kitchen = namedtuple('Kitchen', 'items base upper fronts walls box high has')


def read(lists, shapes):
    """{name: Kitchen}; one that the lists do not have, or whose models cannot be read, is left out."""
    kept = HERE / 'work' / 'kitchens_of_the_game_4.json'
    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(made(lists, shapes)))
    return {name: Kitchen(*one) for name, one in json.loads(kept.read_text()).items()}


def made(lists, shapes):
    wanted, files = {models[0] for models in KITCHENS.values()}, {}
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as lines:
        for line in lines:
            if line.split('\t', 1)[0] in wanted:
                files.setdefault(line.rstrip('\n').rsplit('\t', 1)[1], [])
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as lines:
        for line in lines:
            f = line.rstrip('\n').split('\t')
            if f[-1] in files and f[0] not in ('?', 'name'):
                x, y, z, qx, qy, qz, qw, across, up = map(float, f[2:11])
                if abs(across - 1) < 0.02 and abs(up - 1) < 0.02:
                    files[f[-1]].append((f[0], x, y, z, -qx, -qy, -qz, qw))              # the list has rotations the wrong way round
    out = {}
    for name, (model, more, walls) in KITCHENS.items():
        found = next(((all_of, one) for all_of in files.values() for one in all_of if one[0] == model), None)
        if found:
            one = arranged(model, more, walls.split(), *found, shapes)
            if one:
                out[name] = one
            print('kitchen %s: %s' % (name, [t[0] for t in one.items] if one else 'cannot be read'))
    return out


def arranged(model, more, walls, all_of, main, shapes):
    back = (-main[4], -main[5], -main[6], main[7])
    here, seen = [], set()
    for t in all_of:
        if abs(t[1] - main[1]) + abs(t[2] - main[2]) < 14 and abs(t[3] - main[3]) < 4:
            at = spun(back, (t[1] - main[1], t[2] - main[2], t[3] - main[3]))
            key = (t[0], *(round(v, 1) for v in at))
            if key not in seen:
                seen.add(key)
                here.append((t[0], *(round(v, 4) for v in at), *(round(v, 6) for v in times(back, t[4:]))))
    items = [t for t in here if t[0] == model][:1]
    items += [next(t for t in here if t[0] == one) for one in more if any(t[0] == one for t in here)]
    names = {t[0] for t in items} | {t[0] for t in here if any(kind.match(t[0]) for kind in APPLIANCES.values())}
    shapes.ready(names)
    triangles = [placed(shapes, t) for t in items]
    if any(t is None for t in triangles) or any(t[0] in shapes.boxed for t in items):
        return None
    all_ = np.concatenate(triangles)
    low, high = all_.min((0, 1)), all_.max((0, 1))
    has = {}
    for kind, pattern in APPLIANCES.items():
        for t in sorted(here, key=lambda t: sum(max(low[n] - t[1 + n], t[1 + n] - high[n], 0) for n in (0, 1))):
            if pattern.match(t[0]) and abs(t[4]) + abs(t[5]) < 0.02 and kind not in has:
                a, b = shapes_box(shapes, t)
                if all(b[n] > low[n] - AROUND and a[n] < high[n] + AROUND for n in (0, 1)) and not any(kind != 'hood' and other != 'hood' and overlap((a, b), box) for other, (_, box) in has.items()):
                    if kind == 'fridge' and any(max(a[n], low[n]) - min(b[n], high[n]) > 0.6 for n in (0, 1)):
                        continue                         # it stands somewhere else in the room
                    has[kind] = t, (a, b)
    for kind in [kind for kind, (_, box) in has.items() if through(all_, box) > THROUGH]:             # one that a mission puts there, or that belongs to another row
        gone = has.pop(kind)[1]
        has = {other: (t, box) for other, (t, box) in has.items() if not (abs(box[0][2] - gone[1][2]) < 0.05 and overlap((gone[0], (*gone[1][:2], gone[1][2] + 0.1)), box))}
    floor = has['cooker'][1][0][2] if 'cooker' in has else float(low[2])
    items += [(re.sub('_ky35_.*', '', t[0]), *t[1:]) for t, _ in has.values()]                # the same one, for one mission
    solid = [*triangles, *(corners(box) for kind, (_, box) in has.items() if kind != 'microwave')]
    # The top of a fridge is above the worktop: without this only the wall over it was taken, and it stood before doors and in sofas.
    solid += [corners((box[0], (*box[1][:2], floor + KNEE))) for kind, (_, box) in has.items() if kind == 'fridge']
    all_ = np.concatenate(solid)
    all_[..., 2] -= floor
    low = np.floor(all_[..., :2].min((0, 1)) / CELL) * CELL
    size = tuple(int(v) for v in np.ceil((all_[..., :2].max((0, 1)) - low) / CELL))
    under, over = (all_[mask] for mask in ((all_[..., 2].min(1) < COUNTER) & (all_[..., 2].max(1) > 0.3), all_[..., 2].min(1) > COUNTER))
    base = check.heights(under, low, size, CELL) > 0.3
    upper = check.heights(over, low, size, CELL) > COUNTER if len(over) else np.zeros_like(base)
    counter = check.heights(under[under[..., 2].max(1) < COUNTER], low, size, CELL)
    chosen = []
    for t in sorted(here, key=lambda t: t[0]):
        if not dressing.THING.match(t[0]) or NEVER.search(t[0]) or len(chosen) >= MOST:
            continue
        a, b = shapes_box(shapes, t)
        i, k = (int((v - low[n]) / CELL) for n, v in enumerate((t[1], t[2])))
        if not (0 <= i < size[0] and 0 <= k < size[1]) or max(b[n] - a[n] for n in range(3)) > 0.55 or abs(a[2] - floor - counter[k, i]) > 0.03 or not 0.8 < counter[k, i] < 1.05:
            continue
        kind = re.sub(r'_\d+\w*$', '', t[0])
        if any(kind == re.sub(r'_\d+\w*$', '', o[0][0]) or overlap((a, b), o[1]) for o in chosen) or any(overlap((a, b), box) for _, box in has.values()):
            continue
        chosen.append((t, (a, b)))
    items += [t for t, _ in chosen]
    items += [t for t in here if SINK.match(t[0]) and all(low[n] < t[1 + n] < low[n] + size[n] * CELL for n in (0, 1)) and 0.5 < t[3] - floor < 1.05][:1]
    items = [[t[0], t[1], t[2], round(t[3] - floor, 4), *t[4:]] for t in items]
    fronts = []
    for kind in ('cooker', 'fridge'):
        if kind in has:
            t, (a, b) = has[kind]
            way = spun(t[4:], (0, -1, 0))
            fronts.append([a[0], b[0], b[1], b[1] + FRONT] if way[1] > 0.7 else [a[0], b[0], a[1] - FRONT, a[1]] if way[1] < -0.7 else [b[0], b[0] + FRONT, a[1], b[1]] if way[0] > 0
                          else [a[0] - FRONT, a[0], a[1], b[1]])
    flat = all_[..., :2]
    return Kitchen(items, rectangles(base, low), rectangles(upper, low), [[round(float(v), 3) for v in f] for f in fronts], list(walls),
                   [round(float(v), 3) for v in (flat[..., 0].min(), flat[..., 0].max(), flat[..., 1].min(), flat[..., 1].max())], round(float(all_[..., 2].max()), 3), sorted(has))


def through(triangles, box):
    """Square metres of the units that are inside an appliance."""
    low, high = np.array(box[0]) + 0.06, np.array(box[1]) - 0.06
    sizes = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) / 2
    points = np.einsum('ks,nsx->nkx', SPREAD, triangles)
    return float((((points > low) & (points < high)).all(axis=2).mean(axis=1) * sizes).sum())


def placed(shapes, thing):
    triangles = shapes.of(thing[0])
    if triangles is None:
        return None
    axes = np.array([spun(thing[4:], axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))])
    return np.asarray(triangles, dtype=float) @ axes + np.array(thing[1:4])


def shapes_box(shapes, thing):
    box = shapes.box(thing[0])
    if box is None:
        return [v - 0.05 for v in thing[1:4]], [v + 0.05 for v in thing[1:4]]
    return dressing.around([*box.min((0, 1)), *box.max((0, 1))], thing)


def corners(box):
    (x0, y0, z0), (x1, y1, z1) = box
    return np.array([[(x0, y0, z), (x1, y0, z), (x1, y1, z)] for z in (z0, z1)] + [[(x0, y0, z), (x1, y1, z), (x0, y1, z)] for z in (z0, z1)], dtype=float)


def overlap(a, b):
    return all(a[0][n] < b[1][n] - 0.02 and a[1][n] > b[0][n] + 0.02 for n in range(3))


def rectangles(cells, low):
    """The cells as few rectangles: the largest first."""
    cells, out = cells.copy(), []
    while cells.any():
        best = None
        for k, i in zip(*np.nonzero(cells)):
            wide = cells.shape[1] - i
            for up in range(cells.shape[0] - k):
                row = cells[k + up, i:i + wide]
                wide = wide if row.all() else int(np.argmin(row))
                if not wide:
                    break
                if best is None or wide * (up + 1) > best[0]:
                    best = wide * (up + 1), k, i, up + 1, wide
        _, k, i, up, wide = best
        cells[k:k + up, i:i + wide] = False
        out.append([round(float(v), 3) for v in (low[0] + i * CELL, low[0] + (i + wide) * CELL, low[1] + k * CELL, low[1] + (k + up) * CELL)])
    return out


def turned(rect, quarters):
    for _ in range(quarters):
        rect = -rect[3], -rect[2], rect[0], rect[1]
    return rect


def moved(rect, x, y):
    return rect[0] + x, rect[1] + x, rect[2] + y, rect[3] + y


def meets(a, b):
    return a[0] < b[1] - 0.01 and a[1] > b[0] + 0.01 and a[2] < b[3] - 0.01 and a[3] > b[2] + 0.01


def place(space, sets, names):
    """Puts the first of these kitchens that fits, at its best place. Its name, or None."""
    for name in names:
        kitchen = sets.get(name)
        if kitchen and (FLUE[name] if name in FLUE and space.home.base == 0 and space.home.storeys == 1 else kitchen.high) < space.home.ceiling - 0.02:
            spots = [spot for quarters in range(4) for spot in spots_of(space, kitchen, quarters)]
            best = next((spot for spot in sorted(spots)[:TRIES] if leaves_a_way(space, *used(kitchen, *spot[1:]))), None)
            if best:
                put(space, kitchen, *best[1:])
                close_back(space, kitchen, BACKS.get(name), *best[1:])
                return name
    return None


def used(kitchen, quarters, x, y):
    return ([moved(turned(rect, quarters), x, y) for rect in part] for part in (kitchen.base, kitchen.fronts))


def leaves_a_way(space, more, fronts=()):
    """Whether one can still walk from each door of the room to every other, and to these places before a cooker or a fridge, when more furniture is there."""
    room, step = space.room, 0.1
    size = int(room.deep / step) + 1, int(room.wide / step) + 1
    free = np.ones(size, dtype=bool)
    across, along = room.x0 + np.arange(size[1]) * step, room.y0 + np.arange(size[0]) * step
    free &= (across > room.x0 + WALKER) & (across < room.x1 - WALKER) & ((along > room.y0 + WALKER) & (along < room.y1 - WALKER))[:, None]
    for a, b, c, d in [*space.taken, *more]:
        free &= ~((across > a - WALKER) & (across < b + WALKER) & ((along > c - WALKER) & (along < d + WALKER))[:, None])
    goals = []
    for door in room.doors:
        middle, off = (door.start + door.end) / 2, WALKER + 0.15
        goals.append({'west': (room.x0 + off, middle), 'east': (room.x1 - off, middle), 'south': (middle, room.y0 + off), 'north': (middle, room.y1 - off)}[door.side])
    goals += [((a + b) / 2, (c + d) / 2) for a, b, c, d in (*fronts, *space.goals)]
    cells = [(min(size[0] - 1, max(0, round((v - room.y0) / step))), min(size[1] - 1, max(0, round((u - room.x0) / step)))) for u, v in goals]
    if len(cells) < 2:
        return True
    reached = np.zeros(size, dtype=bool)
    todo = [(k, i) for k in range(-2, 3) for i in range(-2, 3)]
    todo = [(cells[0][0] + k, cells[0][1] + i) for k, i in todo if 0 <= cells[0][0] + k < size[0] and 0 <= cells[0][1] + i < size[1] and free[cells[0][0] + k, cells[0][1] + i]]
    while todo:
        k, i = todo.pop()
        if 0 <= k < size[0] and 0 <= i < size[1] and free[k, i] and not reached[k, i]:
            reached[k, i] = True
            todo += [(k + 1, i), (k - 1, i), (k, i + 1), (k, i - 1)]
    return all(reached[max(0, k - 3):k + 4, max(0, i - 3):i + 4].any() for k, i in cells)


def spots_of(space, kitchen, quarters):
    """(cost, quarters to the left, x, y) for each place in the room where it can be."""
    room, walls = space.room, kitchen.walls
    for _ in range(quarters):
        walls = [TURNED[side] for side in walls]
    x0, x1, y0, y1 = turned(kitchen.box, quarters)
    if x1 - x0 > room.wide - 2 * OFF or y1 - y0 > room.deep - 2 * OFF:
        return

    def along(low, high, first, last, near, far):
        if near in walls:
            return [low + OFF - first]
        if far in walls:
            return [high - OFF - last]
        count = max(1, int((high - low - 2 * OFF - last + first) / 0.1))
        return [low + OFF - first + (high - low - 2 * OFF - last + first) * i / count for i in range(count + 1)]

    base, upper, fronts = ([turned(rect, quarters) for rect in part] for part in (kitchen.base, kitchen.upper, kitchen.fronts))
    for x in along(room.x0, room.x1, x0, x1, 'west', 'east'):
        for y in along(room.y0, room.y1, y0, y1, 'south', 'north'):
            here = [moved(rect, x, y) for rect in base]
            if any(meets(rect, other) for rect in here for other in (*space.taken, *space.clear)):
                continue
            if any(meets(moved(rect, x, y), space.strip(door.side, door.start - 0.1, door.end + 0.1, OVER_DOOR)) for rect in upper for door in (*room.doors, *getattr(room, 'shut', ()))):
                continue
            if any(meets(moved(front, x, y), other) for front in fronts for other in space.taken) or not all(space.inside(shrunk(moved(front, x, y))) for front in fronts):
                continue
            cost = space.rng.random() * 0.2
            for window in room.windows:
                over, under = ([rect for rect in part if before(room, window, rect)] for part in ((moved(rect, x, y) for rect in upper), here))
                if over or under and window.low < 0.94:
                    break
                cost -= 0.6 * bool(under)                # a window over the worktop is what one wants
            else:
                gaps = [gap for gap in (x + x0 - room.x0, room.x1 - x - x1, y + y0 - room.y0, room.y1 - y - y1) if OFF + 0.03 < gap < 0.75]
                yield cost + 0.5 * len(gaps) - (0.4 if len(walls) == 1 and min(x + x0 - room.x0, room.x1 - x - x1, y + y0 - room.y0, room.y1 - y - y1) < 0.05 else 0), quarters, x, y


def shrunk(rect, by=0.05):
    return rect[0] + by, rect[1] - by, rect[2] + by, rect[3] - by


def before(room, window, rect):
    """Whether a rectangle is right before a window."""
    start, end = (rect[0], rect[1]) if window.side in ('north', 'south') else (rect[2], rect[3])
    gap = {'west': rect[0] - room.x0, 'east': room.x1 - rect[1], 'south': rect[2] - room.y0, 'north': room.y1 - rect[3]}[window.side]
    return gap < 0.3 and start < window.end - 0.05 and end > window.start + 0.05


def close_back(space, kitchen, side, quarters, x, y):
    """A low wall behind cabinets that are open at the back, where they stand free in the room."""
    if side is None:
        return
    room, box = space.room, moved(turned(kitchen.box, quarters), x, y)
    for _ in range(quarters):
        side = TURNED[side]
    at, wall = {'west': (box[0], room.x0), 'east': (box[1], room.x1), 'south': (box[2], room.y0), 'north': (box[3], room.y1)}[side]
    if abs(at - wall) < 0.12:
        return
    lengthwise = side in ('west', 'east')
    legs = [rect for rect in (moved(turned(rect, quarters), x, y) for rect in kitchen.base) if abs({'west': rect[0], 'east': rect[1], 'south': rect[2], 'north': rect[3]}[side] - at) < 0.25]
    first, last = min(rect[2 if lengthwise else 0] for rect in legs), max(rect[3 if lengthwise else 1] for rect in legs)
    first, last = max(first, box[2 if lengthwise else 0]), min(last, box[3 if lengthwise else 1])
    out = (-1 if side in ('west', 'south') else 1) * (walls.PARAPET_THICK / 2 + 0.005)
    space.home.panel('y' if lengthwise else 'x', first, last, at + out, 0, LOW_WALL, hanging=True, thin=walls.PARAPET_THICK / walls.WALL_THICK)
    space.home.ledges = [*getattr(space.home, 'ledges', ()), (space.home.base, 'y' if lengthwise else 'x', first, last, at + out)]
    ends = sorted((at, at + 2.2 * out))
    space.taken.append((*ends, first, last) if lengthwise else (first, last, *ends))


def put(space, kitchen, quarters, x, y):
    home, room = space.home, space.room
    turn = (0.0, 0.0, math.sin(math.pi / 4 * quarters), math.cos(math.pi / 4 * quarters))
    for model, *at in kitchen.items:
        a, b, c = spun(turn, at[:3])
        home.add(model, a + x, b + y, c, [round(v, 6) for v in times(turn, at[3:])])
    base, upper, fronts = ([moved(turned(rect, quarters), x, y) for rect in part] for part in (kitchen.base, kitchen.upper, kitchen.fronts))
    space.taken += base
    space.clear += fronts
    space.goals += fronts
    home.cabinets = [*getattr(home, 'cabinets', ()), *((*rect, home.base, home.base + 0.95) for rect in base), *((*rect, home.base + UPPER, home.base + kitchen.high) for rect in upper)]
    for part, high in ((base, 0.95), (upper, kitchen.high)):
        for rect in part:
            for side, gap in (('west', rect[0] - room.x0), ('east', room.x1 - rect[1]), ('south', rect[2] - room.y0), ('north', room.y1 - rect[3])):
                if gap < 0.3:
                    along = (rect[0], rect[1]) if side in ('north', 'south') else (rect[2], rect[3])
                    space.before_wall.append((side, *along, high))
                    if part is upper:
                        space.on_wall.append((side, *along))


INSIDE, TOP = 0.05, 0.92                                 # metres that what is solid stays within the cabinets; and how high they are if nothing stands on them


def solid(layout, sets):
    """[{low, high}] of the units in a finished building, that one walks through otherwise: what the game built as a part of a room has its walls for that. The
    cooker and the fridge have something solid of their own."""
    origin, out = np.array(layout['origin'], float), []
    for item in layout['items']:
        for kitchen in sets.values():
            main = kitchen.items[0]
            if item['model'] != main[0]:
                continue
            turn, at = item['rotation'], np.array(item['position'], float) - origin
            quarters = round(2 * math.atan2(turn[2], turn[3]) / (math.pi / 2)) % 4
            x, y, z = at - np.array(spun(turn, main[1:4]))
            on_top = [t[3] for t in kitchen.items if 0.8 < t[3] < 1.05 and not SINK.match(t[0])]
            top = min(on_top, default=TOP) - 0.005
            own = [t for t in kitchen.items if APPLIANCES['cooker'].match(t[0]) or APPLIANCES['fridge'].match(t[0])]
            for rect in kitchen.base:
                a, b, c, d = moved(turned(rect, quarters), x, y)
                if any(a < u < b and c < v < d and (b - a) * (d - c) < 0.9 for u, v in ((spun(turn, t[1:4])[0] + x, spun(turn, t[1:4])[1] + y) for t in own)):
                    continue                             # mostly the appliance
                if min(b - a, d - c) > 2 * INSIDE + 0.05:
                    out.append({'low': [round(float(v + o), 4) for v, o in zip((a + INSIDE, c + INSIDE, z), origin)],
                                'high': [round(float(v + o), 4) for v, o in zip((b - INSIDE, d - INSIDE, z + top), origin)]})
            break
    return out


def make_solid(layout, sets):
    """Adds those to the rooms that they are in. Gives how many."""
    boxes = solid(layout, sets)
    for box in boxes:
        middle = np.add(box['low'], box['high']) / 2
        room = min(layout['rooms'], key=lambda room: sum(max(low - v, 0, v - high) for v, low, high in zip(middle, room['low'], room['high'])))
        room.setdefault('floors', []).append(box)
    return len(boxes)
