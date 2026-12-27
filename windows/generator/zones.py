"""The parts of a business. A real one is no hall with everything in it: what the customers see is small and full, and a third of the floor is behind it. The
figures are of 435 furnished businesses in the game itself: a counter shop of 7 by 12 metres, a bar of 10 by 20 with its pool table in a room of its own, a
hamburger place of 15 by 18 with 60 of every 100 metres for the guests. None is copied: only what parts there are, and how large.

    names = zones.program(kind, area)            the rooms of a business so large, or None for a kind that is not here
    with zones.sized(kind, names): ...           while a plan is searched: how the floor is shared among them
    zones.cost(kind, rooms)                      what their sizes cost
    zones.open_up(plan, kind)                    takes the wall away between parts that are one to a guest
"""
import contextlib
import dataclasses
import math

from . import plans

LEFT = 0.45                                              # metres of wall that stay at both ends of a wide opening
LEAST_OPEN = 1.9                                         # metres that it is wide at least, or it is a doorway

# What there is of plans.KINDS besides: share of the floor, least, across, longest, no window, ends, most.
plans.KINDS.update({
    'nook': plans.Kind(0.14, 11, 2.8, 2.0, 2, True, 34),         # sofas and low tables
    'games': plans.Kind(0.14, 15, 3.6, 1.9, 0, True, 40),        # a pool table, or machines to play on
    'party': plans.Kind(0.18, 18, 3.4, 2.0, 2, True, 52),        # more tables, for a group
    'cook': plans.Kind(0.16, 12, 2.6, 2.6, 0, False, 48),        # behind the counter
    'bench': plans.Kind(0.10, 10, 2.6, 2.2, 0, True, 26),        # where things are looked over and mended
    'gents': plans.Kind(0.03, 3.4, 1.6, 2.2, 0, True, 8),
    'ladies': plans.Kind(0.03, 3.4, 1.6, 2.2, 0, True, 8),
})
plans.LINKS.update({
    ('shop', 'nook'): 0, ('shop', 'games'): 0, ('shop', 'party'): 0, ('shop', 'cook'): 0, ('shop', 'bench'): 1.5, ('shop', 'hall'): 0,
    ('cook', 'store'): 0, ('cook', 'office'): 1, ('cook', 'hall'): 1, ('store', 'bench'): 0, ('store', 'hall'): 0.5,
    ('hall', 'gents'): 0, ('hall', 'ladies'): 0, ('hall', 'office'): 0, ('hall', 'store'): 0.3, ('hall', 'bench'): 0.5, ('hall', 'cook'): 1, ('hall', 'bath'): 0,
    ('shop', 'gents'): 3, ('shop', 'ladies'): 3,
})
plans.BACK_DOOR.update({'cook': 0, 'party': 1, 'nook': 2, 'games': 2, 'bench': 0})

# For each kind: from how many square metres it has which parts.
PARTS = {
    'pawnbroker': [(0, ('shop', 'store')), (70, ('shop', 'store', 'bath')), (110, ('shop', 'store', 'office', 'bath')), (170, ('shop', 'store', 'bench', 'office', 'bath', 'hall'))],
    'coffee': [(0, ('shop', 'bath')), (60, ('shop', 'cook', 'bath')), (105, ('shop', 'nook', 'cook', 'bath')), (150, ('shop', 'nook', 'cook', 'store', 'bath')),
             (210, ('shop', 'nook', 'party', 'cook', 'store', 'hall', 'gents', 'ladies'))],
    'pizzeria': [(0, ('shop', 'cook')), (70, ('shop', 'cook', 'bath')), (120, ('shop', 'cook', 'store', 'hall', 'gents', 'ladies')),
              (190, ('shop', 'party', 'games', 'cook', 'store', 'hall', 'gents', 'ladies'))],
    'bar': [(0, ('shop', 'bath')), (75, ('shop', 'store', 'bath')), (110, ('shop', 'games', 'store', 'bath')), (128, ('shop', 'games', 'store', 'hall', 'gents', 'ladies')),
            (210, ('shop', 'games', 'nook', 'store', 'office', 'hall', 'gents', 'ladies'))],
    'corner': [(0, ('shop', 'store')), (60, ('shop', 'store', 'bath')), (120, ('shop', 'store', 'office', 'bath'))],
}
# Square metres that a part can have: outside these it costs, and the more the further.
PARTS['cafe'] = PARTS['coffee']
SIZES = {'shop': (35, 110), 'store': (6, 60), 'office': (6, 14), 'bath': (3.4, 7), 'gents': (3.4, 7), 'ladies': (3.4, 7), 'cook': (12, 42), 'nook': (12, 30), 'games': (16, 34),
         'party': (20, 46), 'bench': (10, 24), 'hall': (2, 9)}
OWN = {'pawnbroker': {'shop': (45, 95), 'store': (12, 75)}, 'corner': {'shop': (45, 130)}, 'coffee': {'shop': (45, 95)}}
OUT_OF_SIZE = {'shop': 60}                              # what twice too large or too small costs, about; the others OTHERS
OTHERS = 16
# Between these there is no wall to speak of.
OPEN = {('shop', 'nook'), ('shop', 'games'), ('shop', 'party')}
OTHERS_OF = ('nook', 'games', 'party', 'cook', 'bench', 'hall', 'gents', 'ladies')       # furnished by areas.py
GUESTS = ('shop', 'nook', 'games', 'party')              # those that have a use for windows


def program(kind, area):
    if kind not in PARTS:
        return None
    return next(names for least, names in reversed(PARTS[kind]) if area >= least)


def sizes_of(kind):
    return {**SIZES, **OWN.get(kind, {})}


@contextlib.contextmanager
def sized(kind, names):
    """Shares the floor as the sizes of the parts are to each other, not as in a shop that is nearly all hall."""
    before, sizes = dict(plans.KINDS), sizes_of(kind)
    want = {name: 0.35 * sizes[name][0] + 0.65 * sizes[name][1] for name in names if name in sizes}
    try:
        for name, metres in want.items():
            plans.KINDS[name] = dataclasses.replace(plans.KINDS[name], share=metres / sum(want.values()))
        yield
    finally:
        plans.KINDS.clear()
        plans.KINDS.update(before)


def cost(kind, rooms):
    out, sizes = 0.0, sizes_of(kind)
    for name, room in rooms.items():
        low, high = sizes.get(name, (room.area, room.area))
        out += OUT_OF_SIZE.get(name, OTHERS) * (max(0.0, math.log(low / room.area)) + max(0.0, math.log(room.area / high)))
        if name not in GUESTS and name != 'hall':        # their light is wasted, and one looks in at the boxes
            out += sum((window.end - window.start) * (3 if window.low < 1.3 else 0.2) for window in room.windows)
    if 'games' in rooms and 'shop' in rooms and not plans.shared(rooms['shop'], rooms['games']):
        out += 6
    return out


def open_up(plan, kind):
    """Takes out the wall between parts that a guest sees as one. The doorway that was there becomes as wide as the opening. Gives [(room, other, metres)]."""
    done = []
    for one, other in list(plan.links):
        if (one, other) not in OPEN and (other, one) not in OPEN:
            continue
        side, start, end = plans.shared(plan.rooms[one], plan.rooms[other])
        first, last = start + LEFT, end - LEFT
        if last - first < LEAST_OPEN:
            continue
        along = 'y' if side in ('east', 'west') else 'x'
        at = plan.rooms[one].wall(side) + (plans.THICK / 2 if side in ('east', 'north') else -plans.THICK / 2)
        for number, (way, begin, stop, where, middles) in enumerate(plan.walls):
            if way != along or abs(where - at) > 0.01 or begin > first or stop < last:
                continue
            rest = [middle for middle in middles if not first - 0.7 < middle < last + 0.7]
            plan.walls[number:number + 1] = [(way, a, b, where, [m for m in rest if a < m < b]) for a, b in ((begin, first), (last, stop)) if b - a > 0.02]
            for room, face in ((plan.rooms[one], side), (plan.rooms[other], plans.OPPOSITE[side])):
                for door in room.doors:
                    if door.side == face and not getattr(door, 'outer', False) and start < door.middle < end:
                        door.start, door.end = first, last
            plan.open.append((along, at, first, last))
            done.append((one, other, round(last - first, 2)))
            break
    return done
