"""Tell whether an interior fits its building and can be walked, from its meshes. The game is not needed.

usage: fit_check.py MESH_DIR        MESH_DIR: what blender/scene_meshes.py wrote. Writes MESH_DIR/spots.json, where pictures are taken

Something is wrong when: the way in is blocked; a part of the floor cannot be reached; the building sticks into the rooms;
furniture stands in a wall; an outer door cannot be reached; a window is walled up or furniture stands before most of it.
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
SPACING = 0.04                                           # metres between the points a triangle is taken as
BODY_LOW, BODY_HIGH, BODY_RADIUS = 0.25, 1.8, 0.3        # metres: what of a person can bump into things
FROM_DOOR = 0.6                                          # metres inside the opening, where the walk starts
NEAR_START = 0.4                                         # metres from there to the first free place
MOST_CUT_OFF = 0.5                                       # square metres of floor that may be out of reach, as behind a bed
MARGIN = 0.05                                            # metres the building may reach into the rooms
MOST_STICKING_IN = 0.02                                  # square metres
DEEP = 0.05                                              # metres two things must share, each way, to be listed
SWINGS = re.compile(r'(prop|mint)_.*door_')              # an inner door is not in the way: it opens
WALL = re.compile(r'wall_partition|concretewall')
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
    """Points all over the triangles, and the area each stands for."""
    longest = np.linalg.norm(corners - np.roll(corners, 1, axis=1), axis=2).max(axis=1)
    areas = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
    steps = np.maximum(1, 2 ** np.ceil(np.log2(np.maximum(longest / SPACING, 1)))).astype(int)
    points, shares = [np.empty((0, 3))], [np.empty(0)]
    for count in np.unique(steps):
        a, b = np.divmod(np.arange((count + 1) ** 2), count + 1)
        a, b = a[a + b <= count], b[a + b <= count]
        weights = np.c_[a, b, count - a - b] / count
        for part in np.array_split(corners[steps == count], max(1, len(weights) * int((steps == count).sum()) // 1_000_000)):
            points.append(np.einsum('pk,tkd->tpd', weights, part).reshape(-1, 3))
        shares.append(np.repeat(areas[steps == count] / len(weights), len(weights)))
    return np.concatenate(points), np.concatenate(shares)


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


def start_cell(floor, free, opening):
    """The free cell nearest to just inside the door, or None."""
    middle = (np.array(opening['low']) + opening['high'])[:2] / 2 + np.array(WAY_IN[opening['side']]) * FROM_DOOR
    cells = np.argwhere(free)
    if not len(cells):
        return None
    away = np.linalg.norm(floor.middle_of(cells) - middle, axis=1)
    return tuple(cells[away.argmin()]) if away.min() <= NEAR_START else None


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


def main(folder):
    with open(os.path.join(folder, 'scene.json')) as f:
        scene = json.load(f)
    arrays, room, problems = np.load(os.path.join(folder, 'meshes.npz')), scene['rooms'][0], []
    floor, boxes, walls, solid = Floor(room['low'], room['high']), [], [], [np.empty((0, 3, 3))]
    for number, item in enumerate(scene['items'], 1):
        if SWINGS.match(item['model']) and 'frame' not in item['model']:
            continue
        corners = rotated(item['rotation'], arrays[item['model'] + '_points'] * item['size']) + item['position']
        solid.append(corners[arrays[item['model'] + '_triangles']])
        floor.block(sampled(corners[arrays[item['model'] + '_triangles']])[0])
        box = corners.min(axis=0), corners.max(axis=0)
        if not SHELL.search(item['model']):
            boxes.append(('%d %s' % (number, item['model']), box))
        elif WALL.search(item['model']) and box[1][2] > BODY_LOW and box[0][2] < BODY_HIGH:
            walls.append(box)
    for name, box in boxes:
        deepest = max((depth(box, wall) for wall in walls), default=0)
        if deepest > DEEP:
            problems.append('%s is %.2f metres in a wall' % (name, deepest))
    if scene['building']:
        solid.append(arrays['building_points'][arrays['building_triangles']])
        points, area = sticking_in(*sampled(arrays['building_points'][arrays['building_triangles']]), room)
        if area > MOST_STICKING_IN:
            problems.append('%.2f square metres of the building are in the room, from %s to %s' % (
                area, points.min(axis=0).round(2).tolist(), points.max(axis=0).round(2).tolist()))
    everything = np.concatenate(solid)
    windows = [opening for opening in scene['openings'] if opening.get('window')]
    for window in windows:
        share = seen_through(window, everything)
        if share < LEAST_CLEAR:
            problems.append('only %.0f %% of the window on the %s side at %s can be seen through' % (
                100 * share, window['side'], np.round(window['low'], 1).tolist()))
    if windows:
        print('%d windows' % len(windows))
    free, spots = floor.free(), []
    start, *others = [start_cell(floor, free, opening) for opening in scene['openings'] if not opening.get('window')]
    if start is None:
        problems.append('the way in is blocked: nobody fits just inside the outer door')
    else:
        seen = reached(free, start)
        spots = picture_spots(floor, seen)
        problems += ['one cannot walk to outer door %d' % number for number, cell in enumerate(others, 2) if cell is None or not seen[cell]]
        print('%.1f square metres to walk on, %.1f of them from the door' % (free.sum() * CELL ** 2, seen.sum() * CELL ** 2))
        for part in walking_problems(free, seen):
            problems.append('%.1f square metres round %s cannot be reached' % (
                part.sum() * CELL ** 2, floor.middle_of(np.argwhere(part).mean(axis=0)).round(1).tolist()))
    with open(os.path.join(folder, 'spots.json'), 'w') as out:
        json.dump(spots, out)
    for a, b in shared(boxes):
        print('LOOK    ', a, 'and', b, 'are in the same place')
    for problem in problems:
        print('PROBLEM ', problem)
    return 1 if problems else 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1]))
