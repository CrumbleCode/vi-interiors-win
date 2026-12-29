"""A second place to sit where a room is so large that its middle is bare: a rug, a small table and two chairs like those that the home has. Few homes have such a room."""
import math
import re

import numpy as np

CELL = 0.1
TO_SIT, BESIDE_WALL = re.compile(r'(hall|living|great|den|study|bed|dining|studio|library)\d*(_\d+)?$'), 0.12
LEAST = 1.8                                              # metres: the radius of the bare floor that gets one, so that there is a way round it
SEAT, TABLE = re.compile(r'chair_arm_|sofa_\w+_1s$'), re.compile(r'table_(coffee|side)_')
CHAIRS, TABLES, RUG, BOOKS = ('prop_am_chair_arm_08a', 'prop_am_sofa_34a_1s'), ('prop_am_table_side_02a',), 'mint_rug_18a', ('prop_am_books_02a', 'prop_am_vase_08a')
FLAT = re.compile(r'rug|mat_|decal|floor(?!_lamp|_torch)|ceiling|beam|socket|switch|cornice|stain')
MOST = 2
SOFT = re.compile(r'sofa_|chair_arm_')
LOOSE = re.compile(r'laptop|notebook|sketchbook|controller|_books?_|magazine|_cup_|plate|phone|bottle|remote|pills|newspaper|glass_|_can_')
OVER_SEAT = 0.68                                         # metres above the floor: higher than any seat or arm of a chair


def bare(layout, box_of, low, high, parts=()):
    """(radius, x, y) of the largest circle of bare floor within a rectangle, from the origin of the layout. parts: the (low, high) that there is floor in, of a house
    that is not one rectangle."""
    xs, ys = np.arange(low[0], high[0], CELL), np.arange(low[1], high[1], CELL)
    x, y = np.meshgrid(xs, ys, indexing='ij')
    free = np.minimum.reduce([x - low[0], high[0] - x, y - low[1], high[1] - y])
    if parts:
        floor = np.logical_or.reduce([(x > a[0]) & (x < b[0]) & (y > a[1]) & (y < b[1]) for a, b in parts])
        edge = ~floor & (np.roll(floor, 1, 0) | np.roll(floor, -1, 0) | np.roll(floor, 1, 1) | np.roll(floor, -1, 1))     # just outside it
        for u, v in zip(x[edge], y[edge]):
            free = np.minimum(free, np.hypot(x - u, y - v))
        free = np.where(floor, free, 0.0)
    for item in layout['items']:
        if item.get('outside') and not item.get('door') or FLAT.search(item['model']) and 'partition' not in item['model'] or abs(item['rotation'][0]) + abs(item['rotation'][1]) > 0.02:
            continue
        try:
            (x0, y0, z0), (x1, y1, z1) = box_of(item['model'])
        except ValueError:
            continue
        size = item.get('stretch') or item.get('scale') or (1, 1, 1)
        a, b, c = size if len(size) == 3 else (size[0], 1, size[1])
        px, py, pz = (v - o for v, o in zip(item['position'], layout['origin']))
        if pz + z0 * c > 1.0 or pz + z1 * c < 0.15 or pz < -0.5:
            continue
        turn = 2 * math.atan2(item['rotation'][2], item['rotation'][3])
        u, v = (x - px) * math.cos(turn) + (y - py) * math.sin(turn), (y - py) * math.cos(turn) - (x - px) * math.sin(turn)
        free = np.minimum(free, np.hypot(np.maximum(np.maximum(x0 * a - u, u - x1 * a), 0), np.maximum(np.maximum(y0 * b - v, v - y1 * b), 0)))
    i, k = np.unravel_index(free.argmax(), free.shape)
    return float(free[i, k]), float(xs[i]), float(ys[k])


def on_the_seat(items):
    """Folded blankets that hung in the air over an armchair, as high as the back of the chair they were copied with, lie on its seat. Gives how many."""
    count = 0
    for item in items:
        if 'blanket_fold' not in item['model']:
            continue
        for seat in items:
            up = item['position'][2] - seat['position'][2]
            if not ARMCHAIR.search(seat['model']) or not 0.6 < up < 1.0 or math.dist(item['position'][:2], seat['position'][:2]) > 0.35:
                continue
            turn = 2 * math.atan2(seat['rotation'][2], seat['rotation'][3])
            x, y = ON_SEAT[:2]
            item['position'] = [round(seat['position'][0] + x * math.cos(turn) - y * math.sin(turn), 4), round(seat['position'][1] + x * math.sin(turn) + y * math.cos(turn), 4), round(seat['position'][2] + ON_SEAT[2], 4)]
            count += 1
            break
    return count


ARMCHAIR, ON_SEAT = re.compile(r'sofa_\w+_1s'), (0.01, -0.07, 0.43)


def off_the_back(layout):
    """Takes away what lies in the air over the back of a sofa: in the rooms of the game that it came from, there was a table behind it. Gives how many."""
    seats = [item for item in layout['items'] if SOFT.search(item['model'])]
    away = set()
    for item in layout['items']:
        if not LOOSE.search(item['model']):
            continue
        for seat in seats:
            dx, dy, up = (a - b for a, b in zip(item['position'], seat['position']))
            turn = 2 * math.atan2(seat['rotation'][2], seat['rotation'][3])
            along, back = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
            if OVER_SEAT < up < 1.0 and -0.9 < back < 0.05 and abs(along) < (1.2 if '_3s' in seat['model'] else 0.95 if '_2s' in seat['model'] else 0.5):
                away.add(id(item))
    layout['items'][:] = [item for item in layout['items'] if id(item) not in away]
    return len(away)


def fill(layout, box_of, rng, rooms=None):
    """Changes the layout. Gives how many places to sit it got. rooms: {name: (x0, x1, y0, y1)} of the ground floor: nobody sits down in a laundry, and a chair is not
    in two rooms."""
    room, origin = layout['rooms'][0], layout['origin']
    low, high = ([v - o for v, o in zip(room[end], origin)] for end in ('low', 'high'))
    parts = [tuple([v - o for v, o in zip(box[end], origin)] for end in ('low', 'high')) for box in room.get('boxes', ()) if abs(box['low'][2] - room['low'][2]) < 0.5]
    if rooms:
        parts = [((a + BESIDE_WALL, c + BESIDE_WALL), (b - BESIDE_WALL, d - BESIDE_WALL)) for name, (a, b, c, d) in rooms.items() if TO_SIT.match(name)]
        if not parts:
            return 0
    models = sorted({item['model'] for item in layout['items']})
    chairs, tables = [m for m in models if SEAT.search(m)] or CHAIRS, [m for m in models if TABLE.search(m) and max(box_of(m)[1][:2]) < 0.6] or TABLES
    done = 0
    while done < MOST:
        radius, x, y = bare(layout, box_of, low, high, parts)
        if radius < LEAST:
            break
        chair, table, turn = rng.choice(chairs), rng.choice(tables), rng.choice((0, 90)) + rng.uniform(-12, 12)

        def put(model, on, off, height, facing):
            angle, half = math.radians(turn), math.radians(turn + facing) / 2
            layout['items'].append({'model': model, 'position': [round(origin[0] + x + on * math.cos(angle) - off * math.sin(angle), 4), round(origin[1] + y + on * math.sin(angle) + off * math.cos(angle), 4),
                                                                 round(origin[2] + height, 4)], 'rotation': [0.0, 0.0, round(math.sin(half), 6), round(math.cos(half), 6)]})
        put(RUG, 0, 0, 0.012, 0)
        put(table, 0, 0, 0.012, 0)
        put(rng.choice(BOOKS), 0.04, 0.03, 0.012 + box_of(table)[1][2], rng.uniform(-30, 30))
        front = -box_of(chair)[0][1]                     # a chair at turn 0 looks to -y
        for way, facing in ((1, 0), (-1, 180)):
            put(chair, rng.uniform(-0.08, 0.08), way * (max(box_of(table)[1][:2]) + 0.32 + front), 0.012, facing + rng.uniform(-14, 14))
        done += 1
    return done
