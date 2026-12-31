"""What the ground does under a building, as the game itself said (test in windows/README.md): the copies of its files do not have the bare ground. Where that, or a
slab of the building, is higher than our floor it would lie over the carpet, so there the floor comes up; and where weeds grow right under it they would stand in the
rooms, so there the mod asks the game to grow nothing (pengvin-mod/src/plants.rs)."""
import json
import math
from pathlib import Path

import numpy as np

FILE = Path(__file__).with_name('ground.json')
MOST_UP = 0.16                                           # metres that a floor comes up at most: more would be a step at the door
SIZES = {15: 1.5, 20: 2.0, 25: 2.5, 30: 3.0, 35: 3.5, 50: 5.0, 70: 7.0}    # of the round places without plants that the mod knows, by the end of their names
LEANS = 0.8                                              # metres beside a room of a villa where nothing grows either: a palm there has its leaves in the room
WAY_OUT = 2.0                                            # metres beside a room where it does not matter that nothing grows


def of(name):
    known = json.loads(FILE.read_text(encoding='utf-8')) if FILE.exists() else {}
    return known.get(name, {})


def lifted(chosen, name):
    """A start with its floor over the ground. Its openings stay where the building has them."""
    known, (area, count, start, box, ceiling, *rest), why = of(name), *chosen
    x, y, z = start['origin']
    up = min(known['floor'] + known['up'] - z, MOST_UP) if 'up' in known else 0.0          # it was measured from the floor of then, which another front door can change
    if up < 0.004:
        return chosen
    return (area, count, {**start, 'origin': [x, y, round(z + up, 4)]}, box, ceiling - up, *rest), why


def places(boxes, step=0.25):
    """[(size, x, y)]: few round places that cover boxes [x0, x1, y0, y1] and go little past them. The game has room for some 300 in all, so the largest go first."""
    x0, x1, y0, y1 = (pick(box[i] for box in boxes) for i, pick in enumerate((min, max, min, max)))
    across, along = (np.arange(a - WAY_OUT, b + WAY_OUT + step, step) for a, b in ((x0, x1), (y0, y1)))
    x, y = np.meshgrid(across, along, indexing='ij')
    beside = np.min([np.hypot(np.maximum(np.maximum(a - x, x - b), 0), np.maximum(np.maximum(c - y, y - d), 0)) for a, b, c, d in boxes], axis=0)
    left, spots = beside < 1e-6, []
    held = {size: near(np.pad(beside > WAY_OUT, 1, constant_values=True), radius / step)[1:-1, 1:-1] for size, radius in SIZES.items()}
    while left.any():
        best = None
        for size, radius in SIZES.items():
            gain = np.where(held[size], 0, amount(left, radius / step))
            at = np.unravel_index(np.argmax(gain), gain.shape)
            if gain[at] and (best is None or gain[at] > best[0]):
                best = gain[at], size, at
        if best is None:                                 # a corner that even the smallest goes too far past
            at = np.argwhere(left)[0]
            best = 1, min(SIZES), at
        _, size, at = best
        spots.append((size, float(x[tuple(at)]), float(y[tuple(at)])))
        left &= np.hypot(x - spots[-1][1], y - spots[-1][2]) > SIZES[size]
    inside = beside < 1e-6
    for one in reversed(spots[:]):                       # those that later ones made needless
        others = [spot for spot in spots if spot is not one]
        if others and np.any([np.hypot(x - a, y - b) <= SIZES[size] for size, a, b in others], axis=0)[inside].all():
            spots = others
    return spots


def amount(marks, radius):
    """How many marks are in a circle round each place."""
    reach = int(radius)
    a, b = np.ogrid[-reach:reach + 1, -reach:reach + 1]
    disc, shape = a * a + b * b <= radius * radius, [n + 2 * reach for n in marks.shape]
    whole = np.fft.irfft2(np.fft.rfft2(marks, shape) * np.fft.rfft2(disc, shape), shape)
    return np.rint(whole[reach:reach + marks.shape[0], reach:reach + marks.shape[1]])


def near(marks, radius):
    return amount(marks, radius) > 0


def without_plants(layout, name, turned):
    """Adds to a layout what keeps the weeds out of its rooms on the ground. turned: gives where a place of the layout is on the map."""
    if not of(name).get('plants'):
        return 0
    floor, levels, more = layout['origin'][2], {}, []
    for room in (part for one in layout['rooms'] for part in one.get('boxes') or [one]):      # a villa has a box for each of its rooms
        if 'low' not in room or abs(room['low'][2] - floor) > 0.6:
            continue
        beside = LEANS if 'boxes' in layout['rooms'][0] else 0.0
        low, high = room['low'], room['high']
        levels.setdefault(round(low[2], 1), []).append((low[0] - beside, high[0] + beside, low[1] - beside, high[1] + beside))
    for level, boxes in levels.items():
        for size, x, y in places(boxes):
            more.append({'model': 'vi_interiors_no_plants_%d' % size, 'position': [round(float(v), 3) for v in turned(layout, [x, y, level - 0.2])]})
    layout['hidden'] = [*(one for one in layout.get('hidden', []) if not one['model'].startswith('vi_interiors_no_plants')), *more]
    return len(more)
