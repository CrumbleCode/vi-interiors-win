"""The shape of a building on one of its storeys, measured from its model, as the rectangles that rooms can be made in. For villas and mansions: no box fits those.

    inside = shape.inside(points, doors, low, high)      what is within the outer walls between two heights, as a Plane
    rects = shape.rectangles(inside)                     [(x0, x1, y0, y1)] that touch each other and are in it, the largest first

All in metres, square to the building. points: (n, 3) all over its walls and panes. doors: [(middle, size)], that may be holes in it."""
from collections import deque
from typing import NamedTuple

import numpy as np

CELL = 0.1
GAP = 2                                                  # cells: a crack no wider than twice this is no way in
LEAST_SIDE, LEAST_AREA = 1.5, 3.0                        # metres, square metres: of a rectangle
MOST = 14


class Plane(NamedTuple):
    """Squares of CELL by CELL; mask[i, k] is that from x0 + i * CELL, y0 + k * CELL."""
    x0: float
    y0: float
    mask: np.ndarray

    @property
    def area(self):
        return float(self.mask.sum()) * CELL ** 2


def grown(mask, count):
    for _ in range(count):
        more = mask.copy()
        more[1:] |= mask[:-1]
        more[:-1] |= mask[1:]
        more[:, 1:] |= mask[:, :-1]
        more[:, :-1] |= mask[:, 1:]
        mask = more
    return mask


def reached(blocked):
    """What one gets to from the edge of the plane without going through what is blocked."""
    seen = np.zeros_like(blocked)
    wide, deep = blocked.shape
    todo = deque((i, k) for i in range(wide) for k in (0, deep - 1))
    todo.extend((i, k) for i in (0, wide - 1) for k in range(deep))
    while todo:
        i, k = todo.popleft()
        if 0 <= i < wide and 0 <= k < deep and not seen[i, k] and not blocked[i, k]:
            seen[i, k] = True
            todo.extend(((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)))
    return seen


def inside(points, doors, low, high, margin=1.0):
    """low, high: heights between which all that stands counts as wall: over the rail of a balcony, under the top of a door."""
    points = points[(points[:, 2] > low) & (points[:, 2] < high)][:, :2]
    if not len(points):
        return Plane(0.0, 0.0, np.zeros((1, 1), bool))
    x0, y0 = points.min(axis=0) - margin
    wide, deep = (np.ceil((points.max(axis=0) + margin - (x0, y0)) / CELL)).astype(int)
    walls = np.zeros((wide, deep), bool)
    cells = np.floor((points - (x0, y0)) / CELL).astype(int)
    walls[cells[:, 0], cells[:, 1]] = True
    for middle, size in doors:
        if middle[2] - size[2] / 2 < high and middle[2] + size[2] / 2 > low:
            (a, c), (b, d) = (np.floor((np.array(middle[:2]) + side * np.array(size[:2]) / 2 - (x0, y0)) / CELL).astype(int) for side in (-1, 1))
            walls[max(a, 0):b + 1, max(c, 0):d + 1] = True
    outside = grown(reached(grown(walls, GAP)), GAP)     # back to the face of the walls
    return Plane(float(x0), float(y0), ~outside)


def under_roof(plane, other):
    """What of one plane is in another as well: a room upstairs needs one under it."""
    out = np.zeros_like(plane.mask)
    di, dk = (int(round((a - b) / CELL)) for a, b in ((plane.x0, other.x0), (plane.y0, other.y0)))
    wide, deep = plane.mask.shape
    i, k = np.meshgrid(np.arange(wide), np.arange(deep), indexing='ij')
    fits = (i + di >= 0) & (i + di < other.mask.shape[0]) & (k + dk >= 0) & (k + dk < other.mask.shape[1])
    out[fits] = other.mask[(i + di)[fits], (k + dk)[fits]]
    return plane._replace(mask=plane.mask & out)


def within_walls(plane, thick):
    """The plane without the thickness of the outer walls."""
    return plane._replace(mask=~grown(~plane.mask, 0) & ~square(~plane.mask, max(0, int(round(thick / CELL)))))


def square(mask, count):
    """As grown, but with square corners: a wall is as thick in a corner."""
    for _ in range(count):
        more = mask.copy()
        more[1:] |= mask[:-1]
        more[:-1] |= mask[1:]
        both = more.copy()
        both[:, 1:] |= more[:, :-1]
        both[:, :-1] |= more[:, 1:]
        mask = both
    return mask


def largest(mask, least):
    """(i0, i1, k0, k1) of the largest rectangle of cells that is all in the mask, each side at least so many cells; None without one."""
    wide, deep = mask.shape
    up, best = np.zeros(deep, int), (0, None)
    for i in range(wide):
        up = np.where(mask[i], up + 1, 0)
        stack = []                                       # (from which k, how high)
        for k in range(deep + 1):
            here, start = (up[k] if k < deep else 0), k
            while stack and stack[-1][1] >= here:
                start, high = stack.pop()
                if high >= least and k - start >= least and high * (k - start) > best[0]:
                    best = high * (k - start), (i - high + 1, i + 1, start, k)
            stack.append((start, here))
    return best[1]


def rectangles(plane, most=MOST, least=LEAST_SIDE):
    """Rectangles that cover the plane, each the largest of what the ones before it left: they touch, but are never over each other."""
    left, out = plane.mask.copy(), []
    while len(out) < most:
        found = largest(left, int(round(least / CELL)))
        if found is None:
            break
        a, b, c, d = found
        if (b - a) * (d - c) * CELL ** 2 < LEAST_AREA:
            break
        left[a:b, c:d] = False
        out.append(tuple(round(v, 3) for v in (plane.x0 + a * CELL, plane.x0 + b * CELL, plane.y0 + c * CELL, plane.y0 + d * CELL)))
    return out


def area(rects):
    return sum((b - a) * (d - c) for a, b, c, d in rects)
