#!/usr/bin/env python3
"""Checks the furnishing of an interior with the real shapes of the models: that all of it stands on something, and that no floor is bare.

usage: check.py COPIES TABLES RELEASE LISTS LAYOUT.json...
"""
import json
import math
import sys

import numpy as np

import copied_game
import rpf9_model  # upstream's, which copied_game puts in the path
import whole_floor

STEP, FLOOR_STEP = 0.02, 0.05                            # metres between the places that are looked at
LOOSE, DEEP = 0.025, 0.05                                # metres that a thing may be off what is under it, and in it
SOLES = 0.03                                             # metres from a thing's lowest point that count as its foot
STOREY = 3.31


class Shapes:
    """The triangles of the game's models, each read once."""

    def __init__(self, game):
        self.game, self.known, self.boxes, self.boxed, self.members = game, {}, {}, set(), {}

    def ready(self, models):
        """Finds the files of all these models in one go, for the list of them is long."""
        wanted = {model for model in models if model not in self.members and model not in self.known}
        if not wanted:
            return
        self.members |= dict.fromkeys(wanted)
        with open(self.game.members_path, encoding='utf-8') as lines:
            for line in lines:
                name, version, member = line.rstrip('\n').split('\t')
                if name in wanted and version == copied_game.layout_pack.MODEL_VERSION and self.members[name] is None:
                    self.members[name] = member

    def box(self, model):
        """The triangles of a model's box, for one there is no copy of: what can be broken or moved is in files that are not copied."""
        if not self.boxes:
            with open(self.game.models_path, encoding='utf-8') as lines:
                next(lines)
                for line in lines:
                    name, _, _, _, _, *box = line.split('\t', 11)[:11]
                    self.boxes.setdefault(name, [float(v) for v in box])
        if model not in self.boxes:
            return None
        x0, y0, z0, x1, y1, z1 = self.boxes[model]
        top = [[(x0, y0, z), (x1, y0, z), (x1, y1, z)] for z in (z0, z1)] + [[(x0, y0, z), (x1, y1, z), (x0, y1, z)] for z in (z0, z1)]
        return np.array(top, dtype=float)

    def of(self, model):
        if model not in self.known:
            try:
                self.ready([model])
                if self.members[model] is None:
                    raise KeyError(model)
                content, system_size = self.game.read_content(None, self.members[model])
                meshes = [m for lod, _, _, m in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)) if lod == 0]
                self.known[model] = np.concatenate([np.asarray(m.positions)[:, :3][np.asarray(m.triangles)] for m in meshes])
            except (FileNotFoundError, KeyError, ValueError):
                self.known[model] = self.box(model)
                self.boxed.add(model)
        return self.known[model]

    def placed(self, item, origin):
        shape = self.of(item['model'])
        if shape is None:
            return None
        part = whole_floor.rectangle_of(item['model']) if item.get('laid') and 'paper' not in item else None
        if part:                                         # it is made of one rectangle there (whole_floor.py)
            shape = whole_floor.corners_of(*part)[[[0, 1, 2], [0, 2, 3]]]
        x, y, z, w = item.get('rotation', (0, 0, 0, 1))
        turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        return (shape * np.array(item.get('stretch', (1, 1, 1)))) @ turn.T + np.array(item['position']) - origin


def heights(triangles, low, size, step, highest=True, fill=-np.inf):
    """The height of the highest (or lowest) triangle over every place of a raster."""
    wide, long = size
    out = np.full((long, wide), fill if highest else np.inf)
    for t in triangles:
        flat = (t[:, :2] - low) / step
        x0, y0 = np.maximum(np.floor(flat.min(axis=0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(flat.max(axis=0)).astype(int) + 1, (wide, long))
        if x1 <= x0 or y1 <= y0:
            continue
        (ax, ay), (bx, by), (cx, cy) = flat
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        v, w = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / area, ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / area
        inside = (v >= -1e-6) & (w >= -1e-6) & (v + w <= 1 + 1e-6)
        z = t[0, 2] + v * (t[1, 2] - t[0, 2]) + w * (t[2, 2] - t[0, 2])
        part = out[y0:y1, x0:x1]
        part[inside] = np.maximum(part[inside], z[inside]) if highest else np.minimum(part[inside], z[inside])
    return out


def is_floor(model):
    return 'floor' in model and 'light' not in model


def is_building(model):
    return model.startswith(('int_', 'prefab_')) or '_door' in model or 'stair' in model


def surface_under(triangles, others, foot_height):
    """How far the foot of a thing is above what is under it: the least over all places where it has a foot. others: triangles of what can be under it."""
    low, high = triangles[:, :, :2].min(axis=(0, 1)), triangles[:, :, :2].max(axis=(0, 1))
    size = tuple(np.maximum(np.ceil((high - low) / STEP).astype(int), 1))
    feet = heights(triangles, low, size, STEP, highest=False)
    standing = feet < foot_height + SOLES
    if not standing.any():
        return 0.0
    under = np.full(feet.shape, -np.inf)
    for other in others:
        near = ((other[:, :, :2].max(axis=1) >= low) & (other[:, :, :2].min(axis=1) <= high)).all(axis=1)
        if near.any():
            tops = heights(other[near & (other[:, :, 2].min(axis=1) <= foot_height + DEEP)], low, size, STEP)
            under = np.maximum(under, np.where(tops <= foot_height + DEEP, tops, -np.inf))
    return float((feet - under)[standing].min())


def check(shapes, path):
    """[(what is wrong)] of an interior."""
    interior = json.load(open(path, encoding='utf-8'))
    origin, wrong = np.array(interior['origin']), []
    shapes.ready({item['model'] for item in interior['items']})
    items = [(item, shapes.placed(item, origin)) for item in interior['items']]
    unknown = {item['model'] for item, shape in items if shape is None}
    if unknown:
        wrong.append('no copy of %s' % ', '.join(sorted(unknown)))
    items = [(item, shape) for item, shape in items if shape is not None]
    boxes = [(shape.min(axis=(0, 1)), shape.max(axis=(0, 1))) for _, shape in items]
    for i, (item, shape) in enumerate(items):
        model, (low, high) = item['model'], boxes[i]
        if is_building(model) or is_floor(model) or item.get('hung') or 'light_flush' in model:
            continue
        # In a thing of which only the box is known, there can be a seat or a board at that height.
        if any(k != i and items[k][0]['model'] in shapes.boxed and (boxes[k][0] <= low + 0.02).all() and (boxes[k][1] >= [*high[:2] - 0.02, low[2]]).all() for k in range(len(items))):
            continue
        others = [items[k][1] for k in range(len(items)) if k != i and (boxes[k][0][:2] <= high[:2]).all() and (boxes[k][1][:2] >= low[:2]).all()
                  and boxes[k][0][2] < low[2] + DEEP and boxes[k][1][2] > low[2] - 1]
        gap = surface_under(shape, others, low[2])
        if gap > LOOSE and high[2] - low[2] > 0 and not on_wall(low, high, items, boxes, i):
            wrong.append('%s at %.2f, %.2f, %.2f is %s above what is under it' % (
                model, *(np.array(item['position']) - origin), 'nothing' if gap == np.inf else '%.0f cm' % (gap * 100)))
    wrong += ['bare floor from %.2f, %.2f to %.2f, %.2f, %.1f m up' % (x0, y0, x1, y1, z) for x0, x1, y0, y1, z in bare(interior, items, origin)]
    return wrong


def on_wall(low, high, items, boxes, i):
    """Whether a thing hangs: it is thin or small, above knee height, and against a wall."""
    if low[2] % STOREY < 0.3:
        return False
    for k, (item, _) in enumerate(items):
        if k != i and ('wall' in item['model'] and item['model'].startswith('int_') or 'partition' in item['model']) and (boxes[k][0] <= high + 0.04).all() and (boxes[k][1] >= low - 0.04).all():
            return True
    return False


def bare(interior, items, origin):
    """[(x0, x1, y0, y1, height)] of the pieces of floor that nothing covers."""
    out = []
    floors = [(item, shape) for item, shape in items if is_floor(item['model'])]
    for room in interior['rooms']:
        low, high = np.array(room['low']) - origin, np.array(room['high']) - origin
        here = [shape for item, shape in floors if abs(shape[:, :, 2].max() - low[2]) < 0.4]
        if not here:
            continue
        size = tuple(np.ceil((high - low)[:2] / FLOOR_STEP).astype(int))
        seen = np.isfinite(heights(np.concatenate(here), low[:2], size, FLOOR_STEP))
        todo = ~seen
        while todo.any():                                # one piece of bare floor at a time
            stack, piece = [tuple(np.argwhere(todo)[0])], []
            todo[stack[0]] = False
            while stack:
                y, x = stack.pop()
                piece.append((x, y))
                for b, a in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= b < todo.shape[0] and 0 <= a < todo.shape[1] and todo[b, a]:
                        todo[b, a] = False
                        stack.append((b, a))
            if len(piece) * FLOOR_STEP ** 2 > 0.03:
                piece = np.array(piece) * FLOOR_STEP + low[:2]
                (x0, y0), (x1, y1) = piece.min(axis=0), piece.max(axis=0) + FLOOR_STEP
                out.append((float(x0), float(x1), float(y0), float(y1), float(low[2])))
    return out


if __name__ == '__main__':
    if len(sys.argv) < 6:
        sys.exit(__doc__)
    shapes, bad = Shapes(copied_game.Game(*sys.argv[1:5])), 0
    for path in sys.argv[5:]:
        for line in check(shapes, path):
            print('%s: %s' % (path.replace('\\', '/').rpartition('/')[2][:-5], line))
            bad += 1
    print('%d things to look at' % bad)
