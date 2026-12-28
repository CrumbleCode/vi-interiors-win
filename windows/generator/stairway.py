"""The stairs of a house. The builder has one kind, of steel, as in a workshop. Here that gets what stairs in a house have: wooden treads, painted boards between
them, and on both sides a low wall that goes up with them, with a rail on it, as round the hole upstairs. The steel ones stay inside: one walks on those."""
import math
import random

import rooms as walls

from . import finish

RISE, RUN, STEPS = 0.2077, 0.2, 16                       # metres, of the steel ones as they are made
FIRST, DEEP, FOOT = -3.2, 0.26, -3.31                    # the front of the first step, how deep a step is, and the floor below: from the end of the stairs
TOP, UNDER, LEVEL = 1.42, -0.3, 1.09                     # the edges of the low walls: over the origin, along the slope; and how high they are at the top
SIDE, THICK, INSIDE = 0.523, 0.076, 0.97                 # metres from the middle to that wall, how thick it is, and what is between the two
START, END = -3.31, 0.08
SLAT = 0.1
TREAD = 0.045
LOFTS = ('modern',)                                      # looks in which steel can stay
STEEL = 0.35                                             # of those, how many


def keeps_steel(called, state, name):
    """A squat has whatever was there; a modern home can have steel; in any other it is out of place."""
    return state > 2 or called in LOFTS and random.Random('stairs ' + name).random() < STEEL


def colours_for(called, name):
    """(the paint of the boards, that of the treads) of a home."""
    return random.Random('boards ' + name).choice(finish.style(called)['paints']), random.Random('treads ' + name).choice(finish.BROWNS)


def of_wood(home, called, name, room=None):
    """Gives how many boards. room: the one downstairs that they are in, for the walls under them."""
    how, before = finish.style(called), len(home.items)
    paint, wood = colours_for(called, name)
    for stairs in [item for item in home.items if item['model'] == walls.STAIRS]:
        clad(home, stairs, paint, wood)
        if room is not None:
            close_under(home, stairs, paint, how['floor'], room)
    return len(home.items) - before


SLICE, THIN = 0.8, 0.062                                 # metres of a wall under them, whose top is in the low wall, and that is thinner than that
AT_WALL = 0.2


def close_under(home, stairs, paint, skirting, room):
    """Walls from the floor to the stairs, as in a house: the space under them is a cupboard. The builder's hang in the room."""
    tall = stairs.get('stretch', (1, 1, 1))[2]
    turn = 2 * math.atan2(stairs['rotation'][2], stairs['rotation'][3])
    c, s = round(math.cos(turn)), round(math.sin(turn))
    x0, y0, z0 = (a - b for a, b in zip(stairs['position'], home.place(0, 0, 0)))
    slope, floor, (high, thick) = RISE / RUN * tall, FOOT * tall, skirting
    first, last = (FOOT - UNDER) * tall / slope + 0.03, END - THIN / 2
    base = home.base
    home.base = round(z0 + floor, 2)                     # the ground floor: papers are looked up by it

    def spot(along, aside):
        return x0 + along * c - aside * s, y0 + along * s + aside * c

    def wall(a, b, up):
        (ax, ay), (bx, by) = a, b
        along = 'y' if abs(ax - bx) < 1e-6 else 'x'
        start, end = sorted((ay, by) if along == 'y' else (ax, bx))
        home.panel(along, start, end, ax if along == 'y' else ay, 0, up, hanging=True, thin=THIN / walls.WALL_THICK)

    def foot_board(a, b, out):
        long = math.dist(a, b)
        way = ((b[0] - a[0]) / long, (b[1] - a[1]) / long, 0)
        finish.board(home, a[0] + out[0] * (THICK + thick) / 2, a[1] + out[1] * (THICK + thick) / 2, high / 2, way, (*out, 0), long, high, thick, paint)
    count = math.ceil((last - first) / SLICE)
    for side in (-SIDE, SIDE):
        x, y = spot(last, side)
        away = min(abs(x - room.x0), abs(room.x1 - x)) if c == 0 else min(abs(y - room.y0), abs(room.y1 - y))
        if away < AT_WALL:
            continue
        for i in range(count):
            a, b = first + (last - first) * i / count, first + (last - first) * (i + 1) / count
            wall(spot(a, side), spot(b, side), UNDER * tall + slope * b - floor + 0.06)
        foot_board(spot(first, side), spot(END, side), (-s * (1 if side > 0 else -1), c * (1 if side > 0 else -1)))
    wall(spot(last, -SIDE), spot(last, SIDE), UNDER * tall - floor + 0.06)
    foot_board(spot(END - THICK / 2, -SIDE - THICK / 2), spot(END - THICK / 2, SIDE + THICK / 2), (c, s))
    home.base = base


def clad(home, stairs, paint, wood):
    tall = stairs.get('stretch', (1, 1, 1))[2]
    turn = 2 * math.atan2(stairs['rotation'][2], stairs['rotation'][3])
    c, s = round(math.cos(turn)), round(math.sin(turn))
    x0, y0, z0 = (a - b for a, b in zip(stairs['position'], home.place(0, 0, 0)))
    z0 -= home.base

    def way(along, aside, up):
        return along * c - aside * s, along * s + aside * c, up

    def board(along, aside, up, long_way, flat_way, length, wide, thick, colour, whole=False):
        x, y, _ = way(along, aside, 0)
        if whole:
            home.add(finish.PAINTED, x0 + x, y0 + y, z0 + up, walls.turn_of(walls.cross(way(*flat_way), way(*long_way)), way(*flat_way), way(*long_way)), (wide, thick, length))
            home.items[-1]['tint'] = colour
        else:
            finish.board(home, x0 + x, y0 + y, z0 + up, way(*long_way), way(*flat_way), length, wide, thick, colour)

    slope = RISE / RUN * tall
    long = math.hypot(1, slope)
    ahead, square = (1 / long, 0, slope / long), (-slope / long, 0, 1 / long)
    for step in range(STEPS):
        front, top = FIRST + step * RUN, (FOOT + (step + 1) * RISE) * tall
        board(front - 0.022 + (DEEP + 0.03) / 2, -INSIDE / 2 - 0.01, top + 0.006 - TREAD / 2, (0, 1, 0), (0, 0, 1), INSIDE + 0.02, DEEP + 0.03, TREAD, wood, True)
        board(front + 0.004, -INSIDE / 2 - 0.01, top - TREAD - RISE * tall / 2 + 0.01, (0, 1, 0), (-1, 0, 0), INSIDE + 0.02, RISE * tall, 0.014, paint, True)

    def edge(over, x):
        return over * tall + slope * x
    high = (TOP - UNDER) * tall / long                   # of the wall, square to the slope
    middle = (TOP + UNDER) / 2
    aside = high / 2 * slope / long                      # so far do the corners of its ends come out
    first, last = START + aside, END - aside
    for side in (-SIDE, SIDE):
        board(first, side, edge(middle, first), ahead, (0, 1, 0), (last - first) * long, high, THICK, paint)
        # Its ends are square; what is left there of the shape is of upright boards.
        count = math.ceil((END - START) / SLAT)
        for i in range(count):
            x = START + SLAT * (i + 0.5)
            if first + aside + SLAT < x < last - aside - SLAT or x > END:
                continue
            low, up = max(FOOT * tall, edge(UNDER, x)), min(edge(TOP, x), LEVEL * tall)
            board(x, side, low, (0, 0, 1), (0, 1, 0), up - low, SLAT + 0.002, THICK - 0.006, paint)
        bend = (LEVEL * tall - TOP * tall) / slope       # where the rail becomes level
        board(START - 0.03, side, edge(TOP, START - 0.03), ahead, square, (bend - START + 0.05) * long, THICK + 0.034, 0.075, wood)
        board(bend - 0.02, side, LEVEL * tall, (1, 0, 0), (0, 0, 1), END - bend + 0.03, THICK + 0.034, 0.075, wood)
        foot = (FOOT * tall - UNDER * tall) / slope      # where the wall comes off the floor
        board(foot, side, edge(UNDER, foot), ahead, square, (END - foot - 0.06) * long, THICK + 0.012, 0.075, paint)
        board(START, side, FOOT * tall, (0, 0, 1), (1, 0, 0), edge(TOP, START) - FOOT * tall + 0.07, THICK + 0.024, THICK, paint)       # the post it begins with
    foot = (FOOT * tall - UNDER * tall) / slope
    board(foot, 0, edge(UNDER, foot) + 0.02, ahead, square, (END - foot - 0.08) * long, INSIDE + 0.02, 0.02, paint)
