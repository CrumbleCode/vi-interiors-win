"""Pieces of the game's own shops: stretches of wall with all that stands and hangs there, counters with the wall behind them, and what stands free.

    of_kind(lists, 'cnv')        -> [Shop(name, kind, walls, counters, islands, back)]

The lists have every thing in every room of the game, and the shells of these rooms with their size. A shell tells of what kind its shop is:
int_cnv_1_gf_retail_shl is that of a convenience store. A piece is cut where nothing goes over the cut, so it is whole. In a piece x goes along the
wall, from left to right for one who stands with the back to it, y from the wall into the room and z up from the floor.

usage: blocks.py LISTS       writes what there is, by kind of shop
"""
import collections
import functools
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
KINDS = {'gun': 'gun shop', 'cnv': 'convenience store', 'gas': 'filling station', 'lqr': 'liquor store', 'clt': 'clothes shop', 'jwl': 'jeweller', 'elc': 'electronics shop',
         'tat': 'tattoo parlour', 'ffd': 'fast food', 'bar': 'bar', 'clb': 'night club', 'caf': 'cafe', 'dnr': 'diner', 'rst': 'restaurant', 'phm': 'pharmacy', 'pwn': 'pawn shop', 'brb': 'barber',
         'hdr': 'hairdresser', 'hot': 'hotel', 'lnd': 'launderette', 'bnk': 'bank', 'srf': 'surf shop', 'mal': 'shop in a mall', 'grc': 'grocery', 'har': 'hair salon', 'del': 'delicatessen', 'hsp': 'clinic', 'off': 'office'}
SHELL = re.compile(r'^(?P<place>.*?)_?(?P<kind>[a-z]{3})\d?[a-z]?_\d+[a-z]?_(?P<floor>[a-z]{2}\w?)?_?(?P<room>.*?)_?(?:shl|shell)$')
SALE = re.compile(r'^(rt|gf|amu|cnv|ret|retail|shop|store|sales|burger|bar|main|clt|lqr|gun|fast|dining|dnr|caf)')          # rooms for customers
NOT = re.compile(r'(_|^)(lod|slod|proxy|widget|vfx|shadow|decal|door|doorframe|doorway|ceil|ceiling|cable|vent|duct|pipe|smoke|sprinkler|socket|switch|skirting|trim|camera_clothi|collision|occl|portal|'
                 r'shl|shell|lp|mdnlc|mdnlx|int_wall|floor|window|blind|curtain|beam|column|cctv|alarm|thermostat|sign_exit|exit|fusebox|electricbox|light_fluor\w*|striplight|spotlight|downlight|escalator|lift)(_|\d|$)')
WEAPON = re.compile(r'^w_|_pickup|^pickup|^cs_|^veh_|^ped_')
# Rooms that no shell tells of: {file of the map: [(kind, role, their box, what of it is another room)]}
MORE_ROOMS = {'c697cc33680e574f': [('bar', 'bar', (-4.52, -9.95, 0, 4.65, 9.94, 3.5), (0.95, -30, 30, 30))]}
TILL = re.compile(r'till|cash_reg|_counter|mint_bar_\d|counter_|desk_reception|reception_desk')
FACES = re.compile(r'chair_barber|chair_hair')          # belongs to what is at the wall before it, though it does not touch that
LEANS, REACH, SEAM = 0.16, 4.2, 0.03                      # metres from the wall of what is at it; how far from it a counter still belongs to it; between two things that touch


class Thing:
    def __init__(self, model, at, turn, box):
        """at: x, y, z; turn: quaternion; box: that of the model."""
        self.model, self.at, self.turn = model, at, turn
        corners = [spun(turn, (box[i], box[j], box[k])) for i in (0, 3) for j in (1, 4) for k in (2, 5)]
        self.low = [at[a] + min(c[a] for c in corners) for a in range(3)]
        self.high = [at[a] + max(c[a] for c in corners) for a in range(3)]


def before_wall(things):
    """What hangs flat on the wall, or is for a good part in it, comes out: our walls are straight, those of the game often lie a little behind."""
    for t in things:
        deep = t.high[1] - t.low[1]
        inside = (0.014 if deep < 0.04 else 0.004) - t.low[1]            # a large sheet is a little bent, and a wall not quite flat
        if inside > 0 and (deep < 0.12 or inside > 0.3 * deep):
            t.at = (t.at[0], t.at[1] + inside, t.at[2])
            t.low[1], t.high[1] = t.low[1] + inside, t.high[1] + inside
    return things


class Piece:
    """Things that belong together. parts: [(where it can begin, where it can end, the things)] from left to right; things as [model, x, y, z, qx, qy, qz, qw]."""

    def __init__(self, parts, deep, high, source):
        self.parts, self.deep, self.high, self.source = parts, deep, high, source
        self.wide = parts[-1][1] - parts[0][0]

    @functools.cached_property
    def runs(self):
        """Every run of parts: (how wide, where it starts, the number of its first and last part, how many things)."""
        return [(self.parts[k][1] - self.parts[i][0], self.parts[i][0], i, k, sum(len(part[2]) for part in self.parts[i:k + 1])) for i in range(len(self.parts)) for k in range(i, len(self.parts))]

    def things(self, first, last):
        return [thing for part in self.parts[first:last + 1] for thing in part[2]]


Shop = collections.namedtuple('Shop', 'name kind rooms')
Room = collections.namedtuple('Room', 'role wide deep high walls counters islands')


def spun(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx


def times(a, b):
    (x, y, z, w), (p, q, r, s) = a, b
    return w * p + x * s + y * r - z * q, w * q - x * r + y * s + z * p, w * r + x * q - y * p + z * s, w * s - x * p - y * q - z * r


def read(lists):
    """{file of the map: (its shells, its other things)} of every shop. The list has rotations the wrong way round."""
    kept = HERE / 'work' / 'shops_of_the_game.json'
    if kept.exists():
        return json.loads(kept.read_text())
    lists, shells = Path(lists), {}
    with open(lists / 'levels.placements.tsv', encoding='utf-8') as lines:
        for line in lines:
            name = line[:line.index('\t')]
            found = SHELL.match(name) if name.endswith(('_shl', '_shell')) else None
            if found and found['kind'] in KINDS:
                shells.setdefault(line.rstrip('\n').rsplit('\t', 1)[-1], found['kind'])
    shells.update({file: rooms[0][0] for file, rooms in MORE_ROOMS.items()})
    things, names = {file: [] for file in shells}, set()
    with open(lists / 'levels.placements.tsv', encoding='utf-8') as lines:
        for line in lines:
            file = line.rstrip('\n').rsplit('\t', 1)[-1]
            if file in shells and line[0] != '?':
                f = line.split('\t')
                x, y, z, qx, qy, qz, qw, across, up = map(float, f[2:11])
                if abs(across - 1) < 0.02 and abs(up - 1) < 0.02:
                    things[file].append([f[0], x, y, z, -qx, -qy, -qz, qw])
                    names.add(f[0])
    boxes = {}
    with open(lists / 'levels.models.tsv', encoding='utf-8') as lines:
        for line in lines:
            name = line[:line.index('\t')]
            if name in names and name not in boxes:
                try:
                    boxes[name] = [float(v) for v in line.split('\t', 11)[5:11]]
                except ValueError:
                    pass
    out = {file: [shells[file], [t for t in things[file] if t[0] in boxes]] for file in shells}
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps([out, boxes]))
    return [out, boxes]


def grouped(things, gap):
    """Lists of things that touch each other, seen from above."""
    left, out = list(things), []
    while left:
        group, todo = [], [left.pop()]
        while todo:
            one = todo.pop()
            group.append(one)
            near = [t for t in left if t.low[0] < one.high[0] + gap and t.high[0] > one.low[0] - gap and t.low[1] < one.high[1] + gap and t.high[1] > one.low[1] - gap]
            left = [t for t in left if not any(t is n for n in near)]
            todo += near
        out.append(group)
    return out


def turned(thing):
    """Degrees that a thing is turned, from -180 to 180."""
    return (math.degrees(2 * math.atan2(thing.turn[2], thing.turn[3])) + 180) % 360 - 180


# What can hang on a wall by itself. All else has to stand on something.
HANGS = re.compile(r'poster|projector_screen|defibrillator|sink_surgeon|mask_decor|dream_catcher|beads_wall|sign|sticker|frame|picture|painting|photo|certificate|canvas|wall|mirror|clock|calendar|light_(?!table)|neon|aircon|fuse|exting|hatch|switch|hand_towel|towel_|soap|sanit|hook|toiletroll|'
                   r'bedhead|firstaid|(?<!card)board|trophy|pinup|post_its|crazy_pass|2d_|slats|sconce|vent_|plaque|flag|banner|rug_|curtain|blind|shelf_box|kitchen_unit|cabinet_wood_02|cables|camera|speaker|alarm|thermostat|'
                   r'tool_magnet|pegboard|tv_|phone_wall|organizer|files_wall|key_rack|guitar|surfboard|paddle|rod_display|_rail_wall|hood|boiler|mask_disp|drip|tap_|plug|scoreboard|dartboard|menu_board|vest_fishing|bird_paint|lightswitch|cable_')
STANDS = 0.55, 0.3          # as high and as wide as what stands on the floor: a cabinet, a water cooler


def rests(things):
    """The things without those that stand on nothing: what stood on something that is not here. What stood on a step of the floor comes down to it."""
    good, left = [], sorted(things, key=lambda t: t.low[2])

    def under(one):
        wide = min(one.high[0] - one.low[0], one.high[1] - one.low[1])
        return [o for o in good if o.low[0] - 0.04 < one.at[0] < o.high[0] + 0.04 and o.low[1] - 0.04 < one.at[1] < o.high[1] + 0.04 and o.low[2] - 0.05 < one.low[2] < o.high[2] + 0.12 or (
            wide > 0.3 and o.low[0] < one.high[0] and o.high[0] > one.low[0] and o.low[1] < one.high[1] and o.high[1] > one.low[1] and abs(one.low[2] - o.high[2]) < 0.06)]

    down = {}                                                # how far what stands on these comes down with them
    for one in left:
        tall = one.high[2] - one.low[2] > STANDS[0] and min(one.high[0] - one.low[0], one.high[1] - one.low[1]) > STANDS[1]
        below = [o for o in under(one) if not HANGS.search(o.model) or re.search('shelf|cabinet|unit|slats|_rail_', o.model) or HANGS.search(one.model)]
        if tall:                                             # beside something is not on it
            below = [o for o in below if abs(o.high[2] - one.low[2]) < 0.13]
        if one.low[2] < (0.05 if tall else 0.12) or one.low[1] < 0.12 and HANGS.search(one.model):
            good.append(one)
            continue
        step = 0.0
        if below:
            step = max(down.get(id(o), 0.0) for o in below)
        elif one.low[2] < 0.7 and tall and not HANGS.search(one.model):
            step = one.low[2] - 0.004
        else:
            continue
        if step:
            down[id(one)] = step
        good.append(one)
    for one in good:
        step = down.get(id(one), 0.0)
        if step:
            one.at = (one.at[0], one.at[1], one.at[2] - step)
            one.low[2], one.high[2] = one.low[2] - step, one.high[2] - step
    return good


def parts_of(things, start=None):
    """The things cut where nothing goes over the cut: [(from, to, things)]."""
    parts = []
    for one in sorted(things, key=lambda t: t.low[0]):
        if parts and one.low[0] < parts[-1][1] - SEAM:
            parts[-1][1] = max(parts[-1][1], one.high[0])
            parts[-1][2].append(one)
        else:
            parts.append([one.low[0], one.high[0], [one]])
    return [(a, b, [as_list(t) for t in ts]) for a, b, ts in parts]


def as_list(t):
    return [t.model, *(round(v, 4) for v in t.at), *(round(v, 5) for v in t.turn)]


ONE_SIDED = re.compile(r'shelf_supermarket_0|com_shelving_0')


def both_sides(piece):
    """A piece for the middle of a shop. Of shelves with a bare back there are two, back to back, each with its goods."""
    if len(piece.parts) != 1:
        return piece
    first, last, things = piece.parts[0]
    turns = [(thing[2], round(2 * math.degrees(math.atan2(thing[6], thing[7]))) % 360) for thing in things if ONE_SIDED.search(thing[0])]
    if not turns or max(at for at, _ in turns) - min(at for at, _ in turns) > 0.1 or len({turn for _, turn in turns}) > 1 or turns[0][1] not in (0, 180):
        return piece
    back = turns[0][0]
    if turns[0][1] == 0 and any(thing[2] > back + 0.05 for thing in things) or turns[0][1] == 180 and any(thing[2] < back - 0.05 for thing in things):
        return piece                                     # there is something behind them already
    other = [[thing[0], round(first + last - thing[1], 4), round(2 * back - thing[2], 4), thing[3], *(round(v, 5) for v in times((0, 0, 1, 0), thing[4:8])), *thing[8:]] for thing in things]
    near = max(0.0, piece.deep - 2 * back) if turns[0][1] == 180 else 0.0       # it has to begin at nought still
    things, other = ([[*thing[:2], round(thing[2] + near, 4), *thing[3:]] for thing in some] for some in (things, other))
    return Piece([(first, last, [*things, *other])], piece.deep + near if near else max(2 * back, piece.deep), piece.high, piece.source)


def cut_room(shell, things, boxes, source):
    """A Room of the pieces in the room of a shell."""
    x0, y0, z0, x1, y1, z1 = shell
    inside = []
    for model, x, y, z, *turn in things:
        if x0 - 0.1 < x < x1 + 0.1 and y0 - 0.1 < y < y1 + 0.1 and z0 - 0.1 < z < z1:
            inside.append((model, (x, y, z), turn))
    walls, counters, islands = [], [], []
    sides = {0: ((x0, y0), 0, x1 - x0, y1 - y0), 90: ((x1, y0), 90, y1 - y0, x1 - x0), 180: ((x1, y1), 180, x1 - x0, y1 - y0), 270: ((x0, y1), 270, y1 - y0, x1 - x0)}
    views = {}
    for name, ((cx, cy), turn, wide, deep) in sides.items():
        t = math.radians(-turn)
        back = (0, 0, math.sin(t / 2), math.cos(t / 2))
        seen = []
        for model, (x, y, z), q in inside:
            dx, dy = x - cx, y - cy
            seen.append(Thing(model, (dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t), z - z0), times(back, q), boxes[model]))
        views[name] = [t for t in seen if t.low[2] < 2.3 and t.low[1] > -0.35 and max(t.high[0] - t.low[0], t.high[1] - t.low[1]) < 6], wide, deep
    for name, (seen, wide, deep) in views.items():
        # What is at this wall: groups that touch it and do not go far into the room, or their part that does not.
        at_wall = [t for t in seen if -0.12 < t.low[1] < LEANS and t.high[1] < 1.35]
        for _ in range(3):
            have = {id(t) for t in at_wall}
            at_wall += [t for t in seen if id(t) not in have and t.high[1] < 1.35 and any(
                o.low[0] - SEAM < t.at[0] < o.high[0] + SEAM and o.low[1] - SEAM < t.at[1] < o.high[1] + SEAM and o.low[2] - 0.02 <= t.low[2] <= o.high[2] + 0.1 for o in at_wall)]
        front = [t for t in seen if FACES.search(t.model) and 0.3 < t.low[1] and t.high[1] < 2.75 and abs(turned(t)) < 35 and any(o.low[0] < t.at[0] < o.high[0] for o in at_wall)]
        at_wall = before_wall(rests([*at_wall, *(t for t in front if all(t is not o for o in at_wall))]))
        parts = [p for p in parts_of(at_wall) if p[0] > -0.05 and p[1] < wide + 0.05]
        runs = []
        for part in parts:
            if runs and part[0] - runs[-1][-1][1] < 0.25:
                runs[-1].append(part)
            else:
                runs.append([part])
        for run in runs:
            deepest = max((t.high[1] for t in at_wall if run[0][0] - 0.01 <= t.low[0] and t.high[0] <= run[-1][1] + 0.01), default=0)
            top = max((t.high[2] for t in at_wall if run[0][0] - 0.01 <= t.low[0] and t.high[0] <= run[-1][1] + 0.01), default=0)
            walls.append(Piece(run, deepest, top, source))
        # Counters that stand before this wall, with what is behind them. A counter goes with the wall it is nearest to.
        tills = [t for t in seen if TILL.search(t.model) and t.low[2] < 0.3 and t.high[2] < 1.6]
        for group in grouped(tills, 0.12):
            low, high = [min(t.low[a] for t in group) for a in (0, 1)], [max(t.high[a] for t in group) for a in (0, 1)]
            size = high[0] - low[0], high[1] - low[1]
            if high[1] < 1.1 or high[1] > REACH or size[0] < 0.9 or low[1] > deep / 2 or size[0] < 0.8 * size[1]:
                continue
            behind = [t for t in at_wall if t.high[0] > low[0] + 0.1 and t.low[0] < high[0] - 0.1]
            a, b = min([low[0], *(t.low[0] for t in behind)]), max([high[0], *(t.high[0] for t in behind)])
            around = [t for t in seen if t.low[0] >= a - 0.05 and t.high[0] <= b + 0.05 and t.high[1] <= high[1] + 0.08 and t.low[2] < 2.0]
            if a > -0.1 and b < wide + 0.1 and b - a < 8:
                kept = rests(around)
                if not kept:
                    continue
                counters.append(Piece([(a, b, [as_list(t) for t in kept])], high[1], max(t.high[2] for t in kept), source))
        if name == 0:                                        # what stands free, once
            for group in grouped([t for t in seen if t.low[2] < 2.0 and not FACES.search(t.model)], 0.3 if re.search('^(bar|caf|dnr|rst|ffd|clb|hot|off|hsp|del) ', source) else SEAM):
                low, high = [min(t.low[a] for t in group) for a in (0, 1)], [max(t.high[a] for t in group) for a in (0, 1)]
                if min(low[0], low[1], wide - high[0], deep - high[1]) < 0.45 or any(TILL.search(t.model) and t.low[2] < 0.3 for t in group):
                    continue
                size = high[0] - low[0], high[1] - low[1]
                kept = rests(group)
                if min(size) < 0.35 or max(size) > 6.5 or min(size) > 2.6 or not kept or max(t.high[2] for t in kept) < 0.4:
                    continue
                if size[1] > size[0]:                        # x goes along it
                    s = math.sqrt(0.5)
                    kept = [Thing(t.model, (t.at[1], -t.at[0], t.at[2]), times((0, 0, -s, s), t.turn), boxes[t.model]) for t in kept]
                left, near = min(t.low[0] for t in kept), min(t.low[1] for t in kept)
                kept = [Thing(t.model, (t.at[0] - left, t.at[1] - near, t.at[2]), t.turn, boxes[t.model]) for t in kept]
                islands.append(Piece([(0.0, max(t.high[0] for t in kept), [as_list(t) for t in kept])], max(t.high[1] for t in kept), max(t.high[2] for t in kept), source))
    return walls, counters, islands


DESK = re.compile(r'^(mint_desk_wood_01a|prop_am_desk_office_(03a|12a))$')
AT_DESK = re.compile(r'chair_|clutter_desk|laptop|monitor_lcd|pc_|phone|pen_holder|paper|letter|cup|mug|lamp|light_table|book|magazine|folder|binder|stapler|calculator|plant|flower|frame_photo|printer|calendar|bin_|tissue|tray')


def desks(lists):
    """Desks of all the game's offices, with the chairs at them and what lies on them: pieces that stand free. The one who works there sits at y 0, a visitor
    on the other side."""
    kept = HERE / 'work' / 'desks_of_the_game.json'
    if not kept.exists():
        files, lists = {}, Path(lists)
        with open(lists / 'levels.placements.tsv', encoding='utf-8') as lines:
            for line in lines:
                name = line[:line.index('\t')]
                if DESK.match(name) or AT_DESK.search(name):
                    f = line.rstrip('\n').split('\t')
                    if NOT.search(name) and not DESK.match(name) or abs(float(f[9]) - 1) > 0.02:
                        continue
                    files.setdefault(f[-1], []).append([name, *map(float, f[2:5]), *(-float(v) for v in f[5:8]), float(f[8])])
        files = {file: things for file, things in files.items() if any(DESK.match(t[0]) for t in things)}
        names, boxes = {t[0] for things in files.values() for t in things}, {}
        with open(lists / 'levels.models.tsv', encoding='utf-8') as lines:
            for line in lines:
                if line[:line.index('\t')] in names:
                    f = line.split('\t')
                    boxes[f[0]] = [float(v) for v in f[5:11]]
        kept.write_text(json.dumps([files, boxes]))
    files, boxes = json.loads(kept.read_text())
    out, seen = [], set()
    for file, things in sorted(files.items()):
        for desk in (t for t in things if DESK.match(t[0])):
            angle = 2 * math.atan2(desk[6], desk[7])
            if abs(desk[4]) + abs(desk[5]) > 0.02:
                continue
            for flip in (0, math.pi):
                t = -angle + flip
                back = (0, 0, math.sin(t / 2), math.cos(t / 2))
                near = []
                for model, x, y, z, *q in things:
                    dx, dy = x - desk[1], y - desk[2]
                    if model in boxes and abs(dx) < 2 and abs(dy) < 2 and -0.05 < z - desk[3] < 1.4:
                        near.append(Thing(model, (dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t), z - desk[3]), times(back, q), boxes[model]))
                table = next(n for n in near if n.model == desk[0] and math.hypot(*n.at[:2]) < 0.01)
                on = [n for n in near if n is not table and table.low[0] - 0.03 < n.at[0] < table.high[0] + 0.03 and table.low[1] - 0.03 < n.at[1] < table.high[1] + 0.03 and 0.6 < n.low[2] < 1.0 and max(n.high[0] - n.low[0], n.high[1] - n.low[1]) < 1]
                chairs = [n for n in near if 'chair_' in n.model and n.low[2] < 0.1 and table.low[0] - 0.2 < n.at[0] < table.high[0] + 0.2 and 0.4 < abs(n.at[1]) < 1.35]
                worker = [n for n in chairs if 'office' in n.model and n.at[1] < 0]
                visitors = [n for n in chairs if n.at[1] > 0]
                if len(worker) != 1 or len(on) < 4 or any('office' in n.model for n in visitors):
                    continue
                key = tuple(sorted(n.model for n in (*on, *chairs)))
                if key in seen:
                    break
                seen.add(key)
                all_of = [table, *worker, *visitors, *on]
                left, near_edge = min(n.low[0] for n in all_of), min(n.low[1] for n in all_of)
                moved = [Thing(n.model, (n.at[0] - left, n.at[1] - near_edge, n.at[2]), n.turn, boxes[n.model]) for n in all_of]
                out.append(Piece([(0.0, max(n.high[0] for n in moved), [as_list(n) for n in moved])], max(n.high[1] for n in moved), max(n.high[2] for n in moved), 'desk ' + file))
                break
    return out


def shops(lists, kinds=None):
    """Every shop of these kinds, cut to pieces."""
    files, boxes = read(lists)
    out = []
    for file, (kind, things) in sorted(files.items()):
        if kinds and kind not in kinds:
            continue
        shells = [t for t in things if SHELL.match(t[0]) and SHELL.match(t[0])['kind'] == kind]
        loose = [t for t in things if not NOT.search(t[0]) and not WEAPON.search(t[0]) and not SHELL.match(t[0]) and ('counter' in t[0] or not re.match(r'^[a-z]{2}\d\d?[a-z]?_|^[a-z]{2}_[a-z]{3}\d\d_', t[0]))]
        rooms = []
        for name, x, y, z, *turn in shells:
            whole = Thing(name, (x, y, z), turn, boxes[name])
            angle = math.degrees(2 * math.atan2(turn[2], turn[3])) % 90
            if min(angle, 90 - angle) > 1:
                continue
            role = SHELL.match(name)['room'] or 'shop'
            wide, deep = whole.high[0] - whole.low[0], whole.high[1] - whole.low[1]
            walls, counters, islands = cut_room((*whole.low, *whole.high), loose, boxes, kind + ' ' + name)
            rooms.append(Room(role, wide, deep, whole.high[2] - whole.low[2], walls, counters, islands))
        for _, role, box, (x0, y0, x1, y1) in MORE_ROOMS.get(file, ()):
            walls, counters, islands = cut_room(box, [t for t in loose if not (x0 < t[1] < x1 and y0 < t[2] < y1)], boxes, kind + ' ' + file)
            rooms.append(Room(role, box[3] - box[0], box[4] - box[1], box[5] - box[2], walls, counters, islands))
        if rooms:
            out.append(Shop(shells[0][0] if shells else file, kind, rooms))
    return out


def main():
    found = shops(sys.argv[1])
    for kind in KINDS:
        some = [s for s in found if s.kind == kind]
        rooms = [r for s in some for r in s.rooms]
        if some:
            print('%-18s %3d shops, %3d rooms, %4d walls of %.0f m, %3d counters, %4d that stand free; rooms: %s' % (KINDS[kind], len(some), len(rooms), sum(len(r.walls) for r in rooms), sum(w.wide for r in rooms for w in r.walls),
                  sum(len(r.counters) for r in rooms), sum(len(r.islands) for r in rooms), ' '.join(sorted({r.role for r in rooms}))[:150]))


if __name__ == '__main__':
    main()
