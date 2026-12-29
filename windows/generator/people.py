"""python -m windows.generator.people COPIES TABLES RELEASE LISTS ID...: who lives in the homes of `windows/interiors`.

It reads a home's layout, whoever made it, and writes `windows/people/int_ID.json` for the mod (`people.rs`): everybody has a model of
the game, a list of things to do at the furniture there is, by the hour, and ways to walk between them that are clear of the furniture.
"""
import heapq
import json
import math
import random
import re
import sys
from pathlib import Path

import numpy as np

from . import generate                                    # first: it puts the tools on the path
from . import finish, story, styles  # noqa: E402

check = generate.check

HERE = Path(__file__).resolve().parents[1]
CELL, WALKER = 0.1, 0.23
LOW, HIGH = 0.12, 1.8                       # what somebody who walks would bump into
HEAD, BEFORE = 1.95, 0.38                   # and what somebody who stands would have their face in
ANY, NIGHT, DAY, EVENING = (0, 0), (23, 8), (8, 23), (17, 24)
MASK = 0xFFFFFFFFFFFFFFFF
# Who lives in which kind of home: people of the game's own streets there.
WHO = {
    'farm': ['a_f_x_aa_genpopcountryrural_casual_mixed_mid_00', 'a_m_x_aa_genpopcountryrural_casual_mixed_mid_00',
             'a_f_x_aa_genpoprural_mixed_mixed_mid_00', 'a_m_x_aa_genpoprural_mixed_mixed_mid_00'],
    'poor': ['a_f_x_aa_trailerpark_mixed_mixed_low_00', 'a_m_x_aa_trailerpark_mixed_mixed_low_00',
             'a_f_x_aa_genpoppoorrural_mixed_mixed_low_00', 'a_m_x_aa_genpoprural_casual_xxl_low_00'],
    'villa': ['a_f_x_aa_wealthymansion_casual_mixed_mid_00', 'a_f_x_aa_wealthyoldmoney_mixed_mixed_high_00'],
    'suburb': ['a_f_x_aa_localdaywear_casual_mixed_mid_00', 'a_m_x_aa_localdaywear_casual_mixed_mid_00',
               'a_f_x_aa_genpop_casual_mixed_mid_00', 'a_m_x_aa_genpop_casual_mixed_mid_00'],
    'guests': ['a_f_x_aa_tourist_mixed_mixed_mid_00', 'a_m_x_aa_tourist_mixed_mixed_mid_00', 'a_f_o_ca_touristsnowbird_mixed_mixed_mid_00',
               'a_m_o_ca_touristsnowbird_mixed_mixed_mid_00', 'a_f_x_aa_touristdaywear_casual_mixed_mid_00', 'a_m_x_aa_genpop_casual_mixed_mid_00'],
    'seekers': ['a_m_x_aa_newager_mixed_mixed_mid_00', 'a_f_x_aa_entrepreneurbohemian_casual_mixed_mid_00', 'a_f_x_aa_ruralhippie_casual_mixed_low_00', 'a_m_x_aa_entrepreneurbohemian_casual_mixed_mid_00'],
    'squatters': ['a_m_x_aa_homelesseccentric_mixed_mixed_low_00', 'a_f_x_aa_vagrant_mixed_mixed_low_00'],
}
PATIENTS = 'a_f_x_aa_hospitalpatients_mixed_mixed_mid_00', 'a_m_x_aa_hospitalpatients_mixed_mixed_mid_00'
YOGIS, TELLER = ('a_f_x_aa_yoga_sport_mixed_mid_00', 'a_m_x_aa_yoga_sport_mixed_mid_00'), 'a_f_x_aa_newager_mixed_mixed_mid_00'
STAFF = 'a_f_x_aa_genpop_casual_mixed_mid_00', 'a_m_x_aa_genpop_casual_mixed_mid_00'       # who stands at a desk
# Upstream's buildings that are no homes: who is there, how many in all, and at most in one part that one can walk through.
PUBLIC = {'hotel': ('guests', 41, 5), 'motel': ('guests', 9, 1), 'church': ('farm', 6, 6), 'asylum': ('squatters', 2, 2)}


def joaat(name):
    value = 0
    for letter in name.lower().encode():
        value = (value + letter) * 1025 & 0xFFFFFFFF
        value ^= value >> 6
    value = value * 9 & 0xFFFFFFFF
    return (value ^ value >> 11) * 32769 & 0xFFFFFFFF


def model_key(name):
    """The game's 64-bit number of a model: the first half of MurmurHash3 of its name."""
    data, first, second = name.lower().encode(), 0, 0
    one, two = 0x87C37B91114253D5, 0x4CF5AD432745937F

    def turn(x, r):
        return (x << r | x >> 64 - r) & MASK

    def end(x):
        for factor in (0xFF51AFD7ED558CCD, 0xC4CEB9FE1A85EC53):
            x = (x ^ x >> 33) * factor & MASK
        return x ^ x >> 33

    whole = len(data) // 16 * 16
    for at in range(0, whole, 16):
        a, b = int.from_bytes(data[at:at + 8], 'little'), int.from_bytes(data[at + 8:at + 16], 'little')
        first = ((turn(first ^ turn(a * one & MASK, 31) * two & MASK, 27) + second) * 5 + 0x52DCE729) & MASK
        second = ((turn(second ^ turn(b * two & MASK, 33) * one & MASK, 31) + first) * 5 + 0x38495AB5) & MASK
    a, b = int.from_bytes(data[whole:whole + 8], 'little'), int.from_bytes(data[whole + 8:], 'little')
    second = (second ^ turn(b * two & MASK, 33) * one & MASK) ^ len(data)
    first = (first ^ turn(a * one & MASK, 31) * two & MASK) ^ len(data)
    first = (first + second) & MASK
    second = (second + first) & MASK
    return (end(first) + end(second)) & MASK


INNER_DOOR = re.compile(r'mint_door_\d+\w_1m1_')


def is_board(item):
    """Whether it is a painted board of finish.py: in a pack it is a metre for each 1 of its stretch, not as large as the model it is named after."""
    return 'stretch' in item and min(item['stretch']) < 0.08 and item['model'] == finish.PAINTED


class Floor:
    """Where one can walk: a raster of what stands between the shins and the head."""

    def __init__(self, shapes, items, origin, level=0.0):
        self.level = level
        shapes.ready({i['model'] for i in items})
        placed = [(i, t - np.array([0, 0, level])) for i in items if (t := shapes.placed(i, origin)) is not None]
        placed = [(i, t) for i, t in placed if not check.is_floor(i['model']) or abs(t[..., 2].max()) < 0.4]
        floors = [t for i, t in placed if check.is_floor(i['model']) or lies_flat(i['model'], t)]
        self.low = np.min([t[..., :2].min(axis=(0, 1)) for t in floors], axis=0) - 0.2
        high = np.max([t[..., :2].max(axis=(0, 1)) for t in floors], axis=0) + 0.2
        self.size = tuple(np.ceil((high - self.low) / CELL).astype(int))
        self.triangles = {id(i): t for i, t in placed}
        wide, long = self.size
        stands, ground, tall = np.zeros((long, wide), bool), np.zeros((long, wide), bool), np.zeros((long, wide), bool)
        for item, triangles in placed:
            if INNER_DOOR.match(item['model']) or is_board(item):               # one pushes it open; and nobody trips over a skirting board
                continue
            if check.is_floor(item['model']) or lies_flat(item['model'], triangles):
                ground |= check.heights(triangles, self.low, self.size, CELL) > -0.2
                continue
            points = points_over(triangles)
            for raster, high in (stands, HIGH), (tall, HEAD):
                x, y = ((points[(points[:, 2] > LOW) & (points[:, 2] < high), :2] - self.low) / CELL).astype(int).T
                good = (x >= 0) & (x < wide) & (y >= 0) & (y < long)
                raster[y[good], x[good]] = True
        self.stands = stands
        self.free = ground & ~self.around(stands, WALKER)
        self.roomy = self.free & ~self.around(tall, BEFORE)      # where one can stand for a while, also with what hangs on the walls

    @staticmethod
    def around(raster, far):
        reach, near = int(math.ceil(far / CELL)), np.zeros_like(raster)
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                if math.hypot(dx, dy) * CELL <= far + 0.03:
                    near |= shifted(raster, dx, dy)
        return near

    def cell(self, x, y):
        return int((x - self.low[0]) / CELL), int((y - self.low[1]) / CELL)

    def middle(self, cell):
        return self.low[0] + (cell[0] + 0.5) * CELL, self.low[1] + (cell[1] + 0.5) * CELL

    def is_free(self, cell):
        return 0 <= cell[0] < self.size[0] and 0 <= cell[1] < self.size[1] and bool(self.free[cell[1], cell[0]])

    def nearest(self, x, y, most=1.3, within=None):
        """The free place nearest to a point, as a cell."""
        i, k = self.cell(x, y)
        reach = int(most / CELL)
        cells = [(a, b) for a in range(i - reach, i + reach + 1) for b in range(k - reach, k + reach + 1)
                 if self.is_free((a, b)) and (within is None or (a, b) in within)]
        return min(cells, key=lambda c: (c[0] - i) ** 2 + (c[1] - k) ** 2, default=None)

    def region(self, start):
        seen, todo = {start}, [start]
        while todo:
            i, k = todo.pop()
            for c in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
                if c not in seen and self.is_free(c):
                    seen.add(c)
                    todo.append(c)
        return seen

    def in_sight(self, a, b):
        count = int(math.dist(a, b) * 3) + 1
        return all(self.is_free((round(a[0] + (b[0] - a[0]) * t / count), round(a[1] + (b[1] - a[1]) * t / count))) for t in range(count + 1))

    def way(self, a, b):
        """The cells where one turns, from `a` to `b`."""
        best, before, todo = {a: 0.0}, {}, [(math.dist(a, b), a)]
        while todo:
            _, at = heapq.heappop(todo)
            if at == b:
                break
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    c = at[0] + dx, at[1] + dy
                    if c == at or not self.is_free(c) or not (self.is_free((c[0], at[1])) and self.is_free((at[0], c[1]))):
                        continue
                    length = best[at] + math.hypot(dx, dy)
                    if length < best.get(c, math.inf) - 1e-9:
                        best[c], before[c] = length, at
                        heapq.heappush(todo, (length + math.dist(c, b), c))
        else:
            return None
        steps = [b]
        while steps[-1] != a:
            steps.append(before[steps[-1]])
        out, at = [a], len(steps) - 1
        while at > 0:
            to = next(k for k in range(at) if k == at - 1 or self.in_sight(steps[at], steps[k]))
            out.append(steps[to])
            at = to
        return out


def lies_flat(model, triangles):
    """Whether a piece of wall is laid down as a floor, as in the hotel."""
    points = triangles.reshape(-1, 3)
    low, high = points.min(axis=0), points.max(axis=0)
    return 'wall_partition' in model and -0.2 < high[2] < 0.12 and high[2] - low[2] < 0.5 and min(high[:2] - low[:2]) > 0.8


def points_over(triangles):
    """Points over the triangles that somebody could bump into, close enough that no cell between two of them is missed."""
    if len(triangles) == 4 and len(np.unique(triangles[..., 2].round(3))) == 2:       # only its box is known, and of that the top and the bottom: it has sides too
        low, high = triangles[..., 2].min(), triangles[..., 2].max()
        levels = [z for z in np.arange(low, high + 0.3, 0.3).clip(low, high) if LOW < z < HEAD]
        return np.concatenate([np.zeros((0, 3))] + [spread(np.concatenate((triangles[..., :2], np.full((4, 3, 1), z)), axis=-1)) for z in levels])
    return spread(triangles)


def spread(triangles):
    triangles = triangles[(triangles[..., 2].max(axis=1) > LOW) & (triangles[..., 2].min(axis=1) < HEAD)]
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    counts = (np.max([np.abs(b - a).max(axis=1), np.abs(c - a).max(axis=1), np.abs(c - b).max(axis=1)], axis=0) / (CELL * 0.6)).astype(int) + 2
    out = [np.zeros((0, 3))]
    for count in np.unique(counts):
        u, v = np.meshgrid(np.linspace(0, 1, count), np.linspace(0, 1, count))
        keep = u + v <= 1 + 1e-9
        u, v = u[keep][None, :, None], v[keep][None, :, None]
        of = counts == count
        out.append((a[of][:, None] + u * (b - a)[of][:, None] + v * (c - a)[of][:, None]).reshape(-1, 3))
    return np.concatenate(out)


def shifted(a, dx, dy):
    out = np.zeros_like(a)
    long, wide = a.shape
    out[max(dy, 0):long + min(dy, 0), max(dx, 0):wide + min(dx, 0)] = a[max(-dy, 0):long + min(-dy, 0), max(-dx, 0):wide + min(-dx, 0)]
    return out


def facing(item):
    """The direction of a piece's front, for a person: 0 is north, and it goes on over the west. Pieces are made with the front south."""
    x, y, z, w = item['rotation']
    back = item['model'] in styles.FARM['backwards']
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)) + (0 if back else math.pi)


def turned(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


IN_SOFA, IN_CHAIR = 0.30, 0.34                           # metres behind the front edge that one sits


def things(floor, items, origin):
    """What can be done at every piece: (kind, scenarios with their hours, place, direction)."""
    out = []
    tv = any(re.search(r'_am_tv_\d', i['model']) for i in items)
    for item in items:
        name = re.sub(r'^(prop_am|mint|prefab_am)_', '', item['model'])
        x, y, z = (a - b for a, b in zip(item['position'], origin))
        z -= floor.level
        if not -0.15 < z < 0.6:
            continue
        front = facing(item)
        ahead, left = (-math.sin(front), math.cos(front)), (-math.cos(front), -math.sin(front))

        def at(forward, aside=0.0, up=0.0):
            return x + ahead[0] * forward + left[0] * aside, y + ahead[1] * forward + left[1] * aside, z + up

        def seat(usual, forward, aside=0.0):
            triangles = floor.triangles.get(id(item))
            spot = at(forward, aside)
            if triangles is None or len(triangles) <= 4:            # only its box is known
                return usual
            top = check.heights(triangles, np.array(spot[:2]) - 0.1, (4, 4), 0.05)
            top = float(np.median(top[np.isfinite(top)])) - z if np.isfinite(top).any() else usual
            return top if abs(top - usual) < 0.2 else usual

        if re.match(r'(sofa_(\d+\w_1s|foam)|chair_arm_\d)', name):
            deep = -front_edge(floor, item, origin, ahead) - IN_CHAIR
            out.append(('sit', [('sit_armchair_bored', DAY), ('sit_armchair_drink', EVENING), ('sit_armchair_filenails', DAY)], at(deep, 0, seat(0.44, deep)), front))
        elif re.match(r'sofa_(\d|bamboo)', name):
            small = name.endswith('_2s')
            aside = 0.32 if small else 0.62
            deep = -front_edge(floor, item, origin, ahead) - IN_SOFA           # the zero of one sofa is at its back, that of another in its middle
            up = seat(0.46, deep, aside)
            for part, where in (('left', aside), ('right', -aside)):
                does = [(f'sit_sofa_{part}side_drink', EVENING), (f'sit_sofa_{part}side_bored', DAY), (f'sit_sofa_{part}side', DAY)]
                if part == 'right' and tv:
                    does.insert(0, ('sit_sofa_rightside_watchtv', ANY))
                out.append(('sit', does, at(deep, where, up), front))
            if not small:
                out.append(('sit', [('sit_sofa_middle_watchtv', ANY)] if tv else [('sit_sofa_middle', DAY)], at(deep, 0, up), front))
        elif re.match(r'chair_wood_\d', name):
            out.append(('table', [('sit_chair_attable_eat_handheldfood', (7, 21)), ('sit_chair_attable_read_book', DAY),
                                  ('sit_chair_attable_drink', DAY), ('sit_chair_attable_cellphone', DAY)], at(-0.04, 0, 0.44), front))
        elif re.match(r'(furnset02_)?bed_(twin|double|queen|king|single)', name):
            wide = 0.0 if 'twin' in name or 'single' in name else 0.42
            for aside in {wide, -wide}:
                out.append(('bed', [('lying_ground_sleep_pillow', NIGHT)], at(0.96, aside, 0.61), front))
            out.append(('rest', [('sit_bed_watchtv', DAY)], at(0.56, wide, 0.61), front))
        elif re.match(r'homeless_bed_0[123]|rub_mattress', name):                             # lies along the wall
            out.append(('bed', [('lying_ground_sleep_pillow', NIGHT)], at(0.0, 0.0, 0.2), front + math.pi / 2))
        elif re.match(r'rubbish_mattress_', name):
            out.append(('bed', [('lying_ground_sleep_pillow', NIGHT)], at(0.0, 0.0, 0.21), front))
        elif re.match(r'rub_sofa_0', name):
            out += [('sit', [('sit_sofa_leftside_bored', DAY), ('sit_sofa_leftside_drink', EVENING)], at(0.1, 0.5, 0.44), front), ('sit', [('sit_sofa_rightside_drink', EVENING), ('sit_sofa_rightside_bored', DAY)], at(0.1, -0.5, 0.44), front)]
        elif re.match(r'bench_pew_', name):
            for aside in (-0.6, 0.0, 0.6):
                out.append(('pew', [('sit_bench_bored', DAY), ('sit_bench_interested_left', DAY), ('sit_bench_interested_right', DAY)], at(0.05, aside, 0.45), front))
        elif re.match(r'lectern_', name):
            out.append(('desk', [('stand_read_magazine', DAY)], at(-0.6), front))
        elif re.match(r'reception_desk_', name):
            out.append(('desk', [('stand_clipboard_inventory', ANY)], at(-1.0, 0.8), front))
        elif re.match(r'chair_office_', name) and not any('reception_desk_' in i['model'] and math.dist(i['position'], item['position']) < 1.8 for i in items):
            out.append(('table', [('sit_chair_atdesk_computer', (7, 23))], at(0.0, 0.0, 0.46), front))
        elif re.match(r'(sink_unit|kitchen_units|office_kitchen|kitchen_01)', name):
            reach = max(-front_edge(floor, item, origin, ahead), 0.5)
            out.append(('stand', [('prop_sink_wash_hands', ANY)], at(reach + 0.2), front + math.pi))
        elif re.match(r'cooker_\d', name):
            reach = max(-front_edge(floor, item, origin, ahead), 0.5)
            out.append(('stand', [('stand_clean_counter', DAY)], at(reach + 0.25), front + math.pi))
    return out


def front_edge(floor, item, origin, ahead):
    """How far a piece comes forward of its own place, below zero."""
    triangles = floor.triangles.get(id(item))
    if triangles is None:
        return -0.6
    place = np.array(item['position'][:2]) - origin[:2]
    return -float(((triangles[..., :2] - place) @ np.array(ahead)).max())


def doors_of(layout, level):
    """Where the doors of a storey are, and how far from them nobody should stay standing: an outer door has to swing in."""
    ox, oy, oz = layout['origin']
    outer = [([(a + b) / 2 for a, b in zip(o['low'], o['high'])], o['low'][2], 1.9) for o in layout.get('openings', []) if not o.get('window')]
    inner = [(i['position'], i['position'][2], 1.1) for i in layout['items'] if 'doorframe' in i['model']]
    return [(place[0] - ox, place[1] - oy, clear) for place, foot, clear in outer + inner if abs(foot - oz - level) < 1.0]


def on_the_floor(floor, region, rng, doors=()):
    """Open floor to sweep, or to stand and read: far from what stands about, from one another and from the doors."""
    open_floor = floor.free.copy()
    for step in (3, 4):
        for dx, dy in ((step, 0), (-step, 0), (0, step), (0, -step)):
            open_floor &= shifted(floor.free, dx, dy)
    cells = [c for c in region if open_floor[c[1], c[0]] and all(math.dist(floor.middle(c), door[:2]) > door[2] for door in doors)]
    out = []
    while cells and len(out) < 4:
        cell = rng.choice(cells)
        out.append(cell)
        cells = [c for c in cells if math.dist(c, cell) * CELL > 2.5]
    return out


def levels(items, origin):
    """The heights of the storeys, the lowest first."""
    heights = sorted(round(i['position'][2] - origin[2], 1) for i in items if check.is_floor(i['model']))
    out = []
    for height in heights:
        if not out or height - out[-1] > 2.0:
            out.append(height)
    return [float(np.median([h for h in heights if abs(h - level) < 0.5])) for level in out]


def spots_of(shapes, layout, origin, level, rng):
    """What can be done on one storey: (kind, scenarios, place, direction, where one stands), how many sleep there, and its floor."""
    items = layout['items']
    floor = Floor(shapes, items, origin, level)
    found = things(floor, items, origin)
    starts = [c for _, _, place, _ in found if (c := floor.nearest(*place[:2]))]
    sleepers = sum(kind == 'bed' for kind, *_ in found)
    if not starts:
        return [], sleepers, floor
    region = max((floor.region(c) for c in dict.fromkeys(starts)), key=len)
    spots = []
    for kind, does, place, front in found:
        stand = floor.nearest(*place[:2], within=region)
        if stand and (kind != 'stand' or math.dist(floor.middle(stand), place[:2]) < 0.35):
            spots.append((kind, does, place, front, stand))
    tidy = (layout.get('household') or {}).get('state', 0) == 0
    for number, cell in enumerate(on_the_floor(floor, region, rng, doors_of(layout, level))):
        x, y = floor.middle(cell)
        sweep = [('stand_sweep_withpushbroom', (8, 20))] if tidy and number == 0 else []         # one place per storey, and nobody sweeps in a neglected home
        spots.append(('floor', [*sweep, ('stand_read_magazine', DAY), ('stand_drink_cellphone', DAY)], (x, y, 0.0), rng.uniform(-3.1, 3.1), cell))
    return spots, sleepers, floor


def over_stairs(shapes, items, origin, low, high):
    """[[(x, y, z), ...]] of the stairs between two storeys: where one walks over each, from the lowest step to the highest."""
    out = []
    for item in items:
        if '_stairs_' not in item['model'] or (triangles := shapes.placed(item, origin)) is None:
            continue
        across = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        steps = triangles[(across[:, 2] > 0.95 * np.linalg.norm(across, axis=1)) & (np.linalg.norm(across, axis=1) > 0.02)]
        if not len(steps) or not low - 0.3 < steps[..., 2].min() < low + 0.6 or steps[..., 2].max() < high - 0.6:
            continue
        # Its steps are those that are as wide as the most of them: nothing else that lies flat, such as the top of a banister.
        treads = {}
        for step in steps:
            treads.setdefault(round(float(step[..., 2].mean()), 2), []).append(step)
        ends = {z: (np.min(t, axis=(0, 1)), np.max(t, axis=(0, 1))) for z, t in treads.items() if low + 0.05 < z < high + 0.1}
        wide = {z: max(b[0] - a[0], b[1] - a[1]) for z, (a, b) in ends.items()}
        usual = np.median(list(wide.values()))
        line = [(float(a[0] + b[0]) / 2, float(a[1] + b[1]) / 2, z) for z, (a, b) in sorted(ends.items()) if wide[z] > 0.7 * usual]
        if len(line) > 5:
            out.append(line)
    return out


def life(shapes, layout, look, rng, most=3):
    """The mod's file for one home."""
    household = story.HOUSEHOLDS.get(layout.get('household', {}).get('kind'))
    items, origin = layout['items'], np.array(layout['origin'], dtype=float)
    turn = math.radians(layout.get('heading', 0))

    def world(x, y, z):
        return [round(float(v), 3) for v in (origin[0] + x * math.cos(turn) - y * math.sin(turn), origin[1] + x * math.sin(turn) + y * math.cos(turn), origin[2] + z)]

    places, links, spots, sleepers, middles = {}, set(), [], 0, []

    def number(level, cell, floor):
        return places.setdefault((level, cell), (len(places), world(*floor.middle(cell), level + 1.0)))[0]

    before = None
    apart = [(np.array(room['low']) - origin - 0.2, np.array(room['high']) - origin + 0.2) for room in layout['rooms'][1:] if not joined(layout, room)]           # a garage has no way in
    items = [i for i in items if not any((low <= at).all() and (at <= high).all() for low, high in apart for at in [np.array(i['position']) - origin])]
    layout = {**layout, 'items': items}
    for level in levels(items, origin):
        here, count, floor = spots_of(shapes, layout, origin, level, rng)
        sleepers += count
        stands = list(dict.fromkeys(s[4] for s in here))
        for a, one in enumerate(stands):
            for other in stands[a + 1:]:
                way = floor.way(one, other)
                links |= {tuple(sorted((number(level, p, floor), number(level, q, floor)))) for p, q in zip(way, way[1:])}
        for kind, does, (x, y, z), front, stand in here:
            spots.append((kind, does, (x, y, z + level), front, number(level, stand, floor)))
        middles += [world(*floor.middle(c), level + 1.0) for c in stands]
        # From the last place before the stairs to the first one after them.
        for line in over_stairs(shapes, items, origin, before[0], level) if before and stands and before[2] else ():
            ends = []
            for (storey, there, known), near, back in (before, line[0], line[1]), ((level, floor, stands), line[-1], line[-2]):
                ahead = np.subtract(near[:2], back[:2])
                foot = np.add(near[:2], 0.45 * ahead / max(0.01, np.linalg.norm(ahead)))
                region = there.region(known[0])
                cell = there.nearest(*foot, most=0.9, within=region)
                if cell is None:
                    break
                way = min((w for k in known if (w := there.way(cell, k))), key=len, default=None)
                if way is None:
                    break
                links |= {tuple(sorted((number(storey, p, there), number(storey, q, there)))) for p, q in zip(way, way[1:])}
                ends.append(number(storey, cell, there))
            if len(ends) == 2:
                between = [places.setdefault(('stairs', x, y, z), (len(places), world(x, y, z + 1.0)))[0] for x, y, z in line[1:-1:3]]
                chain = [ends[0], *between, ends[1]]
                links |= {tuple(sorted(pair)) for pair in zip(chain, chain[1:])}
        before = level, floor, stands
    if not spots:
        return None
    beds = [s for s in spots if s[0] == 'bed']
    people = []
    if household:                                        # one of each: he, she, a friend; somebody who lives alone is alone
        models, most = [rng.choice(some) for some in household.people], len(household.people)
        sleepers = max(sleepers, most)
    else:
        models = list(WHO[look])
    seconds = {'sit': (70, 200), 'table': (60, 150), 'rest': (90, 240), 'bed': (600, 1200), 'stand': (15, 35), 'floor': (30, 80)}
    for who in range(min(max(sleepers, 1), most)):
        does = []
        order = [s for s in spots if s[0] != 'bed']
        rng.shuffle(order)
        # What is done upstairs comes in one go: nobody runs up and down all day.
        order.sort(key=lambda s: s[2][2] > 1.5)
        mine = [beds[who]] if who < len(beds) else []
        for kind, scenarios, place, front, stand in mine + order:
            scenario, hours = scenarios[(who + len(does)) % len(scenarios)]
            if hours == ANY and beds and kind != 'bed':
                hours = DAY
            does.append({'name': scenario, 'scenario': f'0x{joaat(scenario):08x}', 'at': world(*place), 'heading': round(turned(front + turn), 4),
                         'seconds': list(seconds[kind]), 'hours': [h % 24 for h in hours], 'stand': stand})
        model = models[who % len(models)]
        people.append({'name': model, 'model': f'0x{model_key(model):016x}', 'does': does})
    middle = [round(float(v), 3) for v in np.mean(middles, axis=0)]
    return {'middle': middle, 'places': [place for _, place in places.values()], 'links': sorted(map(list, links)), 'people': people}


def visitors(shapes, layout, name, rng):
    """The same for a building that is no home: people in many parts of it, that one cannot always walk between."""
    look, most, together = PUBLIC[name]
    items, origin = layout['items'], np.array(layout['origin'], dtype=float)
    turn = math.radians(layout.get('heading', 0))

    def world(x, y, z):
        return [round(float(v), 3) for v in (origin[0] + x * math.cos(turn) - y * math.sin(turn), origin[1] + x * math.sin(turn) + y * math.cos(turn), origin[2] + z)]

    parts = []
    for level in levels(items, origin):
        floor = Floor(shapes, items, origin, level)
        of, regions = {}, {}
        for spot in things(floor, items, origin):
            cell = floor.nearest(*spot[2][:2])
            if not cell:
                continue
            if cell not in of:
                region = floor.region(cell)
                of.update(dict.fromkeys(region, cell))
                regions[cell] = region, []
            regions[of[cell]][1].append((*spot, cell))
        for region, found in regions.values():
            if len(region) * CELL * CELL > 3:
                parts.append((level, floor, region, found))
    # What one enters first is full; of the rest some, all over the building, and rather a room than a bathroom.
    parts.sort(key=lambda part: (part[0] > 1.5, -len(part[3])) if part[0] < 1.5 else (True, not any(spot[0] == 'bed' for spot in part[3]), rng.random()))
    places, links, people, models, middles = [], set(), [], WHO[look], []
    seconds = {'sit': (120, 300), 'table': (120, 300), 'rest': (120, 300), 'bed': (600, 1200), 'stand': (15, 35), 'floor': (30, 80), 'pew': (150, 400), 'desk': (120, 300)}
    for level, floor, region, found in parts:
        # The mod has only those on the floors near the player.
        count = min(together if level < 1.5 else 3, most - len(people), max(1, len(found) // 2))
        if count <= 0:
            break
        spots = list(found)
        for cell in on_the_floor(floor, region, rng, doors_of(layout, level)):
            spots.append(('floor', [('stand_drink_cellphone', DAY), ('stand_read_magazine', DAY)], (*floor.middle(cell), 0.0), rng.uniform(-3.1, 3.1), cell))
        rng.shuffle(spots)
        spots = [s for s in spots if s[0] == 'desk'] + [s for s in spots if s[0] == 'bed'][:count] + [s for s in spots if s[0] not in ('bed', 'desk')][:14]
        number = {cell: len(places) + at for at, cell in enumerate(dict.fromkeys(s[4] for s in spots))}
        places += [world(*floor.middle(cell), level + 1.0) for cell in number]
        stands = sorted(number)
        # To those nearby, and along all of them, so that one gets everywhere.
        pairs = {tuple(sorted((one, other))) for one in stands for other in sorted(stands, key=lambda c: math.dist(c, one))[1:5]} | set(zip(stands, stands[1:]))
        for one, other in sorted(pairs):
            way = floor.way(one, other)
            if way is None:
                continue
            for cell in way:
                if cell not in number:
                    number[cell] = len(places)
                    places.append(world(*floor.middle(cell), level + 1.0))
            links |= {tuple(sorted((number[p], number[q]))) for p, q in zip(way, way[1:])}
        beds, desks = ([s for s in spots if s[0] == kind] for kind in ('bed', 'desk'))
        others = [s for s in spots if s[0] not in ('bed', 'desk')]
        for who in range(count):
            does = []
            # Somebody at a desk stays there.
            mine = [desks[who]] if who < len(desks) else ([beds[who]] if who < len(beds) else []) + rng.sample(others, len(others))
            for kind, scenarios, (x, y, z), front, stand in mine:
                scenario, hours = scenarios[(who + len(does)) % len(scenarios)]
                if hours == ANY and beds and kind != 'bed':
                    hours = DAY
                does.append({'name': scenario, 'scenario': f'0x{joaat(scenario):08x}', 'at': world(x, y, z + level), 'heading': round(turned(front + turn), 4),
                             'seconds': list(seconds[kind]), 'hours': [h % 24 for h in hours], 'stand': number[stand]})
            model = STAFF[len(people) % 2] if who < len(desks) else models[len(people) % len(models)]
            people.append({'name': model, 'model': f'0x{model_key(model):016x}', 'does': does})
        middles.append(world(*np.mean([floor.middle(c) for c in number], axis=0), level + 1.0))
    if not people:
        return None
    middle = [round(float(v), 3) for v in np.mean(middles, axis=0)]
    return {'middle': middle, 'places': places, 'links': sorted(map(list, links)), 'people': people}


BROWSE = [('stand_browse_medshelf', ANY), ('stand_browse_lowshelf', ANY), ('stand_browse_armscrossed', ANY), ('stand_browse_medshelf', ANY)]
AT_BAR = ['sit_barstool_atbar_drink', 'sit_barstool_atbar_interested_left_drink', 'sit_barstool_atbar_cellphone', 'sit_barstool_atbar_interested_right_drink', 'sit_barstool_atbar_waiting']


def before_doors(floor, start, frames):
    """The floor one reaches from the front door without going through a door inside: where customers come, and not the office or the store room."""
    outer = [at for item, at in frames if item.get('outside')]
    inner = [at for item, at in frames if not item.get('outside') and all(math.dist(at[:2], other[:2]) > 0.5 for other in outer)]
    shut = {cell for at in inner for a in range(-8, 9) for b in range(-8, 9)
            if math.dist(floor.middle(cell := (floor.cell(*at[:2])[0] + a, floor.cell(*at[:2])[1] + b)), at[:2]) < 0.55}
    seen, todo = {start}, [start]
    while todo:
        i, k = todo.pop()
        for cell in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
            if cell not in seen and cell not in shut and floor.is_free(cell):
                seen.add(cell)
                todo.append(cell)
    return seen


def customers(shapes, layout, name, rng):
    """The same for a shop: somebody at the till, and people who look at what there is, or drink at the bar."""
    items, origin = layout['items'], np.array(layout['origin'], dtype=float)
    turn, floor = math.radians(layout.get('heading', 0)), Floor(shapes, layout['items'], np.array(layout['origin'], dtype=float))

    def world(x, y, z):
        return [round(float(v), 3) for v in (origin[0] + x * math.cos(turn) - y * math.sin(turn), origin[1] + x * math.sin(turn) + y * math.cos(turn), origin[2] + z)]

    def towards(a, b):
        return math.atan2(-(b[0] - a[0]), b[1] - a[1])

    def act(scenario, place, front, seconds, stand, hours=ANY):
        return {'name': scenario, 'scenario': f'0x{joaat(scenario):08x}', 'at': world(*place), 'heading': round(turned(front + turn), 4), 'seconds': list(seconds), 'hours': [h % 24 for h in hours], 'stand': stand}

    def places_of(pattern):
        return [(item, [a - b for a, b in zip(item['position'], origin)]) for item in items if re.search(pattern, item['model'])]
    door = next(o for o in layout['openings'] if not o.get('window'))
    way_in = [(a + b) / 2 - c for a, b, c in zip(door['low'], door['high'], origin)]
    start = floor.nearest(*way_in[:2], most=1.8)
    if start is None:
        return None
    region = floor.region(start)
    number, places, links, people = {}, [], set(), []

    def place_of(cell):
        if cell not in number:
            number[cell] = len(places)
            places.append(world(*floor.middle(cell), 1.0))
        return number[cell]
    # Behind the till: the free floor near it that is furthest to walk to from the door, or cannot be walked to at all.
    steps, todo = {start: 0}, [start]
    for cell in todo:
        for other in ((cell[0] + 1, cell[1]), (cell[0] - 1, cell[1]), (cell[0], cell[1] + 1), (cell[0], cell[1] - 1)):
            if other in region and other not in steps:
                steps[other] = steps[cell] + 1
                todo.append(other)
    is_bar, staff, seat = bool(places_of(r'mint_bar_01')), None, None
    tills = places_of(r'_till_\d') or places_of(r'counter_(retail|conv|drinks|barber)|gun_counter|reception_desk')
    if tills:
        item, at = min(tills, key=lambda one: steps.get(floor.nearest(*one[1][:2], most=1.5), 9e9))
        till = at
        i, k = floor.cell(*at[:2])
        near = [(a, b) for a in range(i - 13, i + 14) for b in range(k - 13, k + 14) if floor.is_free((a, b)) and math.dist((a, b), (i, k)) < 13]
        if item['model'] == 'prop_am_till_01a':                  # its keys are on the side of who works there
            q = item['rotation']
            way = math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))
            keys = [c for c in near if (floor.middle(c)[0] - at[0]) * math.sin(way) - (floor.middle(c)[1] - at[1]) * math.cos(way) > 0.2]
            near = keys or near
        if near:
            staff = max(near, key=lambda c: (steps.get(c, 9e3) - 9 * math.dist(c, (i, k)) / 2, c))
            x, y = floor.middle(staff)
            does = ['stand_clean_glass', 'stand_clean_bar', 'stand_counter_shopkeeper'] if is_bar else ['stand_counter_shopkeeper']
            model = STAFF[rng.randrange(2)]
            seat = next((one for one in places_of(r'chair_office_') if math.dist(one[1][:2], at[:2]) < 1.7), None)
            if seat is None:                             # else who works there sits, and nobody stands beside them
                people.append({'name': model, 'model': f'0x{model_key(model):016x}', 'does': [act(one, (x, y, 0.0), towards((x, y), at), (60, 180), place_of(staff)) for one in does]})
    spots = []
    if is_bar:
        bars = [at for _, at in places_of(r'mint_bar_01')]
        for item, at in places_of(r'chair_stool_(04|06)a'):
            spots.append((rng.choice(AT_BAR).replace('barstool_', 'barstool_withback_'), (at[0], at[1], at[2] + 0.77), towards(at, min(bars, key=lambda b: math.dist(b[:2], at[:2]))), (120, 400)))
        spots = rng.sample(spots, len(spots))[:max(2, len(spots) // 2)]
        benches = []
        for item, at in places_of(r'ffl_tables_04'):
            q = item['rotation']
            a = math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))
            for side in (-1, 1):
                seat = at[0] + 0.72 * side * math.cos(a), at[1] + 0.72 * side * math.sin(a)
                benches.append((rng.choice(('sit_chair_attable_drink', 'sit_chair_attable_cellphone')), (*seat, at[2] + 0.45), towards(seat, at), (120, 400)))
        spots += rng.sample(benches, min(3, len(benches)))
        # A restaurant with a bar: they eat at its tables, and somebody at the door knows which is free.
        tables = [at for _, at in places_of(r'table_dining_')]
        chairs = [at for _, at in places_of(r'chair_wood_\d')] if tables else []
        for at in rng.sample(chairs, len(chairs))[:min(11, math.ceil(0.4 * len(chairs)))]:
            table = min(tables, key=lambda b: math.dist(b[:2], at[:2]))
            spots.append((rng.choice(('sit_chair_attable_drink', 'sit_chair_attable_drink', 'sit_chair_attable_cellphone')), (at[0], at[1], at[2] + 0.46), towards(at, table), (120, 400)))
        for item, at in places_of(r'lectern_') if tables else ():
            q = item['rotation']
            a = math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))
            behind = at[0] - 0.62 * math.sin(a), at[1] + 0.62 * math.cos(a)
            spots.append(('stand_read_magazine', (*behind, 0.0), towards(behind, at), (200, 600), STAFF[1]))
    else:
        # Who works at a desk, who sits in the barber's chair, who waits.
        def on(item, at, usual, forward):
            q, triangles = item['rotation'], floor.triangles.get(id(item))
            a = math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))
            x, y, up = at[0] + forward * math.sin(a), at[1] - forward * math.cos(a), usual
            if triangles is not None and len(triangles) > 4:
                top = check.heights(triangles, np.array([x, y]) - 0.1, (4, 4), 0.05)
                top = float(np.median(top[np.isfinite(top)])) - at[2] if np.isfinite(top).any() else usual
                up = top if abs(top - usual) < 0.2 else usual
            return (x, y, at[2] + up), turned(a + math.pi)
        screens = [at for _, at in places_of(r'monitor_lcd|computer|pc_keyboard')]

        def at_screen(at, else_):                        # who has a computer before them needs no laptop on their knees (sit_officechair_atdesk_computer never works)
            return 'sit_officechair_atdesk_cellphone' if 'office' in else_ and any(math.dist(at[:2], one[:2]) < 1.3 for one in screens) else else_
        talk = places_of(r'lectern_')                    # somebody speaks, and the others listen
        for item, at in talk:
            (x, y, _), front = on(item, at, 0.0, -0.62)
            spots.append(('stand_read_magazine', (x, y, at[2]), front, (200, 600), STAFF[0]))
        for pattern, usual, forward, does, share, most in (
                (r'chair_(fold|plastic)_\d', 0.45, 0.05, ('sit_chair_bored', 'sit_chair_drink', 'sit_chair_cellphone', 'sit_chair_noback') if talk else ('sit_chair_bored', 'sit_chair_drink'), 0.4, 10 if talk else 3),
                (r'chair_office_', 0.46, 0.0, ('sit_officechair_atdesk_laptop', 'sit_officechair_atdesk_laptop', 'sit_officechair_atdesk_cellphone'), 0.7, 3),
                (r'chair_(barber|hair)_\d', 0.55, 0.05, ('sit_chair_read_magazine', 'sit_chair_cellphone', 'sit_chair_bored'), 0.6, 3),
                (r'chair_(waiting|metal|modern|dining|wood)_\d', 0.45, 0.05, ('sit_chair_cellphone', 'sit_chair_read_magazine', 'sit_chair_bored', 'sit_chair_drink'), 0.3, 3)):
            some = [(item, at) for item, at in places_of(pattern) if at[2] < 0.15]
            for item, at in rng.sample(some, len(some))[:min(most, math.ceil(share * len(some)))]:
                if seat is None or item is not seat[0]:
                    spots.append((at_screen(at, rng.choice(does)), *on(item, at, usual, forward), (120, 400), *((STAFF[len(spots) % 2],) if 'office' in pattern else ())))
        if seat:
            spots.append((at_screen(seat[1], 'sit_officechair_atdesk_cellphone'), *on(*seat, 0.46, 0.0), (120, 400), STAFF[1]))
        # Forms to fill in before one is treated; a patient on every bed but that of the surgeon, and somebody who treats them.
        beds = places_of(r'table_massage|bed_medical_01b')
        if beds:
            spots = [('sit_chair_clipboard_fillout', *one[1:]) if k % 2 and 'office' not in one[0] else one for k, one in enumerate(spots)]
        for k, (item, at) in enumerate(beds):
            (x, y, up), front = on(item, at, 0.86, 0.0)
            if 'animal clinic' not in layout.get('description', ''):    # nobody lies on the table of a vet
                spots.append(('lying_ground_sleep_pillow', (x, y, up), front, (300, 900), PATIENTS[k % 2]))
            beside = floor.nearest(x + 0.95 * math.cos(front), y + 0.95 * math.sin(front), most=0.8, within=region)
            if beside:
                spots.append(('stand_clipboard_inventory', (*floor.middle(beside), 0.0), towards(floor.middle(beside), (x, y)), (120, 400), STAFF[k % 2]))
        # A fortune teller at the table with cards, and a class on its mats.
        for item, at in places_of(r'chair_arm_12a'):
            if places_of(r'table_spiritual'):
                spots.append(('sit_chair_attable_drink', *on(item, at, 0.46, 0.05), (200, 500), TELLER))
        # In a garage: at the bench, at the engine that hangs beside its car, and under the lift.
        if places_of(r'car_lift_|outboard_rack_0[12]'):
            for pattern, does, forward, most in ((r'workbench_(metal|wood)', 'stand_workbench_clean_carpart', 0.68, 1), (r'engine_hoist', 'stand_inspect', -1.25, 1), (r'tool_trolley_01a', 'stand_clipboard_inventory', 0.95, 1)):
                for k, (item, at) in enumerate(places_of(pattern)[:most]):
                    (x, y, _), front = on(item, at, 0.0, forward)
                    spots.append((does, (x, y, 0.0), towards((x, y), at), (120, 400), STAFF[1 - k % 2]))
        # In a gym: curls on the benches, and on the mats somebody who warms up.
        if places_of(r'gym_rack_|punching_bag_'):
            for k, (item, at) in enumerate(places_of(r'weight_bench_01[bd]')[:3]):
                spots.append((('sit_bench_curls_rightarm', 'sit_bench_curls_leftarm')[k % 2], *on(item, at, 0.45, 0.3), (120, 400)))
            for k, (item, at) in enumerate(places_of(r'gym_mat_01a')[:3]):
                spots.append((('stand_stretch_arms', 'stand_curls_botharmsalternating')[k % 2], (at[0], at[1], at[2] + 0.05), 1.3 * k, (120, 400)))
        mats = places_of(r'yogamat_unrolled')
        for k, (item, at) in enumerate(rng.sample(mats, len(mats))[:max(0, min(8, len(mats) - 2))]):
            q = item['rotation']
            along = math.atan2(2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] ** 2 + q[2] ** 2))
            spots.append((('sit_ground_yoga', 'sit_ground_meditate')[k % 3 == 2], (at[0], at[1], at[2]), turned(along - math.pi / 2), (120, 400), YOGIS[k % 2]))
    # Before the shelves, as one looks at them.
    shelves = [(i, t) for i, t in ((i, floor.triangles.get(id(i))) for i in items) if t is not None and re.search(r'shelf|rack|display|fridge|chiller|produce_stall|gunstore_wall|counter|table_|slat', i['model'])]
    looks, sale = [], before_doors(floor, start, places_of(r'doorframe'))
    roomy = {cell for cell in sale if floor.roomy[cell[1], cell[0]]}
    for item, triangles in shelves:
        low, high = triangles[..., :2].min(axis=(0, 1)), triangles[..., :2].max(axis=(0, 1))
        middle = (low + high) / 2
        cell = floor.nearest(*middle, most=1.3, within=roomy)
        if cell and max(high - low) > 0.5:
            place = floor.middle(cell)
            if staff is not None:                        # not where only who works there comes
                back = np.subtract(floor.middle(staff), till[:2])
                back, there = back / max(0.01, np.linalg.norm(back)), np.subtract(place, till[:2])
                if 0.1 < there @ back < 1.9 and abs(there[0] * back[1] - there[1] * back[0]) < 2.4:
                    continue
            # Straight before it, not past its corner.
            if (low[0] - 0.05 < place[0] < high[0] + 0.05 or low[1] - 0.05 < place[1] < high[1] + 0.05) and math.dist(place, way_in[:2]) > 1.4 and (staff is None or math.dist(cell, staff) * CELL > 1.5):
                looks.append((cell, towards(place, middle), triangles[..., 2].max()))
    rng.shuffle(looks)
    apart = []
    for one in looks:
        if all(math.dist(one[0], other[0]) * CELL > 1.3 for other in apart):
            apart.append(one)
    models, area = WHO['seekers'] if places_of(r'table_spiritual') else WHO['guests'] + WHO['suburb'], len(region) * CELL * CELL
    models = list(models)
    rng.shuffle(models)
    for scenario, place, front, seconds, *who in spots:      # these stay where they are
        cell = floor.nearest(*place[:2], within=region)
        if cell:
            model = who[0] if who else models[len(people) % len(models)]
            people.append({'name': model, 'model': f'0x{model_key(model):016x}', 'does': [act(scenario, place, front, seconds, place_of(cell))]})
    count = min(1 if is_bar else 4, max(1, int(area / 11)), len(apart) // 3)
    walked = apart[:count * 4 if count else 0]
    for who in range(count):
        does = []
        for cell, front, high in walked[who::count] + walked[:0]:
            scenario = 'stand_browse_armscrossed' if is_bar else 'stand_counter_browse_glasscase' if high < 1.25 and rng.random() < 0.5 else rng.choice(BROWSE)[0]
            does.append(act(scenario, (*floor.middle(cell), 0.0), front, (20, 60), place_of(cell)))
        if does:
            model = models[len(people) % len(models)]
            people.append({'name': model, 'model': f'0x{model_key(model):016x}', 'does': does})
    stands = [one[0] for one in walked]
    for a, one in enumerate(stands):
        for other in stands[a + 1:]:
            way = floor.way(one, other)
            links |= {tuple(sorted((place_of(p), place_of(q)))) for p, q in zip(way or [], (way or [])[1:])}
    if not people:
        return None
    return {'middle': [round(float(v), 3) for v in np.mean(places, axis=0)], 'places': places, 'links': sorted(map(list, links)), 'people': people}


def in_a_row(shapes, layout, name, rng):
    """The people of shops side by side that share one interior: each unit gets its own, as if it were alone."""
    origin, whole = np.array(layout['origin'], dtype=float), {'middle': [], 'places': [], 'links': [], 'people': []}
    floor, doors = Floor(shapes, layout['items'], origin), [o for o in layout['openings'] if not o.get('window')]
    for door in doors:
        start = floor.nearest(*((np.array(door['low']) + door['high']) / 2 - origin)[:2], most=1.8)
        if start is None:
            continue
        cells = np.array(sorted(floor.region(start)))
        (x0, y0), (x1, y1) = floor.middle(cells.min(axis=0)), floor.middle(cells.max(axis=0))
        # What stands against its walls belongs to it; a wall between two units to both.
        near = [i for i in layout['items'] if x0 - 0.75 < i['position'][0] - origin[0] < x1 + 0.75 and y0 - 0.75 < i['position'][1] - origin[1] < y1 + 0.75 or check.is_floor(i['model']) or 'wall' in i['model']]
        made = customers(shapes, {**layout, 'items': near, 'openings': [door]}, name, rng)
        if made:
            before = len(whole['places'])
            for person in made['people']:
                for act in person['does']:
                    act['stand'] += before
            whole['places'] += made['places']
            whole['links'] += [[a + before, b + before] for a, b in made['links']]
            whole['people'] += made['people']
    if not whole['people']:
        return None
    whole['middle'] = [round(float(v), 3) for v in np.mean(whole['places'], axis=0)]
    return whole


INSIDE, OUTSIDE = 0.75, 1.5                              # metres from the middle of an outer door


def joined(layout, room):
    """Whether one walks into a room from another one, as into the part that sticks out of a house; not a garage with a door of its own."""
    return any('to' in opening and layout['rooms'][opening['to']] is room for opening in layout['openings'])


def ways_out(made, shapes, layout):
    """Adds for each outer door of the ground floor where one runs to when something happens: [the place inside before it, a point outside]. The game does not
    know our rooms: who flees on its own runs straight on, against a wall."""
    origin, turn = np.array(layout['origin'], dtype=float), math.radians(layout.get('heading', 0))
    apart = [(np.array(room['low']) - origin - 0.2, np.array(room['high']) - origin + 0.2) for room in layout['rooms'][1:] if 'low' in room and not joined(layout, room)]
    items = [i for i in layout['items'] if not i.get('outside') and not any((low <= at).all() and (at <= high).all() for low, high in apart for at in [np.array(i['position']) - origin])]
    floor = Floor(shapes, items, origin)
    back = lambda place: ((place[0] - origin[0]) * math.cos(turn) + (place[1] - origin[1]) * math.sin(turn), (place[1] - origin[1]) * math.cos(turn) - (place[0] - origin[0]) * math.sin(turn))
    world = lambda x, y: [round(float(v), 3) for v in (origin[0] + x * math.cos(turn) - y * math.sin(turn), origin[1] + x * math.sin(turn) + y * math.cos(turn), origin[2] + 1.0)]
    known = {number: cell for number, place in enumerate(made['places']) if abs(place[2] - origin[2] - 1.0) < 0.3 and (cell := floor.nearest(*back(place), most=0.3))}
    links, numbers, made['exits'] = {tuple(link) for link in made['links']}, {cell: number for number, cell in known.items()}, []
    for door in layout['openings']:
        if door.get('window') or 'to' in door or abs(door['low'][2] - origin[2]) > 0.5:
            continue
        x, y = ((np.array(door['low']) + door['high']) / 2 - origin)[:2]
        out = {'west': (-1, 0), 'east': (1, 0), 'south': (0, -1), 'north': (0, 1)}[door['side']]
        before = floor.nearest(x - out[0] * INSIDE, y - out[1] * INSIDE, most=0.8)
        if before is None:
            continue
        region = floor.region(before)
        way = min((w for number, cell in sorted(known.items(), key=lambda one: math.dist(one[1], before))[:12] if cell in region and (w := floor.way(cell, before))),
                  key=lambda w: sum(math.dist(p, q) for p, q in zip(w, w[1:])), default=None)
        if way is None:
            continue
        for cell in way:
            if cell not in numbers:
                numbers[cell] = len(made['places'])
                made['places'].append(world(*floor.middle(cell)))
        links |= {tuple(sorted((numbers[p], numbers[q]))) for p, q in zip(way, way[1:])}
        made['exits'].append([numbers[before], world(x + out[0] * OUTSIDE, y + out[1] * OUTSIDE)])
    made['links'] = sorted(map(list, links))
    return made


def text_of(made):
    """The file, with a line for each thing that somebody does."""
    people = ',\n'.join('  {"name": %s, "model": %s, "does": [\n%s]}' % (
        json.dumps(person['name']), json.dumps(person['model']), ',\n'.join('   ' + json.dumps(act) for act in person['does'])) for person in made['people'])
    return '{"middle": %s,\n "places": %s,\n "links": %s,\n "exits": %s,\n "people": [\n%s]}\n' % (
        *(json.dumps(made.get(key, [])) for key in ('middle', 'places', 'links', 'exits')), people)


def main(copies, tables, release, lists, *names):
    shapes = check.Shapes(generate.game_of(copies, tables, release, lists))
    (HERE / 'people').mkdir(exist_ok=True)
    for name in names:
        ours = HERE / 'interiors' / (name + '.json')
        layout = json.loads((ours if ours.exists() else HERE.parent / 'interiors' / ours.name).read_text(encoding='utf-8'))
        if layout.get('description', '').startswith('A shop'):
            made = (in_a_row if 'row of' in layout['description'] else customers)(shapes, layout, name, random.Random(name))
        elif PUBLIC.get(name):
            made = visitors(shapes, layout, name, random.Random(name))
        else:
            look = {'farmhouse': 'farm', 'orchard_house': 'farm', 'bayou_house': 'poor'}.get(name) or styles.style_for(layout['cutout']['model'])
            made = life(shapes, layout, look, random.Random(name))
        if not made:
            print(f'{name}: nothing to do there')
            continue
        ways_out(made, shapes, layout)
        (HERE / 'people' / f'int_{name}.json').write_text(text_of(made), encoding='utf-8', newline='\n')
        print(f"{name}: {len(made['people'])} people, {len(made['people'][0]['does'])} things to do, {len(made['places'])} places, {len(made['links'])} links, {len(made['exits'])} ways out")


if __name__ == '__main__':
    main(*sys.argv[1:])
