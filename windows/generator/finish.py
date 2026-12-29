"""The finishing of a home: sashes with glass in its windows and something to close them with, boards round doors and windows and along the floor, switches and
sockets. What it is of, and in what state, goes with the look of the home."""
import math
import random
import re

import rooms as walls

from . import colours, pairs, plans, veils

UP = (0, 0, 1)
SASH, SASH_WIDE, SASH_HIGH = 'mint_win_secglass_1m9_1m1_01a', 1.9, 1.099                 # a frame with clear glass, its origin at the middle of its foot
SASH_ROUND, SASH_IN, SASH_APART = 0.03, 0.035, 0.03      # metres it goes on behind the wall's edge; from the building's own window; and one sash before the other
LENGTHS = 4.0, 2.0, 1.0, 0.5, 0.25                       # boards are made in these only, and go over each other: few models for many boards
SHORTEST = 0.06
BESIDE_HOLE = 0.015                                      # metres of a frame that the boards round it cover
WET = re.compile(r'mint_(bath|shower)_01')
SWITCH_HIGH, SOCKET_HIGH, CLEAR = 1.2, 0.35, 0.35          # metres; both have their height in their model

PAINTED = colours.PLASTER                                # what the boards are made of: panel.py makes it at any size, and it takes a paint
WHITES, CREAMS, BROWNS, GREYS = (0, 23, 31), (14, 6, 35), (12, 13, 10), (2, 36, 4)       # of colours.PAINTS
# How it is done, by what a look is called: the paints of its boards; how high and thick those along the floor are, and how wide and thick those round doors
# and windows; the sashes, what hangs before the windows, and the switches.
PLAIN = {'paints': WHITES, 'floor': (0.09, 0.014), 'round': (0.07, 0.016), 'sashes': 'hung', 'before': ('lamellae', 'roller', None), 'switch': 'mint_lightswitch_03a'}
LOOKS = {
    'modern': {'paints': (*WHITES, *GREYS), 'floor': (0.12, 0.014), 'round': (0.055, 0.014), 'sashes': 'one', 'before': ('roller', 'lamellae', None)},
    'havana': {'paints': (*WHITES, *CREAMS), 'floor': (0.14, 0.018), 'round': (0.09, 0.02), 'before': ('lamellae', None, 'curtain')},
    'patio': {'paints': (*CREAMS, *BROWNS), 'before': ('lamellae', None)},
    'family': {'floor': (0.11, 0.016), 'before': ('roller', 'lamellae', 'curtain')},
    'lodge': {'paints': BROWNS, 'floor': (0.12, 0.02), 'round': (0.09, 0.022), 'before': ('roller', None, 'curtain')},
    'cottage': {'paints': (*WHITES, *CREAMS), 'floor': (0.14, 0.018), 'round': (0.09, 0.02), 'before': ('curtain', None)},
    'grandma': {'paints': (*CREAMS, *BROWNS), 'floor': (0.1, 0.018), 'round': (0.08, 0.018), 'before': ('curtain', 'roller')},
    'panelled': {'paints': BROWNS, 'floor': (0.07, 0.012), 'round': (0.05, 0.012), 'sashes': 'sliding', 'before': ('broken', None, 'lamellae')},
    'faded': {'paints': (*CREAMS, *GREYS), 'floor': (0.07, 0.012), 'round': (0.05, 0.012), 'before': ('broken', 'roller', None)},
    'riviera': {'paints': (*WHITES, *CREAMS), 'floor': (0.18, 0.02), 'round': (0.12, 0.024), 'before': ('curtain', None)},
    'gallery': {'paints': WHITES, 'floor': (0.15, 0.014), 'round': (0.06, 0.014), 'sashes': 'one', 'before': ('roller', None)},
    'worn': {'paints': (*CREAMS, *GREYS, *BROWNS), 'floor': (0.07, 0.012), 'round': (0.05, 0.012), 'before': ('torn', 'broken', None)},
}
# model: (its width, its height, how far its top is above its origin, how far it comes from the wall, whether it takes a size). Most do not: the game shows
# those as large as they are, whatever a recipe says, so they only go where they fit.
BEFORE = {
    'lamellae': (('mint_blind_vertical_1m1_1m2_01a', 1.12, 1.271, 0.079, 0.102, False), ('mint_blind_vertical_1m9_1m2_01a', 1.93, 1.281, -0.002, 0.065, False)),
    'roller': (('mint_ky35_hse1b_rollerblind_down_01a', 1.674, 1.377, 0.604, 0.052, True),),
    'broken': (('mint_blind_venetian_low_1m1_01a', 1.094, 1.059, 0.0, 0.041, False),),
    'torn': (('int_con_2_gfa_kitchen_curtain_02', 0.79, 1.22, 0.61, 0.077, True),),
    'curtain': (('int_con_1_gfa_living_curtain_05', 1.36, 1.09, 0.55, 0.042, True),
                ('int_con_1_gfa_bed_curtain_04', 2.0, 1.65, 0.83, 0.053, True)),
}
WIDER, NARROWER, LONGER = 0.2, 0.06, 0.35                 # metres that one of its own size can be wider or narrower than the window with its frame, and go on below it
MOST = 2 / 3                                             # of the windows that a kind has to fit for a home to have it
TWO_DEEP = 0.12                                          # metres of wall before the glass that it takes for two sashes, one before the other
NEGLECTED = 2                                            # the state of a home from which on nobody looks after it
FILLING = 0.05                                           # metres that the boards beside and over the frame of a double door are thick
NICHE = 0.3                                              # metres from our wall to the glass: such a sill has something on it
ON_SILL = ('veg_pot_succulent_int_05', 'veg_pot_succulent_int_01', 'veg_pot_flowervase_int_01', 'veg_pot_grass_int_01', 'prop_am_books_02a', 'prop_am_books_03a', 'prop_am_books_05a', 'prop_am_vase_08a',
           'prop_am_vase_18a')
LINING = 0.012                                           # metres that the boards in the window's opening are thick


# Shops: plain boards of a colour that shows no dirt, or of wood; nothing before the windows, as people should look in.
SHOP = {'paints': GREYS, 'floor': (0.1, 0.014), 'round': (0.06, 0.016), 'sashes': 'row', 'before': (None,)}
SHOPS = {'bar': {'paints': BROWNS, 'floor': (0.14, 0.02), 'round': (0.09, 0.022)}, 'coffee': {'paints': (*WHITES, *BROWNS), 'floor': (0.12, 0.018)},
         'cafe': {'paints': (*WHITES, *BROWNS), 'floor': (0.12, 0.018)}, 'pizzeria': {'paints': BROWNS}, 'ribs': {'paints': BROWNS}, 'seafood': {'paints': (*WHITES, *BROWNS), 'floor': (0.12, 0.018)},
         'jeweller': {'paints': WHITES, 'floor': (0.12, 0.018)}, 'clothes': {'paints': WHITES}, 'psychic': {'paints': (*WHITES, *BROWNS), 'floor': (0.12, 0.018)},
         'renu': {'paints': WHITES}, 'lodge': {'paints': BROWNS, 'floor': (0.12, 0.02)}}


def style(called):
    return {**PLAIN, **LOOKS.get(called, {})}


def board(home, x, y, z, long_way, flat_way, length, wide, thick, paint):
    """A board from a place in the direction long_way, with its broad side to flat_way: of pieces of the usual lengths, that go over each other."""
    if length < SHORTEST:
        return
    size = next((one for one in LENGTHS if one <= length), length)
    count = math.ceil(round(length / size, 4))
    for i in range(count):
        on = (length - size) * i / max(count - 1, 1)
        home.add(PAINTED, x + long_way[0] * on, y + long_way[1] * on, z + long_way[2] * on, walls.turn_of(walls.cross(flat_way, long_way), flat_way, long_way), (wide, thick, size))
        home.items[-1]['tint'] = paint


class Side:
    """One side of a room: a line along x or y, and the way from it into the room."""

    def __init__(self, along, at, first, last, into):
        self.along, self.at, self.first, self.last, self.into = along, at, first, last, into

    def place(self, on, off=0.0):
        return (on, self.at + self.into * off) if self.along == 'x' else (self.at + self.into * off, on)

    @property
    def way(self):
        return (1, 0, 0) if self.along == 'x' else (0, 1, 0)

    @property
    def facing(self):
        return (0, self.into, 0) if self.along == 'x' else (self.into, 0, 0)

    @property
    def turned(self):
        """For what is made with its back to the north."""
        return {('x', -1): 0, ('x', 1): 180, ('y', 1): 90, ('y', -1): 270}[self.along, self.into]


def sides_of(room):
    return [Side('x', room.y0, room.x0, room.x1, 1), Side('x', room.y1, room.x0, room.x1, -1), Side('y', room.x0, room.y0, room.y1, 1), Side('y', room.x1, room.y0, room.y1, -1)]


def shut_holes(plan, side):
    """[(first, last, True)] of the doors that stay shut (shut_doors.py) in a side of a room."""
    half = plans.DOOR / 2
    return [(min(door.start, door.middle - half), max(door.end, door.middle + half), True) for room in plan.rooms.values() for door in room.shut
            if (door.side in ('south', 'north')) == (side.along == 'x') and abs(room.wall(door.side) - side.at) < 0.01 and side.first < door.middle < side.last]


def doorways(home, plan, side):
    """[(first, last, whether it is an inner door)] of the doorways in a side of a room."""
    out, half = [], plans.DOOR / 2
    for along, _, _, at, middles in plan.walls:
        if along == side.along and abs(abs(at - side.at) - plans.THICK / 2) < 0.02:
            out += [(m - half, m + half, True) for m in middles if side.first - half < m < side.last + half]
    out += shut_holes(plan, side)
    out += [(first, last, False) for along, at, first, last in plan.passages if along == side.along and abs(at - side.at) < 0.02]
    # Of two parts of one room (villa.py) the side of one can be on the line itself.
    out += [(first, last, False) for along, at, first, last in plan.open if along == side.along and min(abs(abs(at - side.at) - plans.THICK / 2), abs(at - side.at)) < 0.02]
    origin, axis = home.interior['origin'], 0 if side.along == 'x' else 1
    for opening in home.interior['openings']:
        if opening.get('window') or 'to' in opening or abs(opening['low'][2] - origin[2] - home.base) > 1 or (opening['side'] in ('north', 'south')) != (axis == 0):
            continue
        if (opening['side'] in ('north', 'east')) != (side.into < 0) or abs(opening['low'][1 - axis] - origin[1 - axis] - side.at) > walls.DEEPEST_WINDOW:
            continue
        first, last = (opening[end][axis] - origin[axis] for end in ('low', 'high'))
        if last > side.first and first < side.last:
            out.append((min(first, (first + last) / 2 - half), max(last, (first + last) / 2 + half), False))
    return sorted(out)


def round_doors(home, plan, how):
    paint, (wide, thick) = how['paint'], how['round']
    for room in plan.rooms.values():
        for side in sides_of(room):
            for first, last, is_inner in doorways(home, plan, side):
                if not is_inner:
                    continue
                off, high = thick / 2, walls.DOOR_HIGH - BESIDE_HOLE
                for x in (first + BESIDE_HOLE - wide / 2, last - BESIDE_HOLE + wide / 2):
                    board(home, *side.place(x, off), 0, UP, side.facing, high, wide, thick, paint)
                board(home, *side.place(first + BESIDE_HOLE - wide, off), high + wide / 2, side.way, side.facing, last - first - 2 * BESIDE_HOLE + 2 * wide, wide, thick, paint)


def round_frames(home, how):
    """Boards in what the frame of a double door leaves open of the old doorway, as one saw the garden there."""
    origin = home.interior['origin']
    for opening, _ in ((one, None) for one in pairs.joined(home.interior['openings'])):
        if opening.get('window') or not opening.get('pair') or abs(opening['low'][2] - origin[2] - home.base) > 1:
            continue
        axis = 0 if opening['side'] in ('north', 'south') else 1
        way, facing = ((1, 0, 0), (0, 1, 0)) if axis == 0 else ((0, 1, 0), (1, 0, 0))
        for first, last, low, high in pairs.left_open(opening, origin[2] + home.base + opening.get('raised', 0)):
            place = [0.0, 0.0]
            place[axis], place[1 - axis] = first - origin[axis], opening['low'][1 - axis] - origin[1 - axis]
            if last - first >= high - low:
                board(home, *place, (low + high) / 2 - origin[2] - home.base, way, facing, last - first, high - low, FILLING, how['paint'])
            else:
                place[axis] = (first + last) / 2 - origin[axis]
                board(home, *place, low - origin[2] - home.base, UP, facing, high - low, last - first, FILLING, how['paint'])


def in_shower(home, side):
    """[(first, last, False)] of the showers that are against a side of a room: no wood there."""
    axis = 'xy'.index(side.along)
    return [(*rect[2 * axis:2 * axis + 2], False) for base, rect in getattr(home, 'wet', ())
            if abs(base - home.base) < 0.1 and min(abs(at - side.at) for at in rect[2 - 2 * axis:4 - 2 * axis]) < 0.05 and rect[2 * axis] < side.last and rect[2 * axis + 1] > side.first]


def is_dry(home, x, y):
    """Whether a socket can be there: the electrical code wants none within reach of a bath or a shower."""
    place = home.place(x, y, home.base)
    return all(math.dist(item['position'][:2], place[:2]) > (1.9 if 'bath' in item['model'] else 1.4) for item in home.items
               if WET.search(item['model']) and abs(item['position'][2] - place[2]) < 1.5)


def along_the_floor(home, plan, how):
    paint, (high, thick), beside = how['paint'], how['floor'], how['round'][0]
    for name, room in plan.rooms.items():
        for side in sides_of(room) if name != 'garage' else ():
            at = side.first
            for first, last, is_inner in [*sorted([*doorways(home, plan, side), *in_shower(home, side)]), (side.last + beside, side.last + beside, True)]:
                end = min(first + (BESIDE_HOLE - beside if is_inner else 0), side.last)
                board(home, *side.place(at, thick / 2), high / 2, side.way, side.facing, end - at, high, thick, paint)
                at = max(at, last - (BESIDE_HOLE - beside if is_inner else 0))


LEDGE = 0.95


def round_stairs(home, how):
    """A rail on the low walls round the hole of the stairs, and a board before each end: the builder leaves them bare."""
    paint, half, x0, x1, y0, y1 = how['paint'], walls.PARAPET_THICK / 2, *home.space
    for base, side, a, b, c, d in getattr(home, 'low_walls', ()):
        beside = {'west': a - x0, 'east': x1 - b, 'south': c - y0, 'north': y1 - d}[side]
        if abs(base - home.base) > 0.1 or beside <= walls.PARAPET_THICK:
            continue
        lengthwise = side in ('west', 'east')
        at = {'west': a - half, 'east': b + half, 'south': c - half, 'north': d + half}[side]
        first, last = (max(c, y0), min(d, y1)) if lengthwise else (max(a, x0), min(b, x1))
        first, last = first - 2 * half, last + 2 * half
        spot = (lambda on: (at, on)) if lengthwise else (lambda on: (on, at))
        way = (0, 1, 0) if lengthwise else (1, 0, 0)
        board(home, *spot(first - 0.012), walls.PARAPET_HIGH + 0.012, way, UP, last - first + 0.024, walls.PARAPET_THICK + 0.05, 0.03, paint)
        for on, out in ((first, -1), (last, 1)):
            board(home, *spot(on + out * 0.006), 0, UP, tuple(out * v for v in way), walls.PARAPET_HIGH, walls.PARAPET_THICK + 0.03, 0.014, paint)


def ledges(home, how):
    """A board on top of each low wall behind a kitchen, and one at each of its ends."""
    for base, along, first, last, at in getattr(home, 'ledges', ()):
        if abs(base - home.base) > 0.1:
            continue
        spot, way = (lambda on: (on, at)) if along == 'x' else (lambda on: (at, on)), (1, 0, 0) if along == 'x' else (0, 1, 0)
        board(home, *spot(first - 0.015), LEDGE + 0.012, way, UP, last - first + 0.03, walls.PARAPET_THICK + 0.05, 0.03, how['paint'])
        for on, out in ((first, -1), (last, 1)):
            board(home, *spot(on + out * 0.006), 0, UP, tuple(out * v for v in way), LEDGE, walls.PARAPET_THICK + 0.02, 0.014, how['paint'])


def windows_of(home):
    """[(opening, side of the room, first, last, low, high, where the glass is)] of the storey that everything goes into now."""
    origin, out = home.interior['origin'], []
    for opening in home.interior['openings']:
        room = home.interior['rooms'][opening.get('room', 0)]
        (x0, y0, _), (x1, y1, _) = ([v - o for v, o in zip(room[end], origin)] for end in ('low', 'high'))
        low, high = ([v - o for v, o in zip(opening[end], origin)] for end in ('low', 'high'))
        if not opening.get('window') or opening.get('glass') or 'way' in opening or not home.base < low[2] < home.base + home.ceiling:
            continue
        if hasattr(home, 'space_of'):                    # one whose walls are not those of one rectangle
            x0, x1, y0, y1 = home.space_of(opening)
        axis = 0 if opening['side'] in ('north', 'south') else 1
        at, into = {'west': (x0, 1), 'east': (x1, -1), 'south': (y0, 1), 'north': (y1, -1)}[opening['side']]
        out.append((opening, Side('xy'[axis], at, *((x0, x1) if axis == 0 else (y0, y1)), into), low[axis], high[axis], low[2] - home.base, high[2] - home.base, low[1 - axis]))
    return out


PANE_OF_SHOP = 1.5                                      # metres that one of its panes is wide, about


def sashes(home, side, first, last, low, high, glass, kind):
    """Frames with glass, right behind the building's own window, that shows from outside only."""
    first, last, low, high = first - SASH_ROUND, last + SASH_ROUND, low - SASH_ROUND, high + SASH_ROUND
    wide, tall = last - first, high - low
    kind = 'row' if kind == 'row' else 'one' if min(wide, tall) < 0.55 or abs(side.at - glass) < TWO_DEEP else 'sliding' if kind != 'one' and wide > 1.35 * tall else 'hung' if kind == 'sliding' and tall > 1.35 * wide else kind
    if kind == 'row':                                    # the front of a shop: panes beside each other in one frame
        count = max(1, round(wide / PANE_OF_SHOP))
        parts = [(n / count, 0, 1 / count, 1, 0) for n in range(count)]
    parts = parts if kind == 'row' else {'one': ((0, 0, 1, 1, 0),), 'hung': ((0, 0, 1, 0.52, SASH_APART), (0, 0.48, 1, 0.52, 0)), 'sliding': ((0, 0, 0.52, 1, SASH_APART), (0.48, 0, 0.52, 1, 0))}[kind]
    for left, foot, share, height, on in parts:
        x, y = side.place(first + wide * (left + share / 2))
        place = glass + side.into * (SASH_IN + on)
        x, y = (x, place) if side.along == 'x' else (place, y)
        home.add(SASH, x, y, low + tall * foot, walls.upright(side.turned))
        home.items[-1]['scale'] = [round(wide * share / SASH_WIDE, 5), round(tall * height / SASH_HIGH, 5)]


def that_fits(kind, wide, tall):
    """The one of a kind for a window of that size, or None."""
    ones = [one for one in BEFORE.get(kind, ()) if one[5] or -NARROWER <= one[1] - wide <= WIDER and -0.02 <= one[2] - tall <= LONGER]
    return min(ones, key=lambda one: abs(math.log(wide / one[1])), default=None)


def kind_for(sizes, kinds, rng):
    """What hangs before the windows of a home: one of the kinds that its look has, and that most of its windows can have."""
    return rng.choice([kind for kind in kinds if kind is None or sum(that_fits(kind, *size) is not None for size in sizes) >= MOST * len(sizes)] or ['roller'])


def before(home, side, first, last, low, high, kind, things=()):
    free = veils.room_for(things, first - 0.05, last + 0.05, low - 0.04, high + 0.04)
    if free is None:
        return
    first, last, low = free[0] + 0.05, free[1] - 0.05, free[2] + 0.04
    wide, tall = last - first + 0.1, high - low + 0.08
    one = that_fits(kind, wide, tall) or (that_fits('roller', wide, tall) if kind not in ('broken', 'torn') else None)
    if one is None:
        return
    model, own_wide, own_tall, top, off, sized = one
    factors = (wide / own_wide, tall / own_tall) if sized else (1.0, 1.0)
    home.add(model, *side.place((first + last) / 2, off * factors[0] + 0.022), high + 0.04 - top * factors[1], walls.upright(side.turned))
    if sized:
        home.items[-1]['scale'] = [round(factors[0], 5), round(factors[1], 5)]


def lining(home, side, first, last, low, high, glass, paint):
    """Boards against the four sides of the opening in the wall, as the paper of the room does not go round its corner there."""
    deep = round(abs(side.at - glass) - walls.OFF_GLASS, 2)
    if deep < 0.02:
        return
    ends = [tuple(way * one for one in side.way) for way in (1, -1)]
    for x, facing in zip((first + LINING / 2, last - LINING / 2), ends):
        board(home, *side.place(x, -deep / 2), low, UP, facing, high - low, deep, LINING, paint)
    for z, facing in ((low + LINING / 2, UP), (high - LINING / 2, (0, 0, -1))):
        board(home, *side.place(first, -deep / 2), z, side.way, facing, last - first, deep, LINING, paint)


def on_the_sill(home, side, first, last, low, glass, rng):
    """Where the wall is as deep as a shelf, it is one: a plant, some books. Else it looks as the wall of a bunker."""
    deep, at, end = abs(side.at - glass), first + 0.12, last - 0.12
    for model in rng.sample(ON_SILL, len(ON_SILL))[:1 + int((last - first) / 0.6)]:
        (x0, y0, z0), (x1, y1, z1) = home.box_of(model)
        wide = x1 - x0
        if at + wide > end or y1 - y0 > deep - 0.1:
            continue
        on = at + wide / 2 + rng.uniform(0, max(0.0, min(0.35, end - at - wide)))
        home.add(model, *side.place(on, -deep * 0.45), low + LINING - z0 + 0.003, walls.upright((side.turned + rng.uniform(-14, 14)) % 360))
        at = on + wide / 2 + 0.12


def windows(home, how, rng):
    paint, (wide, thick) = how['paint'], how['round']
    papered = {id(item) for base, item in getattr(home, 'papered_linings', ()) if abs(base - home.base) < 0.1}
    home.items[:] = [item for item in home.items if id(item) not in papered]
    for _, side, first, last, low, high, glass in windows_of(home):
        if how['sashes']:
            sashes(home, side, first, last, low, high, glass, how['sashes'])
        lining(home, side, first, last, low, high, glass, paint)
        off = thick / 2
        for x in (first - wide / 2, last + wide / 2):
            board(home, *side.place(x, off), low - wide, UP, side.facing, high - low + 2 * wide, wide, thick, paint)
        board(home, *side.place(first, off), high + wide / 2, side.way, side.facing, last - first, wide, thick, paint)
        board(home, *side.place(first, off), low - wide / 2, side.way, side.facing, last - first, wide, thick, paint)
        board(home, *side.place(first - wide - 0.02, 0.03), low + 0.011, side.way, UP, last - first + 2 * wide + 0.04, 0.06, 0.022, paint)       # the sill
        kind = how['closed'] if rng.random() < 0.85 else None
        if how.get('sills') and abs(side.at - glass) > NICHE and 0.4 < low < 1.4 and not (kind and high - low > 0.6):
            on_the_sill(home, side, first, last, low, glass, rng)
        if kind and high - low > 0.6:
            before(home, side, first, last, low, high, kind, veils.before(home, side))


def is_free(home, x, y, z):
    """Whether nothing hangs or stands just there, as far as one can tell from where things are."""
    place = home.place(x, y, z + home.base)
    return all(math.dist(item['position'], place) > CLEAR for item in home.items if item['model'] not in (walls.WALL, SASH, PAINTED))


def glass_in(home, side, height):
    """[(first, last)] of the windows in a side of a room that are at that height, with their frames: nothing is screwed to those."""
    return [(first - 0.12, last + 0.12) for _, other, first, last, low, high, _ in windows_of(home)
            if (other.along, other.into) == (side.along, side.into) and abs(other.at - side.at) < 0.1 and low - 0.15 < height < high + 0.15]


def switches(home, plan, how, rng):
    for name, room in plan.rooms.items():
        sides = sides_of(room)
        for side in sides:
            glass = glass_in(home, side, SWITCH_HIGH)
            ways = doorways(home, plan, side)
            for first, last, _ in ways[:1]:
                for x in rng.sample((first - 0.2, last + 0.2), 2):
                    if any(a - 0.1 < x < b + 0.1 for a, b, _ in ways):
                        continue                         # on the other leaf of a pair
                    if side.first + 0.08 < x < side.last - 0.08 and not any(a < x < b for a, b in glass) and is_free(home, *side.place(x), SWITCH_HIGH):
                        home.add(how['switch'], *side.place(x, 0.002), 0, walls.upright(side.turned))
                        break
        for side in rng.sample(sides, 2):
            glass = glass_in(home, side, SOCKET_HIGH)
            for _ in range(6):
                x = rng.uniform(side.first + 0.3, side.last - 0.3)
                if all(x < first - 0.2 or x > last + 0.2 for first, last, _ in doorways(home, plan, side)) and not any(a < x < b for a, b in glass) and is_dry(home, *side.place(x)):
                    home.add('mint_socket_wall_01a', *side.place(x, 0.002), 0, walls.upright(side.turned))
                    break


def wall_ends(home, plan, how):
    """Boards on the ends of a wall that stops where two parts of a shop are open to each other."""
    paint, thick = how['paint'], how['round'][1]
    for along, at, first, last in plan.open:
        for on, into in ((first, 1), (last, -1)):
            side = Side('y' if along == 'x' else 'x', on, at, at, into)
            board(home, *side.place(at, thick / 2), 0, UP, side.facing, home.ceiling - 0.01, plans.THICK + 0.03, thick, paint)


def shop(home, plan, kind, name):
    """The same for a shop."""
    how, rng = {**PLAIN, **SHOP, **SHOPS.get(kind, {})}, random.Random(f'finish {name}')
    how['paint'], how['closed'] = random.Random('boards ' + name).choice(how['paints']), None
    round_doors(home, plan, how)
    round_frames(home, how)
    wall_ends(home, plan, how)
    along_the_floor(home, plan, how)
    windows(home, how, rng)
    switches(home, plan, how, rng)


def finish(home, plan, called, name, state=0):
    """Everything of the storey that things go into now; after its furniture."""
    how, rng = {**style(called), 'sills': True}, random.Random(f'finish {name} {home.base}')
    if state < NEGLECTED:                                # a torn curtain is for who does not care
        how['before'] = tuple('curtain' if kind == 'torn' else kind for kind in how['before'])
    how['paint'] = random.Random('boards ' + name).choice(how['paints'])
    sizes = [(max(o['high'][0] - o['low'][0], o['high'][1] - o['low'][1]) + 0.1, o['high'][2] - o['low'][2] + 0.08) for o in home.interior['openings'] if o.get('window')]
    how['closed'] = kind_for(sizes, how['before'], random.Random('windows ' + name))       # one home has one kind
    round_doors(home, plan, how)
    round_frames(home, how)
    along_the_floor(home, plan, how)
    windows(home, how, rng)
    round_stairs(home, how)
    ledges(home, how)
    switches(home, plan, how, rng)
