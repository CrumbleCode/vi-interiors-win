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
    'exam': plans.Kind(0.08, 9, 2.6, 1.8, 0, True, 18),          # where a doctor or a vet sees you
    'exam2': plans.Kind(0.08, 9, 2.6, 1.8, 0, True, 18),
    'kennel': plans.Kind(0.10, 10, 2.6, 2.2, 0, True, 26),       # animals that stay the night
    'desks': plans.Kind(0.16, 14, 3.0, 2.2, 2, True, 40),        # where the people of an office work
    'desks2': plans.Kind(0.14, 12, 3.0, 2.2, 2, True, 36),
    'meeting': plans.Kind(0.12, 14, 3.2, 2.0, 2, True, 34),
    'gents': plans.Kind(0.03, 3.4, 1.6, 2.2, 0, True, 8),
    'ladies': plans.Kind(0.03, 3.4, 1.6, 2.2, 0, True, 8),
})
plans.LINKS.update({
    ('shop', 'nook'): 0, ('shop', 'games'): 0, ('shop', 'party'): 0, ('shop', 'cook'): 0, ('shop', 'bench'): 1.5, ('shop', 'hall'): 0,
    ('cook', 'store'): 0.3, ('cook', 'office'): 1, ('cook', 'hall'): 1, ('store', 'bench'): 0, ('store', 'hall'): 0.5,
    ('hall', 'gents'): 0, ('hall', 'ladies'): 0, ('hall', 'office'): 0, ('hall', 'store'): 0.3, ('hall', 'bench'): 0.5, ('hall', 'cook'): 1, ('hall', 'bath'): 0,
    ('shop', 'gents'): 3, ('shop', 'ladies'): 3,
})
plans.LINKS.update({(one, room): price for room in ('exam', 'exam2', 'kennel', 'desks', 'desks2', 'meeting') for one, price in (('hall', 0), ('shop', 0.6), ('store', 1.5))})
plans.LINKS.update({('store', room): 14 for room in ('exam', 'exam2')})                  # nobody goes to a doctor by way of the boxes
plans.BACK_DOOR.update({'cook': 0, 'party': 1, 'nook': 2, 'games': 2, 'bench': 0, 'kennel': 0, 'desks': 1, 'desks2': 1, 'meeting': 1, 'exam': 12, 'exam2': 12})

# For each kind: from how many square metres it has which parts.
PARTS = {
    'pawnbroker': [(0, ('shop', 'store')), (70, ('shop', 'store', 'bath')), (110, ('shop', 'store', 'office', 'bath')), (170, ('shop', 'store', 'bench', 'office', 'bath', 'hall'))],
    'coffee': [(0, ('shop', 'bath')), (60, ('shop', 'cook', 'bath')), (105, ('shop', 'nook', 'cook', 'bath')), (150, ('shop', 'nook', 'cook', 'store', 'bath')),
             (210, ('shop', 'nook', 'party', 'cook', 'store', 'hall', 'gents', 'ladies'))],
    'pizzeria': [(0, ('shop', 'cook')), (70, ('shop', 'cook', 'bath')), (120, ('shop', 'cook', 'store', 'hall', 'gents', 'ladies')),
              (170, ('shop', 'party', 'cook', 'store', 'hall', 'gents', 'ladies')), (240, ('shop', 'party', 'games', 'cook', 'store', 'hall', 'gents', 'ladies'))],
    'bar': [(0, ('shop', 'bath')), (75, ('shop', 'store', 'bath')), (110, ('shop', 'games', 'store', 'bath')), (128, ('shop', 'games', 'store', 'hall', 'gents', 'ladies')),
            (210, ('shop', 'games', 'nook', 'store', 'office', 'hall', 'gents', 'ladies'))],
    'corner': [(0, ('shop', 'store')), (60, ('shop', 'store', 'bath')), (120, ('shop', 'store', 'office', 'bath'))],
}
# Square metres that a part can have: outside these it costs, and the more the further.
PARTS['cafe'] = PARTS['coffee']
PARTS['food'] = PARTS['ribs'] = PARTS['pizzeria']
PARTS['seafood'] = [(0, ('shop', 'cook', 'bath')), (120, ('shop', 'cook', 'store', 'hall', 'gents', 'ladies')), (190, ('shop', 'party', 'cook', 'store', 'office', 'hall', 'gents', 'ladies'))]
# Who sells things: what is not sold yet, or waits to be mended, is behind the shop.
PARTS.update({kind: [(0, ('shop',)), (45, ('shop', 'store')), (75, ('shop', 'store', 'bath')), (115, ('shop', 'store', 'office', 'bath')), (190, ('shop', 'store', 'bench', 'office', 'bath', 'hall'))]
              for kind in ('tackle', 'hatch', 'outdoor', 'gifts', 'clothes', 'electronics', 'chandler', 'baitmart', 'paddler', 'trails', 'diver', 'liquor', 'gun', 'decor')})
PARTS.update({kind: [(0, ('shop', 'repair')), (90, ('shop', 'repair', 'bath')), (140, ('shop', 'repair', 'store', 'office', 'bath'))] for kind in ('engines', 'hook')})
PARTS['icecream'] = [(0, ('shop', 'cook')), (60, ('shop', 'cook', 'bath')), (120, ('shop', 'party', 'cook', 'store', 'bath')), (190, ('shop', 'party', 'games', 'cook', 'store', 'office', 'hall', 'gents', 'ladies'))]
PARTS['contractor'] = [(0, ('shop', 'repair')), (90, ('shop', 'repair', 'office', 'bath')), (230, ('shop', 'repair', 'store', 'office', 'hall', 'bath'))]
PARTS['clinic'] = [(0, ('shop', 'bath')), (55, ('shop', 'exam', 'bath')), (95, ('shop', 'exam', 'exam2', 'hall', 'bath')), (150, ('shop', 'exam', 'exam2', 'store', 'office', 'hall', 'bath'))]
PARTS['vet'] = [(0, ('shop', 'exam')), (70, ('shop', 'exam', 'store', 'bath')), (115, ('shop', 'exam', 'exam2', 'kennel', 'hall', 'bath')), (170, ('shop', 'exam', 'exam2', 'kennel', 'store', 'office', 'hall', 'bath'))]
PARTS['agency'] = [(0, ('shop', 'bath')), (60, ('shop', 'desks', 'bath')), (110, ('shop', 'desks', 'office', 'hall', 'bath')),
                   (160, ('shop', 'desks', 'desks2', 'meeting', 'office', 'hall', 'bath')), (190, ('shop', 'desks', 'desks2', 'meeting', 'office', 'store', 'hall', 'gents', 'ladies'))]
SIZES = {'shop': (35, 110), 'store': (6, 60), 'office': (6, 14), 'bath': (3.4, 7), 'gents': (3.4, 7), 'ladies': (3.4, 7), 'cook': (12, 42), 'nook': (12, 30), 'games': (16, 34),
         'party': (20, 46), 'bench': (10, 24), 'hall': (2, 9), 'repair': (24, 85), 'exam': (9, 18), 'exam2': (9, 18), 'kennel': (10, 26), 'desks': (16, 42), 'desks2': (14, 38), 'meeting': (14, 30)}
OWN = {'contractor': {'shop': (50, 115), 'repair': (40, 130), 'store': (12, 60)}, 'icecream': {'shop': (45, 120), 'cook': (12, 55), 'store': (6, 24), 'party': (20, 60)}, **{kind: {'shop': (45, 125), 'store': (10, 95)} for kind in ('tackle', 'hatch', 'outdoor', 'gifts', 'clothes', 'chandler', 'baitmart', 'paddler', 'trails', 'diver', 'decor')}, 'pawnbroker': {'shop': (45, 95), 'store': (12, 75)}, 'corner': {'shop': (45, 130)}, 'coffee': {'shop': (45, 95)}, **{kind: {'shop': (18, 62)} for kind in ('vet', 'agency')}, 'vet': {'shop': (18, 62), 'exam': (10, 22), 'exam2': (10, 20), 'kennel': (10, 28)},
       'clinic': {'shop': (18, 84), 'store': (8, 26), 'exam': (9, 26), 'exam2': (9, 26), 'office': (6, 20)}}
OUT_OF_SIZE = {'shop': 60, 'exam': 48, 'exam2': 48}                              # what twice too large or too small costs, about; the others OTHERS
OTHERS = 16
LARGE_STORE = {'clinic': 50, 'vet': 40}                   # what theirs costs in place of that: a clinic had a store of 60 square metres
ELSEWHERE = 60
COUNTERS = {'pizzeria': 4.4, 'ribs': 4.3, 'coffee': 5.15, 'icecream': 4.3, 'bar': 4.4}                 # metres of wall that it takes
DEEP_COUNTER, NO_WALL = 4.3, 30                          # metres; and what it costs without
OF_KIND = {'clinic': 0.8, 'vet': 0.8, 'agency': 0.8}      # they have many small rooms: a waiting room can be somewhat large
# Between these there is no wall to speak of.
OPEN = {('shop', 'nook'), ('shop', 'games'), ('shop', 'party')}
OTHERS_OF = ('exam', 'exam2', 'kennel', 'desks', 'desks2', 'meeting', 'nook', 'games', 'party', 'cook', 'bench', 'hall', 'gents', 'ladies')       # furnished by areas.py
GUESTS = ('shop', 'nook', 'games', 'party')              # those that have a use for windows


def program(kind, area):
    if kind not in PARTS:
        return None
    return next(names for least, names in reversed(PARTS[kind]) if area >= least)


def most_of(kind):
    """How many square metres the parts of such a business can fill; None for a kind without parts."""
    if kind not in PARTS:
        return None
    sizes = sizes_of(kind)
    return sum(sizes[name][1] for name in PARTS[kind][-1][1])


def sizes_of(kind):
    return {**SIZES, **OWN.get(kind, {})}


@contextlib.contextmanager
def sized(kind, names):
    """Shares the floor as the sizes of the parts are to each other, not as in a shop that is nearly all hall."""
    before, sizes, links = dict(plans.KINDS), sizes_of(kind), dict(plans.LINKS)
    want = {name: 0.35 * sizes[name][0] + 0.65 * sizes[name][1] for name in names if name in sizes}
    if 'exam' in names:                                  # the way to the doctor is not by the boxes
        plans.LINKS.update({(one, room): 14 for one in ('store', 'office') for room in ('hall', 'exam', 'exam2') if (one, room) in links})
        plans.LINKS['store', 'bath'] = 3                 # it is for who waits
    try:
        for name, metres in want.items():
            plans.KINDS[name] = dataclasses.replace(plans.KINDS[name], share=metres / sum(want.values()))
        yield
    finally:
        plans.KINDS.clear()
        plans.KINDS.update(before)
        plans.LINKS.clear()
        plans.LINKS.update(links)


def cost(kind, rooms):
    out, sizes = 0.0, sizes_of(kind)
    for name, room in rooms.items():
        low, high = sizes.get(name, (room.area, room.area))
        out += (LARGE_STORE.get(kind) if name == 'store' and kind in LARGE_STORE else OUT_OF_SIZE.get(name, OTHERS)) * OF_KIND.get(kind, 1) * (max(0.0, math.log(low / room.area)) + max(0.0, math.log(room.area / high)))
        if name not in GUESTS:        # their light is wasted, and one looks in at the boxes
            out += sum((window.end - window.start) * (3 if window.low < 1.3 else 0.2) for window in room.windows)
    if 'shop' in rooms:
        out += counter_wall(kind, rooms['shop'])
    if 'cook' in rooms and 'shop' in rooms:              # one brings the plates from the kitchen to the counter, and does not go round by the hall or the store
        if not plans.shared(rooms['shop'], rooms['cook']):
            out += 30
        if 'store' in rooms and rooms['store'].area > rooms['cook'].area:
            out += 14
    if 'games' in rooms and 'shop' in rooms and not plans.shared(rooms['shop'], rooms['games']):
        out += 6
    return out


def counter_wall(kind, room, beside=1.2):
    """What it costs when there is no wall for the long counter: without a window or a door, and with room before it for who works there and who waits.
    beside: metres more for a door to what is behind, as long as those are not there yet."""
    if kind not in COUNTERS:
        return 0.0
    longest = 0.0
    for side in plans.OPPOSITE:
        low, high = room.along(side)
        if (room.deep if side in ('north', 'south') else room.wide) < DEEP_COUNTER:
            continue
        busy = sorted((o.start - 0.1, o.end + 0.1) for o in (*room.doors, *room.windows) if o.side == side)
        at = low
        for start, end in [*busy, (high, high)]:
            longest, at = max(longest, start - at), max(at, end)
    return NO_WALL * min(1.0, max(0.0, COUNTERS[kind] + beside - longest))


def entrance(rooms, door):
    """What it costs when customers do not come in where they are helped: a clinic had its store behind the front door, and its desk two rooms on."""
    return 0.0 if 'shop' not in rooms or door in rooms['shop'].doors else ELSEWHERE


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
