"""Tell whether an interior fits its building and can be walked, from its meshes. The game is not needed.

usage: fit_check.py MESH_DIR        MESH_DIR: what blender/scene_meshes.py wrote. Writes MESH_DIR/spots.json, where pictures are taken

Each storey is walked on its own; stairs lead from one to the next.
Something is wrong when: the way in is blocked; stairs cannot be used; a part of the floor cannot be reached; the building sticks into the rooms;
furniture stands in a wall; a wall comes through the floor above; an outer door cannot be reached; a window is walled up or furniture stands before most of it.
Things standing in each other are only listed: a cup on a table is right. Look at the pictures for those.
"""
import itertools
import json
import math
import os
import re
import sys

import numpy as np

CELL = 0.05                                              # metres
TINY = 1e-9
SPACING = 0.04                                           # metres between the points a triangle is taken as
BODY_LOW, BODY_HIGH, BODY_RADIUS = 0.25, 1.8, 0.3        # metres: what of a person can bump into things
LEANING = 0.1                                            # of a wall's thickness that is upwards
WAY_DEEP = 0.3                                           # metres that the walls between two rooms reach from the middle of their way
FROM_DOOR = 0.6                                          # metres inside the opening, where the walk starts
NEAR_START = 0.4                                         # metres from there to the first free place
MOST_CUT_OFF = 0.5                                       # square metres of floor that may be out of reach, as behind a bed
MARGIN = 0.05                                            # metres the building may reach into the rooms
MOST_STICKING_IN = 0.02                                  # square metres
DEEP = 0.05                                              # metres two things must share, each way, to be listed
STAIRS = re.compile(r'prefab_am_int_stairs_')            # climb along their x; their origin is the middle of the top step
LANDING, STEP_OFF = 0.45, 0.6                            # metres from either end where one stands; how far to look for a place
COVERING, MOST_BARE = 0.08, 0.1                          # metres above the storey's floor; square metres
CURB = 0.03                                              # metres a step may be too high unnoticed
GROUND = (-0.12, 0.06)                                   # metres round a storey's floor in which there must be something to stand on
SWINGS = re.compile(r'(prop|mint)_.*door_')              # an inner door is not in the way: it opens
WALL, WALL_THICK = re.compile(r'wall_partition|concretewall'), 0.35     # one that is no higher than thick lies flat: a floor
SHELL = re.compile(r'wall|floor|ceiling|frame|rug|carpet|door|painting')
WAY_IN = {'south': (0, 1), 'north': (0, -1), 'west': (1, 0), 'east': (-1, 0)}
WINDOW_RAYS, LOOK_OUT, LOOK_IN = 12, 0.5, 0.8             # each way over a window; metres outside and inside it
LEAST_CLEAR = 0.4                                        # share of a window: bars take some of it
SPOTS, DIRECTIONS, EYE = 6, 16, 1.6


def rotated(rotation, points):
    x, y, z, w = rotation
    axis = np.array([x, y, z])
    side = 2 * np.cross(axis, points)
    return points + w * side + np.cross(axis, side)


def sampled(corners):
    """Points all over the triangles, and the area each stands for. They lie in rows along a triangle's longest side, so that a
    long thin one takes few."""
    sides = np.linalg.norm(np.roll(corners, -1, axis=1) - corners, axis=2)
    longest = sides.argmax(axis=1)
    a, b, c = (corners[np.arange(len(corners)), (longest + k) % 3] for k in range(3))
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    length = sides.max(axis=1, initial=0)
    counts = np.c_[few_different(length), few_different(2 * areas / np.maximum(length, TINY))]     # along the side, and rows
    points, shares = [np.empty((0, 3))], [np.empty(0)]
    for along, rows in np.unique(counts, axis=0):
        here = (counts == (along, rows)).all(axis=1)
        u, t = (v.ravel() for v in np.meshgrid(np.linspace(0, 1, along + 1), np.linspace(0, 1, rows + 1)))
        weights = np.c_[(1 - u) * (1 - t), u * (1 - t), t]           # a row is as much shorter as it is nearer to c
        points.append(np.einsum('pk,ktd->tpd', weights, np.stack([a[here], b[here], c[here]])).reshape(-1, 3))
        shares.append(np.outer(areas[here], (1 - t) / (1 - t).sum()).ravel())
    return np.concatenate(points), np.concatenate(shares)


def few_different(lengths):
    """Steps no longer than SPACING for each length, rounded up so that many triangles have the same."""
    return np.ceil(2 ** (np.ceil(2 * np.log2(np.maximum(lengths / SPACING, 1))) / 2)).astype(int)


class Floor:
    """The room from above, as cells that a person's middle can or cannot be in."""

    def __init__(self, low, high):
        self.low = np.array(low[:2])
        self.shape = tuple(np.ceil((np.array(high[:2]) - self.low) / CELL).astype(int))
        self.solid = np.zeros(self.shape, bool)

    def cells(self, points):
        found = np.floor((np.asarray(points)[:, :2] - self.low) / CELL).astype(int)
        return found[((found >= 0) & (found < self.shape)).all(axis=1)]

    def middle_of(self, cell):
        return self.low + (np.array(cell) + 0.5) * CELL

    def block(self, points):
        found = self.cells(points[(points[:, 2] > BODY_LOW) & (points[:, 2] < BODY_HIGH)])
        self.solid[found[:, 0], found[:, 1]] = True

    def block_outside(self, boxes):
        """Block what is in none of the boxes [(low, high)]."""
        middles = self.middle_of(np.moveaxis(np.indices(self.shape), 0, -1))
        within = [((middles >= np.array(low[:2])) & (middles <= np.array(high[:2]))).all(axis=-1) for low, high in boxes]
        self.solid |= ~np.any(within, axis=0)

    def block_holes(self, points):
        """Block where there is nothing to stand on. points: from this storey's floor."""
        held = self.cells(points[(points[:, 2] > GROUND[0]) & (points[:, 2] < GROUND[1])])
        ground = np.zeros((self.shape[0] + 2, self.shape[1] + 2), bool)
        for x, y in itertools.product(range(3), repeat=2):           # a cell between two points is held too
            ground[held[:, 0] + x, held[:, 1] + y] = True
        self.solid |= ~ground[1:-1, 1:-1]

    def cover(self, points):
        """Note where a covering is on this storey's floor."""
        held = self.cells(points[(points[:, 2] > -COVERING) & (points[:, 2] < COVERING)])
        covered = np.zeros((self.shape[0] + 2, self.shape[1] + 2), bool)
        for x, y in itertools.product(range(3), repeat=2):
            covered[held[:, 0] + x, held[:, 1] + y] = True
        self.covered = covered[1:-1, 1:-1]

    def nearest(self, free, place, reach):
        """The free cell nearest to a place, or None."""
        cells = np.argwhere(free)
        if not len(cells):
            return None
        away = np.linalg.norm(self.middle_of(cells) - place, axis=1)
        return tuple(cells[away.argmin()]) if away.min() <= reach else None

    def free(self):
        """Where a person fits."""
        reach = int(BODY_RADIUS / CELL)
        padded, blocked = np.pad(self.solid, reach, constant_values=True), np.zeros(self.shape, bool)
        for x, y in itertools.product(range(-reach, reach + 1), repeat=2):
            if math.hypot(x, y) * CELL <= BODY_RADIUS:
                blocked |= padded[reach + x:reach + x + self.shape[0], reach + y:reach + y + self.shape[1]]
        return ~blocked


def reached(free, start):
    """The cells one can walk to from start."""
    seen, waiting = np.zeros(free.shape, bool), [start]
    seen[start] = True
    while waiting:
        x, y = waiting.pop()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if min(cell) < 0 or cell[0] >= free.shape[0] or cell[1] >= free.shape[1] or seen[cell] or not free[cell]:
                continue
            seen[cell] = True
            waiting.append(cell)
    return seen


def inside_door(opening):
    """The place just inside an outer door."""
    return (np.array(opening['low']) + opening['high'])[:2] / 2 + np.array(WAY_IN[opening['side']]) * FROM_DOOR


def is_upright(item):
    """Whether a wall stands or hangs, and is no side of a pointed ceiling: the box round one of those holds half the room."""
    return abs(rotated(item['rotation'], np.array([[0, 1.0, 0]]))[0][2]) < LEANING


def hull(rooms):
    """The box round all rooms."""
    return {end: [pick(room[end][k] for room in rooms) for k in range(3)] for end, pick in (('low', min), ('high', max))}


class Stairs:
    """Where stairs begin and end, and between which heights."""

    def __init__(self, item, corners):
        ahead = rotated(item['rotation'], np.array([[1.0, 0, 0]]))[0]
        along = (corners - item['position']) @ ahead
        self.top, self.bottom = item['position'][2], float(corners[:, 2].min())
        self.head = (np.array(item['position']) + ahead * (along.max() + LANDING))[:2]
        self.foot = (np.array(item['position']) + ahead * (along.min() - LANDING))[:2]


def walking_problems(free, seen):
    left, problems = free & ~seen, []
    while left.any():
        part = reached(left, tuple(np.argwhere(left)[0]))
        left &= ~part
        if part.sum() * CELL ** 2 > MOST_CUT_OFF:
            problems.append(part)
    return problems


def seen_through(window, corners):
    """The share of a window that one can see through from inside, between the building, the walls and the furniture."""
    axis = 0 if WAY_IN[window['side']][0] else 1
    low, high, way = np.array(window['low']), np.array(window['high']), np.array([*WAY_IN[window['side']], 0.0])
    steps = (np.arange(WINDOW_RAYS) + 0.5) / WINDOW_RAYS
    clear = 0
    near = corners[((corners.max(axis=1) > low - LOOK_IN) & (corners.min(axis=1) < high + LOOK_IN)).all(axis=1)]
    for across, up in itertools.product(steps, steps):
        at = low + (high - low) * np.array([across, across, up])
        at[axis] = low[axis]
        clear += not crossed(near, at - way * LOOK_OUT, at + way * LOOK_IN)
    return clear / WINDOW_RAYS ** 2


def crossed(triangles, start, end):
    """Whether a triangle lies between two points."""
    a, e1, e2, way = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0], end - start
    p = np.cross(way, e2)
    size = (e1 * p).sum(axis=1)
    flat = np.abs(size) < 1e-12
    size = np.where(flat, 1, size)
    s = start - a
    q = np.cross(s, e1)
    u, v, t = (s * p).sum(axis=1) / size, q @ way / size, (e2 * q).sum(axis=1) / size
    return bool((~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).any())


def sticking_in(points, areas, room):
    inside = ((points > np.array(room['low']) + MARGIN) & (points < np.array(room['high']) - MARGIN)).all(axis=1)
    return points[inside], float(areas[inside].sum())


def depth(one, other):
    """How far two boxes are in each other, the shortest way; below 0 when they are apart."""
    return float((np.minimum(one[1], other[1]) - np.maximum(one[0], other[0])).min())


def shared(boxes):
    """Pairs of furniture whose boxes are in each other."""
    for (a, a_box), (b, b_box) in itertools.combinations(boxes, 2):
        if depth(a_box, b_box) > DEEP:
            yield a, b


def picture_spots(floor, seen):
    """[(where, looking where)]: places far from each other, each looking the longest way."""
    cells = np.argwhere(seen)
    chosen, away = [], np.full(len(cells), np.inf)
    at = cells[np.abs(cells - cells.min(axis=0)).sum(axis=1).argmin()]
    for _ in range(min(SPOTS, len(cells))):
        chosen.append(at)
        away = np.minimum(away, np.linalg.norm(cells - at, axis=1))
        at = cells[away.argmax()]
    ways = [(math.cos(a), math.sin(a)) for a in np.arange(DIRECTIONS) * 2 * math.pi / DIRECTIONS]

    def clear(cell, way):
        for step in range(sum(floor.shape)):
            x, y = int(cell[0] + way[0] * step), int(cell[1] + way[1] * step)
            if not (0 <= x < floor.shape[0] and 0 <= y < floor.shape[1]) or floor.solid[x, y]:
                return step
        return sum(floor.shape)
    return [([*floor.middle_of(cell).round(2).tolist(), EYE], [round(v, 3) for v in max(ways, key=lambda w: clear(cell, w))]) for cell in chosen]


def walk(scene, points, coverings, stairs):
    """(problems, spots) of walking through all storeys from the first outer door. points: of everything but doors that open; coverings:
    of what is not bare building material."""
    room, problems, spots = hull(scene['rooms']), [], []
    first, *others = [inside_door(opening) for opening in scene['openings'] if not opening.get('window') and not opening.get('between')]
    places = [(room['low'], room['high']) for room in scene['rooms']]
    places += [(np.array(o['low']) - WAY_DEEP, np.array(o['high']) + WAY_DEEP) for o in scene['openings'] if o.get('between')]
    starts, total, reachable, walked = {0.0: first}, 0, 0, []
    levels = [0.0, *sorted({flight.top for flight in stairs})]
    for number, level in enumerate(levels):
        name = 'on storey %d' % number if len(levels) > 1 else 'in it'
        floor, own = Floor(room['low'], room['high']), points - [0, 0, level]
        floor.block(own)
        floor.block_outside(places)
        if level:
            floor.block_holes(own)
        free = floor.free()
        total += free.sum()
        start = floor.nearest(free, starts[level], NEAR_START if not level else STEP_OFF) if level in starts else None
        if start is None:
            problems.append('nobody can get %s: %s' % (name, 'the stairs to it end at a wall or a thing, or cannot be reached' if level
                                                       else 'the way in is blocked, nobody fits just inside the outer door'))
            continue
        seen = reached(free, start)
        reachable += seen.sum()
        for flight in stairs:
            if abs(flight.bottom - level) < BODY_LOW:
                foot = floor.nearest(seen, flight.foot, STEP_OFF)
                if foot is not None:
                    starts[flight.top] = flight.head
        if not level:
            problems += ['one cannot walk to outer door %d' % n for n, place in enumerate(others, 2) if floor.nearest(seen, place, NEAR_START) is None]
        for part in walking_problems(free, seen):
            problems.append('%.1f square metres round %s %s cannot be reached' % (
                part.sum() * CELL ** 2, floor.middle_of(np.argwhere(part).mean(axis=0)).round(1).tolist(), name))
        floor.cover(coverings - [0, 0, level])
        walked.append((name, floor, seen))
        spots += [([*where[:2], where[2] + level], way) for where, way in picture_spots(floor, seen)]
    for name, floor, seen in walked:
        bare = seen & ~floor.covered
        if bare.sum() * CELL ** 2 > MOST_BARE:
            print('LOOK     %.1f square metres of floor %s have no covering, round %s' % (
                bare.sum() * CELL ** 2, name, floor.middle_of(np.argwhere(bare).mean(axis=0)).round(1).tolist()))
    print('%.1f square metres to walk on, %.1f of them from the door' % (total * CELL ** 2, reachable * CELL ** 2))
    return problems, spots, levels


def main(folder):
    with open(os.path.join(folder, 'scene.json')) as f:
        scene = json.load(f)
    arrays, problems = np.load(os.path.join(folder, 'meshes.npz')), []
    boxes, walls, solid, points, coverings, stairs = [], [], [np.empty((0, 3, 3))], [np.empty((0, 3))], [np.empty((0, 3))], []
    for number, item in enumerate(scene['items'], 1):
        if SWINGS.match(item['model']) and 'frame' not in item['model']:
            continue
        corners = rotated(item['rotation'], arrays[item['model'] + '_points'] * item['size']) + item['position']
        triangles = corners[arrays[item['model'] + '_triangles']]
        solid.append(triangles)
        points.append(sampled(triangles)[0])
        if not WALL.search(item['model']):
            coverings.append(points[-1])
        box = corners.min(axis=0), corners.max(axis=0)
        if STAIRS.match(item['model']):
            stairs.append(Stairs(item, corners))
        elif not SHELL.search(item['model']):
            boxes.append(('%d %s' % (number, item['model']), box))
        elif WALL.search(item['model']) and box[1][2] - box[0][2] > WALL_THICK and is_upright(item):
            walls.append(box)
    for name, box in boxes:
        deepest = max((depth(box, wall) for wall in walls), default=0)
        if deepest > DEEP:
            problems.append('%s is %.2f metres in a wall' % (name, deepest))
    if scene['building']:
        solid.append(arrays['building_points'][arrays['building_triangles']])
        found = sampled(solid[-1])
        for room in scene['rooms']:
            inside, area = sticking_in(*found, room)
            if area <= MOST_STICKING_IN:
                continue
            problems.append('%.2f square metres of the building are in the room, from %s to %s' % (
                area, inside.min(axis=0).round(2).tolist(), inside.max(axis=0).round(2).tolist()))
    for level in {flight.top for flight in stairs}:
        for low, high in walls:
            if low[2] < level - WALL_THICK and CURB < high[2] - level < BODY_LOW:
                problems.append('a wall of the storey below comes %.2f metres through the floor, from %s to %s' % (
                    high[2] - level, low[:2].round(2).tolist(), high[:2].round(2).tolist()))
    everything = np.concatenate(solid)
    windows = [opening for opening in scene['openings'] if opening.get('window')]
    for window in windows:
        share = seen_through(window, everything)
        if share < LEAST_CLEAR:
            problems.append('only %.0f %% of the window on the %s side at %s can be seen through' % (
                100 * share, window['side'], np.round(window['low'], 1).tolist()))
    if windows:
        print('%d windows' % len(windows))
    found, spots, levels = walk(scene, np.concatenate(points), np.concatenate(coverings), stairs)
    problems += found
    with open(os.path.join(folder, 'spots.json'), 'w') as out:
        json.dump({'levels': levels, 'spots': spots}, out)
    for a, b in shared(boxes):
        print('LOOK    ', a, 'and', b, 'are in the same place')
    for problem in problems:
        print('PROBLEM ', problem)
    return 1 if problems else 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
