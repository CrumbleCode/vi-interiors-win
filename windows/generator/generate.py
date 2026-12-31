#!/usr/bin/env python3
"""Makes a home in a building of the game: finds its doors, windows and empty space, plans rooms that a home of that size has, and furnishes them.

usage, from the repo's folder:
  python -m windows.generator.generate COPIES TABLES RELEASE LISTS ID MODEL [--style farm|poor|suburb] [--shop KIND] [--seed N] [--try N]

Writes windows/interiors/ID.json. COPIES needs the building's model and the collision files of its region, as c<name>.bin.
The first four are as in copied_game.py. MODEL has to be on the map once.
"""
import functools
import argparse
import json
import math
import pickle
import random
import re
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import check  # noqa: E402
import copied_game  # noqa: E402
import build_room_pack as room_pack  # noqa: E402
import doorway_panels  # noqa: E402
import interior_files  # noqa: E402
import loader_data  # noqa: E402
import rooms  # noqa: E402
import rpf9_bounds as bounds  # noqa: E402
import rpf9_model  # noqa: E402
import start_interior  # noqa: E402
import survey_building as survey  # noqa: E402
from windows.generator import compiled_here  # noqa: E402,F401  the program that takes a building's filling away
from windows.generator import facing  # noqa: E402,F401  looks which way a wall faces
from windows.generator import annex, beds, clothes, colours, doors as doorways, doorstep, dressing, facade, fakes, finish, front, furnish, gaps, garage, greens, ground, inner_doors, kitchens, loosen, luxury, pairs, passage, plans, raised, reveals, settle, shops, shut_doors, stairway, stoop, storeys, story, styles, sun_room  # noqa: E402
from windows.homes.home import Home  # noqa: E402

doorways.doorway_panels.out_of_rooms = doorways.out_of_rooms

THICK = plans.THICK
# {model: {number of a door: what was seen in the game}}
SEEN_SHUT = {
    'ss_20_house_08': {0: 'somebody who walks in stops at the threshold'},
    'tr_abi_02_house5a': {1: 'a generator stands before it'},
    'ky_27b_housestilt_031': {3: 'a piece of wall beside the sliding door'},
    'tw7_19_01': {1: 'a piece of wall beside the front door'},
    'ky_41_house_02': {1: 'it is under the roof, without stairs'},
    'sb_45_house_06': {1: 'it goes under the floor', 9: 'a metre above the ground, without steps', 11: 'a metre above the ground, without steps'},
    'ky_41_house_04': {0: 'a piece of wall beside the front door', 1: 'a piece of wall beside the front door'},
    'tr_abi_02_house10a': {0: 'a piece of wall beside the front door', 1: 'a piece of wall beside the front door'},
}
# Doors of a porch that is shut all round, which nobody could go through: they are taken out. {model: [(middle on the map, width, height)]}, square to the building.
PORCH_DOORS = {'ky_34_trailer_yellow': [((-2191.624, -5428.968, 4.315), 'y', 1.14, 2.28)]}
PORCH_NETS = {'ky_34_trailer_yellow': [('ky_34_trailer_yellow_net', [-2188.155, -5430.043, 4.559]), ('ky_34_trailer_yellow_net_sp', [-2188.155, -5430.043, 4.559])]}      # the gauze is one piece, in front of that door too
LEAST_AREA, MOST_AREA = 16, 190                          # square metres of a home on one floor
FRONT_LEAST = 0.6                                        # of the largest rooms there can be, those behind the front door are at least so large
GOOD_SHOP = 30
GOOD = 22                                                # what a plan of rooms may cost before more are tried
MORE_TRIES = 5                                           # times as many plans are tried while the best one still lacks something
LEAST_DEEP = 6.0                                         # metres that is left of a space that was too large
SHOP_HIGH = 3.05                                         # metres: a wall of fridges is 2.9, and a hall with a low ceiling looks like a cellar
MOST_SHOP = 480
DEEPEST_WINDOW = 0.9
TWO_DOORS, PARTED = 2.6, 1.9                             # metres between the middles of two outer doors in one wall, at least; and when their old leaves go away from each other

LIES = 0.012                        # metres that a rug lies above the floor, not to flicker


def wall_points(building, spacing=0.06):
    """Points all over the building's triangles, in the axes of its layout from its middle, few enough to go through often."""
    if not hasattr(building, 'points'):
        corners = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3) - building.layout['origin']
        longest = np.linalg.norm(np.roll(corners, -1, axis=1) - corners, axis=2).max(axis=1)
        counts, cells = np.ceil(2 ** np.ceil(np.log2(np.maximum(longest / spacing, 1)))).astype(int), []
        for count in np.unique(counts):
            u, v = (w.ravel() for w in np.meshgrid(np.linspace(0, 1, count + 1), np.linspace(0, 1, count + 1)))
            kept = u + v <= 1 + 1e-9
            weights = np.c_[1 - u - v, u, v][kept]
            for some in np.array_split(corners[counts == count], max(1, len(weights) * (counts == count).sum() // 2000000)):
                cells.append(np.unique(np.round(np.einsum('pk,tkd->tpd', weights, some).reshape(-1, 3) / 0.05).astype(np.int64) @ (1, 1 << 16, 1 << 32) + (1 << 48)))
        packed = np.unique(np.concatenate(cells)) - (1 << 48)
        x = (packed + (1 << 15)) % (1 << 16) - (1 << 15)
        packed = (packed - x) >> 16
        y = (packed + (1 << 15)) % (1 << 16) - (1 << 15)
        building.points = np.c_[x, y, (packed - y) >> 16] * 0.05
    return building.points


HIGH = (('trailer|motel', 2.25, 2.4), ('cabin|shack|slum', 2.35, 2.5), ('lrghouse|villa|mansion', 3.15, 3.5), ('frm|farm|orc_|ranch|rural|cottage', 2.45, 2.7), ('floating', 2.45, 2.65))
BY_GROUND = ((130, 2.4, 2.5), (290, 2.45, 2.65), (420, 2.55, 2.8), (560, 2.75, 3.05), (math.inf, 2.9, 3.3))               # with its porches and eaves


def wanted_height(model, ground):
    """How high somebody who built such a house would have made its rooms: low in a trailer, high in a villa, and in between by the square metres of ground that
    the house takes. The same for a house every time. A window that comes higher still raises the ceiling, and what is above it can keep it lower."""
    low, high = next(((low, high) for words, low, high in HIGH if re.search(words, model)), None) or next((low, high) for most, low, high in BY_GROUND if ground <= most)
    return round(low + (high - low) * random.Random(model).random(), 2)


# Outer walls as thick as those of a wooden house. Upstream's are of 21 cm and stay 35 from the building's: a small house then has walls like a bunker, and
# beside a door in a corner there is no place for them, so that front doors stayed shut.
OUTER_THICK = 0.1
start_interior.OFF_WALLS, start_interior.OUTER_WALL = 0.16, 0.16
OFF_BITS, A_WALL = 0.14, 0.25                             # metres from what sticks out; what part of a side it takes to be a wall
UNDER_ROOF = 0.35                                        # metres
BY_THE_DOOR = 0.7                                        # metres: a wall of the room is no further than this from its door
OVERHEAD = 0.18                                          # what part of the floor it is worth that no window is cut off by the ceiling
LOWER, WORTH = (0, 0.1, 0.2, 0.3, 0.4, 0.5), 0.5                    # metres under the height that suits the house; what part of the floor a metre of height is worth


def best_box(start, clear, building, heads, above, openings):
    """The empty box at the height that suits the house, or a little lower where a beam or the eaves would take much of the floor, or the way to a door."""
    highest, best = start_interior.HIGHEST, None
    try:
        for less in LOWER:
            if highest - less < min(highest, 2.4):
                break
            start_interior.HIGHEST = highest - less
            # The largest; where a part of the house sticks out with the door in it, that part; and those with thinner walls, for a door in a corner.
            under = [head for head in heads if head + start_interior.OVER_WINDOW <= start_interior.HIGHEST]      # without raising it for a window under the slope of a roof
            lower = len(under) < len(heads)
            for hold, thin, tops in ((False, False, heads), *([(False, False, under)] if lower else []), (True, False, heads), (False, True, heads), (True, True, heads), (False, IN_THE_CORNER, heads)):
                found = empty_box(start, clear, building, tops, above, hold, thin)
                if found is None:
                    continue
                (x0, y0), (x1, y1) = found[:2]
                shut = [on_edge(one, (x0, x1, y0, y1), np.array(start['origin'])) is None for one in openings]
                worth = not shut[0], -sum(shut), ((x1 - x0) * (y1 - y0) + FRONT_WORTH[0] * glass_of(start, (x0, x1, y0, y1))) * (1 - WORTH * less - (OVERHEAD if tops is under else 0))
                if best is None or worth > best[0]:
                    best = worth, found
                if not any(shut) and (tops is under or not lower):
                    break
    finally:
        start_interior.HIGHEST = highest
    return best and best[1]


def glass_of(start, box):
    """Metres of low windows in the walls of a box."""
    found = [on_edge(o, box, np.array(start['origin'])) for o in start['openings'] if o.get('window') and o['low'][2] - start['origin'][2] < 1.2] if FRONT_WORTH[0] else []
    return sum(last - first for _, first, last in filter(None, found))


FRONT_WORTH = [0]                                        # square metres of floor that a metre of shop window is worth; in a home nothing


def seen_glass(west, east, south, north, panes):
    """Metres of glass in the walls of each of these boxes. panes: (axis through it, which way is out, where it is, from, to)."""
    out = np.zeros(np.broadcast_shapes(west.shape, south[:, None].shape, north[None].shape))
    for axis, way, at, first, last in panes:
        wall = (east if way > 0 else west) if axis == 0 else (north[None] if way > 0 else south[:, None])
        inside = (south[:, None] < first) & (north[None] > last) if axis == 0 else (west < first) & (east > last)
        out += (last - first) * (inside & (np.abs(wall - at) < DEEPEST_WINDOW))
    return out


def largest(low, high, spot, walls, held=None, thin=False, panes=()):
    """The largest box within low and high with the spot in it: OFF_WALLS from what is a wall along it, and OFF_BITS from what only sticks out somewhere.
    None if there is none. thin: OFF_BITS from walls too, for a door that is in the corner of a house. held: (axis, which way is out, how far in the wall on that side may come), for one that stays by its door."""
    off, cell = thin if 0 < thin < 1 else OFF_BITS, 0.05
    away = walls - spot
    phase = (away[0, 1] + cell / 2) % cell - cell / 2    # the points are on a grid
    rows = np.round((away[:, 1] - phase) / cell).astype(int)
    # How far the box reaches to each side when it goes so many rows down, or up: what is nearest in any of those rows.
    down, up = int(max(0, (spot[1] - low[1] + off) / cell)) + 1, int(max(0, (high[1] - spot[1] + off) / cell)) + 1

    def reach(sign, count):
        west, east = np.full(count + 1, low[0] - spot[0]), np.full(count + 1, high[0] - spot[0])
        k = rows * sign
        here = (k >= 0) & (k <= count)
        left = here & (away[:, 0] < 0)
        np.maximum.at(west, k[left], away[left, 0] + off)
        right = here & (away[:, 0] >= 0)
        np.minimum.at(east, k[right], away[right, 0] - off)
        return np.maximum.accumulate(west), np.minimum.accumulate(east)
    (west_down, east_down), (west_up, east_up) = reach(-1, down), reach(1, up)
    # With an edge as far as may be before row n, the rows up to n - 1 are in the way.
    south = np.maximum(phase - np.arange(down + 1) * cell + off, low[1] - spot[1])
    north = np.minimum(phase + np.arange(up + 1) * cell - off, high[1] - spot[1])
    west = np.maximum(west_down[np.maximum(np.arange(down + 1) - 1, 0)][:, None], west_up[np.maximum(np.arange(up + 1) - 1, 0)][None])
    east = np.minimum(east_down[np.maximum(np.arange(down + 1) - 1, 0)][:, None], east_up[np.maximum(np.arange(up + 1) - 1, 0)][None])
    fits = (west < 0) & (east > 0) & (south < 0)[:, None] & (north > 0)[None]
    if held:
        axis, out, limit = held
        edge = ((east if out > 0 else west) if axis == 0 else (north[None] if out > 0 else south[:, None])) + spot[axis]
        fits = fits & ((edge - limit) * out >= 0)
    if not fits.any():
        return None
    area = np.where(fits, (east - west) * (north[None] - south[:, None]), -1)
    if panes and FRONT_WORTH[0]:
        moved = [(axis, way, at - spot[axis], first - spot[1 - axis] + off, last - spot[1 - axis] - off) for axis, way, at, first, last in panes]
        area = np.where(fits, area + FRONT_WORTH[0] * seen_glass(west, east, south, north, moved), -1)
    i, k = np.unravel_index(area.argmax(), area.shape)
    low, high = np.array([west[i, k] + spot[0], south[i] + spot[1]]), np.array([east[i, k] + spot[0], north[k] + spot[1]])
    for axis in range(0 if thin else 2):
        beside = (walls[:, 1 - axis] > low[1 - axis]) & (walls[:, 1 - axis] < high[1 - axis])
        for edge, out in ((low, -1), (high, 1)):
            near = walls[beside & ((walls[:, axis] - edge[axis]) * out > -0.01) & ((walls[:, axis] - edge[axis]) * out < start_interior.OFF_WALLS)]
            if len(np.unique(np.round(near[:, 1 - axis] / 0.1))) * 0.1 > A_WALL * (high - low)[1 - axis]:
                edge[axis] = (near[:, axis] * out).min() * out - out * start_interior.OFF_WALLS
    return (low, high) if (low < spot).all() and (high > spot).all() else None


FAR = 45.0                                               # metres from a door: what is farther is no wall of the room behind it


def walls_there(building, start, under, door):
    """Where walls stand below a height, from the origin of a start and on a grid of 5 cm. Kept, as it is asked for a few times with each door."""
    known = building.__dict__.setdefault('walls_known', {})
    key = tuple(np.round((*start['origin'], start.get('heading') or 0, under, *door), 3))
    if key not in known:
        known[key] = find_walls(building, start, under, door)
    return known[key]


def find_walls(building, start, under, door):
    origin = np.array(start['origin'])
    # Both layouts have the same axes: only the origins differ.
    points = wall_points(building) + (room_pack.in_layout(start, np.array([building.layout['origin']]))[0] - origin)
    walls = points[(points[:, 2] > start_interior.ABOVE_FLOOR) & (points[:, 2] < under) & (np.abs(points[:, :2] - door) < FAR).all(axis=1)][:, :2]
    if getattr(building, 'game', None):                  # nor may it reach into a room that the game itself has there
        walls = np.vstack([walls, *(place[:, :2] for place in places_in_own_rooms(building.game, start, under, 14))])
    if not len(walls):
        return None
    walls = np.round(walls / 0.05).astype(np.int64)      # as one number each: a large building has millions of them
    walls = np.unique(walls[:, 0] * 2 ** 32 + walls[:, 1] + 2 ** 31)
    walls = np.c_[walls >> 32, (walls & 2 ** 32 - 1) - 2 ** 31] * 0.05
    return walls


def empty_box(start, clear, building, heads, above, hold=False, thin=False):
    """As start_interior.py's, which is made for one building at a time and wants a function that upstream took away."""
    opening = start['openings'][0]
    out, origin = np.array(start_interior.WAY_OUT[opening['side']]), np.array(start['origin'])
    door = (np.array(opening['low']) + opening['high'])[:2] / 2 - origin[:2]
    under = survey.EYE + clear['up'] - UNDER_ROOF - above
    if under < start_interior.LOWEST:
        return None
    ceiling = min(max([start_interior.HIGHEST, *(head + start_interior.OVER_WINDOW for head in heads if head < start_interior.HIGHEST_WINDOW)]), under)
    walls = walls_there(building, start, above + ceiling, door)
    if walls is None:
        return None
    low, high = walls.min(axis=0) + start_interior.OFF_WALLS, walls.max(axis=0) - start_interior.OFF_WALLS
    low, high = start_interior.behind_doors(start, low, high)
    spot, axis = door - out * start_interior.INSIDE, int(out[1] != 0)
    held = axis, out[axis], door[axis] - out[axis] * BY_THE_DOOR
    panes = [(axis_, sum(start_interior.WAY_OUT[o['side']]), o['low'][axis_] - origin[axis_], o['low'][1 - axis_] - origin[1 - axis_], o['high'][1 - axis_] - origin[1 - axis_])
             for o in start['openings'] if o.get('window') and o['low'][2] - origin[2] < 1.2 for axis_ in (int(o['side'] in ('north', 'south')),)]
    found = largest(low, high, spot, walls, held if hold else None, thin, panes)
    return found and (*start_interior.behind_doors(start, *found), ceiling)


class Collisions:
    """The collision files among the copies, by where they are."""

    def __init__(self, game):
        self.game, self.index = game, Path(game.copies) / 'collisions.index'
        self.boxes = pickle.loads(self.index.read_bytes()) if self.index.exists() else {}
        fresh = [key for key in game.files if key[1] == '6' and key[0] not in self.boxes]
        for name, version in fresh:
            try:
                resource = self.resource(name)
                corners = [(bounds.read_bound(resource, at), transform) for _, at, transform in doorway_panels.geometries(resource, 0, np.eye(4))]
                points = [np.c_[g.vertices, np.ones(len(g.vertices))] @ t for g, t in corners if len(g.vertices)]
                every = np.concatenate(points)[:, :3]
                self.boxes[name] = every.min(axis=0).tolist(), every.max(axis=0).tolist()
            except (ValueError, IndexError, KeyError, struct.error):
                self.boxes[name] = None
        if fresh:
            self.index.write_bytes(pickle.dumps(self.boxes))

    def resource(self, name):
        return rpf9_model.Resource(self.game.content(name, '6'), self.game.sizes[name, '6'])

    def reaching(self, low, high):
        """[(name, resource)] of the files with something in a box."""
        return [(name, self.resource(name)) for name, box in self.boxes.items()
                if box and (np.array(box[0]) <= high).all() and (np.array(box[1]) >= low).all()]

    def pieces(self, _, archive, low, high):
        """In place of survey_building.solid_pieces."""
        for _, resource in self.reaching(low, high):
            for _, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
                geometry = bounds.read_bound(resource, at)
                for box in geometry.boxes:
                    yield (np.c_[bounds.box_corners(geometry.vertices[box]), np.ones(8)] @ transform)[:, :3]

    def triangles(self, low, high):
        """(n, 3, 3) of all that is solid in a box of the world, boxes as well."""
        out = [np.zeros((0, 3, 3))]
        for _, resource in self.reaching(low, high):
            for _, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
                geometry = bounds.read_bound(resource, at)
                placed = lambda points: (np.c_[points, np.ones(len(points))] @ transform)[:, :3]  # noqa: E731
                if len(geometry.triangles):
                    out.append(placed(geometry.vertices)[geometry.triangles])
                out += [placed(bounds.box_corners(geometry.vertices[box]))[np.array(bounds.BOX_FACES)] for box in geometry.boxes]
        every = np.concatenate(out)
        return every[(every.min(axis=1) < high).all(axis=1) & (every.max(axis=1) > low).all(axis=1)]


IN_THE_CORNER = 0.01                                     # metres from the inside of the building's walls for a door right in the corner of it: our wall goes into theirs, which is thicker
IN_CORNER = 0.07                                         # metres of wall beside an outer door, at least


def on_edge(opening, box, origin, deepest=DEEPEST_WINDOW):
    """Whether an outer door is in a wall of the box: (side, start, end) in its metres, or None."""
    x0, x1, y0, y1 = box
    low, high = np.array(opening['low']) - origin, np.array(opening['high']) - origin
    side = opening['side']
    through, along = (0, 1) if side in ('west', 'east') else (1, 0)
    wall = {'west': x0, 'east': x1, 'south': y0, 'north': y1}[side]
    first, last = (y0, y1) if along else (x0, x1)
    beyond = (low[through] + high[through]) / 2 - wall
    if side in ('west', 'south'):
        beyond = -beyond
    if not 0 <= beyond < deepest or low[along] < first + IN_CORNER or high[along] > last - IN_CORNER:
        return None
    return side, float(low[along]), float(high[along])


def apart(windows, floor=None, least=0.12):
    """Without those that overlap a larger one along their wall at the same height: panes before one another, as of a window with shutters. floor: where
    one stands: glass that goes down into the ground there begins just over it."""
    if floor is not None:
        windows = [{**w, 'low': [*w['low'][:2], floor + OVER_FLOOR], 'pane': w['low'][2]} if floor - INTO_GROUND < w['low'][2] <= floor and w['high'][2] > floor + 1 else w for w in windows]
    kept = []
    for window in sorted(windows, key=lambda w: -float(np.prod(np.sort(np.subtract(w['high'], w['low']))[1:]))):
        along = 1 if window['side'] in ('west', 'east') else 0
        if not any(o['side'] == window['side'] and o['low'][along] - least < window['high'][along] and window['low'][along] < o['high'][along] + least
                   and o['low'][2] < window['high'][2] and window['low'][2] < o['high'][2]          # not those of two storeys
                   and abs(o['low'][1 - along] - window['low'][1 - along]) < DEEPEST_WINDOW for o in kept):
            kept.append(window)
    return kept


TOO_CLOSE, FROM_DOOR, LEFT_OVER = 0.25, 0.3, 0.45         # metres between a window and a door: less than the first does not go with the frames; then it gets the second


def beside_doors(windows, openings):
    """Shop windows that go on right up to a door end a little before it. Such a one was left out before: glass outside, and a wall behind it."""
    out = []
    for window in windows:
        axis = int(window['side'] in ('west', 'east'))
        low, high = list(window['low']), list(window['high'])
        for door in openings:
            if door['side'] != window['side'] or abs(door['low'][1 - axis] - low[1 - axis]) > DEEPEST_WINDOW or door['high'][2] < low[2] or door['low'][2] > high[2]:
                continue
            if (low[axis] + high[axis]) / 2 < (door['low'][axis] + door['high'][axis]) / 2:
                if high[axis] > door['low'][axis] - TOO_CLOSE:
                    high[axis] = round(door['low'][axis] - FROM_DOOR, 4)
            elif low[axis] < door['high'][axis] + TOO_CLOSE:
                low[axis] = round(door['high'][axis] + FROM_DOOR, 4)
        out.append(window if (low, high) == (list(window['low']), list(window['high'])) or high[axis] - low[axis] < LEFT_OVER else {**window, 'low': low, 'high': high})
    return out


OVER_FLOOR, INTO_GROUND = 0.03, 0.3                      # metres


def too_near(door, other):
    """Whether two doors are side by side in one wall: the old leaf of the one is moved into the opening of the other."""
    middles = [(np.array(one.opening['low']) + one.opening['high']) / 2 for one in (door, other)]
    widest = max(np.linalg.norm(np.subtract(one.opening['high'], one.opening['low'])[:2]) for one in (door, other))
    return door.side == other.side and np.linalg.norm(middles[0] - middles[1]) < (PARTED if widest < 1.3 else TWO_DOORS)


def part_leaves(doors):
    """Of two doors that are near each other, the old leaves go away from each other."""
    for n, door in enumerate(doors):
        for other in doors[:n]:
            one, two = ((np.array(d.doorway['low']) + d.doorway['high']) / 2 for d in (door, other))
            if door.side == other.side and np.linalg.norm(one - two) < TWO_DOORS:
                for d, way in ((door, one - two), (other, two - one)):
                    d.doorway['aside'] = [round(math.copysign(abs(v), w), 4) if v else 0.0 for v, w in zip(d.doorway['aside'], way)]


def on_a_floor(up, storey):
    """Whether a door so much higher than another is on the same floor, or on the one above."""
    return abs(up) < 0.15 or bool(storey) and abs(up - storey) < 0.12


def not_too_large(low, high, side):
    """The part by the front door of a space that is larger than a home may be: the wall across from the door comes nearer."""
    axis = 0 if side in ('west', 'east') else 1
    most = (MOST_AREA - 0.5) / (high - low)[1 - axis]
    low, high = np.array(low, float), np.array(high, float)
    if high[axis] - low[axis] > most >= LEAST_DEEP:
        if side in ('west', 'south'):
            high[axis] = low[axis] + most
        else:
            low[axis] = high[axis] - most
    return low, high


def panes_left(building, layout, floor):
    """The panes beside a glass door that were taken for doors as well, as windows of the layout. Those that windows_of finds too are left to it."""
    out, known = [], survey.windows_of(building, layout) if getattr(building, 'large_panes', None) else []
    for at, size in getattr(building, 'large_panes', ()):
        one = {**survey.Door(building, at, size, layout).opening, 'window': True}
        axis = int(one['side'] in ('west', 'east'))
        one['low'][2] = max(one['low'][2], round(floor + 0.06, 4))
        if not any(w['side'] == one['side'] and w['low'][axis] < one['high'][axis] and w['high'][axis] > one['low'][axis] for w in known):
            out.append(one)
    return out


def starts_of(building, doors, own_places, shut=(), storey=0):
    """[(area, how many doors, start, box, ceiling, their numbers)]: the empty space behind each of the building's fake doors. shut: the numbers of
    those that stay as they are. storey: for a home of two, how high the lower one is; the ceiling is then that of the upper one."""
    out = []
    for number, door in enumerate(doors):
        if number in shut:
            continue
        first = survey.Door(building, *door)
        first.number = number
        size = np.subtract(first.opening['high'], first.opening['low'])
        if max(size[:2]) < survey.HUNG_DOOR - 0.12 or first.beside(own_places).any():
            continue
        floor = first.layout['origin'][2]
        windows = [w for w in apart([*survey.windows_of(building, first.layout), *panes_left(building, first.layout, floor)], floor) if floor < w['low'][2] and w['high'][2] < floor + storey + start_interior.HIGHEST_WINDOW]
        others = []
        for k, other in enumerate(doors):
            if k != number and k not in shut:
                others.append(survey.Door(building, *other, first.layout))
                others[-1].number = k
        others = [other for n, other in enumerate(others) if not any(too_near(other, one) for one in (first, *others[:n]))]
        others = [other for other in others if not other.beside(own_places).any() and on_a_floor(other.opening['low'][2] - first.opening['low'][2], storey)]
        part_leaves([first, *others])
        clear = first.clear()
        for chosen in ([first, *others], [first]) if others else ([first],):
            start = survey.start_of_interior(chosen, beside_doors([w for w in windows if not any(start_interior.in_door(w, d.opening) for d in chosen)], [d.opening for d in chosen]))
            found = best_box(start, clear, building, [o['high'][2] - floor - storey for o in start['openings'] if o.get('window')], storey, [d.opening for d in chosen])
            if found is None:
                continue
            low, high, ceiling = found
            if getattr(building, 'game', None):
                low, high = not_too_large(low, high, first.opening['side'])
            box, origin = (float(low[0]), float(high[0]), float(low[1]), float(high[1])), np.array(start['origin'])
            if any(on_edge(d.opening, box, origin) is None for d in chosen):
                if len(chosen) > 1:                      # those that are elsewhere stay shut
                    kept = [first, *(d for d in others if on_edge(d.opening, box, origin))]
                    if len(kept) == len(chosen) or len(kept) == 1 or on_edge(first.opening, box, origin) is None:
                        continue
                    start = survey.start_of_interior(kept, beside_doors([w for w in windows if not any(start_interior.in_door(w, d.opening) for d in kept)], [d.opening for d in kept]))
                    chosen = kept
                else:
                    continue
            area = (box[1] - box[0]) * (box[3] - box[2])
            out.append((area, len([o for o in start['openings'] if not o.get('window')]), start, box, float(ceiling), [d.number for d in chosen]))
    return sorted(out, key=lambda one: (-round(math.log(one[0] * (1 + 0.15 * (one[1] - 1))) / 0.03), -one[1], -one[0]))          # one more door is worth 15 % of the room


def start_with_doors(building, doors, own_places, collisions, things=None, storey=0, alone=False, must=None):
    """(the largest start of which every outer door can be used, {number of a door that stays shut: why}), or why there is none."""
    # must: the number of a door that has to be among them
    shut_by_hand = getattr(building, 'shut_by_hand', {})
    why, problems = {} if alone else dict(shut_by_hand), []
    while True:
        starts = [one for one in starts_of(building, doors, own_places, set(why), storey) if one[0] >= (storeys.LEAST_FLOOR if storey else LEAST_AREA) and (must is None or must in one[5])]
        for found in starts:
            _, _, start, (x0, x1, y0, y1), ceiling, numbers = found
            x, y, z = start['origin']
            layout = {**start, 'rooms': [{'low': [x + x0, y + y0, z], 'high': [x + x1, y + y1, z + storey + ceiling]}]}
            seconds = []
            try:
                refused = doorways.refused(layout, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(layout, where))], things, seconds)
            except ValueError as problem:                # what fills the building cannot be taken out of these rooms
                problems.append(str(problem))
                continue
            if not refused:
                return in_order(found, seconds), why
            # Those stay as the game has them. The others may have less room behind them, so it is all looked for again.
            why.update({numbers[one]: reason for one, reason in refused.items()})
            break
        else:
            # A door may be refused for what is in the way of rooms that suit another door too: each by itself, with rooms of its own.
            found = [] if alone or must is not None or len(doors) < 2 else [(start_with_doors(building, [door], own_places, collisions, things, storey, True), number)
                                                        for number, door in enumerate(doors) if number not in shut_by_hand]
            found = [(one, number) for one, number in found if not isinstance(one, str)]
            if found:
                (best, _), number = max(found, key=lambda one: one[0][0][0])
                return (*best[:5], [number]), {other: reason for other, reason in why.items() if other != number}
            reasons = ['door %d: %s' % one for one in why.items()] + list(dict.fromkeys(problems))
            return 'no room behind its %d doors' % len(doors) + (' (%s)' % '; '.join(reasons) if reasons else '')


def with_front_door(building, doors, front_door, *rest, least=FRONT_LEAST):
    """As start_with_doors, but with the front door among those that open, as long as the rooms behind it are not much smaller."""
    largest = start_with_doors(building, doors, *rest)
    if isinstance(largest, str) or front_door is None or front_door in largest[0][5]:
        return largest
    found = start_with_doors(building, doors, *rest, must=front_door)
    return largest if isinstance(found, str) or found[0][0] < least * largest[0][0] else found


def or_with_wing(building, chosen, doors, points, front_door, collisions, things):
    """The start with the front door, or the largest one where that door is in a part that sticks out, when that gives more rooms: so in a house like an L."""
    largest = start_with_doors(building, doors, things[1], collisions, things[0])
    if isinstance(largest, str) or front_door in largest[0][5] or largest[0][0] < MORE_ROOM * chosen[0][0]:
        return chosen
    whole = [with_annexes(building, one, doors, points, collisions, things)[0][0] for one in (chosen, largest)]
    return largest if front_door in whole[1][5] and whole[1][0] > 0.9 * whole[0][0] else chosen


def in_order(found, seconds):
    """A start with the doors that one comes in by before those to a balcony, and those of the ground floor before those above."""
    area, count, start, box, ceiling, numbers = found
    outer = [o for o in start['openings'] if not o.get('window')]
    order = sorted(range(len(outer)), key=lambda n: (abs(outer[n]['low'][2] - start['origin'][2]) > 0.8, n in seconds, bool(outer[n].get('pair')), n))
    start = {**start, 'openings': [*(outer[n] for n in order), *(o for o in start['openings'] if o.get('window'))], 'doorways': [start['doorways'][n] for n in order],
             'cutout': {**start['cutout'], 'boxes': [start['cutout']['boxes'][n] for n in order]}}
    return area, count, start, box, ceiling, [numbers[n] for n in order]


LEAST_PART, MOST_PART = 60, {'renu': 215}                # square metres of a shop in a part of a building; the others at most 300
WING = 0.45                                             # of the first rectangle, a part with a door that is not the front door: it is one room
MORE_ROOM = 1.08                                         # times the rooms with the front door in them
GLASS_WORTH = 9.0                                        # square metres for each metre of the glass that a shop shows its goods behind
CUSTOMERS = 2.5                                          # points for a glass door of two leaves
SHOP_LEAST, ALIKE = 0.4, 1.0                             # of the largest rooms, those behind the door of a shop; how much less than the best a door may look like its front


ENTRANCES = {'shop_ky_24_renu': (-3211.14, -6687.89)}     # in the building's own coordinates (re/doorsof.py)


def with_shop_front(points, start, usable=lambda found: True):
    """The start of a shop through the door that looks most like where customers come in and has the shop behind it, not a porch or the office next door;
    None when no such door opens. start: gives a start with that door among those that open, or why there is none; with None the largest. usable: whether a
    start can become a shop, as one that is far too large or has a room of the game in it cannot."""
    if not points:
        return None
    every = {door: start(door) for door in [None] + [door for door in range(len(points)) if points[door] >= max(points) - ALIKE]}
    every = {door: found for door, found in every.items() if not isinstance(found, str) and usable(found)}
    largest = max((found[0][0] for found in every.values()), default=0)
    for door in sorted((door for door in every if door is not None), key=lambda one: -points[one]):
        if every[door][0][0] >= SHOP_LEAST * largest:
            return every[door] if None not in every or door not in every[None][0][5] else every[None]
    return None


def beside_own_rooms(game, chosen, door, most_area=300):
    """The largest part of a start, with this door in one of its walls, where the game has no room of its own, not larger than a shop is; or None."""
    (_, _, start, box, ceiling, numbers), why = chosen
    points = [place for place in places_in_own_rooms(game, start, ceiling)]
    points = np.concatenate(points)[:, :2] if points else np.zeros((0, 2))
    points = points[(points[:, 0] > box[0] - 0.5) & (points[:, 0] < box[1] + 0.5) & (points[:, 1] > box[2] - 0.5) & (points[:, 1] < box[3] + 0.5)]
    outer, origin = [o for o in start['openings'] if not o.get('window')], np.array(start['origin'])
    if door not in numbers or len(numbers) != len(outer):
        return None
    own, parts = outer[numbers.index(door)], [tuple(box)]
    if len(points):
        (a, b), (c, d) = points.min(axis=0) - 0.6, points.max(axis=0) + 0.6
        parts = [(box[0], a, box[2], box[3]), (c, box[1], box[2], box[3]), (box[0], box[1], box[2], b), (box[0], box[1], d, box[3])]
    best = None
    for part in parts:
        if min(part[1] - part[0], part[3] - part[2]) < LEAST_DEEP or on_edge(own, part, origin) is None:
            continue
        axis = 0 if own['side'] in ('west', 'east') else 1
        most = most_area / (part[3 - 2 * axis] - part[2 - 2 * axis])                  # what is too deep ends nearer to the door
        low, high = part[2 * axis], part[2 * axis + 1]
        low, high = (low, min(high, low + most)) if own['side'] in ('west', 'south') else (max(low, high - most), high)
        part = (low, high, *part[2:]) if axis == 0 else (*part[:2], low, high)
        area = (part[1] - part[0]) * (part[3] - part[2])
        if best is None or area > best[0]:
            best = area, part
    if best is None:
        return None
    area, part = best
    stay = [n for n, o in enumerate(outer) if on_edge(o, part, origin)]
    for number in reversed(range(len(outer))):
        if number not in stay:
            start = without_door(start, number)
    start = {**start, 'openings': [o for o in start['openings'] if not o.get('window') or on_edge(o, part, origin)]}
    return (area, len(stay), start, part, ceiling, [numbers[n] for n in stay]), why


def by_front(chosen, points):
    """A start with the door that looks most like the front door first: the counter, and all that a customer sees, goes by that one. points: of every door of the building."""
    (area, count, start, box, ceiling, numbers), why = chosen
    outer = [o for o in start['openings'] if not o.get('window')]
    if len(outer) < 2 or len(numbers) != len(outer) or max(numbers) >= len(points):
        return chosen
    order = sorted(range(len(outer)), key=lambda n: -points[numbers[n]])
    start = {**start, 'openings': [*(outer[n] for n in order), *(o for o in start['openings'] if o.get('window'))], 'doorways': [start['doorways'][n] for n in order],
             'cutout': {**start['cutout'], 'boxes': [start['cutout']['boxes'][n] for n in order]}}
    return (area, count, start, box, ceiling, [numbers[n] for n in order]), why


def storey_heights(building, doors, front_door=None):
    """How high the lower of two storeys can be behind any of the doors, the likeliest first. front_door: the number of the one that counts for three."""
    votes = {}
    for number, door in enumerate(doors):
        if number in getattr(building, 'shut_by_hand', {}):
            continue
        first = survey.Door(building, *door)
        floor = first.layout['origin'][2]
        levels = [survey.Door(building, *other, first.layout).opening['low'][2] for other in doors]
        for place, height in enumerate(storeys.heights_of(apart(survey.windows_of(building, first.layout)), levels, floor, survey.EYE + first.clear()['up'])[:3]):
            votes[height] = votes.get(height, 0) + (3 - place) * (3 if number == front_door else 1)
    return sorted(votes, key=lambda height: (-votes[height], height))


def openings_of(start, box):
    """(outer doors, windows) as plans.py wants them."""
    origin, doors, windows = np.array(start['origin']), [], []
    for opening in start['openings']:
        found = on_edge(opening, box, origin)
        if found is None:
            continue
        side, first, last = found
        if opening.get('window'):
            windows.append(plans.Opening(side, first, last, opening['low'][2] - origin[2], opening['high'][2] - origin[2]))
        else:
            middle, half = (first + last) / 2, (last - first) / 2 + pairs.BESIDE if opening.get('pair') else plans.DOOR / 2
            door = plans.Opening(side, middle - half, middle + half)
            door.up = opening['low'][2] - origin[2]
            door.outer = abs(door.up) < 0.8              # the others are to a balcony
            doors.append(door)
    return doors, windows


def gates_of(look, start, box):
    """The garage doors of the building that are in the outer walls of these rooms, on the ground floor. A small house needs that room to live in."""
    out = []
    if (box[1] - box[0]) * (box[3] - box[2]) < garage.LEAST_HOUSE and not look.get('only garage'):
        return out
    for place, size in look.get('gates', ()):
        middle = room_pack.in_layout(start, np.array([place]))[0] - start['origin']
        if abs(middle[2] - size[2] / 2) < 0.7 and (gate := garage.opening_of(middle, size, *box)):
            out.append(gate)
    return out


def make(name, model, start, box, ceiling, look, seed, folder, names=None):
    """(cost, home, plan) of one try; None when it did not work out."""
    rng = random.Random('%s %d' % (name, seed))
    doors, windows = openings_of(start, box)
    if not doors:
        return None
    parts = look.get('annexes') or ()
    front_part = any(out.door for out in parts)
    doors, _ = with_ways(doors, parts)
    space = plans.Box(*box, doors, [w for w in windows if w.high < ceiling + 0.05], gates=gates_of(look, start, box))
    fixed = shops.KINDS[look['shop']].get('plan') if 'shop' in look else None
    plan = fixed(space, rng) if fixed else shop_plan(space, look['shop'], rng) if 'shop' in look else plans.best_plan(space, rng, names)
    if plan is None:
        return None
    if 'shop' in look:
        start = without_shop_windows(start, plan)
    interior = interior_of(name, start, describe(plan, look.get('shop')), last=front_part)
    home = home_of(interior, name, folder)
    x0, x1, y0, y1 = box
    for room in plan.rooms.values():
        home.paper(look['papers'][room.name], *grown(room, box))
    for out in parts:
        home.way(out.side, (out.first + out.last) / 2, out.last - out.first, ceiling - 0.2)
    home.shell(x0, x1, y0, y1, ceiling)
    if look.get('raise'):
        where = next(plan.rooms[n] for n in raised.ROOMS if n in plan.rooms) if any(n in plan.rooms for n in raised.ROOMS) else None
        higher = where and raised.find(look['over'], where, ceiling, look['raise'])
        if higher:
            raised.build(home, higher, look.get('called'), name)
    reveals.close(home)
    walls_and_floors(home, plan, look, box)
    begin = add_annexes(home, plan, look, box, start, ceiling)
    spaces = shops.furnish(home, plan, look, rng, ceiling) if 'shop' in look else furnish.furnish(home, plan, look, rng)
    if 'shop' in look:
        finish.shop(home, plan, look['shop'], name)
        shut_doors.hang(home, plan, name, shop=True)
        inner_doors.hang(home, plan, spaces, 'shop', 0, name, inner_doors.AT_WORK)
    else:
        finish.finish(home, plan, look.get('called'), name, look['story'].state)
        garage.doors(home, plan, name)
        shut_doors.hang(home, plan, name)
        inner_doors.hang(home, plan, spaces, look.get('called'), look['story'].state, name)
    shut = furnish.cannot_reach(plan, spaces, begin or inside_of(plan, doors[0]))
    if fixed:                                            # units that one walks into from the street, each through its own door
        shut = [n for n in shut if all(n in furnish.cannot_reach(plan, spaces, inside_of(plan, door)) for door in doors[1:])]
    half_baths(spaces)
    lacks = sorted({what for s in spaces.values() for what in s.lacks})
    return price_of(plan, spaces, shut), home, plan, shut, space, lacks


def shop_plan(space, kind, rng):
    """The parts of a business, as large as they are in a real one, with the walls gone between what is one to its guests."""
    names = shops.program(space.area, kind)
    if not shops.zones.program(kind, space.area):
        return plans.best_plan(space, rng, names, fits=shops.fits)
    with shops.zones.sized(kind, names):
        found = []
        for _ in range(4):                               # only a ready plan has the doors between its rooms, and those can take the wall that the counter needs
            plan = plans.best_plan(space, rng, names, fits=lambda rooms: shops.fits(rooms) + shops.zones.cost(kind, rooms) + shops.zones.entrance(rooms, space.doors[0]))
            if plan:
                found.append((plan.cost + shops.zones.counter_wall(kind, plan.rooms['shop'], 0.0), len(found), plan))
            if not plan or not shops.zones.counter_wall(kind, plan.rooms['shop'], 0.0):
                break
        plan = min(found)[2] if found else None
    if plan:
        shops.zones.open_up(plan, kind)
    return plan


WAY_HIGH, DOORSTEP = 2.1, 0.2                            # metres: how high the way counts as in a plan; how much higher or lower than the floor the old door may hang


def with_ways(doors, parts):
    """(the outer doors with the ways to the parts that stick out, those ways). Who comes in through such a part comes from there, so that way is first."""
    ways = [plans.Opening(out.side, out.first, out.last, 0, WAY_HIGH) for out in parts]
    for way, out in zip(ways, parts):
        way.side_room = not out.door
    return [*(way for way, out in zip(ways, parts) if out.door), *doors, *(way for way, out in zip(ways, parts) if not out.door)], ways


def add_annexes(home, plan, look, box, start, ceiling):
    """All of them. Gives where one stands who comes in by the front door, if that is in one."""
    begins = [add_annex(home, plan, look, box, start, ceiling, out, 'annex' + str(number or '')) for number, out in enumerate(look.get('annexes') or (), 0)]
    return next((begin for begin in begins if begin), None)


def add_annex(home, plan, look, box, start, ceiling, out, called):
    """Makes the part that sticks out, open to the room that it is against, and gives where one stands who comes in there. It is a room of the plan from then on."""
    kept_ = {name: getattr(home, name) for name in ('room_number', 'space', 'ceiling', 'ways', 'floors')}
    against = next(room for room in plan.rooms.values() if any(door.side == out.side and abs(door.start - out.first) < 1e-6 for door in room.doors))
    x0, x1, y0, y1 = out.box(box)
    home.paper(look['papers'][against.name], x0 - 0.1, x1 + 0.1, y0 - 0.1, y1 + 0.1)
    home.ways = {side: way for side, way in getattr(home, 'every_way', ()) if side == out.side and abs(way.start - out.first) < 0.01}
    home.hall(out.side, out.first, out.last, out.length, ceiling)
    doors, windows = openings_of(start, (x0, x1, y0, y1))
    room = plans.Room(called, x0, x1, y0, y1, [door for door in doors if door.outer], [w for w in windows if w.high < ceiling + 0.05])
    back = plans.OPPOSITE[out.side]
    begin = furnish.at_side(room, room.doors[0].side, 0.6, room.doors[0].middle) if out.door else None
    room.doors.append(plans.Opening(back, out.first, out.last))
    look['papers'][called], look['floors'][called] = look['papers'][against.name], look['floors'][against.name]
    edge, near = against.wall(out.side), room.wall(back)
    along = 'y' if out.side in ('east', 'west') else 'x'
    plan.passages += [(along, edge, out.first, out.last), (along, near, out.first, out.last)]
    low, high = sorted((edge, near))
    kind = look['floors'][against.name]
    home.floor(kind, x0, x1, y0, y1)
    home.floor(kind, *((low, high, out.first, out.last) if along == 'y' else (out.first, out.last, low, high)))
    plan.rooms[called] = room
    plan.links.append((against.name, called))
    for name, value in kept_.items():
        setattr(home, name, value)
    return begin


def with_annexes(building, chosen, doors, points, collisions, things, most=3, front_part=True):
    """(the start, its parts that stick out): first the one with the front door in it, then those without a door, one at a side at most. points: how much each door
    looks like the front door; one is only looked for that does so more than all that open already."""
    x0, x1, y0, y1 = chosen[0][3]
    parts, largest_box = [], (x1 - x0) * (y1 - y0)
    opened = max((points[number] for number in chosen[0][5] if number < len(points)), default=-99.0)
    for number in sorted(range(len(points)), key=lambda one: -points[one]) if front_part else ():
        if points[number] <= opened:
            break
        chosen, found = annex_with(building, chosen, doors, number, collisions, things)
        if found:
            parts.append(found)
            break
    while len(parts) < most:
        chosen, found = annex_beside(building, chosen, doors, collisions, things, parts)
        if not found and front_part:                     # or one with a door of its own, that is not the front door
            for number in sorted(range(len(points)), key=lambda one: -points[one]):
                more, found = annex_with(building, chosen, doors, number, collisions, things)
                if found and (not annex.WORTH_IT < found.area < WING * largest_box or any(touch(found.box(chosen[0][3]), one.box(chosen[0][3])) for one in parts)):
                    found = None
                if found:
                    chosen = more
                    break
        if not found:
            break
        parts.append(found)
    return chosen, parts


DEEP_IN_A_HOME, NICHES = 0.42, 5                         # metres from the face of a wall to the glass that are too many; and how many niches at most
BAY, BAYS, SHALLOW = 3.2, 3, 0.75                         # metres that the space behind a shop window goes on beyond the wall with the door, at most and at least, and how many
MOST_OF_IT, OF_GLASS = 0.5, 0.9                          # of a window that is seen from a room; and metres of it at least


def within(windows, rects, origin):
    """The windows, each no wider than the wall of the room that it is in: glass goes on behind the wall at its side."""
    out = []
    for window in windows:
        along = 1 if window['side'] in ('west', 'east') else 0
        low, high = list(window['low']), list(window['high'])
        for rect in rects if not any(on_edge(window, rect, origin) for rect in rects) else ():
            first, last = (rect[2 * along + k] + origin[along] + (1 - 2 * k) * (IN_CORNER + 0.01) for k in (0, 1))
            first, last = max(first, low[along]), min(last, high[along])
            part = {**window, 'low': [first if k == along else low[k] for k in range(3)], 'high': [last if k == along else high[k] for k in range(3)]}
            if last - first > max(OF_GLASS, MOST_OF_IT * (high[along] - low[along])) and on_edge(part, rect, origin):
                window = part
                break
        out.append(window)
    return out


def with_bays(building, chosen, collisions, things, parts):
    """The same for the spaces behind the windows of a shop whose door lies further back than its glass: that is where it shows what it has."""
    (area, count, start, box, ceiling, numbers), why = chosen
    parts, origin = list(parts), np.array(start['origin'])
    outer = [o for o in start['openings'] if not o.get('window')]
    walls_ = walls_there(building, start, ceiling, ((np.array(outer[0]['low']) + outer[0]['high']) / 2 - origin)[:2])
    start = {**start, 'openings': [*outer, *within([o for o in start['openings'] if o.get('window')], [box, *(part.box(box) for part in parts)], origin)]}
    for window in sorted((o for o in start['openings'] if o.get('window')), key=lambda o: -float(np.max(np.subtract(o['high'], o['low'])[:2]))):
        if walls_ is None or len(parts) >= BAYS or any(on_edge(window, rect, origin) for rect in (box, *(part.box(box) for part in parts))):
            continue
        low, high = (np.array(window[end], float) - origin for end in ('low', 'high'))
        found = annex.find(walls_, box, (((low + high) / 2)[:2], window['side'], float(max((high - low)[:2])) / 2), largest, SHALLOW)
        if found is None or found.side != window['side'] or found.length > BAY or any(touch(found.box(box), one.box(box)) for one in parts) or area + found.area > MOST_SHOP:
            continue
        rooms_ = [{'low': [*(origin[:2] + (a, c)), origin[2]], 'high': [*(origin[:2] + (b, d)), origin[2] + ceiling]} for a, b, c, d in (box, *(one.box(box) for one in (*parts, found)))]
        try:
            refused = doorways.refused({**start, 'rooms': rooms_}, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(start, where))], things[0], [])
        except ValueError:
            continue
        if not refused:
            parts.append(found._replace(door=False))
            area += found.area
            start['openings'] = [*outer, *within([o for o in start['openings'] if o.get('window')], [box, *(part.box(box) for part in parts)], origin)]
    return ((area, count, start, box, ceiling, numbers), why), parts


def with_niches(building, chosen, collisions, things, parts):
    """A home with the rooms going on to the windows that would be deep in a wall, as in that of a bunker: from floor to ceiling, as wide as those windows."""
    (area, count, start, box, ceiling, numbers), why = chosen
    parts, origin = list(parts), np.array(start['origin'])
    outer = [o for o in start['openings'] if not o.get('window')]
    walls_ = walls_there(building, start, ceiling, ((np.array(outer[0]['low']) + outer[0]['high']) / 2 - origin)[:2])
    if walls_ is None:
        return chosen, parts
    made = []
    for side in annex.WAY_OUT:
        axis = 0 if side in ('west', 'east') else 1
        rects = [box, *(part.box(box) for part in parts)]
        deep = [o for o in start['openings'] if o.get('window') and o['side'] == side and not any(on_edge(o, rect, origin, DEEP_IN_A_HOME) for rect in rects) and on_edge(o, box, origin)]
        while deep and len(made) < NICHES:
            found = annex.niche(walls_, box, side, [(o['low'][1 - axis] - origin[1 - axis], o['high'][1 - axis] - origin[1 - axis], (o['low'][axis] + o['high'][axis]) / 2 - origin[axis]) for o in deep])
            if found is None:
                break
            rect = found.box(box)
            left = [o for o in deep if not on_edge(o, rect, origin)]
            if len(left) == len(deep) or any(touch(rect, one.box(box)) for one in (*parts, *made)):
                break
            deep = left
            rooms_ = [{'low': [*(origin[:2] + (a, c)), origin[2]], 'high': [*(origin[:2] + (b, d)), origin[2] + ceiling]} for a, b, c, d in (*rects, *(one.box(box) for one in made), rect)]
            try:
                refused = doorways.refused({**start, 'rooms': rooms_}, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(start, where))], things[0], [])
            except ValueError:
                continue
            if not refused:
                made.append(found)
    return chosen, [*parts, *made]


def touch(a, b):
    """Whether two rectangles, (x0, x1, y0, y1), are in one another, or with less than a wall between them."""
    return a[0] < b[1] + 0.3 and b[0] < a[1] + 0.3 and a[2] < b[3] + 0.3 and b[2] < a[3] + 0.3


ROOF_AT_MOST = 6.0                                       # metres over somebody's eyes


def roofed(building, start, rect):
    """Whether the building has a roof or a floor over all of a rectangle, seen from inside."""
    x, y, z = start['origin']
    for a in np.linspace(rect[0] + 0.3, rect[1] - 0.3, 4):
        for b in np.linspace(rect[2] + 0.3, rect[3] - 0.3, 4):
            if survey.clear_way(building.triangles, np.array(room_pack.turned(start, [x + a, y + b, z + 1.6])), np.array([0, 0, 1.0])) > ROOF_AT_MOST:
                return False
    return True


def annex_beside(building, chosen, doors, collisions, things, others=()):
    """(the start, a part of the house against its rooms without an outer door), so that they follow the shape of the building; or (the start, None)."""
    (area, count, start, box, ceiling, numbers), why = chosen
    outer = [o for o in start['openings'] if not o.get('window')]
    walls_ = walls_there(building, start, ceiling, ((np.array(outer[0]['low']) + outer[0]['high']) / 2 - start['origin'])[:2])
    found = annex.beside(walls_, box, lambda rect: roofed(building, start, rect), largest, {one.side for one in others}) if walls_ is not None else None
    if found is None or area + found.area > MOST_SHOP:
        return chosen, None
    rect, (x, y, z) = found.box(box), start['origin']
    if any(on_edge(survey.Door(building, *door, start).opening, rect, np.array(start['origin'])) for door in doors):
        return chosen, None                              # a door that does not open would be in it: that one is told about already
    rooms_ = [{'low': [x + a, y + c, z], 'high': [x + b, y + d, z + ceiling]} for a, b, c, d in (box, *(one.box(box) for one in others), rect)]
    try:
        refused = doorways.refused({**start, 'rooms': rooms_}, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(start, where))], things[0], [])
    except ValueError:
        return chosen, None
    return (chosen, None) if refused else (((area + found.area, count, start, box, ceiling, numbers), why), found)


def annex_with(building, chosen, doors, front_door, collisions, things):
    """(the start with the front door in a part that sticks out, that part), or (what it was, None) when the front door opens already or is in no such part."""
    (area, count, start, box, ceiling, numbers), why = chosen
    if front_door in numbers or front_door in getattr(building, 'shut_by_hand', {}):
        return chosen, None
    door, origin = survey.Door(building, *doors[front_door], start), np.array(start['origin'])
    low, high = (np.array(door.opening[end], float) - origin for end in ('low', 'high'))
    if abs(low[2]) > DOORSTEP or door.beside(things[1]).any():
        return chosen, None
    middle, wide = ((low + high) / 2)[:2], float(max((high - low)[:2]))
    walls_ = walls_there(building, start, ceiling, middle)
    found = annex.find(walls_, box, (middle, door.opening['side'], wide), largest) if walls_ is not None else None
    if found is None or area + found.area > MOST_SHOP:
        return chosen, None
    outer = [o for o in start['openings'] if not o.get('window')]
    x0, x1, y0, y1 = found.box(box)
    if on_edge(door.opening, (x0, x1, y0, y1), origin) is None:
        return chosen, None
    windows = [w for w in start['openings'] if w.get('window') and not start_interior.in_door(w, door.opening)]
    more = {**start, 'openings': [*outer, door.opening, *windows], 'doorways': [*start['doorways'], door.doorway],
            'cutout': {**start['cutout'], 'boxes': [*start['cutout']['boxes'], door.cut]}}
    x, y, z = origin
    rooms_ = [{'low': [x + a, y + c, z], 'high': [x + b, y + d, z + ceiling]} for a, b, c, d in (box, (x0, x1, y0, y1))]
    try:
        refused = doorways.refused({**more, 'rooms': rooms_}, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(start, where))], things[0], [])
    except ValueError as problem:
        refused = {len(outer): str(problem)}
    if refused:
        why = {**why, front_door: 'the part that it is in cannot be opened: ' + '; '.join(refused.values())}
        return (chosen[0], why), None
    return ((area + found.area, count + 1, more, box, ceiling, [*numbers, front_door]), why), found


def interior_of(name, start, description, height=0, last=False):
    """The interior file before it has rooms. last: whether its last outer door is the front door, and not the first."""
    opening = [o for o in start['openings'] if not o.get('window')][-1] if last else start['openings'][0]
    out = np.array([*start_interior.WAY_OUT[opening['side']], 0])
    floor = start['origin'][2]
    spot = room_pack.turned(start, [*((np.array(opening['low']) + opening['high']) / 2 + out * start_interior.IN_FRONT)[:2], floor + 1])
    facing_in = math.radians(start['heading'] + start_interior.rooms.WALL_TURN[opening['side']])
    return {'name': name, 'author': 'the generator of the Windows version', 'description': description,
            'outside': [round(v, 2) for v in (*spot, (facing_in + math.pi) % (2 * math.pi) - math.pi)], **start, 'openings': [one for o in start['openings'] for one in pairs.split(o)],
            'rooms': [], 'items': [item for o in start['openings'] if not o.get('window') for item in pairs.items(o, pairs.floor_at(floor, o, height))]}


def home_of(interior, name, folder):
    path = folder / (name + '.json')
    path.write_text(json.dumps(interior))
    home = Home(str(path)[:-5])
    home.outer = OUTER_THICK
    home.path = str(HERE / 'interiors' / (name + '.json'))
    # Upstream's keeps only what is outside, as it makes the frames of single doors itself.
    home.items += [item for item in interior['items'] if item['model'] in {frame[2] for frame in pairs.FRAMES} and not item.get('outside')]
    return home


def walls_and_floors(home, plan, look, box):
    """The inner walls and the floors of the storey that everything goes into now."""
    shut_doors.mark(plan, [door for door in look.get('shut_doors', ()) if abs(door.up - home.base) < DOORSTEP + 0.1])
    for along, first, last, at, middles in plan.walls:
        home.wall(along, first, last, at, middles)
    kinds = {name: look['floors'][name] for name in plan.rooms}
    for kind, upstairs in styles.SHEETS.items():
        if kind in kinds.values() and home.base:
            kinds = {name: upstairs if one == kind else one for name, one in kinds.items()}
        elif kind in kinds.values():
            sheet(home, kind, *box)
            kinds = {name: one for name, one in kinds.items() if one != kind}
    for name, kind in kinds.items():
        home.floor(kind, *grown(plan.rooms[name], box))


def sheet(home, kind, x0, x1, y0, y1):
    """One piece of floor under the whole house, as large as that: marble has no tiles, so one would see where pieces meet. The other floors go over it."""
    model, (wide, long) = rooms.FLOORS[kind][0][0], rooms.FLOORS[kind][0][2]
    x0, x1, y0, y1 = x0 - rooms.UNDER_WALL, x1 + rooms.UNDER_WALL, y0 - rooms.UNDER_WALL, y1 + rooms.UNDER_WALL
    turned = (x1 - x0 > y1 - y0) != (wide > long)
    across, along = (y1 - y0, x1 - x0) if turned else (x1 - x0, y1 - y0)
    home.floors += 1
    home.add(model, (x0 + x1) / 2, (y0 + y1) / 2, rooms.FLOOR_LIFT * home.floors, rooms.upright(90 * turned), (across / wide, along / long, 1))


def inside_of(plan, door):
    """Where one stands who has come in through an outer door."""
    return furnish.at_side(plan.rooms[next(n for n, r in plan.rooms.items() if door in r.doors)], door.side, 0.6, door.middle)


def without_shop_windows(start, plan):
    """Nobody sits on a toilet behind a shop window: there the wall goes on, and only a small window high up stays."""
    origin, gone = start['origin'], []
    for name in ('gents', 'ladies', 'bath', 'bath2'):
        room = plan.rooms.get(name)
        for window in list(room.windows) if room else ():
            if window.end - window.start > 1.0 or window.low < 1.2 and window.end - window.start > 0.5:
                axis = 0 if window.side in ('north', 'south') else 1
                gone += [id(o) for o in start['openings'] if o.get('window') and o['side'] == window.side
                         and abs((o['low'][axis] + o['high'][axis]) / 2 - origin[axis] - (window.start + window.end) / 2) < 0.1]
                room.windows.remove(window)
    return {**start, 'openings': [o for o in start['openings'] if id(o) not in gone]} if gone else start


def half_baths(*storeys_):
    """A second bathroom with only a toilet and a basin is what many American homes have: no fault, when there is a bath or a shower in another."""
    wet = [space for spaces in storeys_ for name, space in spaces.items() if name in ('bath', 'bath2')]
    if any('bath' not in space.lacks for space in wet):
        for space in wet:
            space.lacks.pop('bath', None)


def price_of(plan, spaces, shut):
    missing = [n for n, s in spaces.items() if n != 'hall' and not s.taken]
    return plan.cost + 30 * len(shut) + 10 * len(missing) + sum(bad for s in spaces.values() for bad in s.lacks.values()) - 0.05 * sum(len(s.taken) for s in spaces.values())


def make_two(name, model, start, box, ceiling, look, seed, folder, height):
    """As make, for a home of two storeys. In place of the plan it gives both, and the stairs."""
    rng = random.Random('%s %d' % (name, seed))
    storeys.set_height(height)
    doors, windows = openings_of(start, box)
    low, high = [], []
    for window in windows:
        if window.high < height - storeys.STAIRS_THICK - 0.02:
            low.append(window)
        elif window.low > height and window.high < height + ceiling:
            high.append(plans.Opening(window.side, window.start, window.end, window.low - height, window.high - height))
    if not doors or len(high) < storeys.LEAST_WINDOWS:
        return None
    parts = look.get('annexes') or ()
    front_part = any(out.door for out in parts)
    doors, ways = with_ways(doors, parts)
    for way in ways:
        way.outer = True                                 # on the ground floor; it is no door of its own any more once the plan is there
    spaces_below = plans.Box(*box, [d for d in doors if d.outer], low, gates=gates_of(look, start, box))
    spaces_above = plans.Box(*box, [d for d in doors if not d.outer], high)
    found = storeys.two_plans(spaces_below, spaces_above, rng)
    if found is None:
        return None
    _, lower, upper, stairs = found
    home = home_of(interior_of(name, start, 'A home of two storeys, made by the generator: %s; upstairs %s.' % (rooms_of(lower), rooms_of(upper)), height, last=front_part), name, folder)
    x0, x1, y0, y1 = box
    for number, plan in enumerate((lower, upper)):
        for room in plan.rooms.values():
            home.paper_of(number, look['papers'][room.name], *grown(room, box))
    for out, way in zip(parts, ways):
        way.outer = False
        home.way(out.side, (out.first + out.last) / 2, out.last - out.first, rooms.BETWEEN - 0.2)
    home.shell(x0, x1, y0, y1, ceiling, storeys=2)
    reveals.close(home)
    space, home.space = home.space, (x0 - 1e-6, x1 + 1e-6, y0 - 1e-6, y1 + 1e-6)       # stairs right against a wall are not outside it by a rounding
    home.stairs(stairs.x, stairs.y, stairs.up)
    home.space = space
    cost, shut, lacks = 0, [], set()
    for number, (plan, begin, end) in enumerate(((lower, inside_of(lower, doors[0]), stairs.foot()), (upper, stairs.top(), None))):
        home.storey(number)
        walls_and_floors(home, plan, look, box)
        if not number:
            begin = add_annexes(home, plan, look, box, start, rooms.BETWEEN) or begin
        holds = next(n for n, room in plan.rooms.items() if storeys.within(stairs.hole, room))
        spaces = furnish.furnish(home, plan, look, rng, {holds: (stairs.hole, stairs.step_off if number else stairs.step_on, storeys.shut_off(plan.rooms[holds], stairs.hole))})
        finish.finish(home, plan, look.get('called'), name, look['story'].state)
        garage.doors(home, plan, name)
        shut_doors.hang(home, plan, name)
        inner_doors.hang(home, plan, spaces, look.get('called'), look['story'].state, name)
        away = furnish.cannot_reach(plan, spaces, begin, end)
        cost += price_of(plan, spaces, away)
        shut += [('upstairs ' if number else '') + room for room in away]
        lacks |= {('upstairs ' if number else '') + what for s in spaces.values() for what in s.lacks}
    storeys.without_lights(home, stairs)
    storeys.stretched(home, height)
    if not stairway.keeps_steel(look.get('called'), look['story'].state, name):
        stairway.of_wood(home, look.get('called'), name, next(room for room in lower.rooms.values() if storeys.within(stairs.hole, room)))
    return cost, home, (lower, upper, stairs), shut, (spaces_below, spaces_above), sorted(lacks)


def cover_floors(home, plan, look, shapes, box, hole=None):
    """Pieces of floor over what the notches in the edges of the others leave bare, on the storey that everything goes into now. hole: that of the stairs."""
    origin = np.array(home.interior['origin']) + [0, 0, home.base]
    parts = [(r.x0, r.x1, r.y0, r.y1) for r in plan.rooms.values()] if look.get('villa') else [box]      # a villa is not one rectangle
    whole_room = [{'low': (origin + [a, c, 0]).tolist(), 'high': (origin + [b, d, 2]).tolist()} for a, b, c, d in parts]
    over_hole = [] if hole is None else [({'model': 'floor of a hole'}, np.array([[(hole[0], hole[2], 0), (hole[1], hole[2], 0), (hole[1], hole[3], 0)], [(hole[0], hole[2], 0), (hole[1], hole[3], 0), (hole[0], hole[3], 0)]], float))]
    for number in range(4):
        items = [(item, shapes.placed(item, origin)) for item in home.items if check.is_floor(item['model'])] + over_hole
        places = check.bare({'rooms': whole_room}, items, origin)
        for x0, x1, y0, y1, _ in places:
            room = min(plan.rooms.values(), key=lambda r: math.hypot(max(r.x0 - (x0 + x1) / 2, 0, (x0 + x1) / 2 - r.x1), max(r.y0 - (y0 + y1) / 2, 0, (y0 + y1) / 2 - r.y1)))
            kind, whole = look['floors'][room.name], grown(room, box)
            # The same floor again: its pattern goes on from the one below, so nobody sees where it begins. It has notches too, so each round reaches further.
            more = 0.35 + 0.25 * number
            home.patch(kind, max(x0 - more, whole[0] - 0.05), min(x1 + more, whole[1] + 0.05), max(y0 - more, whole[2] - 0.05), min(y1 + more, whole[3] + 0.05))
        if not places:
            break


def flatten(interior, shapes, level=0.0):
    """Pieces of floor that go over each other must not be as high as each other, or they flicker. The builder of rooms lays each a little higher than
    the one before, which in a large hall comes to 13 cm, and to a step of 9 between two rows. Here each is only as high as those it touches ask for."""
    base, laid, pieces = interior['origin'][2] + level, [], []
    for item in interior['items']:
        if check.is_floor(item['model']) and item.get('laid') != stoop.STEP and abs(item['position'][2] - base) < 0.3 and (shape := shapes.placed(item, interior['origin'])) is not None:
            (x0, y0), (x1, y1) = shape.reshape(-1, 3).min(axis=0)[:2], shape.reshape(-1, 3).max(axis=0)[:2]
            pieces.append((item, (x0, x1, y0, y1)))

    much = {}
    for item, (x0, x1, y0, y1) in pieces:
        much[item['model']] = much.get(item['model'], 0) + (x1 - x0) * (y1 - y0)
    much.update(dict.fromkeys((rooms.FLOORS[kind][0][0] for kind in styles.SHEETS), 0))      # what is under all others mends nothing

    def mends(piece):
        """Whether it closes a gap in a floor of another kind: it goes under that, so that only the gap shows it."""
        item, (x0, x1, y0, y1) = piece
        x, y = np.meshgrid(np.linspace(x0 + 0.05, x1 - 0.05, 12), np.linspace(y0 + 0.05, y1 - 0.05, 12))
        over = np.zeros_like(x, dtype=bool)
        for other, (a, b, c, d) in pieces:
            if much[other['model']] > much[item['model']]:
                over |= (x > a) & (x < b) & (y > c) & (y < d)
        return over.mean() > 0.5
    under = {id(piece[0]) for piece in pieces if mends(piece)}
    for item, (x0, x1, y0, y1) in sorted(pieces, key=lambda piece: (id(piece[0]) not in under, piece[0]['position'][2])):
        near = [(number, below) for number, (a, b, c, d), below in laid if x0 < b + 0.02 and a < x1 + 0.02 and y0 < d + 0.02 and c < y1 + 0.02]
        lowest = 0 if id(item) in under else max((number for number, below in near if below), default=0)
        number = next(n for n in range(lowest + 1, lowest + len(laid) + 2) if n not in {number for number, _ in near})
        laid.append((number, (x0, x1, y0, y1), id(item) in under))
        item['position'][2] = round(base + rooms.FLOOR_LIFT * number, 4)


def set_on_floor(interior, shapes, level=0.0):
    """Puts what stands or lies on the floor on top of it, and what stands on that along with it. Pieces of floor that go over each other each lie a
    little higher, up to 6 cm above the room's own height: furniture would stand in the floor, and a rug lie under it."""
    origin, step = np.array(interior['origin']) + [0, 0, level], 0.05
    floors = np.concatenate([shapes.placed(item, origin) for item in interior['items'] if check.is_floor(item['model']) and abs(item['position'][2] - origin[2]) < 0.4])
    corner = floors[:, :, :2].reshape(-1, 2).min(axis=0)
    size = np.ceil((floors[:, :, :2].reshape(-1, 2).max(axis=0) - corner) / step).astype(int)
    tops = check.heights(floors[np.abs(floors[:, :, 2]).max(axis=1) < 0.3], corner, tuple(size), step)
    stands, others = [], []
    for item in interior['items']:
        z = item['position'][2] - origin[2]
        if check.is_floor(item['model']) or check.is_building(item['model']) or 'doorframe' in item['model'] or not -0.01 <= z < 2.2:
            continue
        shape = shapes.placed(item, origin)
        if shape is None:
            continue
        (x0, y0, _), (x1, y1, top) = shape.reshape(-1, 3).min(axis=0), shape.reshape(-1, 3).max(axis=0)
        (stands if z < 0.05 else others).append([item, z, (x0, x1, y0, y1), top, 0.0])
    for one in stands:
        item, z, (x0, x1, y0, y1), _, _ = one
        (a, c), (b, d) = ((np.array(at) - corner) / step for at in ((x0, y0), (x1, y1)))
        under = tops[max(int(c), 0):max(int(np.ceil(d)), 0), max(int(a), 0):max(int(np.ceil(b)), 0)]
        under = under[np.isfinite(under)]
        one[4] = float(np.percentile(under, 97)) if len(under) else 0.0
        lies = LIES if re.search('rug|mat_', item['model']) else 0.0 if 'toilet_brush' in item['model'] else z
        item['position'][2] = round(float(origin[2] + one[4] + lies), 4)
    for item, z, _, _, _ in others:
        x, y = item['position'][0] - origin[0], item['position'][1] - origin[1]
        below = [one for one in stands if one[2][0] - 0.03 <= x <= one[2][1] + 0.03 and one[2][2] - 0.03 <= y <= one[2][3] + 0.03 and one[3] > z - 0.35]
        if below:                                        # not what hangs on a wall
            lift = max(below, key=lambda one: one[3])[4]
            item['position'][2] = round(float(item['position'][2] + lift), 4)


def grown(room, box):
    """The room's rectangle to the middle of its inner walls."""
    half = THICK / 2
    return (room.x0 - half * (room.x0 > box[0]), room.x1 + half * (room.x1 < box[1]), room.y0 - half * (room.y0 > box[2]), room.y1 + half * (room.y1 < box[3]))


NAMES = {'great': 'living room with kitchen', 'studio': 'one room to live, cook and sleep in', 'living': 'living room', 'kitchen': 'kitchen', 'bath': 'bathroom', 'laundry': 'laundry',
         'study': 'study', 'hall': 'hall', 'dining': 'dining room', 'den': 'den', 'closet': 'walk-in closet', 'garage': 'garage'}


def rooms_of(plan):
    beds = sum(plans.like(name) in ('bed', 'bed2', 'bed3') for name in plan.rooms)
    parts = [NAMES[name] for name in ('great', 'studio', 'living', 'kitchen') if name in plan.rooms]
    parts += ['a bedroom' if beds == 1 else '%d bedrooms' % beds] if beds else []
    parts += [NAMES[name] for name in ('dining', 'den', 'bath', 'laundry', 'study', 'closet', 'garage') if name in plan.rooms]
    return ', '.join(parts)


def describe(plan, shop=None):
    if shop:
        return 'A shop, made by the generator: %s.' % shops.KINDS[shop]['name']
    return 'A home, made by the generator: %s.' % rooms_of(plan)


def turned_corners(layout, box):
    """The four corners of a room on the map."""
    turn, origin = math.radians(layout.get('heading', 0)), np.array(layout['origin'], float)
    corners = np.array([(x, y, box['low'][2]) for x in (box['low'][0], box['high'][0]) for y in (box['low'][1], box['high'][1])], float) - origin
    return origin + np.c_[corners[:, 0] * math.cos(turn) - corners[:, 1] * math.sin(turn), corners[:, 0] * math.sin(turn) + corners[:, 1] * math.cos(turn), corners[:, 2]]


def interior_in(building, name, rooms=None):
    """Another interior that is in the building already: one of upstream's, or a home that we have a recipe of. rooms: (layout, box) of the space
    that is to be used, to find also what another building has there. Buildings can stand within each other's outlines, with a jetty for example."""
    ours = [file.name[len('int_'):-len('.recipe')] for file in (*HERE.glob('recipes/*.recipe'), *HERE.glob('more/*/*.recipe'))]
    files = {file.stem: file for file in (HERE.parent / 'interiors').glob('*.json')}
    files.update({one: HERE / 'interiors' / (one + '.json') for one in ours if one not in files})
    for other, file in files.items():
        if other == name or not file.exists():
            continue
        layout = json.loads(file.read_text(encoding='utf-8'))
        cutout = layout.get('cutout') or {}
        if cutout.get('model') == building.cutout['model'] and np.linalg.norm(np.subtract(cutout['position'], building.cutout['position'])) < 1:
            return other
        for room in layout['rooms'] if rooms else ():
            if 'low' not in room:
                continue
            space, box = rooms
            low, high = np.array(box['low'], float), np.array(box['high'], float)
            place = room_pack.in_layout(space, turned_corners(layout, room))
            if (place.min(axis=0)[:2] < high[:2]).all() and (place.max(axis=0)[:2] > low[:2]).all() and place[0, 2] < high[2] and place[0, 2] + room['high'][2] - room['low'][2] > low[2]:
                return other
    return None


def main(game, name, model, style=None, seed=1, tries=6, quiet=False, wanted=None, most=2, shop=None, part=None):
    """shop: one of shops.KINDS, for a shop of one storey in place of a home.
    part: ([(x, y)], low, high, deep) of a building with more than one shop: the doors nearest to there, and no more of the building than so far to both sides
    of them (to the south or west, to the north or east) and behind it."""
    storeys.set_height(storeys.CLIMB)
    styles.extend(start_interior.rooms)
    lists = str(Path(game.members_path).parent)
    building = survey.find_building(None, model, lists)
    plans.CHOOSER.clear()
    tale, style = None, style or styles.style_for(model)
    if not shop or not shops.KINDS[shop].get('plan') or shops.KINDS[shop].get('glass'):    # the front of a shop is mostly of plain glass too; in a row the walls between the units come against it
        building.painted = building.painted + building.glass + (facade.fronts_of(building, game, check.Shapes(game)) if shop else [])
    if not shop:
        corners = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)) - building.layout['origin']
        yard = story.round_house(lists, building.layout['origin'], building.layout['heading'], corners.min(axis=0), corners.max(axis=0))
        signs = story.beside(yard) | story.quarter(lists, *building.layout['origin'][:2])
        tale = story.of(name, model, style, signs)
        tale.yard = tuple(yard)
        gates = [(room_pack.turned(building.layout, middle), size) for middle, size in facade.gates_of(building)]
        plans.CHOOSER.append(tale.rooms)
        if tale.household.looks and not wanted:
            style, wanted = styles.with_looks(style, tale.household.looks, random.Random('look ' + name))
    called, look = styles.look_for(style, name, wanted)
    look, scheme = colours.paint({**look, 'called': called, 'story': tale, 'plain': bool((not shop or not shops.KINDS[shop].get('plan')) and building.glass), 'gates': [] if shop else gates}, called, name, start_interior.rooms)
    if shop:
        called, most = shop, 1
        look = {**look, **shops.look(shop, name, start_interior.rooms), 'shop': shop, 'lists': str(Path(game.members_path).parent)}
    else:
        look = {**look, 'sets': kitchens.read(Path(game.members_path).parent, check.Shapes(game))}
    collisions = Collisions(game)
    survey.solid_pieces = collisions.pieces
    building.game = None if shop else game
    FRONT_WORTH[0] = GLASS_WORTH if shop else 0
    if not shop:
        size = np.ptp(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)), axis=0)
        start_interior.HIGHEST = max(start_interior.LOWEST, wanted_height(model, float(size[0] * size[1])))
        look['raise'] = raised.wish(model, float(size[0] * size[1]))
    taken = interior_in(building, name)
    if taken:
        return 'has an interior already: ' + taken
    doors = pairs.doors_of(building, model) + survey.doors_of(None, building.archive, building.layout, building.low, building.high)
    doors = facade.with_wide(building, pairs.whole(doors))
    doors += facade.doors_of(building, doors)            # the front door often has no collision of its own, and only shows
    if not shop:
        doors = [one for one in doors if not any(math.dist(one[0], at) < facade.SAME for at, _ in facade.french(building, doors))] + facade.french(building, doors)
    customers, doors = [], facade.not_doors(building, doors)
    if shop and not part:                                # they come in by a glass door of two leaves, of which each was found as a door, or as a window
        near = lambda one, others: any(math.dist(one[0][:2], at[:2]) < 0.75 and abs(one[0][2] - at[2]) < 1 for at, _ in others)
        customers = [*pairs.measured(building, model), *pairs.of_glass(doors)]
        customers += [one for one in facade.french(building, doors) if not near(one, customers)]
        doors = [one for one in doors if not near(one, customers)] + customers
        windows = [doors[number] for number in facade.hung_up(doors, *facade.AT_A_SHOP)]
        customers, doors = ([one for one in some if not any(one is other for other in windows)] for some in (customers, doors))
        building.large_panes = windows                   # they are windows all the same, down to the floor
    building.behind = facade.boxes_behind(building, customers)
    building.pockets = [] if shop or part else facade.pockets_behind(building)
    if not doors:
        return 'no fake door'
    doors = pairs.whole(doors)
    shown = facade.shown(building, doors, facade.parts_of(building, game, check.Shapes(game)))
    is_customers = lambda door: any(math.dist(door[0], at) < 0.3 for at, _ in customers)
    shown = [one for one in doors if is_customers(one) or any(one[0] is at for at, _ in shown)] if shown else shown
    if not shown:
        print(name + ': NONE of its doors looks like one from outside')
    elif len(shown) < len(doors) and not quiet:
        print('%s: %d of its %d doors are not to be seen as a door' % (name, len(doors) - len(shown), len(doors)))
    every = doors
    if shown:                                            # the numbers in SEEN_SHUT are of all doors that are known
        by_hand = {id(doors[number][0]): why for number, why in SEEN_SHUT.get(building.cutout['model'], {}).items() if number < len(doors)}
        building.shut_by_hand = {number: by_hand[id(door[0])] for number, door in enumerate(shown) if id(door[0]) in by_hand}
        doors = shown
    points = front.scores(building.layout, doors, Path(game.members_path).parent)
    points = [one + CUSTOMERS * is_customers(door) for one, door in zip(points, doors)]
    if name in ENTRANCES:                                # told by who walked there: the door with the shop's own name on it
        there = min(range(len(doors)), key=lambda one: math.dist(doors[one][0][:2], ENTRANCES[name]))
        points[there] += 20
    front_door = max(range(len(points)), key=lambda one: points[one]) if points else None
    if part:
        doors = [min(doors, key=lambda one: math.dist(one[0][:2], place)) for place in part[0]]
    below = None if shop else lambda home: garage_below(game, name, model, building, doors, collisions, look, scheme, seed, home)
    height = 0
    for storey in storey_heights(building, doors, front_door)[:3] if most > 1 else ():
        chosen = with_front_door(building, doors, front_door, game.own_places, collisions, things_on_map(game), storey)
        if not isinstance(chosen, str) and chosen[0][0] <= MOST_AREA:
            height = storey
            made = in_shape(building, chosen, doors, points, collisions, (things_on_map(game), game.own_places), 3, lambda chosen, parts, shut_, high: build(
                game, name, model, building, chosen, height, {**look, 'annexes': parts, 'shut_doors': shut_, 'raise': look.get('raise') if high else None}, scheme, called, seed, tries, quiet, below))
            if made and not made.startswith('too large'):
                return made
    storeys.set_height(storeys.CLIMB)
    chosen = None
    if shop:
        start_interior.HIGHEST = SHOP_HIGH
    if shop and not part:
        usable = lambda found: found[0][0] <= MOST_SHOP and not has_own_room(game, found[0][2], found[0][3], found[0][4])
        at_door = lambda must: start_with_doors(building, doors, game.own_places, collisions, things_on_map(game), must=must)
        chosen = with_shop_front(points, at_door, usable)
        if chosen is None:                               # a part of a large building, beside what the game has in it
            for door in sorted(range(len(points)), key=lambda one: -points[one]):       # the best one can be the door of the game's own shop
                found = at_door(door)
                found = None if isinstance(found, str) else beside_own_rooms(game, found, door, MOST_PART.get(shop, 300))
                if found and found[0][0] >= LEAST_PART:
                    chosen = found
                    break
    if shop and not part and chosen is None:             # customers come in through the large door, if there is one
        among = [*pairs.doors_of(building, model), *pairs.of_glass(doors)]
        high = facade.hung_up([*among, *doors], *facade.AT_A_SHOP)
        for wide in [one for number, one in enumerate(among) if number not in high]:
            one = start_with_doors(building, [wide], game.own_places, collisions, things_on_map(game))
            if not isinstance(one, str) and (chosen is None or one[0][0] > chosen[0][0]):
                chosen = one
        if chosen is None and (glass := [one for one in doors if max(one[1][:2]) < pairs.SINGLE]):        # not the one for those who work there
            chosen = start_with_doors(building, glass, game.own_places, collisions, things_on_map(game))
            chosen = None if isinstance(chosen, str) else chosen
    chosen = chosen or with_front_door(building, doors, None if part else front_door, game.own_places, collisions, things_on_map(game))
    if not shop and not part and not isinstance(chosen, str) and front_door in chosen[0][5]:
        chosen = or_with_wing(building, chosen, doors, points, front_door, collisions, (things_on_map(game), game.own_places))
    if isinstance(chosen, str) and shown and len(shown) < len(every):    # better by a door that one does not see than not at all; it is told, to be looked at
        print(name + ': NO ROOM behind the doors that one sees, so one that is not seen opens: ' + chosen[:120])
        building.shut_by_hand = SEEN_SHUT.get(building.cutout['model'], {})
        doors = every
        chosen = start_with_doors(building, every, game.own_places, collisions, things_on_map(game))
    if isinstance(chosen, str):
        return chosen
    if shop and not part and (most := shops.zones.most_of(shop)) and chosen[0][0] > most and max(chosen[0][5]) < len(points):
        # Nobody fills so much with what he sells: the rest of the building is not his. The part by the best door.
        less = beside_own_rooms(game, chosen, max(chosen[0][5], key=lambda one: points[one]), most)
        chosen = less if less and less[0][0] > LEAST_PART else chosen
    if shop and not part:
        chosen = by_front(chosen, points)
        if shops.KINDS[shop].get('plan'):
            chosen = street_doors(chosen)
    if part:
        chosen = only_part(chosen, *part[1:])
        start = chosen[0][2]                             # the first door is that of the shop itself
        turn = lambda o: 9e9 if o.get('window') else math.dist(room_pack.turned(start, [(a + b) / 2 for a, b in zip(o['low'], o['high'])])[:2], part[0][0])
        start['openings'].sort(key=turn)
    chosen = ground.lifted(chosen, name)
    if part:
        return build(game, name, model, building, chosen, 0, look, scheme, called, seed, tries, quiet, below) or 'no plan for %.0f m2' % chosen[0][0]
    shaped = lambda chosen: in_shape(building, chosen, doors, points, collisions, (things_on_map(game), game.own_places), 0 if shop else 3, lambda chosen, parts, shut_, high: build(
        game, name, model, building, chosen, 0, {**look, 'annexes': parts, 'shut_doors': shut_, 'raise': look.get('raise') if high else None}, scheme, called, seed, tries, quiet, below))
    made = shaped(chosen)
    if not made and not shop:                            # the rooms behind the front door are too narrow to live in, and others are not
        others = [start_with_doors(building, doors, game.own_places, collisions, things_on_map(game), must=must) for must in (None, *range(len(doors)))]
        others = sorted((one for one in others if not isinstance(one, str) and set(one[0][5]) != set(chosen[0][5])), key=lambda one: -one[0][0])
        for other in others:
            made = shaped(ground.lifted(other, name))
            if made:
                break
    return made or 'no plan for %.0f m2' % chosen[0][0]


def in_shape(building, chosen, doors, points, collisions, things, most, make):
    """The home with as many of the parts that stick out as it can have: with one of them its walls can be in the way of the rooms, or no plan fits; and so can what is
    over a ceiling that is higher than usual. make: builds it from a start, its parts, the doors that stay shut, and whether the ceiling may be so high."""
    wrong, before = None, None
    for count in ((*range(most, -1, -1), None) if most else (1, 0)):          # None: without niches as well
        start, parts = with_annexes(building, chosen, doors, points, collisions, things, (count or 0) if most else 0, bool(count) or not most)
        if count or most and count is not None:
            start, parts = (with_niches if most else with_bays)(building, start, collisions, things, parts)
        if before is not None and len(parts) >= before:
            continue                                     # the same as what did not work
        before = len(parts)
        start, shut_ = with_shut_doors(building, start, doors)
        for high in (True, False):
            try:
                made = make(start, parts, shut_, high)
            except ValueError as problem:
                wrong = problem
                continue
            if made and (not made.startswith('too large') or not parts):
                return made
            break
    if wrong is None:
        return None
    print('no wall can be made again: %s' % wrong)       # opening the building says it once more, if that is so
    WALLS_AGAIN.clear()
    try:
        return make(*with_shut_doors(building, chosen, doors)[:1], [], with_shut_doors(building, chosen, doors)[1], False)
    finally:
        WALLS_AGAIN.append(True)


WALLS_AGAIN = [True]                                     # empty while a home is made without them

def garage_below(game, name, model, building, doors, collisions, look, scheme, seed, home):
    """Makes the garage that is under a home, or beside it, with a door of its own: a room that is not joined to the others. Says what it did."""
    interior, said = home.interior, []
    for place, size in look['gates']:
        middle = room_pack.in_layout(building.layout, np.array([place]))[0]
        foot = room_pack.in_layout(interior, np.array([place]))[0][2] - size[2] / 2
        if any(room['low'][2] - 0.7 < foot < room['high'][2] - 0.7 and garage.beside(room_pack.in_layout(interior, np.array([place]))[0], room) for room in interior['rooms']):
            continue                                     # it is a room of the home
        level = [door for door in doors if abs(door[0][2] - door[1][2] / 2 - middle[2] + size[2] / 2) < 0.4]
        highest, start_interior.HIGHEST = start_interior.HIGHEST, min(3.1, size[2] + 0.3)
        by_hand = getattr(building, 'shut_by_hand', {})
        building.shut_by_hand = {number: by_hand[n] for number, door in enumerate(level) for n in by_hand if n < len(doors) and doors[n] is door and 'under the roof' not in by_hand[n]}
        try:
            chosen = start_with_doors(building, level, game.own_places, collisions, things_on_map(game))
        finally:
            start_interior.HIGHEST, building.shut_by_hand = highest, by_hand
        if isinstance(chosen, str):
            said.append('no garage: ' + chosen)
            continue
        chosen, shut_ = with_shut_doors(building, chosen, level)
        (area, _, start, box, ceiling, _), _ = chosen
        its = {**look, 'gates': [(place, size)], 'only garage': True, 'annexes': [], 'shut_doors': shut_}
        if not gates_of(its, start, box) or not garage.fits(None, None, box) or area > garage.LARGEST:
            said.append('no garage: %.0f m2 behind its side door, %s' % (area, 'too large' if area > garage.LARGEST else 'the garage door is elsewhere'))
            continue
        storeys.set_height(storeys.CLIMB)
        folder = HERE / 'work' / 'starts'
        made = [one for n in range(3) if (one := make(name + '_garage', model, start, box, ceiling, its, seed + n, folder, ('garage', 'laundry') if area > 45 else ('garage',)))]
        if not made:
            continue
        _, its_home, plan, shut, space, _ = min(made, key=lambda one: one[0])
        ready(game, name + '_garage', its_home, plan, space, its, scheme, box, 0)
        join(home, its_home)
        said.append('a garage of %.0f m2' % area)
    return ''.join(', ' + one for one in said)


def join(home, other):
    """Puts the rooms of another interior in the same building with those of a home, as rooms with doors of their own."""
    into, its = home.interior, other.interior
    shift = room_pack.in_layout(into, np.array([its['origin']]))[0] - its['origin']

    def moved(one):
        return {**one, **{end: [round(float(v), 4) for v in np.add(one[end], shift)] for end in ('low', 'high', 'position') if end in one}}
    first = len(into['rooms'])
    into['rooms'] += [{**moved(room), **({'floors': [moved(floor) for floor in room['floors']]} if 'floors' in room else {})} for room in its['rooms']]
    into['openings'] += [{**moved(opening), 'room': opening['room'] + first} for opening in its['openings']]
    into['cutout']['boxes'] = [*into['cutout']['boxes'], *(moved(box) for box in its['cutout']['boxes'])]
    into['doorways'] = [*into['doorways'], *(moved(doorway) for doorway in its['doorways'])]
    home.items += [moved(item) for item in other.items]
    into['items'] = home.items


def ready(game, name, home, plan, space, look, scheme, box, height):
    """What is left to do when a plan is chosen: floors without gaps, colours, what lies on the furniture, and everything as high as it stands. (shapes, floors)"""
    floors = ((plan[0], space[0], None), (plan[1], space[1], plan[2].hole)) if height else ((plan, space, None),)
    shapes = check.Shapes(game)
    shapes.ready({item['model'] for item in home.items})
    for number, (one, _, hole) in enumerate(floors):
        if height:
            home.storey(number)
            home.floors = sum(check.is_floor(item['model']) and abs(item['position'][2] - home.place(0, 0, home.base)[2]) < 0.4 for item in home.items)
        cover_floors(home, one, look, shapes, box, hole)
    doorways.sills(home.interior)
    pairs.cover(home.interior)
    if look.get('plain'):
        for opening in home.interior['openings']:
            if opening.get('window'):
                opening['plain'] = True
    home.interior['items'] = home.items
    if look.get('story'):
        pairs.front_doors(home.items, look.get('called'), look['story'].state, look['story'].called, name)
        home.interior['household'] = {'kind': look['story'].called, 'state': look['story'].state, 'manner': look['story'].household.manner}
        if look['story'].state > 1:
            for item in home.items:
                if item.get('paper') and item['model'] == start_interior.rooms.WALL:
                    item['holes'] = True
    if 'shop' in look:
        home.interior['items'] = shops.decent(home.items)
        settle.settle(home.interior, shapes)
        home.items[:] = home.interior['items']
    if 'shop' not in look:
        tale, childs = look.get('story'), []
        for number, (one, _, _) in enumerate(floors):
            for room in one.rooms.values() if tale and tale.household.children else ():
                if plans.like(room.name) in ('bed2', 'bed3'):
                    low, high = home.place(room.x0, room.y0, (height or 0) * number), home.place(room.x1, room.y1, (height or 0) * number + 2.4)
                    childs.append((low[0], high[0], low[1], high[1], low[2] - 0.2, high[2]))
        dressing.dress(home.items, Path(game.members_path).parent, random.Random(name), dressing.fits_them(tale and tale.called, tale.state if tale else 0, childs))
        home.interior['items'] = home.items
        settle.settle(home.interior, shapes)
        home.items = home.interior['items']
    colours.colour(home.items, scheme, name)
    shapes.ready({item['model'] for item in home.items})
    for number in range(len(floors)):
        flatten(home.interior, shapes, number * height)
        set_on_floor(home.interior, shapes, number * height)
    return shapes, floors


def street_doors(chosen):
    """A row of small shops has the doors on the street side only, one for each."""
    (area, _, start, box, ceiling, numbers), why = chosen
    sides = [o['side'] for o in start['openings'] if not o.get('window')]
    street = max(sides, key=sides.count)
    for number in reversed(range(len(sides))):
        if sides[number] != street:
            start, numbers = without_door(start, number), [*numbers[:number], *numbers[number + 1:]]
    return (area, len(numbers), start, box, ceiling, numbers), why


PRIVATE = ('bath', 'bath2', 'bath3', 'bath4', 'closet', 'closet2', 'gents', 'ladies')


def with_shut_doors(building, chosen, doors):
    """(the start without the panes in the doors of the building that do not open, those doors as openings in the walls of the rooms)."""
    (area, count, start, box, ceiling, numbers), why = chosen
    origin, out = np.array(start['origin']), []
    for number in range(len(doors)):
        if number in numbers:
            continue
        opening = survey.Door(building, *doors[number], start).opening
        found = on_edge(opening, box, origin)
        if found is None or any(start_interior.in_door(o, opening) for o in start['openings'] if not o.get('window')):
            continue
        door = plans.Opening(*found)
        door.at, door.up = dict(west=box[0], east=box[1], south=box[2], north=box[3])[door.side], opening['low'][2] - origin[2]
        out.append(door)
        start = {**start, 'openings': [o for o in start['openings'] if not (o.get('window') and start_interior.in_door(o, opening))]}
    return ((area, count, start, box, ceiling, numbers), why), out


def wrong_door(plan, start):
    """The number among the outer doors of a start of one that comes out in a room where nobody comes in, None when there is none or it is the only door."""
    outer = [o for o in start['openings'] if not o.get('window')]
    if len(outer) < 2:
        return None
    origin = start['origin']
    for name in PRIVATE:
        for door in plan.rooms[name].doors if name in plan.rooms else ():
            if not getattr(door, 'outer', False):
                continue
            for number, opening in enumerate(outer):
                axis = 0 if opening['side'] in ('north', 'south') else 1
                if opening['side'] == door.side and abs((opening['low'][axis] + opening['high'][axis]) / 2 - origin[axis] - door.middle) < 0.05:
                    return number
    return None


def without_door(start, number):
    """A start with one outer door less: that one stays as the building has it."""
    outer = [o for o in start['openings'] if not o.get('window')]
    keep_ = [n for n in range(len(outer)) if n != number]
    return {**start, 'openings': [*(outer[n] for n in keep_), *(o for o in start['openings'] if o.get('window'))], 'doorways': [start['doorways'][n] for n in keep_],
            'cutout': {**start['cutout'], 'boxes': [start['cutout']['boxes'][n] for n in keep_]}}


def over_rooms(game, building, start, box, ceiling):
    """(n, 3) of what the building, or a room that the game has in it, has in the two metres over the ceiling of a home, from the origin of its start."""
    points = wall_points(building) + (room_pack.in_layout(start, np.array([building.layout['origin']]))[0] - np.array(start['origin']))
    points = np.vstack([points, *places_in_own_rooms(game, start, ceiling + 2)])
    return points[(points[:, 2] > ceiling - 0.05) & (points[:, 2] < ceiling + 2) & (points[:, 0] > box[0]) & (points[:, 0] < box[1]) & (points[:, 1] > box[2]) & (points[:, 1] < box[3])]


def build(game, name, model, building, chosen, height, look, scheme, called, seed, tries, quiet, below=None):
    """Makes the home and writes it. Gives a line about it; None when no plan was found. height: of the lower of two storeys, 0 for one."""
    (area, _, start, box, ceiling, _), why = chosen
    x, y, z = start['origin']
    taken = interior_in(building, name, (start, {'low': [x + box[0], y + box[2], z], 'high': [x + box[1], y + box[3], z + height + ceiling]}))
    if taken:
        return 'has an interior already: ' + taken
    if has_own_room(game, start, box, height + ceiling):
        return 'has an interior already: one of the game itself'
    if area > (MOST_SHOP if 'shop' in look else MOST_AREA):
        return 'too large: %.0f m2' % area
    if look.get('raise'):
        look = {**look, 'raise': None if height else look['raise'], 'over': over_rooms(game, building, start, box, ceiling)}
    folder, best = HERE / 'work' / 'starts', None
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(tries * MORE_TRIES):
        if number >= tries and best and not best[3] and not best[5] and (best[0] < (GOOD_SHOP if 'shop' in look else GOOD) or number >= 2 * tries):
            break                                        # every room can be reached and has what it needs, and the rooms are as those of a real home
        plans.WORKING[:] = [True] * (number >= tries)    # by chance first: most homes have a good plan then
        try:
            made = make_two(name, model, start, box, ceiling, look, seed + number, folder, height) if height else make(name, model, start, box, ceiling, look, seed + number, folder)
        finally:
            plans.WORKING[:] = [True]
        if made and (best is None or made[0] < best[0]):
            best = made
    if best is None:
        return None
    wrong = wrong_door(best[2][0] if height else best[2], start)
    if wrong is not None and tries:                      # better one door less than one into a bathroom
        less = without_door(start, wrong)
        other = build(game, name, model, building, ((area, chosen[0][1] - 1, less, box, ceiling, []), {**why, 'more': 'it would come out in a bathroom'}), height, look, scheme, called, seed, tries, quiet, below)
        if other:
            return other
    return complete(game, name, building, best, look, scheme, called, box, height, area, ceiling, why, folder, quiet, below)


def complete(game, name, building, made, look, scheme, called, box, height, area, ceiling, why, folder, quiet=True, below=None):
    """Everything that is left once the rooms are furnished: makes the file of the interior, and gives a line about it. height: of the lower of two storeys."""
    cost, home, plan, shut, space, lacks = made
    shapes, floors = ready(game, name, home, plan, space, look, scheme, box, height)
    more = below(home) if below else ''
    fakes.hide(home.interior, Path(game.members_path).parent)
    if away := doorways.put_away(home.interior, things_on_map(game)):
        home.interior['hidden'] = [*home.interior.get('hidden', []), *away]
    from windows.generator.villa import GLAZED
    fakes.other_doors(home.interior, GLAZED)
    ground.without_plants(home.interior, name, room_pack.turned)
    if look.get('villa'):
        lower, at = plan[0] if isinstance(plan, tuple) else plan, np.array(home.interior['origin'], float)
        garages = [(at + (room.x0, room.y0, -0.5), at + (room.x1, room.y1, 3.0)) for one, room in lower.rooms.items() if one.startswith('garage')]
        print(f'{name}: {luxury.refined(home.interior, garages)} cheap things are gone or are a glass of wine now')
        ways = [doorways.Way(home.interior, one) for one in home.interior['doorways'] if 'aside' in one]
        ways = [(way.across, way.inward, doorways.part_of(home.interior, way.doorway)['low' if way.inward > 0 else 'high'][way.across], way.middle[way.along] - way.post, way.middle[way.along] + way.post, way.level) for way in ways]
        print(f'{name}: {luxury.seats_off_the_doors(home.interior, ways, home.box_of)} seats stood before an outer door, {luxury.off_the_doorways(home.interior, home.box_of, getattr(home, 'soffits', ()))} things hung in one')
    if home.interior.get('cutout'):
        fakes.right_part(home.interior, Path(game.members_path).parent, shapes.of)
        middle = room_pack.in_layout(home.interior, np.array([building.layout['origin']]))[0]
        home.interior['cutout']['boxes'] += [{end: [round(float(v), 4) for v in middle + at + far] for end, at, far in (('low', low, -0.01), ('high', high, 0.01))} for low, high in getattr(building, 'behind', ())]
        for doorway, wall in fakes.clean_doorways(home.interior, Path(game.members_path).parent, shapes.of):
            print(f'{name}: something of the building stays in doorway {doorway}, as {wall} m2 of the wall is part of it')
        if panes := facade.glass_of_wings(home.interior, game, shapes):
            print(f'{name}: {panes} panes of painted glass in the wings go too')
        spot = np.array(home.interior['origin'], float)
        out = [{'low': (spot + (x0, y0, low)).round(4).tolist(), 'high': (spot + (x1, y1, high)).round(4).tolist()} for x0, x1, y0, y1, low, high in getattr(home, 'gone', ())]
        fakes.take_out(home.interior, Path(game.members_path).parent, shapes.of, out)
        if left := fakes.clean_rooms(home.interior, Path(game.members_path).parent, shapes.of):
            print(f'{name}: {left} pieces of the building were left in the rooms and go too')
    open_porch(home.interior)
    if leaves := sun_room.through(home.interior):
        print(f'{name}: {leaves} leaves of a door that never opens are gone')
    if home.interior.get('cutout'):
        facade.windows_first(home.interior, game, shapes)
    if home.interior.get('cutout') and (count := facade.glass_stays(home.interior, game, shapes, 'shop' in look)):
        print(f'{name}: {count} windows keep the glass of the building')
    if home.interior.get('cutout') and getattr(building, 'pockets', ()):
        there = room_pack.in_layout(home.interior, np.array([building.layout['origin']]))[0]
        count, blind = facade.without_pockets(home.interior, [(low + there, high + there) for low, high in building.pockets])
        print(f'{name}: {count} of {len(building.pockets)} boxes behind windows are gone' + (f', of which without an opening of ours: {blind}' if blind else ''))
    walls_again(game, home.interior)
    kitchens.make_solid(home.interior, look.get('sets') or {})
    home.items[:], up, gone = clothes.hung(beds.made(home.interior['items']), home.box_of)
    if up or gone:
        print(f'{name}: {up} clothes came up to their rail, {gone} had none')
    home.interior['items'] = home.items
    gaps.on_the_seat(home.interior['items'])
    if count := gaps.off_the_back(home.interior):
        print(f'{name}: {count} things lay in the air over the back of a sofa')
    if 'shop' not in look and (seats := gaps.fill(home.interior, home.box_of, random.Random('gaps ' + name), {n: (r.x0, r.x1, r.y0, r.y1) for n, r in floors[0][0].rooms.items()})):
        print(f'{name}: {seats} more places to sit, as its floor was bare')
    turned, moved = loosen.loosen(home.interior, shapes, random.Random('loose ' + name))
    print(f'{name}: {turned} things stand less square, {moved} tables came off the wall')
    if gone := loosen.one_rug(home.interior, home.box_of):
        print(f'{name}: {gone} rugs lay over another and are gone')
        home.items[:] = home.interior['items']
    greens.varied(home.interior, home.box_of, name)
    without_crashes(home)
    if gone := passage.clear(home.interior, shapes):
        print(f'{name}: stood in the way and is gone: {gone}')
        home.items[:] = home.interior['items']           # which is what is saved
    if left := [one for one in passage.shut_off(home.interior, shapes) if one[3] < 1]:
        print(f'{name}: SHUT OFF {left}')
    if count := doorstep.add(home.interior, name):
        print(f'{name}: {count} steps outside its doors')
        home.items[:] = home.interior['items']
    home.save()
    rooms = {('up_' if number else '') + n: [round(v, 3) for v in (r.x0, r.x1, r.y0, r.y1)] + [number * height] * bool(number) for number, (one, _, _) in enumerate(floors) for n, r in one.rooms.items()}
    (folder / (name + '.plan.json')).write_text(json.dumps(rooms))
    if not quiet:
        for one, around, _ in floors:
            print(plans.drawing(around, one) + '\n')
    return called + ': cost %.1f, %.0f m2%s, ceiling %.2f, %d doors, %d windows, %s%s' % (
        cost, area, ' twice, %.2f m high' % height if height else '', ceiling, len(floors[0][1].doors), sum(len(around.windows) for _, around, _ in floors), ' / '.join(' '.join(one.rooms) for one, _, _ in floors),
        ', NOT REACHED: ' + ' '.join(shut) if shut else '') + (', LACKS: ' + ', '.join(lacks) if lacks else '') + more + ''.join(', door %s stays shut: %s' % one for one in why.items())


def without_crashes(home):
    """Takes away what stops the game. Both lists: home.items is the one that is saved."""
    home.interior['items'] = [item for item in home.interior['items'] if not dressing.CRASHES.search(item['model'])]
    home.items[:] = home.interior['items']


def open_porch(layout):
    """Takes the door of a shut porch out of the building, to be seen and to walk through."""
    for place, along, wide, high in PORCH_DOORS.get(layout['cutout']['model'], ()) if layout.get('cutout') else ():
        middle, half = room_pack.in_layout(layout, np.array([place]))[0], np.array([0.1, wide / 2, high / 2] if along == 'y' else [wide / 2, 0.1, high / 2])
        box = {end: [round(float(v), 4) for v in middle + way * half] for end, way in (('low', -1), ('high', 1))}
        layout['cutout']['boxes'].append(box)
        layout['doorways'].append({**box, 'aside': layout['doorways'][0]['aside'], 'whole': True})
        layout['hidden'] = [*layout.get('hidden', []), *({'model': model, 'position': at} for model, at in PORCH_NETS.get(layout['cutout']['model'], ()))]


def walls_again(game, layout):
    """What is solid of the walls that the building loses for its doors: boxes that nobody sees, in the building's own walls."""
    collisions = Collisions(game)
    for box in doorways.walls_again(layout, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(layout, where))]) if WALLS_AGAIN else ():
        middle = np.add(box['low'], box['high']) / 2
        room = min(layout['rooms'], key=lambda room: sum(max(low - v, 0, v - high) for v, low, high in zip(middle, room['low'], room['high'])))
        room.setdefault('floors', []).append(box)


def only_part(chosen, low, high, deep):
    """The start with a smaller box: so far to both sides of its doors, and so deep."""
    (_, count, start, box, *rest), why = chosen
    outer, box = [o for o in start['openings'] if not o.get('window')], list(box)
    side = outer[0]['side']
    across, first = (0, 2) if side in ('north', 'south') else (1, 0)         # the axis along the wall with the doors, and where the other one is in the box
    middles = [(o['low'][across] + o['high'][across]) / 2 - start['origin'][across] for o in outer if o['side'] == side]
    box[2 * across], box[2 * across + 1] = max(box[2 * across], min(middles) - low), min(box[2 * across + 1], max(middles) + high)
    if side in ('south', 'west'):
        box[first + 1] = min(box[first + 1], box[first] + deep)
    else:
        box[first] = max(box[first], box[first + 1] - deep)
    return ((box[1] - box[0]) * (box[3] - box[2]), count, start, tuple(box), *rest), why


def things_on_map(game):
    """(names, which name, places) of everything that the map has, names that nobody knows as #hash."""
    kept = Path(game.copies) / 'things.npz'
    if not kept.exists():
        names, places = [], []
        with open(Path(game.members_path).parent / 'levels.placements.tsv', encoding='utf-8') as lines:
            next(lines)
            for line in lines:
                name, number, x, y, z, _ = line.split('\t', 5)
                names.append('#' + number if name == '?' else name)
                places.append((x, y, z))
        names, which = np.unique(np.array(names), return_inverse=True)
        np.savez(kept, names=names, which=which.astype(np.int32), places=np.array(places, dtype=np.float32))
    found = np.load(kept)
    return found['names'], found['which'], found['places']


# What is in none of the lists, but stands in the running game: a closed box with its own doors at the back of a building. Who is inside it sees nothing of
# ours that is outside. Found by looking for such boxes at every building that we have; (x, y, z, turn, box), and the box 40 cm larger as below.
# This one is as wide as the building, so that the shop keeps the front with the entrance.
FOUND_IN_THE_GAME = [(-2497.597, -6016.304, 3.65, math.radians(-28.6765), (-5.2, 4.0, 0, 12.9, 13.5, 3.6))]             # behind ky_42_building_02


@functools.lru_cache(maxsize=2)
def own_rooms(game):
    """[(x, y, z, turn, box)] of every room that the game itself has on the map. They have no name in the list, but their floor is 2 cm below their
    origin, they are as high as a room and one bit of their flags is set."""
    kept = Path(game.copies) / 'own_rooms.json'
    if not kept.exists():
        boxes, out, lists = {}, [], Path(game.members_path).parent
        with open(lists / 'levels.models.tsv', encoding='utf-8') as lines:
            for line in lines:
                if line[0] == '?':
                    f = line.split('\t', 11)
                    if f[3] == '1' and f[7] in ('-0.019', '-0.020', '-0.021') and 2.2 < float(f[10]) < 30:
                        boxes[f[1]] = [float(v) for v in f[5:11]]
        with open(lists / 'levels.placements.tsv', encoding='utf-8') as lines:
            for line in lines:
                f = line.rstrip('\n').split('\t')
                if line[0] == '?' and f[1] in boxes and int(f[11], 16) & 0x40:
                    x, y, z, _, _, turn, w = map(float, f[2:9])
                    out.append((x, y, z, -2 * math.atan2(turn, w), boxes[f[1]]))
        kept.write_text(json.dumps(out))
    return [*json.loads(kept.read_text()), *FOUND_IN_THE_GAME]


def has_own_room(game, start, box, height):
    """Whether the game has a room of its own in the space of a start."""
    for place in places_in_own_rooms(game, start, height):
        if ((place[:, 0] > box[0]) & (place[:, 0] < box[1]) & (place[:, 1] > box[2]) & (place[:, 1] < box[3])).any():
            return True
    return False


def places_in_own_rooms(game, start, height, count=6):
    """Points all over each room of the game itself that is near, from the origin of a start."""
    around = {**start, 'rooms': []}
    for x, y, z, turn, (x0, y0, _, x1, y1, top) in own_rooms(game):
        if abs(x - start['origin'][0]) > 60 or abs(y - start['origin'][1]) > 60 or not -2 < z - start['origin'][2] < height:
            continue
        across, along = (np.linspace(a + 0.4, b - 0.4, count) if b - a > 1.2 else np.array([(a + b) / 2]) for a, b in ((x0, x1), (y0, y1)))
        points = np.array([[x + a * math.cos(turn) - b * math.sin(turn), y + a * math.sin(turn) + b * math.cos(turn), z] for a in across for b in along])
        yield room_pack.in_layout(around, points) - start['origin']


def game_of(copies, tables, release, lists):
    game = copied_game.Game(copies, tables, release, lists)
    game.copies = copies
    kept = Path(copies) / 'own_doors.index'
    if not kept.exists():
        kept.write_bytes(pickle.dumps(survey.own_doors(lists)[1]))
    game.own_places = pickle.loads(kept.read_bytes())
    return game


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for word in ('copies', 'tables', 'release', 'lists', 'id', 'model'):
        parser.add_argument(word)
    parser.add_argument('--style', choices=sorted(styles.STYLES))
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--try', type=int, default=6, dest='tries')
    parser.add_argument('--look', help='one of the looks of the style, in styles.py')
    parser.add_argument('--shop', choices=sorted(shops.KINDS), help='a shop of this kind in place of a home')
    given = parser.parse_args()
    print(main(game_of(given.copies, given.tables, given.release, given.lists), given.id, given.model, given.style, given.seed, given.tries, wanted=given.look, shop=given.shop))
