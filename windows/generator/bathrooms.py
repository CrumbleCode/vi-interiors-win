"""What finishes a bathroom, as the game does it round the same bath, basin and toilet in its own rooms: taps, a shower on the wall, soap, a holder for paper,
a ring with a towel. And a side for a bath that stands free at an end: it is made to be between walls, and is open there."""
import math

import rooms as walls

from . import finish, kitchens
from .blocks import spun, times

M, P = 'mint_', 'prop_am_'
END = 0.87                                               # metres from the middle of a bath to its ends
NEAR_WALL, REACH = 0.16, 0.55                            # metres: an end is at a wall; and what a ring beside the basin needs of the wall
DEEP, HIGH, WHITE = 0.86, 0.5, 23
QUARTER = math.sqrt(0.5)


def beside(space, piece):
    """How to put something in the frame of a piece, whose back is to a wall."""
    turn, origin = piece['rotation'], piece['position']
    zero = space.home.place(0, 0, 0)

    def put(model, x, y, z, q=(0, 0, 0, 1)):
        a, b, c = spun(turn, (x, y, z))
        long = math.sqrt(sum(v * v for v in q))
        q = [v / long for v in q]                        # as they are in the lists, rounded
        space.home.items.append({'model': model, 'position': [round(o + v, 4) for o, v in zip(origin, (a, b, c))], 'rotation': [round(v, 6) for v in times(turn, q)]})

    def where(x, y):
        a, b, _ = spun(turn, (x, y, 0))
        return origin[0] + a - zero[0], origin[1] + b - zero[1]
    return put, where


SHOWER, SCREEN, TRAY = 0.9, 2.0, 0.05                    # metres: how wide and deep one to stand in is, how high the board beside it, and how thick what one stands on
SMALL, SILL = 0.78, 0.8                                  # metres of a tray for the smallest rooms; how high a window beside a shower starts
OPEN = 0.6                                               # metres of floor before it
KERB_HIGH, KERB_THICK = 0.09, 0.05                       # metres, of the edge that keeps the water in
GLASS, GLASS_WIDE, GLASS_HIGH, GLASS_FOOT = 'int_hse_7_gfa_bth_2_shower_screen_01', 1.168, 2.442, 1.239          # takes a size; its foot is so far under its origin
DRAIN, DRAIN_WIDE = 'mint_decal_drain_cover_01a', 0.32


def shower(space, small=False):
    """The largest one that has a place, or a small one, first away from the windows. Gives (what, side, middle), as Space.add does, or None."""
    return next((found for beside_window in (False, True) for wide in ((SMALL,) if small else (SHOWER, SMALL)) if (found := shower_of(space, wide, beside_window))), None)


def shower_of(space, wide, beside_window):
    """A shower to walk into, in a corner of a room that has no place for a bath: a tray with a kerb and a drain, glass on the side that is open,
    and the shower on the wall. wide: of the tray; beside_window: whether a window that starts at the height of a table may be in its other wall."""
    home, room, rng = space.home, space.room, space.rng
    corners = [(side, end) for side in ('west', 'east', 'south', 'north') for end in (0, 1)]
    rng.shuffle(corners)
    for side, end in corners:
        low, high = room.along(side)
        start = low if not end else high - wide
        across = [('south', 'north'), ('west', 'east')][side in ('south', 'north')][end]                  # the wall that is its other side
        rect, front = space.strip(side, start, start + wide, wide), space.strip(side, start, start + wide, OPEN, wide)
        wall = room.wall(side)
        along = sorted((wall, wall + (wide if side in ('west', 'south') else -wide)))
        if not space.is_free(rect, front) or not space.inside(front) or space.windows(side, start, start + wide) or any(not beside_window or w.low < SILL for w in space.windows(across, *along)):
            continue
        if not kitchens.leaves_a_way(space, [rect], [front]):
            continue
        space.take(rect, front)
        space.goals.append(front)
        flat = side in ('south', 'north')
        x, y = (start, (rect[2] + rect[3]) / 2) if flat else ((rect[0] + rect[1]) / 2, start)
        way = (1, 0, 0) if flat else (0, 1, 0)
        finish.board(home, x, y, TRAY / 2 + 0.005, way, finish.UP, wide, wide, TRAY, WHITE)
        edge = start if end else start + wide
        x, y = (edge, y) if flat else (x, edge)
        thick = KERB_THICK / 2 if end else -KERB_THICK / 2         # all of it is over the tray
        across_it = (0, 1, 0) if flat else (1, 0, 0)
        near = min((rect[2], rect[3]) if flat else (rect[0], rect[1]))
        at = (x + thick, near) if flat else (near, y + thick)
        finish.board(home, *at, KERB_HIGH / 2, across_it, finish.UP, wide, KERB_THICK, KERB_HIGH, WHITE)
        far = wall + (wide - KERB_THICK / 2) * (1 if side in ('west', 'south') else -1)
        at = (start, far) if flat else (far, start)
        finish.board(home, *at, KERB_HIGH / 2, way, finish.UP, wide, KERB_THICK, KERB_HIGH, WHITE)
        tall = (SCREEN - KERB_HIGH) / GLASS_HIGH
        x, y = (x + thick, y) if flat else (x, y + thick)
        home.add(GLASS, x, y, KERB_HIGH + GLASS_FOOT * tall, walls.upright(90 if flat else 0))
        home.items[-1]['scale'] = [round((wide - 0.02) / GLASS_WIDE, 5), round(tall, 5)]
        middle = start + wide / 2
        home.add(DRAIN, *((middle, (rect[2] + rect[3]) / 2) if flat else ((rect[0] + rect[1]) / 2, middle)), TRAY + 0.007, walls.upright(0))
        home.items[-1]['scale'] = [0.4, 0.4]
        home.wet = [*getattr(home, 'wet', ()), (home.base, rect)]
        middle = start + wide / 2
        piece = home.stand(side, wall, middle, M + 'shower_01a')
        space.on_wall.append((side, start, start + wide))
        return piece, side, middle
    return None


def to_wall(space, x, y, way):
    """How far it is from a place to the wall of the room in a direction along x or y."""
    room = space.room
    return min((edge - at) / v for at, v, edge in ((x, way[0], room.x1 if way[0] > 0 else room.x0), (y, way[1], room.y1 if way[1] > 0 else room.y0)) if abs(v) > 0.5)


def dress(space, name):
    rng, home = space.rng, space.home
    low, top = home.base - 0.3, home.base + home.ceiling
    here = [item for item in home.items if low < item['position'][2] - home.place(0, 0, 0)[2] < top
            and space.inside((*[item['position'][0] - home.place(0, 0, 0)[0]] * 2, *[item['position'][1] - home.place(0, 0, 0)[1]] * 2))]
    for item in here:
        put, where = beside(space, item)
        if item['model'] in (M + 'bath_01a', M + 'bath_01b'):
            bath(space, item, put, where, rng)
        elif 'sink_unit_01a' in item['model'] or 'sink_unit_04a' in item['model']:
            put(P + rng.choice(('soap_bottle_01a', 'soap_bottle_02a')), rng.choice((-0.2, 0.2)), -0.1, 0.9, (0, 0, math.sin(0.4), math.cos(0.4)))
            free_wall(space, item, put, where, M + 'towel_ring_01a', (0.46, -0.48))
        elif 'mint_toilet_0' in item['model']:
            free_wall(space, item, put, where, M + rng.choice(('toiletroll_hold_01a', 'toiletroll_hold_01b')), (0.36, -0.38, 0.42, -0.44))


def free_wall(space, item, put, where, model, places):
    """Hangs it at the first of these places along the wall where there is wall."""
    side = min(('west', 'east', 'south', 'north'), key=lambda one: abs(where(0, 0)[0 if one in ('west', 'east') else 1] - space.room.wall(one)))
    for x in places:
        a, b = where(x, 0)
        along = b if side in ('west', 'east') else a
        low, high = space.room.along(side)
        others = [*((d.side, d.start - 0.1, d.end + 0.1) for d in space.room.doors), *((w.side, w.start - 0.05, w.end + 0.05) for w in space.room.windows)]
        if low + 0.12 < along < high - 0.12 and not any(s == side and start < along + 0.1 and end > along - 0.1 for s, start, end in others):
            rect = (a - 0.1, a + 0.1, b - 0.1, b + 0.1)
            if not any(rect[0] < o[1] and rect[1] > o[0] and rect[2] < o[3] and rect[3] > o[2] for o in space.taken):
                put(model, x, 0, 0)
                return


def bath(space, item, put, where, rng):
    walls = {}
    for sign in (-1, 1):
        way = [a - b for a, b in zip(where(sign, 0), where(0, 0))]
        walls[sign] = to_wall(space, *where(sign * END, -0.4), way)
    at = next((sign for sign in (-1, 1) if walls[sign] < NEAR_WALL), None)
    end = at or -1
    turn = (0, 0, QUARTER, QUARTER) if end < 0 else (0, 0, -QUARTER, QUARTER)
    put(M + 'bath_tap_01b', 0.8 * end, -0.42, 0, turn)
    if at:
        wall = (END + walls[at]) * at
        kinds = (('wall_shower_01a', 0), ('shower_tap_01a', 0)) if rng.random() < 0.6 else (('shower_01a', 0),)
        for model, z in kinds:
            put(M + model, wall, -0.42, z, turn)
    put(P + 'soap_bottle_01b', 0.79 * end, -0.72, 0.5, (0, 0, 0.93, 0.36))
    for sign in (-1, 1):
        if walls[sign] >= NEAR_WALL:                     # the open end
            x, y = where(sign * (END + 0.008), -0.002)
            out = [round(a - b) for a, b in zip(where(sign, 0), where(0, 0))]
            depth = [round(a - b) for a, b in zip(where(0, -1), where(0, 0))]
            finish.board(space.home, x, y, HIGH / 2 - 0.005, (*depth, 0), (*out, 0), DEEP, HIGH - 0.02, 0.016, WHITE)
