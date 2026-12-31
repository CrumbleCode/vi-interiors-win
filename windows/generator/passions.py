"""What somebody who lives in a home cares about: a corner of its own in a home that is furnished already, and pictures to go with it. Nothing that is
there moves, but for a picture that makes room for another; one can still walk wherever one could.

    python -m windows.generator.passions COPIES TABLES RELEASE LISTS FOLDER NAME...        puts one into each of these homes, and writes it to FOLDER
"""
import collections, json, math, random, re, sys
from pathlib import Path

import numpy as np

import interior_files

from . import generate, people, story, styles
from .people import HERE, check

CELL = people.CELL
OFF = 0.03                                                  # between the wall and what stands at it
BEFORE = 0.6                                                # room to stand in front of it
DOOR = 1.05                                                 # as far from the middle of a doorway as nothing stands
P = 'prop_am_'
M = 'mint_'

# On the floor, and on what stands there: [piece, metres along the wall, metres from the wall to its origin, height, turn]. On the wall the same.
# A piece at turn 0 has its back to the wall. `pictures` take the place of those that hang in the same room.
SETS = {
    'angler': dict(rooms='living', floor=[[P + 'fishing_bucket_01a', 0.05, 0.26, 0, 20], [P + 'fishingnet_pile_01a', 0.15, 0.95, 0.04, 30], [P + 'coolbox_01a', 1.24, 0.27, 0, 0], [P + 'fishing_tacklebox_01a', 1.2, 0.27, 0.5, 8]],
                   wall=[[P + 'trophy_fish_02a', 0.55, 0.15, 1.8, 0]], pictures=[M + 'nautical_map_01a', M + 'nautical_map_02a', M + 'art_anchor_01a']),
    'lobsters': dict(rooms='living', floor=[[P + 'lobstertrap_01a', 0, 0.35, 0, 0], [P + 'lobstertrap_01a', 0.02, 0.34, 0.43, 4], [P + 'fishing_bucket_01a', 0.68, 0.25, 0, 0], [P + 'coolbox_02a', 1.2, 0.22, 0, 0]],
                     wall=[[M + 'decor_oar_01a', 0.55, 0.02, 1.75, 0]], pictures=[M + 'nautical_map_02a', M + 'chart_diving_01a']),
    'diver': dict(rooms='bed living', floor=[[P + 'drawers_unit_01e', 0, 0.03, 0, 0], [P + 'tank_scuba_01b', 0.85, 0.25, 0, 20], [P + 'tank_scuba_01a', 1.1, 0.16, 0, 0], [M + 'ship_none', 0, 0, 0, 0]],
                  wall=[[P + 'trophy_fish_01a', 0, 0.03, 1.75, -90]], pictures=[M + 'chart_diving_01a', M + 'nautical_map_01a']),
    'surfer': dict(rooms='bed living', floor=[[P + 'surfboard_03a', 0, 0.2, 0, 0], [P + 'surfboard_01a', 0.68, 0.2, 0, 0], [P + 'coolbox_04a', 1.35, 0.38, 0, 0]],
                   wall=[[M + 'skateboards_dsp_03a', 1.5, 0.02, 1.65, 0]], pictures=[M + 'poster_surf_01c']),
    'guitars': dict(rooms='living bed', floor=[[P + 'guitar_amp_01a', 0, 0.25, 0, 0], [P + 'guitar_acoustic_01a', 0.62, 0.14, 0, 0], [P + 'crate_plastic_vinyl_01a', 1.2, 0.33, 0, 0], [P + 'microphone_stand_02a', 1.75, 0.4, 0, 0]],
                    wall=[[P + 'guitar_bracket_01a', 0, 0.03, 1.97, 0], [P + 'guitar_electric_01a', 0, 0.13, 1.60, 0], [P + 'guitar_bracket_01a', 0.6, 0.03, 1.97, 0], [P + 'guitar_electric_02a', 0.6, 0.13, 1.60, 0]],
                    pictures=[M + 'poster_music_01a', M + 'poster_music_02a', M + 'poster_music_03a', M + 'poster_music_06a']),
    'drums': dict(rooms='living', floor=[[P + 'drum_kit_01a', 0, 1.2, 0, 0], [P + 'chair_stool_02b', 0, 0.42, 0, 0]], wall=[[M + 'poster_music_06b', 0, 0.01, 1.7, 0]],
                  pictures=[M + 'poster_music_05a', M + 'poster_music_02a', M + 'poster_music_03a']),
    'records': dict(rooms='living', floor=[[P + 'table_console_06a', 0, 0.3, 0, 0], [P + 'turntable_01a', -0.3, 0.3, 0.8, 0], [P + 'stereo_amp_01a', 0.3, 0.3, 0.8, 0], [P + 'speaker_01a', -1.05, 0.25, 0, 0], [P + 'speaker_01a', 1.05, 0.25, 0, 0],
                                             [P + 'crate_plastic_vinyl_01a', 1.65, 0.35, 0, 0]], wall=[[M + 'poster_music_01a', 0, 0.02, 1.7, 0]], pictures=[M + 'poster_music_03a', M + 'poster_music_06a', M + 'poster_music_02a']),
    'painter': dict(rooms='living bed', floor=[[P + 'painting_easel_02a', 0, 0.62, 0, 15], [M + 'canvas_artisan_01b', 0.03, 0.74, 0.88, 15], [M + 'canvas_artisan_01a', 0.95, 0.10, 0.46, 0], [M + 'canvas_artisan_01b', 1.1, 0.2, 0.46, 6], [P + 'paint_brushes_01a', 1.75, 0.3, 0.57, 0], [M + 'table_side_01a', 1.75, 0.36, 0, 0]],
                    wall=[[M + 'art_canvas_02c', 1.0, 0.02, 1.75, 0]], pictures=[M + 'canvas_artisan_01a', M + 'canvas_artisan_01b']),
    'fitness': dict(rooms='bed living', floor=[[P + 'exercise_bike_01a', 0, 0.68, 0, 0], [M + 'yogamat_unrolled_01a', 1.35, 0.4, 0, 0]], wall=[[M + '2d_poster_sport_04a', 0.9, 0.01, 1.7, 0]],
                    pictures=[M + '2d_poster_sport_01a', M + '2d_poster_sport_02a', M + '2d_poster_sport_05a']),
    'arcade': dict(rooms='living bed', floor=[[P + 'arcade_game_04a', 0, 0.03, 0, 0]], wall=[],
                   pictures=[M + '2d_poster_game_retro_01a', M + '2d_poster_game_retro_02a', M + '2d_poster_game_retro_03a', M + '2d_poster_game_retro_05a']),
    'hunter': dict(rooms='living', floor=[[P + 'drawers_unit_01e', 0, 0.03, 0, 0], [P + 'trophy_beaver_01a', 0, 0.32, 0.8, 0]],
                   wall=[[P + 'trophy_deer_01a', 0, 0.02, 1.95, 0], [P + 'trophy_deer_antler_02a', -0.72, 0.02, 1.75, 0], [P + 'trophy_deer_skull_01a', 0.72, 0.02, 1.75, 0]], pictures=[]),
    'reptiles': dict(rooms='living bed', floor=[[P + 'table_console_06a', 0, 0.38, 0, 0], [P + 'terrarium_reptile_01a', 0, 0.38, 0.8, 0], [P + 'drawers_unit_01i', 1.1, 0.03, 0, 0], [P + 'terrarium_reptile_02a', 1.1, 0.27, 0.7, 0]], wall=[], pictures=[]),
    'needlework': dict(rooms='bed living', floor=[[P + 'table_side_02a', 0, 0.42, 0, 0], [P + 'sewing_01a', 0, 0.42, 0, 0], [P + 'mannequin_06a', 0.75, 0.32, 0, 10], [P + 'basket_wicker_01a', 1.22, 0.25, 0, 0]], wall=[], pictures=[]),
    'nursery': dict(rooms='bed', floor=[[P + 'bed_crib_01a', 0, 0.5, 0, 90], [M + 'toy_teddy_large_01a', 1.25, 0.6, 0, 0]], wall=[], pictures=[]),
    'radio ham': dict(rooms='living bed', floor=[[P + 'table_console_05a', 0, 0.32, 0, 0], [M + 'ham_radio_setup_01a', 0, 0.32, 0.8, 0], [P + 'chair_stool_02b', 0, 0.85, 0, 0]], wall=[], pictures=[]),
    'biker': dict(rooms='living bed', floor=[[P + 'toolbox_05a', 0, 0.47, 0, 0], [P + 'ld_motorbike_engine_tw10_01a', 0, 0.45, 0.95, 90]], wall=[[M + 'helmet_scooter_wall_01a', -0.4, 0.02, 1.95, 0], [M + 'helmet_scooter_wall_01d', 0.4, 0.02, 1.95, 0]],
                  pictures=[M + 'licenceplates_wall_01a']),
    'chess': dict(rooms='living', floor=[[M + 'table_side_01a', 0, 0.4, 0, 0], [P + 'chess_01a', 0, 0.4, 0.57, 0], [P + 'chair_stool_02b', -0.62, 0.4, 0, 0], [P + 'chair_stool_02b', 0.62, 0.4, 0, 0], [P + 'shelf_book_res_01a', 1.4, 0.03, 0, 0]], wall=[], pictures=[]),
    'golfer': dict(rooms='living bed', floor=[[P + 'golf_bag_01a', 0, 0.28, 0, 0], [P + 'drawers_unit_01e', 0.9, 0.03, 0, 0], [P + 'trophy_business_01a', 0.7, 0.3, 0.8, 0], [P + 'ld_trophy_momoney_02a', 1.05, 0.3, 0.8, 0]], wall=[], pictures=[]),
    'football': dict(rooms='living bed', floor=[[P + 'drawers_unit_01e', 0, 0.03, 0, 0], [P + 'football_helmet_jackals_01a', -0.25, 0.28, 0.8, 0], [P + 'orn_football_signed_01a', 0.2, 0.28, 0.8, 0]], wall=[[M + 'poster_sport_01a', 0, 0.02, 1.75, 0]],
                     pictures=[M + 'poster_sport_01b', M + '2d_poster_sport_01a']),
}
# What one finds in Little Cuba: a game of dominoes with coffee, and drums with the cigars beside them.
SETS |= {
    'dominoes': dict(rooms='living', floor=[[M + 'table_side_01a', 0, 0.42, 0, 0], [P + 'domino_cuban_01a', 0.02, 0.44, 0.574, 0], [P + 'domino_cuban_box_01b', -0.18, 0.2, 0.574, 12],
                                            [P + 'cup_cafecito_01a', 0.24, 0.22, 0.574, 40], [P + 'cup_cafecito_01a', -0.24, 0.62, 0.574, 200], [P + 'chair_stool_02b', -0.62, 0.42, 0, 0],
                                            [P + 'chair_stool_02b', 0.62, 0.42, 0, 0], [P + 'orn_rooster_01a', 1.12, 0.33, 0, 20]],
                     wall=[[P + 'flag_nation_cuba_fix_01a', 0, 0.004, 2.25, 0]], pictures=[]),
    'congas': dict(rooms='living bed', floor=[[P + 'table_console_06a', 0, 0.3, 0, 0], [P + 'cigarbox_macizo_02a', -0.42, 0.3, 0.801, 8], [P + 'cigarbox_espinosa_01a', -0.18, 0.28, 0.801, -6],
                                              [P + 'orn_rooster_01a', 0.38, 0.3, 0.801, 15], [P + 'drum_conga_01a', 0.98, 0.32, 0, 0], [P + 'drum_conga_01a', 1.42, 0.38, 0, 60]],
                   wall=[[M + 'poster_conv_latinx_01a', 0.98, 0.002, 1.65, -90], [M + 'poster_conv_latinx_02a', 1.55, 0.002, 1.65, -90]], pictures=[]),
}
SETS['diver']['floor'].pop()
# How often each is there, by where the home is; one that is not named goes everywhere, once.
SEA = {'angler': 3, 'lobsters': 2, 'diver': 3, 'surfer': 2, 'hunter': 0, 'golfer': 0.5}
WHERE = {'farm': {'hunter': 3, 'biker': 2, 'radio ham': 2, 'surfer': 0, 'diver': 0, 'lobsters': 0, 'golfer': 0.3},
         'poor': {'hunter': 2, 'biker': 3, 'reptiles': 2, 'angler': 2, 'surfer': 0.3, 'diver': 0, 'lobsters': 0, 'golfer': 0, 'records': 0.5},
         'villa': {'golfer': 3, 'fitness': 2, 'hunter': 0, 'lobsters': 0, 'diver': 0.3, 'reptiles': 0, 'biker': 0},
         'suburb': {'golfer': 2, 'arcade': 2, 'fitness': 2, 'hunter': 0, 'lobsters': 0, 'diver': 0.5}}
HANGS = r'trophy_|mint_(painting|picture|art_|2d_|poster|frame|clock_wall|coathooks|mirror_wall)|_clock_wall'
PICTURE = r'mint_(painting_low|picture|art_print)'
KINDS = {'living': r'_sofa_|_tv_stand|_tv_\d', 'bed': r'_bed_(?!crib)|_mattress', 'wet': r'toilet|bath|shower|washing|kitchen|cooker|fridge|_sink'}


def quarter(angle):
    return [0.0, 0.0, round(math.sin(angle / 2), 6), round(math.cos(angle / 2), 6)]


class Storey:
    """One floor of a home: what stands where, where the walls are, and which cells are one room."""

    def __init__(self, shapes, items, origin, level):
        self.level, self.floor = level, people.Floor(shapes, items, origin, level)
        wide, long = self.floor.size
        self.any, self.wall, self.high = (np.zeros((long, wide), bool) for _ in range(3))
        self.doors, self.models = [], []
        for item in items:
            triangles = shapes.placed(item, origin)
            if triangles is None:
                continue
            triangles = triangles - np.array([0, 0, level])
            if check.is_floor(item['model']) or people.lies_flat(item['model'], triangles) or re.search(r'_rug_|_mat_', item['model']):
                continue
            low, high = triangles[..., 2].min(), triangles[..., 2].max()
            if high < 0.05 or low > 2.2:
                continue
            centre = triangles.reshape(-1, 3).mean(axis=0)
            if 'doorframe' in item['model'] or item.get('door'):
                self.doors.append(centre[:2])
            points = people.points_over(triangles)
            x, y = ((points[:, :2] - self.floor.low) / CELL).astype(int).T
            good = (x >= 0) & (x < wide) & (y >= 0) & (y < long)
            x, y, z = x[good], y[good], points[good, 2]
            if re.search(r'wall_partition|_concretewall|_wall_\d|partition', item['model']) and 'picture' not in item['model']:
                self.wall[y, x] = True
            else:
                self.models.append((item, centre))
                self.any[y, x] = True
                self.high[y[z > 1.2], x[z > 1.2]] = True
        # What stands between two rooms is not one room: the doorways are shut for the count.
        shut = self.wall.copy()
        for x, y in self.doors:
            i, k = self.floor.cell(x, y)
            far = int(0.65 / CELL)
            shut[max(0, k - far):k + far + 1, max(0, i - far):i + far + 1] = True
        self.shut = shut
        self.rooms, self.known = rooms, known = [], np.full((long, wide), -1)
        for item, centre in self.models:
            cell = self.floor.cell(*centre[:2])
            if 0 <= cell[0] < wide and 0 <= cell[1] < long and not self.shut[cell[1], cell[0]]:
                if known[cell[1], cell[0]] < 0:
                    for i, k in self.room(cell):
                        known[k, i] = len(rooms)
                    rooms.append(collections.Counter())
                for kind, names in KINDS.items():
                    rooms[known[cell[1], cell[0]]][kind] += bool(re.search(names, item['model']))

    def room(self, cell):
        seen, todo = {cell}, [cell]
        wide, long = self.floor.size
        while todo:
            i, k = todo.pop()
            for c in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
                if 0 <= c[0] < wide and 0 <= c[1] < long and c not in seen and not self.shut[c[1], c[0]]:
                    seen.add(c)
                    todo.append(c)
        return seen


def corners(shapes, piece, along, away, height, turn):
    box = shapes.placed({'model': piece, 'position': [0, 0, 0], 'rotation': quarter(math.radians(turn))}, [0, 0, 0])
    if box is None:
        raise ValueError(f'{piece}: no such piece')
    points = box.reshape(-1, 3)
    low, high = points.min(axis=0), points.max(axis=0)
    return low[0] + along, high[0] + along, low[1] - away, high[1] - away, low[2] + height, high[2] + height


def sized(shapes, pieces):
    """The box round these: along the wall, how deep, how high."""
    boxes = np.array([corners(shapes, *piece) for piece in pieces])
    return boxes[:, 0].min(), boxes[:, 1].max(), -boxes[:, 2].min(), boxes[:, 5].max()


def smaller(shapes, wanted):
    """The first piece of a set, with what is on it and what hangs over it: for a home that has no more room."""
    left, right, *_ = corners(shapes, *wanted['floor'][0])
    over = lambda piece: left - 0.2 < piece[1] < right + 0.2
    return {**wanted, 'floor': wanted['floor'][:1] + [p for p in wanted['floor'][1:] if over(p) and (p[3] or p[1:3] == wanted['floor'][0][1:3])], 'wall': [p for p in wanted['wall'] if over(p)]}


def places(shapes, storey, wanted, openings):
    """[(how good, side, where the middle of the set is on the wall)]: every place at a wall of a fitting room where it goes."""
    floor, out = storey.floor, []
    left, right, deep, high = sized(shapes, wanted['floor'])
    over = [corners(shapes, *piece) for piece in wanted['wall']]
    left, right = min([left] + [b[0] for b in over]), max([right] + [b[1] for b in over])
    blocked = storey.any | storey.wall
    wide, long = floor.size
    full, walls = (np.pad(raster.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0))) for raster in (blocked, storey.wall))
    rooms, known = storey.rooms, storey.known
    kinds = wanted['rooms'].split()
    for side, (dx, dy) in {'north': (0, -1), 'south': (0, 1), 'east': (-1, 0), 'west': (1, 0)}.items():
        turn = {'north': 0.0, 'east': -math.pi / 2, 'south': math.pi, 'west': math.pi / 2}[side]
        ax, ay = math.cos(turn), math.sin(turn)            # along the wall
        ix, iy = round(ax), round(ay)
        for k in range(1, long - 1):
            for i in range(1, wide - 1):
                if storey.wall[k, i] or not storey.wall[k - dy, i - dx] or known[k, i] < 0:
                    continue
                room = rooms[known[k, i]]
                kind = next((n for n, one in enumerate(kinds) if room[one]), None)
                if kind is None or room['wet'] > 1 and not room['living']:
                    continue
                def count(sums, a, b, c, d):
                    """How many cells of the box (a..b along the wall, c..d away from it) are set, and how many it has; none if it reaches outside."""
                    u, v = (round(q / CELL) for q in (a, b)), (round(q / CELL) for q in (c, d))
                    (u0, u1), (v0, v1) = u, v
                    xs, ys = sorted((i + ix * u0 + dx * v0, i + ix * u1 + dx * v1)), sorted((k + iy * u0 + dy * v0, k + iy * u1 + dy * v1))
                    if xs[0] < 0 or ys[0] < 0 or xs[1] >= wide or ys[1] >= long:
                        return None
                    total = sums[ys[1] + 1, xs[1] + 1] - sums[ys[0], xs[1] + 1] - sums[ys[1] + 1, xs[0]] + sums[ys[0], xs[0]]
                    return total, (xs[1] - xs[0] + 1) * (ys[1] - ys[0] + 1)

                behind = count(walls, left, right, -CELL, -CELL)
                if not behind or behind[0] < behind[1]:
                    continue
                there, before = count(full, left, right, 0, deep), count(full, (left + right) / 2 - 0.35, (left + right) / 2 + 0.35, deep, deep + BEFORE)
                if not there or there[0] or not before or before[0]:
                    continue
                x, y = floor.middle((i, k))
                x, y = x - dx * CELL / 2, y - dy * CELL / 2
                middle = np.array([x + ax * (left + right) / 2 + dx * deep / 2, y + ay * (left + right) / 2 + dy * deep / 2])
                half = np.array([abs(ax) * (right - left) / 2 + abs(dx) * deep / 2, abs(ay) * (right - left) / 2 + abs(dy) * deep / 2])
                if any(np.all(np.abs(np.asarray(d) - middle) < half + 0.75) or math.dist(d, np.clip(d, middle - half, middle + half)) < DOOR for d in storey.doors):
                    continue
                round_ = np.where([abs(dx), abs(dy)], 1.0, 0.25)      # a window is at the outside of the wall, which can be thick
                if (high > 0.95 or over) and any(np.all(low < middle + half + round_) and np.all(high_ > middle - half - round_) for low, high_ in openings):
                    continue
                corner = sum(bool((one := count(full, a, a, 0.1, min(deep, 0.4))) and one[0] == one[1]) for a in (left - 2 * CELL, right + 2 * CELL))
                out.append((kind - 0.4 * corner, side, (x, y), turn))
    return out


def still_walks(storey, starts, rect):
    """Whether one gets everywhere one got before, but for where the new things are."""
    floor = storey.floor
    wide, long = floor.size
    new = np.zeros((long, wide), bool)
    (a, b), (c, d) = floor.cell(*rect[0]), floor.cell(*rect[1])
    new[max(0, b):d + 1, max(0, a):c + 1] = True
    lost = floor.around(new, people.WALKER)
    before, kept = set().union(*(floor.region(s) for s in starts)) if starts else set(), floor.free
    floor.free = kept & ~lost
    after = floor.region(next(iter(s for s in before if not lost[s[1], s[0]]), None)) if any(not lost[s[1], s[0]] for s in before) else set()
    floor.free = kept
    return before and all(lost[c[1], c[0]] or c in after for c in before) and len(after) > 0


def change(hung, wanted, rng):
    """Other pictures in the place of these, how many."""
    chosen = list(zip(hung, rng.sample(wanted['pictures'], len(wanted['pictures']))))
    for item, model in chosen:
        item['model'] = model
        item.pop('tint', None), item.pop('stretch', None)
    return len(chosen)


def put(shapes, layout, wanted, rng, storeys):
    """Puts one in, or says why it does not go."""
    items, origin = layout['items'], np.array(layout['origin'], float)
    openings = [(np.array(o['low'][:2]) - origin[:2], np.array(o['high'][:2]) - origin[:2]) for o in layout['openings']]
    found = []
    for storey in storeys:
        near = [o for o, k in zip(openings, layout['openings']) if storey.level - 0.5 < k['low'][2] - origin[2] < storey.level + 2.6]
        rng.shuffle(some := places(shapes, storey, wanted, near))
        found += [(cost, side, spot, turn, storey) for cost, side, spot, turn in some]
    found.sort(key=lambda f: f[0])
    left, right, deep, high = sized(shapes, wanted['floor'])
    for cost, side, (x, y), turn, storey in found[:60]:
        c, s = math.cos(turn), math.sin(turn)
        at = lambda u, v: (x + c * u + s * v, y + s * u - c * v)           # u along the wall, v away from it
        ends = np.array([at(left, 0), at(right, deep)])
        starts = [q for d in storey.doors if (q := storey.floor.nearest(*d, most=0.9))]
        if not still_walks(storey, starts, (ends.min(axis=0), ends.max(axis=0))):
            continue
        new = []
        for model, along, away, height, own in wanted['floor'] + wanted['wall']:
            px, py = at(along, away + OFF if away else OFF)
            low = corners(shapes, model, 0, 0, 0, own)[4]
            z = storey.level + (height - low if [model, along, away, height, own] in wanted['floor'] else height)
            new.append({'model': model, 'position': [round(float(origin[0] + px), 4), round(float(origin[1] + py), 4), round(float(origin[2] + z), 4)], 'rotation': quarter(turn + math.radians(own))})
        # The pictures of that room.
        room = storey.room(storey.floor.cell(*at((left + right) / 2, 0.3)))
        near = storey.floor.around(np.array([[(i, k) in room for i in range(storey.floor.size[0])] for k in range(storey.floor.size[1])]), 0.25)
        hung = []
        for item, centre in storey.models:
            i, k = storey.floor.cell(*centre[:2])
            if re.search(PICTURE, item['model']) and 0 <= i < near.shape[1] and 0 <= k < near.shape[0] and near[k, i]:
                hung.append(item)
        # What hung where this comes would be behind it.
        low, high_ = ends.min(axis=0) - 0.35, ends.max(axis=0) + 0.35
        behind = [item for item, centre in storey.models if re.search(HANGS, item['model']) and np.all(centre[:2] > low) and np.all(centre[:2] < high_)
                  and (wanted['wall'] or high > 1.2)]
        items[:] = [item for item in items if not any(item is one for one in behind)]
        changed = change([item for item in hung if not any(item is one for one in behind)], wanted, rng)
        items += new
        return f'{side} wall at {x:.1f} {y:.1f}, floor {storey.level:.1f}, {len(new)} pieces, {changed} pictures; {len(found)} places'
    return None


def main(copies, tables, release, lists, to, *names):
    shapes = check.Shapes(generate.game_of(copies, tables, release, lists))
    shapes.ready({piece[0] for one in SETS.values() for piece in one['floor'] + one['wall']})
    used = collections.Counter()
    for name in names:
        layout = json.loads((HERE / 'interiors' / f'{name}.json').read_text(encoding='utf-8'))
        shapes.ready({i['model'] for i in layout['items']})
        rng = random.Random(name)
        look = styles.style_for(layout['cutout']['model'])
        often = SEA if '_ky_' in name else WHERE.get(look, {})
        storeys = [Storey(shapes, layout['items'], np.array(layout['origin'], float), level) for level in people.levels(layout['items'], layout['origin'])]
        order = sorted((one for one in SETS if often.get(one, 1)), key=lambda one: ((used[look, one] + 1) / often.get(one, 1), rng.random()))
        if household := story.HOUSEHOLDS.get(layout.get('household', {}).get('kind')):
            order = sorted(household.hobbies, key=lambda one: ((used['', one] + 1), rng.random()))
            look = ''
        there = {item['model'] for item in layout['items']}         # a room of its own can have one already (dens.py)
        order = [one for one in order if SETS[one]['floor'][0][0] not in there] or order
        tries = [(one, SETS[one]) for one in order] + [(one, smaller(shapes, SETS[one])) for one in order]
        for one, wanted in tries:
            if said := put(shapes, layout, wanted, rng, storeys):
                used[look, one] += 1
                (Path(to) / f'{name}.json').write_text(interior_files.text_of(layout), encoding='utf-8', newline='\n')
                print(f'{name}: {look}, {one}, {said}', flush=True)
                break
        else:
            hung = [item for storey in storeys for item, _ in storey.models if re.search(PICTURE, item['model'])]
            one = next((one for one in [*order, 'records'] if len(SETS[one]['pictures']) > 1))
            changed = change(hung, SETS[one], rng)
            (Path(to) / f'{name}.json').write_text(interior_files.text_of(layout), encoding='utf-8', newline='\n')
            print(f'{name}: {look}, {one}, NO ROOM, {changed} pictures', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
