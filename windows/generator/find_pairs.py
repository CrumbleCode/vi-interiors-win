"""Measures the doors of two leaves in the shape of buildings, for pairs.py. A front door of a shop is often a piece of the building's own drawable:
one that is as large as two leaves, or two of a leaf's size side by side. Look at a photo of the front before it is put into pairs.json: a window
that goes down to the floor has the same shape.

    python -m windows.generator.find_pairs COPIES TABLES RELEASE LISTS MODEL...      {model: [[foot, across, height]]}
"""
import json
import sys

import numpy as np

from windows.generator import generate  # first: it finds the others
import check  # noqa: E402

LEAF, BOTH, HIGH, DEEP = (0.7, 1.25), (1.5, 2.75), (1.85, 2.95), 0.35     # metres: one leaf wide, two of them, how high, how thick


def pieces(triangles, weld=0.002):
    """The parts of a model that hang together: (lowest corner, highest corner) of each."""
    places = np.round(triangles.reshape(-1, 3) / weld).astype(np.int64)
    _, corner = np.unique(places, axis=0, return_inverse=True)
    corner = corner.reshape(-1, 3)
    label = np.arange(corner.max() + 1)
    while True:
        least, new = label[corner].min(1), label.copy()
        np.minimum.at(new, corner.ravel(), np.repeat(least, 3))
        new = new[new]
        if (new == label).all():
            break
        label = new
    part = label[corner[:, 0]]
    order = np.argsort(part, kind='stable')
    triangles, part = triangles[order], part[order]
    starts = np.flatnonzero(np.r_[True, part[1:] != part[:-1]])
    return np.minimum.reduceat(triangles.min(1), starts), np.maximum.reduceat(triangles.max(1), starts)


def leaves(triangles):
    """[(middle of the foot, axis along the wall, wide, high, thick)] of all that has the size of one leaf or of two."""
    triangles = triangles[np.linalg.norm(triangles.max(1) - triangles.min(1), axis=1) < 4]
    if not len(triangles):
        return []
    low, high = pieces(triangles)
    size, out = high - low, []
    for axis in (0, 1):
        wide = size[:, axis]
        fits = ((wide > LEAF[0]) & (wide < LEAF[1]) | (wide > BOTH[0]) & (wide < BOTH[1])) & (size[:, 1 - axis] < DEEP) & (size[:, 2] > HIGH[0]) & (size[:, 2] < HIGH[1])
        for i in np.flatnonzero(fits):
            middle = (low[i] + high[i]) / 2
            out.append((np.array([middle[0], middle[1], low[i][2]]), axis, wide[i], size[i][2], size[i][1 - axis]))
    return out


def beside(found):
    """[(one, other, gap)] of single leaves that hang next to each other."""
    single = [leaf for leaf in found if leaf[2] < LEAF[1]]
    for i, one in enumerate(single):
        for other in single[i + 1:]:
            axis = one[1]
            step = np.abs(one[0] - other[0])
            gap = step[axis] - (one[2] + other[2]) / 2
            if axis == other[1] and step[2] < 0.1 and abs(one[2] - other[2]) < 0.1 and step[1 - axis] < 0.12 and -0.06 < gap < 0.12:
                yield one, other, gap


def doors(triangles):
    """[[foot, [along x, along y], height]] of the doors of two leaves; the frame and the leaves in it are one."""
    found = leaves(triangles)
    all_of_them = [(foot, axis, wide, high, thick) for foot, axis, wide, high, thick in found if wide > BOTH[0] and high > 1.95]
    all_of_them += [((one[0] + other[0]) / 2, one[1], one[2] + other[2] + gap, max(one[3], other[3]), one[4]) for one, other, gap in beside(found)]
    out = []
    for foot, axis, wide, high, thick in sorted(all_of_them, key=lambda one: -one[2]):
        if all(np.hypot(*(foot - before[0])[:2]) > 0.8 for before in out):
            out.append((foot, [wide, max(thick, 0.06)] if axis == 0 else [max(thick, 0.06), wide], high))
    return [[[round(float(v), 3) for v in foot], [round(float(v), 3) for v in across], round(float(high), 3)] for foot, across, high in out]


if __name__ == '__main__':
    shapes = check.Shapes(generate.game_of(*sys.argv[1:5]))
    print(json.dumps({model: doors(np.asarray(shapes.of(model)[0] if isinstance(shapes.of(model), tuple) else shapes.of(model), float)) for model in sys.argv[5:]}, indent=1))
