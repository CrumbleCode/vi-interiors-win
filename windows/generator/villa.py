"""Villas: large houses whose shape is not one rectangle. Their rooms are given by hand (windows/homes/villas.py), storey by storey, up to the walls that the
building has; from those this makes outer walls along the real outline, with every window and glass door that is in them, a hall as high as the house, and
stairs in it. The rooms are then furnished and finished as those of the other homes."""
import math
import os
import re
from dataclasses import dataclass, field
from unittest import mock

import numpy as np

from windows.generator import generate  # noqa: F401, first: it sets up the tools
import build_room_pack as room_pack
import rooms as walls
import survey_building as survey
from windows.generator import finish as finishing, garage, grand, luxury, plans, railing, stairway, stoop, storeys

HALF = plans.THICK / 2
TOUCH = 0.01                                             # metres
WAY = {'west': (-1, 0), 'east': (1, 0), 'south': (0, -1), 'north': (0, 1)}
VOID = 'void'                                            # what a room upstairs is called that is the upper part of the hall
RAIL_HIGH, RAIL_THICK = 0.95, 0.1


@dataclass
class Storey:
    """rooms: {name: [(x0, x1, y0, y1), ...]}: to the middle of the walls between them, and to the inner face of the outer ones. A room of more than one part has
    no wall between those. open: pairs of rooms that are one to a guest. ways: pairs with a doorway, and where along the wall it is, or None for the middle."""
    rooms: dict
    ways: list
    open: list = field(default_factory=list)


@dataclass
class Villa:
    model: str
    floor: float                                         # the ground floor, from the origin of the building
    height: float                                        # of the lower storey
    ceiling: float                                       # of the upper one
    below: Storey
    above: Storey
    stairs: tuple                                        # x, y, and where they go up to
    doors: list                                          # (side, middle along the wall, the wall, foot over the ground floor, wide, high); the front door first
    panes: list = field(default_factory=list)            # (side, low, high) from the origin of the building
    gates: list = field(default_factory=list)            # (side, first, last, how high): the garage doors, on the ground floor; panes in them are theirs
    parts: bool = False                                  # whether it is made of more models, called after the first
    falls: list = field(default_factory=list)            # the doors upstairs with nothing outside to step on
    soffits: list = field(default_factory=list)          # (x0, x1, y0, y1, height over its floor): upstairs along a wall, where the roof of the part beside it is in the room
    gone: list = field(default_factory=list)             # (x0, x1, y0, y1, low, high): what of the building goes too, that nothing else finds
    outer_steps: list = field(default_factory=list)      # (side it goes up to, x0, x1, y0, y1, foot, top): a step outside, before a door that is too high over its terrace
    flight: object = None                                # the stairs as they are made (grand.py): what `stairs` says is only where they were drawn
    low: dict = field(default_factory=dict)              # {room of the ground floor under a roof of its own: how high its ceiling is}


class Ceilings:
    """How high the ceiling is at a place on the ground floor, for the lamps (raised.top)."""

    def __init__(self, rects, low, other):
        self.parts, self.other = [(rects[name], low_at(low, name)) for name in rects if low_at(low, name)], other

    def at(self, x, y):
        return next((high for (a, b, c, d), high in self.parts if a <= x <= b and c <= y <= d), self.other)


def low_at(low, name, other=None):
    """The ceiling of a part of a room that has one of its own: given for that part ('hall_3'), or for the whole room."""
    return low.get(name, low.get(base(name), other))


def part_name(name, number):
    return name if not number else '%s_%d' % (name, number + 1)


def rects_of(storey):
    """{name of a part: rectangle}. The second part of a kitchen is kitchen_2."""
    return {part_name(name, number): rect for name, parts in storey.rooms.items() for number, rect in enumerate(parts)}


def face(rect, side):
    return rect[{'west': 0, 'east': 1, 'south': 2, 'north': 3}[side]]


def along(rect, side):
    return (rect[2], rect[3]) if side in ('west', 'east') else (rect[0], rect[1])


def touching(one, other, side):
    """(from, to) of what two rectangles share of that side of the first one, or None."""
    if abs(face(one, side) - face(other, plans.OPPOSITE[side])) > TOUCH:
        return None
    (a, b), (c, d) = along(one, side), along(other, side)
    first, last = max(a, c), min(b, d)
    return (first, last) if last - first > TOUCH else None


def without(start, end, taken):
    """The parts of a length that none of these take."""
    out, at = [], start
    for first, last in sorted(taken):
        if first > at + TOUCH:
            out.append((at, first))
        at = max(at, last)
    return out + ([(at, end)] if end > at + TOUCH else [])


def outline(rects, low=None):
    """[(side, from, to, face, whether it goes on round a corner at its start, and at its end, the ceiling if that is a low one)] of the outer walls."""
    found = []
    for name, rect in rects.items():
        for side in WAY:
            taken = [shared for other, one in rects.items() if other != name and (shared := touching(rect, one, side))]
            found += [[side, *part, face(rect, side), low_at(low or {}, name)] for part in without(*along(rect, side), taken)]
    joined = []
    for side, start, end, at, high in sorted(found, key=lambda one: (one[0], one[3], one[1])):
        if joined and joined[-1][0] == side and abs(joined[-1][3] - at) < TOUCH and start < joined[-1][2] + TOUCH and joined[-1][4] == high:
            joined[-1][2] = max(end, joined[-1][2])
        else:
            joined.append([side, start, end, at, high])

    def inside(x, y):
        return any(a < x < b and c < y < d for a, b, c, d in rects.values())
    out = []
    for side, start, end, at, high in joined:
        behind = at - 0.05 * sum(WAY[side])
        corners = [not (inside(place, behind) if side in ('north', 'south') else inside(behind, place)) for place in (start - 0.05, end + 0.05)]
        out.append((side, start, end, at, *corners, high))
    return out


def shrunk(rects):
    """The rooms as they are between their walls: half a wall less on each side where another room is."""
    out = {}
    for name, rect in rects.items():
        inner = {side: any(other != name and touching(rect, one, side) and not same(name, other) for other, one in rects.items()) for side in WAY}
        out[name] = (rect[0] + HALF * inner['west'], rect[1] - HALF * inner['east'], rect[2] + HALF * inner['south'], rect[3] - HALF * inner['north'])
    return out


def same(one, other):
    """Whether these are parts of one room."""
    return base(one) == base(other)


def base(name):
    head, _, tail = name.rpartition('_')
    return head if tail.isdigit() and head else name


def plan_of(storey, doors, windows):
    """A plan, as the generator makes them itself, with the walls between the rooms, their doorways, and the openings of the outer walls."""
    rects, inner = rects_of(storey), {}
    small = shrunk(rects)
    rooms = {name: plans.Room(name, *small[name]) for name in rects}
    plan = plans.Plan(rooms, [], 0.0, [])
    wanted = {frozenset(way[:2]): (way[2] if len(way) > 2 else None) for way in storey.ways}
    opened = {frozenset(pair) for pair in storey.open}
    for one in rects:
        for other in rects:
            for side in ('east', 'north'):
                shared = touching(rects[one], rects[other], side) if one != other else None
                if not shared:
                    continue
                inner[one, other] = side, shared
    for (one, other), (side, (start, end)) in inner.items():
        way, at, pair = 'y' if side == 'east' else 'x', face(rects[one], side), frozenset((one, other))
        if same(one, other):
            plan.open.append((way, at, start, end))
            link(plan, one, other, side, start, end)
            continue
        if VOID in (base(one), base(other)) and pair in opened:
            continue                                     # a rail stands there
        if pair in opened:
            first, last = start + 0.35, end - 0.35
            plan.walls += [(way, a, b, at, []) for a, b in ((start, first), (last, end))]
            plan.open.append((way, at, first, last))
            link(plan, one, other, side, first, last)
        elif pair in wanted:
            middle = wanted[pair] if wanted[pair] is not None else (start + end) / 2
            plan.walls.append((way, start, end, at, [middle]))
            link(plan, one, other, side, middle - plans.DOOR / 2, middle + plans.DOOR / 2)
        else:
            plan.walls.append((way, start, end, at, []))
    for kind, openings in (('doors', doors), ('windows', windows)):
        for opening, at in openings:
            for name, rect in rects.items():
                first, last = along(rect, opening.side)
                if first - TOUCH < opening.middle < last + TOUCH and -0.05 < (at - face(rect, opening.side)) * sum(WAY[opening.side]) < 0.95:
                    getattr(rooms[name], kind).append(opening)
                    break
    return plan


def link(plan, one, other, side, first, last):
    plan.rooms[one].doors.append(plans.Opening(side, first, last))
    plan.rooms[other].doors.append(plans.Opening(plans.OPPOSITE[side], first, last))
    plan.links.append((one, other))


def frame(building, villa):
    """The layout's origin and heading: the building's own, at the height of the ground floor."""
    x, y, z = building.layout['origin']
    return {'origin': [round(x, 4), round(y, 4), round(z + villa.floor, 4)], 'heading': building.layout['heading']}


NO_PART = re.compile(r'lod|pool|water|shadow|emissive|_grg|garage|fakeint|_ground|decal|terrain')


def parts_of(model, lists):
    """The other models that a mansion is made of: those that are called after it. Its own holds only some of its walls."""
    with open(lists + '/levels.placements.tsv', encoding='utf-8', errors='replace') as lines:
        return sorted({line.split('\t', 1)[0] for line in lines if line.startswith(model + '_') and not NO_PART.search(line.split('\t', 1)[0][len(model):])})


def gathered(building, model, lists, near=30.0):
    """The building with the walls and the panes of its other parts, where it stood by itself. Gives which parts could not be read."""
    missing, origin = [], np.array(building.layout['origin'], float)
    for part in parts_of(model, lists):
        try:
            other = survey.find_building(None, part, lists, building.cutout['position'][:2])
        except Exception as problem:
            missing.append((part, str(problem)[:80]))
            continue
        if np.abs((other.low + other.high) / 2 - origin).max() > near:
            continue
        building.triangles = np.concatenate([building.triangles, other.triangles])
        building.painted, building.glass = [*building.painted, *other.painted], [*building.glass, *other.glass]
        building.low, building.high = np.minimum(building.low, other.low), np.maximum(building.high, other.high)
    return missing


REACH = 0.95                                             # metres between a room and an outer door that leads into it


def leads_in(villa, door):
    """Whether there is a room right behind an outer door. One before which the rooms end sooner, as a roof or a chimney is there, stays the shut door that it is in the game."""
    side, middle, wall, foot, wide, _ = door
    storey = villa.above if foot > villa.height / 2 else villa.below
    if not any(way == side and first - 0.04 < middle - wide / 2 and middle + wide / 2 < last + 0.04 and abs(at - wall) < REACH for way, first, last, at, *_ in outline(rects_of(storey))):
        return False                                     # a corner of the house is in it
    for one, rect in rects_of(storey).items():
        low, high = along(rect, side)
        if base(one) != VOID and low < middle - wide / 4 and middle + wide / 4 < high and -0.3 < (wall - face(rect, side)) * sum(WAY[side]) < REACH:
            return True
    return False


def start_of(building, villa):
    """The part of the interior file about the building: its doors, and all of its windows that are in a wall of ours."""
    layout, origin = frame(building, villa), np.array(building.layout['origin'], float)
    doors = []
    for side, middle, wall, foot, wide, high in villa.doors:
        at = [middle, wall] if side in ('north', 'south') else [wall, middle]
        size = np.array([wide, 0.05, high] if side in ('north', 'south') else [0.05, wide, high], float)
        with mock.patch.object(survey, 'room_side', lambda *_, inward=-sum(WAY[side]): inward):      # known here; in a wing it was guessed the wrong way round
            door = survey.Door(building, origin + [*at, villa.floor + foot + high / 2], size, layout)
        if door.side != side:                            # which side the rooms are on is known here, and not to be guessed
            raise ValueError('the door at %s opens to the %s' % (at, door.side))
        doors.append(door)
    windows = []
    for side, low, high in villa.panes:
        place = {end: [round(float(v), 4) for v in np.array(one) + origin] for end, one in (('low', low), ('high', high))}
        window = {'room': 0, 'side': side, **place, 'window': True}
        if not any(covers(door.opening, window) for door in doors) and not in_gate(villa, side, low, high):
            windows.append(window)
    for door in doors:
        door.opening['villa'] = True                     # its leaves are chosen by the size of the doorway (pairs.stately)
    start = survey.start_of_interior(doors, windows)
    for door in stoop.of_doors(villa.doors, villa.height):
        axis = 0 if door[0] in ('north', 'south') else 1
        place = [door[1], door[2]] if axis == 0 else [door[2], door[1]]
        nearest_ = min(start['doorways'], key=lambda way: sum(abs((way['low'][a] + way['high'][a]) / 2 - origin[a] - place[a]) for a in (0, 1)) + abs(way['low'][2] - origin[2] - villa.floor - door[3]))
        nearest_['raised'] = True
        start['openings'][villa.doors.index(door)]['raised'] = door[3]
    return start


def raises_floor(name, room, door):
    """Whether the whole end of a room goes up to a door that is higher than its floor, in place of a box of steps before it: in a deep room to be in."""
    deep = room[3] - room[2] if door[0] in ('north', 'south') else room[1] - room[0]
    return base(name) in ('hall', 'living', 'den', 'den2', 'den3', 'den4', 'dining') and deep > DEEP_ROOM


DEEP_ROOM = 5.0                                          # metres


def behind_panes(villa):
    """Draws the outer walls in that a window of the building comes through: its back showed in a bedroom as a dark picture on the wall. All rooms along that wall go
    with it, so that it stays one wall. Not one with an outer door in it: the frame of that would stand in the way then. Gives [(storey, side, how far)]."""
    moved = []
    for number, storey in enumerate((villa.below, villa.above)):
        floor, top = villa.floor + villa.height * number, villa.floor + (villa.height + villa.ceiling if number else villa.height)
        for side, low, high in villa.panes:
            if not floor - 0.7 < low[2] < high[2] < top + 0.7 or min(high[2], top) - max(low[2], floor) < LEAST_PANE:
                continue
            axis, out = (0, 1) if side in ('north', 'south') else (1, 0), sum(WAY[side])
            middle, wall = (low[axis[0]] + high[axis[0]]) / 2, (low[axis[1]] + high[axis[1]]) / 2
            rects = [(name, k, rect) for name, parts in storey.rooms.items() for k, rect in enumerate(parts)]
            for _, _, rect in rects:
                first, last = along(rect, side)
                at = face(rect, side)
                if not first < middle < last or not -THROUGH < (wall - at) * out < -0.005 or any(
                        door[0] == side and first < door[1] < last and abs(door[2] - at) < REACH and (door[3] > villa.height / 2) == bool(number) for door in villa.doors):
                    continue
                edge = {'west': 0, 'east': 1, 'south': 2, 'north': 3}[side]
                to = round(wall - out * BEFORE_PANE, 3)
                for name, k, other in rects:             # the whole wall
                    if abs(face(other, side) - at) < TOUCH and not any(touching(other, one, side) for _, _, one in rects):
                        storey.rooms[name][k] = (*other[:edge], to, *other[edge + 1:])
                moved.append((number, side, round(abs(to - at), 2)))
                break
    return moved


THROUGH, BEFORE_PANE = 0.3, 0.08                         # metres: how far a window can be inside our wall; and the wall then before its glass


def in_gate(villa, side, low, high):
    """Whether a pane is in a garage door: that is shown shut, of boards."""
    axis = 0 if side in ('north', 'south') else 1
    return any(side == one and first - 0.2 < low[axis] and high[axis] < last + 0.2 and high[2] < villa.floor + tall + 0.2 for one, first, last, tall in villa.gates)


def with_gates(plan, villa):
    """Gives the rooms that are garages their doors."""
    parts = {name: room for name, room in plan.rooms.items() if garage.is_garage(base(name))}
    for room in parts.values():
        room.gates = []
    for side, first, last, tall in villa.gates:          # in the part that comes out furthest there
        there = [room for room in parts.values() if room.along(side)[0] - 0.1 < first and last < room.along(side)[1] + 0.1]
        if there:
            max(there, key=lambda room: room.wall(side) * sum(WAY[side])).gates.append(plans.Opening(side, first, last, 0.0, tall))
    return plan


def covers(door, window):
    """Whether a pane is of that door."""
    axis = 0 if door['side'] in ('north', 'south') else 1
    middle = [(a + b) / 2 for a, b in zip(window['low'], window['high'])]
    return door['side'] == window['side'] and abs(door['low'][1 - axis] - middle[1 - axis]) < 0.4 and door['low'][axis] - 0.1 < middle[axis] < door['high'][axis] + 0.1 \
        and door['low'][2] - 0.2 < middle[2] < door['high'][2] + 0.1


def openings_of(start, up, ceiling):
    """((doors, windows) of one storey, each with the wall it is in)."""
    origin, doors, windows = start['origin'], [], []
    for one in start['openings']:
        axis = 0 if one['side'] in ('north', 'south') else 1
        first, last, at = one['low'][axis] - origin[axis], one['high'][axis] - origin[axis], one['low'][1 - axis] - origin[1 - axis]
        low, high = one['low'][2] - origin[2] - up, one['high'][2] - origin[2] - up
        if one.get('window'):
            if low < ceiling - 0.3 and high > 0.6:           # one that goes on past a ceiling is a window in both storeys: nothing hangs before it
                low, high = max(low, 0.02), min(high, ceiling - 0.02)
                windows.append((plans.Opening(one['side'], first, last, low, high), at))
        elif abs(low) < 0.8:
            door = plans.Opening(one['side'], first, last)
            door.up, door.outer = low + up, not up
            doors.append((door, at))
    return doors, windows


def holes_in(rect, holes):
    """The parts of a rectangle that are not in a hole."""
    parts = [rect]
    for a, b, c, d in holes:
        cut = []
        for x0, x1, y0, y1 in parts:
            if a >= x1 - TOUCH or b <= x0 + TOUCH or c >= y1 - TOUCH or d <= y0 + TOUCH:
                cut.append((x0, x1, y0, y1))
                continue
            a_, b_, c_, d_ = max(a, x0), min(b, x1), max(c, y0), min(d, y1)
            cut += [one for one in ((x0, a_, y0, y1), (b_, x1, y0, y1), (a_, b_, y0, c_), (a_, b_, d_, y1)) if one[1] - one[0] > TOUCH and one[3] - one[2] > TOUCH]
        parts = cut
    return parts


LONGEST_STRIP = 18.0                                     # metres: the paper of a longer sheet does not go on
BARE_END = 0.045                                         # metres: a longer bare end of the last sheet has one more sheet under it. It is an eighth of the sheet, and did not stay in the wall
LEDGE = 0.08                                             # metres
CEILING_DOWN = 0.02                                      # metres that a ceiling hangs under the end of the plaster of the walls: daylight came in between the two
OVER, LIFT = 0.03, 0.004                                 # the plaster of a sheet ends a few centimetres before its edge: with two just beside each other their dark insides were a black line


def lay(home, x0, x1, start, end, z):
    """A ceiling from south to north, as home.sheets makes it, but each sheet begins under the end of the one before."""
    count = math.ceil((end - start) / LONGEST_STRIP)
    ends = [start + (end - start) * number / count for number in range(count + 1)]
    last = end - ends[-2]
    while len(ends) < count + 2 or last * (1 / walls.PLASTERED - 1) > BARE_END:
        last *= walls.LAST_SHEET
        ends[-1:] = [end - last, end]
    for number, (first, last) in enumerate(zip(ends, ends[1:])):
        first -= OVER if number else 0
        across, along = (1, 0, 0), (0, 1, 0)
        home.add(walls.WALL, (x0 + x1) / 2, first, z + (len(ends) - 2 - number) * walls.SHEET_LIFT, walls.turn_of(across, walls.cross(along, across), along),
                 ((x1 - x0) / walls.WALL_LONG, 1, (last - first) / walls.PLASTERED / walls.WALL_HIGH), walls.CEILING_PAPER)


def ceilings(home, parts, z, short=(0, 0)):
    """Those over rooms at one height. short: metres that a sheet stays from the outside of the wall in the east, and in the north: its bare end stays in there."""
    parts, laid = [(a + (b - a) * n / count, a + (b - a) * (n + 1) / count, c, d) for a, b, c, d in strips(parts) for count in [math.ceil((b - a) / LONGEST_STRIP)] for n in range(count)], []
    for a, b, c, d in parts:
        west, east = (any(abs(at - other[end]) < TOUCH and other[2] < d and other[3] > c for other in parts) for at, end in ((a, 1), (b, 0)))
        used = {level for (x0, x1, y0, y1), level in laid if x0 < b + TOUCH and x1 > a - TOUCH and y0 < d + TOUCH and y1 > c - TOUCH}
        level = next(n for n in range(len(used) + 1) if n not in used)
        laid.append(((a, b, c, d), level))
        lay(home, a - OVER * west, b + (OVER if east else -short[0]), c, d - short[1], z - CEILING_DOWN + level * LIFT)


def strips(parts):
    """The same floor plan in rectangles that go on from south to north as far as they can. A sheet of a ceiling has a bare end in the north, that belongs in a wall: with
    one for each room upstairs, those ends and the slits beside them were over the middle of the rooms below."""
    ends = []
    for x in sorted(x for part in parts for x in part[:2]):
        if not ends or x - ends[-1] > TOUCH:
            ends.append(x)
    out = []
    for a, b in zip(ends, ends[1:]):
        runs = []
        for c, d in sorted((part[2], part[3]) for part in parts if part[0] < (a + b) / 2 < part[1]):
            if runs and c <= runs[-1][1] + 0.05:
                runs[-1][1] = max(runs[-1][1], d)
            else:
                runs.append([c, d])
        for c, d in runs:
            before = next((one for one in out if abs(one[1] - a) < TOUCH and abs(one[2] - c) < TOUCH and abs(one[3] - d) < TOUCH), None)
            if before:
                before[1] = b
            else:
                out.append([a, b, c, d])
    return [tuple(one) for one in out]


def shell(home, villa, start):
    """Outer walls, the floors and the ceilings, and the stairs. In place of home.shell, which makes one rectangle."""
    below, above = rects_of(villa.below), rects_of(villa.above)
    home.top_ceiling, home.storeys, home.candidates = villa.ceiling, 2, [one for one in home.candidates]
    everything = [*below.values(), *above.values()]
    home.space = tuple(pick(rect[k] for rect in everything) for k, pick in enumerate((min, max, min, max)))
    x0, x1, y0, y1 = home.space
    home.interior['rooms'] = [{'low': home.place(x0, y0, 0), 'high': home.place(x1, y1, villa.height + villa.ceiling), 'boxes': [
        *({'low': home.place(a, c, 0), 'high': home.place(b, d, low_at(villa.low, name, villa.height))} for name, (a, b, c, d) in below.items()),
        *({'low': home.place(a, c, villa.height), 'high': home.place(b, d, villa.height + villa.ceiling)} for a, b, c, d in above.values())]}]
    home.interior['openings'], kept, half = [], [], walls.WALL_THICK / 2
    voids = [rect for name, rect in above.items() if base(name) == VOID]
    faces = [(villa.height * number, *wall[:4]) for number, rects in enumerate((below, above)) for wall in outline(rects)]
    home.space_of = lambda opening: space_of(opening, faces, home.space, home.interior['origin'])
    for number, rects in enumerate((below, above)):
        home.storey(number)
        ceiling = home.ceiling
        for side, first, last, at, begins, ends, high in outline(rects, None if number else villa.low):
            home.ceiling = high + half if high else ceiling
            kept += outer_wall(home, side, first, last, at, begins, ends)
        home.ceiling = ceiling
    home.interior['openings'] += [one for one in home.candidates if one in kept]
    if lost := [one for one in home.candidates if not one.get('window') and one not in kept]:
        raise ValueError('%s: %d outer doors go past the end of their wall: %s' % (home.interior['name'], len(lost), [[round(a - b, 2) for a, b in zip(one['low'], home.interior['origin'])] for one in lost]))
    home.storey(1)
    ceilings(home, [wider(rect, above, half) for rect in above.values()], villa.ceiling + half)
    for x0, x1, y0, y1, low in villa.soffits:
        lay(home, x0, x1, y0, y1, low + half)
        for way, first, last, at in (('y', y0, y1, x0), ('y', y0, y1, x1), ('x', x0, x1, y0), ('x', x0, x1, y1)):
            home.panel(way, first, last, at, low, villa.ceiling, hanging=True, thin=0.05 / walls.WALL_THICK)
    slabs = [*(rect for name, rect in above.items() if base(name) != VOID), *left_over({name: rect for name, rect in below.items() if not low_at(villa.low, name)}, above)]
    ceilings(home, [part for rect in slabs for part in holes_in(wider(rect, {**above, **below}, half), voids)], -half - walls.UNDER_UPPER_FLOOR - walls.SHEET_LIFT)
    home.storey(0)
    low_ones = {}
    for name, rect in below.items():
        home.ground(*wider(rect, below, half))
        if high := low_at(villa.low, name):
            low_ones.setdefault(high, []).extend(wider(part, below, half) for part in own_ceiling({name: rect}, above, high + half, villa.height))
    for high, parts in low_ones.items():
        ceilings(home, parts, high + half, (NARROW_IN, 0))
    for part in left_over({name: rect for name, rect in above.items() if base(name) == VOID}, below):
        if min(part[1] - part[0], part[3] - part[2]) > LEDGE:  # where the hall is wider upstairs one looked down into the open top of the wall below
            lay(home, *part, villa.height - half)
    for way, first, last, at, low, high in bands(villa, home.ceiling, half):
        home.panel(way, first, last, at, low, high, hanging=True, thin=BAND_THICK / walls.WALL_THICK)
    if villa.low:
        home.raised = Ceilings(below, villa.low, home.ceiling)
    if not above:                                        # the ceiling of a villa of one floor was made as the floor over it: its inner walls go up to that
        home.top_ceiling = home.ceiling
    home.storeys = 2 if above else 1
    return kept


STEP_OUT = 0.45, 0.8, 1.15                                # metres outside the wall that one steps on
FALL = 1.0                                               # and what is lower than that under the threshold is no balcony


def falls(villa, triangles):
    """The doors upstairs with nothing outside to step on, by the surfaces of the building (triangles, in the plan)."""
    out = []
    for door in villa.doors:
        side, middle, wall, foot, wide, _ = door
        if foot < 1.5 or stoop.is_high(foot, villa.height):
            continue
        axis, sign = {'north': (1, 1), 'south': (1, -1), 'east': (0, 1), 'west': (0, -1)}[side]
        low, count = villa.floor + foot, 0
        for off in STEP_OUT:
            for part in (-0.3, 0.0, 0.3):
                point = [0.0, 0.0]
                point[axis], point[1 - axis] = wall + sign * off, middle + part * wide
                count += any(low - FALL < z < low + 0.35 for z in surfaces(triangles, *point))
        if count < 5:
            out.append(door)
    return out


def surfaces(triangles, x, y):
    """How high the triangles are over a point."""
    near = triangles[(triangles[:, :, 0].min(1) <= x) & (triangles[:, :, 0].max(1) >= x) & (triangles[:, :, 1].min(1) <= y) & (triangles[:, :, 1].max(1) >= y)]
    a, b, c = near[:, 0], near[:, 1] - near[:, 0], near[:, 2] - near[:, 0]
    size = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
    flat = abs(size) > 1e-9
    a, b, c, size = a[flat], b[flat], c[flat], size[flat]
    u, v = ((x - a[:, 0]) * c[:, 1] - (y - a[:, 1]) * c[:, 0]) / size, (b[:, 0] * (y - a[:, 1]) - b[:, 1] * (x - a[:, 0])) / size
    inside = (u >= 0) & (v >= 0) & (u + v <= 1)
    return (a[:, 2] + u * b[:, 2] + v * c[:, 2])[inside].tolist()


def up_to_the_ceiling(home):
    """What is over a doorway goes on to the sheet of the ceiling: the bare metal end of the piece showed under it."""
    panel = home.panel

    def higher(way, start, end, at, low, high, hanging=False, thin=1):
        if not hanging or low < OVERHEAD:
            goes_on = high + BARE * (not hanging and abs(high - home.ceiling) < TOUCH)
            if not hanging and low > 1 and home.base == 0 and home.storeys > 1:      # its bare end stays under the floor upstairs, and still goes past the ceiling
                goes_on = max(high, min(goes_on, low + (walls.STOREY - UNDER_FLOOR - low - walls.OVER) * walls.PLASTERED))
            panel(way, start, end, at, low, goes_on, hanging, thin)
            return
        plaster = high - (high - low - walls.OVER) * walls.PLASTERED      # one looks up at the bare metal end of what hangs over an opening: it ends at low, in a casing
        panel(way, start, end, at, plaster, high, hanging, thin)
        half = walls.WALL_THICK * thin / 2
        x, y = (start - half, at) if way == 'x' else (at, start - half)
        finishing.board(home, x, y, (low + plaster) / 2, (1, 0, 0) if way == 'x' else (0, 1, 0), (0, 0, 1), end - start + 2 * half, 2 * half + CASED, plaster - low + CASED, finishing.WHITES[0])
    home.panel = higher


UNDER_FLOOR = 0.015                                      # metres
BARE, OVERHEAD, CASED = 0.1, 1.9, 0.014                  # metres; from which height a hanging piece is over one's head, and how much larger than its end the casing is
IN_WALL = 0.05                                           # metres
NARROW_IN = 0.015                                        # the same at the long side of a ceiling, whose plaster ends a little before its edge
BELT, BELT_THICK = (-0.10, 0.09), 0.03                   # how far it goes under the ceiling below and over the floor above


def belt(home, villa, half, paint):
    """A smooth band all round a hall of two storeys at the height of the floor: over the bare edge of what is there, and over the slit between the wall below and the one above."""
    below, above = rects_of(villa.below), rects_of(villa.above)
    outer = [(side, first, last, at) for side, first, last, at, *_ in outline(below)]
    low, high = home.ceiling + BELT[0], villa.height + BELT[1]
    home.storey(0)
    for name, rect in above.items():
        for side in WAY if base(name) == VOID else ():
            void_too = [shared for other, there in above.items() if other != name and base(other) == VOID and (shared := touching(rect, there, side))]
            landing = [shared for other, there in above.items() if base(other) != VOID and frozenset((name, other)) in {frozenset(pair) for pair in villa.above.open} and (shared := touching(rect, there, side))]
            at, inward = face(rect, side), -sum(WAY[side])
            for first, last in landing:                  # a post where the low wall ends at a corner of the hall that comes out: its bare end showed
                for end, way in ((first, -1), (last, 1)):
                    x, y = (end + way * 0.2, at + inward * 0.2) if side in ('north', 'south') else (at + inward * 0.2, end + way * 0.2)
                    if any(base(other) == VOID and other != name and there[0] < x < there[1] and there[2] < y < there[3] for other, there in above.items()):
                        x, y = (end, at) if side in ('north', 'south') else (at, end)
                        finishing.board(home, x, y, low, (0, 0, 1), (1, 0, 0), villa.height + walls.PARAPET_HIGH + 0.04 - low, POST, POST, paint)
            edges = [(*part, high, False) for part in without(*along(rect, side), void_too + landing)] + [(*part, villa.height - 0.012, True) for part in landing]      # not over the floor that one walks on
            for first, last, high_, walked in edges:
                solid = any(its == side and abs(there - at) < 0.35 and one - TOUCH < (first + last) / 2 < two + TOUCH for its, one, two, there in outer)
                thick = BELT_THICK + BAND_THICK / 2 * (solid and walked)      # from the wall below to before the low wall above, which is thicker
                off = at + inward * ((0 if solid else BAND_THICK / 2) + thick / 2)
                past = BAND_THICK / 2 + BELT_THICK       # over the end of the next one at a corner that comes out; elsewhere it goes into a wall
                first, last = first - past, last + past
                x, y = (first, off) if side in ('north', 'south') else (off, first)
                way, out = ((1, 0, 0), (0, inward, 0)) if side in ('north', 'south') else ((0, 1, 0), (inward, 0, 0))
                finishing.board(home, x, y, (low + high_) / 2, way, out, last - first, high_ - low, thick, paint)


SHEET = 0.12                                             # metres that a ceiling is thick over its height
POST = 0.18                                              # metres square: a little more than the band
BAND_THICK = 0.13                                        # metres: a little more than an inner wall, that it goes on from


def bands(villa, ceiling, half):
    """[(x or y, from, to, where, from what height, to what height)] of the walls that close what is between two storeys, or between two ceilings: along the edge of a
    hall of two storeys, where an outer wall of the house does not go on under it, and where a room is open to one with a lower ceiling. Daylight came in there, over
    the roof of the part beside it."""
    below, above, opened, out = rects_of(villa.below), rects_of(villa.above), {frozenset(pair) for pair in villa.below.open}, []
    way = {'west': 'y', 'east': 'y', 'south': 'x', 'north': 'x'}
    walls_below = [(side, first, last, at) for side, first, last, at, *_ in outline(below)]
    for one, rect in above.items():
        for side in WAY if base(one) == VOID else ():
            solid = [(first, last) for its, first, last, at in walls_below if its == side and abs(at - face(rect, side)) < TOUCH]
            void_too = [shared for other, there in above.items() if other != one and base(other) == VOID and (shared := touching(rect, there, side))]
            out += [(way[side], first, last, face(rect, side), ceiling - 0.03, villa.height + 0.02) for first, last in without(*along(rect, side), solid + void_too)]
    high = lambda one: low_at(villa.low, one, ceiling)
    for one, rect in below.items():
        for other, there in below.items():
            if frozenset((one, other)) in opened and high(one) < high(other) - 0.03:
                out += [(way[side], *shared, face(rect, side), high(one), high(other) + half) for side in WAY if (shared := touching(rect, there, side))]
    return out


def space_of(opening, faces, space, origin):
    """The rectangle that somebody at this opening takes the house for: the wall that it is in, from end to end, and the whole house for the rest."""
    axis = 0 if opening['side'] in ('north', 'south') else 1
    middle, glass, up = (opening['low'][axis] + opening['high'][axis]) / 2 - origin[axis], opening['low'][1 - axis] - origin[1 - axis], (opening['low'][2] + opening['high'][2]) / 2 - origin[2]
    near = [(abs(at - glass), first, last, at) for floor, side, first, last, at in faces if side == opening['side'] and first < middle < last and floor <= up < floor + storeys.walls.STOREY]
    out = list(space)
    if near:
        _, first, last, at = min(near)
        out[2 * axis], out[2 * axis + 1] = first, last
        out[{'west': 0, 'east': 1, 'south': 2, 'north': 3}[opening['side']]] = at
    return out


def left_over(below, above):
    """What the lower storey has that nothing is above: its ceiling."""
    return [part for rect in below.values() for part in holes_in(rect, list(above.values()))]


def own_ceiling(room, above, high, storey):
    """The rectangles of a room downstairs that has a ceiling of its own at this height: not what is under a room upstairs, if the sheet would lie over the floor of that.
    What is under one has the ceiling that belongs to that floor."""
    return left_over(room, above) if high + SHEET > storey - 0.02 else list(room.values())


def holding(rooms, rect):
    """The room that most of a rectangle is in; None if no room has half of it."""
    def share(room):
        wide, deep = min(rect[1], room.x1) - max(rect[0], room.x0), min(rect[3], room.y1) - max(rect[2], room.y0)
        return max(wide, 0) * max(deep, 0) / ((rect[1] - rect[0]) * (rect[3] - rect[2]))
    one = max(rooms, key=lambda name: share(rooms[name]))
    return one if share(rooms[one]) > 0.5 else None


def wider(rect, others, half):
    """The rectangle, half a wall wider on the sides where nothing else of the house is."""
    grow = {side: half * (not any(other != rect and touching(rect, other, side) for other in others.values())) for side in WAY}
    return rect[0] - grow['west'], rect[1] + grow['east'], rect[2] - grow['south'], rect[3] + grow['north']


def before_wall(home, window, inner):
    """A window with its glass (nearly) in the face of our wall, a little further out: there it is before the wall, where a frame has room."""
    axis, out = 1 if window['side'] in ('north', 'south') else 0, sum(WAY[window['side']])
    gap = (window['low'][axis] - home.interior['origin'][axis] - inner) * out
    if not window.get('window') or not -0.006 < gap <= walls.OFF_GLASS + 0.002:
        return window
    place = {end: list(window[end]) for end in ('low', 'high')}
    for one in place.values():
        one[axis] = round(one[axis] + (walls.OFF_GLASS + 0.004 - gap) * out, 4)
    return {**window, **place, 'moved': True}


def in_storey(home, window):
    """The part of a window between the floor and the ceiling of this storey, where it goes past one of them, as glass from floor to ceiling does; None for one that
    has nothing past those, and where less is left of it than is worth a hole."""
    if not window.get('window'):
        return None
    floor = home.interior['origin'][2] + home.base
    low, high = max(window['low'][2], floor + LEDGE), min(window['high'][2], floor + home.ceiling - walls.OVER)
    if (low, high) == (window['low'][2], window['high'][2]) and not window.get('moved') or high - low < LEAST_PANE:
        return None
    return {**{key: value for key, value in window.items() if key != 'moved'}, 'low': [*window['low'][:2], round(low, 4)], 'high': [*window['high'][:2], round(high, 4)]}


LEDGE, LEAST_PANE = 0.05, 0.6                            # metres: under glass that comes down to the floor, and the height that a part must have


def outer_wall(home, side, start, end, inner, begins, ends):
    """As home.outer_wall_with, of a part of a side that may end at an inner corner of the outline."""
    way, half, holes, kept = 'x' if side in ('north', 'south') else 'y', home.outer / 2, [], []
    for opening in sorted((one for one in home.candidates if one['side'] == side), key=lambda one: bool(one.get('window'))):
        up = opening.get('raised', 0)
        home.sill += up
        hole = home.opened(opening, way, start, end, inner, holes, walls.DEEPEST_WINDOW)
        if hole is None and (part := in_storey(home, before_wall(home, opening, inner))):
            hole = home.opened(part, way, start, end, inner, holes, walls.DEEPEST_WINDOW)
            if hole:
                opening = part
                home.candidates.append(part)
        home.sill -= up
        if hole and start - TOUCH < hole.start and hole.end < end + TOUCH:
            holes.append(hole)
            kept.append(opening)
    round_corner = home.outer if way == 'x' else 0
    home.thinner = home.outer / walls.WALL_THICK
    holes, axis = home.pairs_as_one(holes), 'xy'.index(way)
    for opening in kept:
        middle = (opening['low'][axis] + opening['high'][axis]) / 2 - home.interior['origin'][axis]
        for hole in holes if opening.get('raised') else ():
            if hole.start < middle < hole.end and not hole.low:              # the wall goes on under it, behind the steps
                hole.low, hole.high = opening['raised'], hole.high if opening.get('pair') else hole.high + opening['raised']
    home.pierced(way, start - round_corner * begins, end + round_corner * ends, inner + half * sum(WAY[side]), holes)
    home.thinner = 1
    return kept


def flight_of(villa):
    """The broad stairs that the hall has the best place for (grand.py)."""
    below, above, plan = rects_of(villa.below), rects_of(villa.above), plan_of(villa.below, [], [])
    one_with = {'hall', *(base(name) for pair in villa.below.open if 'hall' in map(base, pair) for name in pair)}
    halls = [rect for name, rect in below.items() if base(name) in one_with and not low_at(villa.low, name)]
    across = lambda side, middle, wall: (middle, wall) if side in ('north', 'south') else (wall, middle)
    ways = [across(door.side, door.middle, room.wall(door.side)) for name, room in plan.rooms.items() if base(name) in one_with for door in room.doors]
    for side, middle, wall, foot, wide, _ in villa.doors:
        if foot < villa.height - 1:
            ways += [across(side, middle + aside, wall) for aside in (0.4 - wide / 2, 0, wide / 2 - 0.4)]
    voids, opened = [name for name in above if base(name) == VOID], {frozenset(pair) for pair in villa.above.open}
    landings = [[above[name] for name in above if frozenset((name, void)) in opened and base(name) != VOID] for void in voids]
    found = grand.fitting(halls, [above[name] for name in voids], landings, villa.height, ways,
                          door=across(*villa.doors[0][:3]))
    if found is None:
        raise ValueError('%s: the hall has no room for stairs' % villa.model)
    found.halls = halls
    return found


def stairs(home, villa):
    """The flight in the hall, and a rail along the void upstairs where the landing is open to it."""
    flight, up, rects, opened = villa.flight, villa.flight.up, rects_of(villa.above), {frozenset(pair) for pair in villa.above.open}
    home.holes[1] = flight.hole
    home.storey(1)
    for one, rect in rects.items():
        for other, void in rects.items():
            if base(other) != VOID or base(one) == VOID or frozenset((one, other)) not in opened:       # nobody walks between two parts of a void
                continue
            for side in WAY:
                shared = touching(rect, void, side)
                if not shared:
                    continue
                gap = along(flight.hole, side)
                steps = [gap] if plans.OPPOSITE[side] == up and abs(face(flight.hole, up) - face(rect, side)) < 0.3 else []       # one steps off there
                for first, last in without(*shared, steps):
                    home.panel('y' if side in ('west', 'east') else 'x', first, last, face(rect, side), 0, RAIL_HIGH, hanging=True, thin=RAIL_THICK / walls.WALL_THICK)
                home.void_edges = [*getattr(home, 'void_edges', ()), (1, side, *shared, face(rect, side))]
    home.storey(0)
    return flight


PANE = 0.25, 9.0                                         # metres that a pane is wide or high at least, and at most


def panes_of(building):
    """[(side, low, high)] of all glass of the building, from its origin."""
    kept, survey.WINDOW_SIZE = survey.WINDOW_SIZE, PANE
    painted, building.painted = building.painted, [*building.painted, *building.glass]
    try:
        found = survey.windows_of(building, building.layout)
    finally:
        survey.WINDOW_SIZE, building.painted = kept, painted
    origin = np.array(building.layout['origin'], float)
    return [(one['side'], *((np.array(one[end], float) - origin).tolist() for end in ('low', 'high'))) for one in found]


# The same leaves with glass, by those that a home gets: a front door, and the pairs of a metre and of 83 cm each.
GLAZED = {'prop_am_door_res_08a': 'prop_am_door_com_01a', 'prop_am_door_res_13a': 'prop_am_door_res_12c', 'prop_am_door_res_10a': 'prop_am_door_com_13a_tall'}
ONE_GLAZED = 'prop_am_door_res_12a_l'
# The one that every home has is ten centimetres short of its frame, and worn: in a villa it is this one with panels, and one of glass on a balcony.
ONE_SOLID = 'prop_am_door_res_01a_l'


LEAF_TOP, FRAME_TOP, TRANSOM = 2.115, 2.25, 0.05         # metres over its foot: where that one of glass ends and where its frame does; and how thick the board between them is


def transoms(home, villa):
    """Closes the slit over each leaf of glass that is lower than its frame, or daylight comes over it. Gives how many."""
    from windows.generator import reveals
    origin, count = home.interior['origin'], 0
    for item in [one for one in home.items if one.get('door') and one['model'] == ONE_GLAZED]:
        x, y, z = (a - b for a, b in zip(item['position'], origin))
        for side, middle, wall, foot, _, _ in villa.doors:
            along = 'y' if side in ('west', 'east') else 'x'
            if abs((y if along == 'y' else x) - middle) < 0.9 and abs((x if along == 'y' else y) - wall) < 0.4 and abs(z - foot) < 0.5:
                half = walls.DOOR_WIDE / 2 - 0.01
                reveals.board(home, along, middle - half, wall, z + (LEAF_TOP + FRAME_TOP) / 2, walls.UNIT[along], (0, 0, 1), 2 * half, TRANSOM, FRAME_TOP - LEAF_TOP, reveals.WOOD, True)
                count += 1
                break
    return count


def glass_in(villa, door):
    """Which part of an outer door is glass in the building of the game: most of it or nothing."""
    side, middle, wall, foot, wide, high = door
    axis, low = 1 if side in ('west', 'east') else 0, villa.floor + foot
    seen = 0.0
    for way, start, end in villa.panes or ():
        if way != side or abs((start[1 - axis] + end[1 - axis]) / 2 - wall) > 0.35:
            continue
        seen += max(0.0, min(end[axis], middle + wide / 2) - max(start[axis], middle - wide / 2)) * max(0.0, min(end[2], low + high) - max(start[2], low))
    return min(1.0, seen / (wide * high))


def glass_doors(items, villa, origin, single):
    """Hangs doors of glass where the building has those, and better ones than those of a home elsewhere. single: the model that every home has. Gives how many."""
    glazed, count = [door for door in villa.doors if glass_in(villa, door) > 0.4], 0
    for item in items:
        if not item.get('door'):
            continue
        x, y, z = (a - b for a, b in zip(item['position'], origin))
        for side, middle, wall, foot, wide, _ in glazed:
            along, across = (y, x) if side in ('west', 'east') else (x, y)
            if abs(along - middle) < wide / 2 + 0.35 and abs(across - wall) < 0.4 and abs(z - foot) < 0.5:
                old, leaf = item['model'][:-2], item['model'][-2:]
                item['model'] = GLAZED[old] + leaf if old in GLAZED else ONE_GLAZED if item['model'] == single else item['model']
                count += 1
                break
        if item['model'] == single:
            item['model'] = ONE_GLAZED if z > villa.height / 2 else ONE_SOLID
    return count


def make(game, name, villa, seed=1, tries=int(os.environ.get('TRIES', 3))):
    """Makes the villa and writes it. Gives a line about it."""
    import contextlib  # noqa: F401
    import json
    import math
    import random
    from pathlib import Path

    from windows.generator import colours, doors as doorways, facade, finish, furnish, generate as gen, inner_doors, kitchens, reveals, shut_doors, story, styles
    import check
    storeys.set_height(villa.height)
    styles.extend(walls)
    lists = str(Path(game.members_path).parent)
    building = survey.find_building(None, villa.model, lists)
    if villa.parts and (missing := gathered(building, villa.model, lists)):
        print(name, 'parts without a copy:', [part for part, _ in missing])
    plans.CHOOSER.clear()
    collisions = gen.Collisions(game)
    survey.solid_pieces, building.game = collisions.pieces, game
    villa.panes = villa.panes or panes_of(building)
    if drawn := behind_panes(villa):
        print(name, 'walls drawn in from windows that came through them:', drawn)
    if shut := [door for door in villa.doors if not leads_in(villa, door)]:
        print(name, 'doors that stay shut, with no room right behind them:', [door[:4] for door in shut])
        villa.doors = [door for door in villa.doors if door not in shut]
    villa.flight = None if villa.stairs is None else flight_of(villa)
    start = start_of(building, villa)
    corners = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)) - building.layout['origin']
    villa.falls = falls(villa, corners.reshape(-1, 3, 3))
    if villa.falls:                                      # nobody builds a door there; where it has glass, that is a window then
        print(name, 'doors upstairs with no balcony, that are left out:', [door[:4] for door in villa.falls])
        villa.doors, villa.falls = [door for door in villa.doors if door not in villa.falls], []
        start = start_of(building, villa)
    yard = story.round_house(lists, building.layout['origin'], building.layout['heading'], corners.min(axis=0), corners.max(axis=0))
    tale = story.of(name, villa.model, 'villa', story.beside(yard) | story.quarter(lists, *building.layout['origin'][:2]))
    tale.yard = tuple(yard)
    called, look = styles.look_for('villa', name)
    look, scheme = colours.paint({**look, 'called': called, 'story': tale, 'plain': bool(building.glass), 'gates': [], 'villa': True}, called, name, walls)
    look['sets'] = kitchens.read(Path(lists), check.Shapes(game))
    for part in ('papers', 'floors'):
        for storey in (villa.below, villa.above):
            for one in rects_of(storey):
                look[part].setdefault(one, look[part].get(plans.like(base(one)), look[part]['living']))
    layout = {**start, 'rooms': [{'low': [villa_ + v for villa_, v in zip(start['origin'], (a, c, up))], 'high': [villa_ + v for villa_, v in zip(start['origin'], (b, d, up + (high if up else low_at(villa.low, one, high))))]}
                                 for storey, up, high in ((villa.below, 0, villa.height), (villa.above, villa.height, villa.ceiling)) for one, (a, b, c, d) in rects_of(storey).items()]}
    layout['rooms'] = [{'low': np.min([room['low'] for room in layout['rooms']], axis=0).tolist(), 'high': np.max([room['high'] for room in layout['rooms']], axis=0).tolist(), 'boxes': layout['rooms']}]
    try:
        refused = doorways.refused(layout, lambda _, where: [(key.hex(), resource) for key, resource in collisions.reaching(*gen.loader_data.world_box(layout, where))], gen.things_on_map(game), [])
    except ValueError as problem:
        refused = {'all': str(problem)}
    print(name, 'doors that nobody can come in by:', refused or 'none', flush=True)
    folder, best = gen.HERE / 'work' / 'starts', None
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(tries):
        made = one_try(name, villa, start, look, random.Random('%s %d' % (name, seed + number)), folder, gen, finish, furnish, inner_doors, reveals, shut_doors)
        if best is None or made[0] < best[0]:
            best = made
    x0, x1, y0, y1 = best[1].space
    area = sum((b - a) * (d - c) for storey in (villa.below, villa.above) for one, (a, b, c, d) in rects_of(storey).items() if base(one) != VOID)
    print(name, glass_doors(best[1].items, villa, best[1].interior['origin'], gen.start_interior.DOOR), 'leaves of glass,', transoms(best[1], villa), 'closed above')
    return gen.complete(game, name, building, best, look, scheme, called, (x0, x1, y0, y1), 0 if villa.stairs is None else villa.height, area, villa.ceiling, {}, folder)


def one_try(name, villa, start, look, rng, folder, gen, finish, furnish, inner_doors, reveals, shut_doors):
    """As generate.make_two."""
    lower = with_gates(plan_of(villa.below, *openings_of(start, 0, villa.height - storeys.STAIRS_THICK)), villa)
    upper = plan_of(villa.above, *openings_of(start, villa.height, villa.ceiling))
    voids = {one: upper.rooms.pop(one) for one in list(upper.rooms) if base(one) == VOID}
    upper.links = [pair for pair in upper.links if not set(pair) & set(voids)]
    single = villa.stairs is None
    said = 'A villa, made by the generator: %s' % gen.rooms_of(whole(lower)) + ('.' if single else '; upstairs %s.' % gen.rooms_of(whole(upper)))
    interior = gen.interior_of(name, start, said, 0 if single else villa.height)
    home = gen.home_of(interior, name, folder)
    up_to_the_ceiling(home)
    for number, plan in enumerate((lower, upper)):
        for room in plan.rooms.values():
            home.paper_of(number, look['papers'][room.name], room.x0 - HALF, room.x1 + HALF, room.y0 - HALF, room.y1 + HALF)
    for room in voids.values():
        home.paper_of(1, look['papers']['hall'], room.x0 - HALF, room.x1 + HALF, room.y0 - HALF, room.y1 + HALF)
    shell(home, villa, start)
    reveals.close(home)
    flight = None if single else stairs(home, villa)
    if voids:
        belt(home, villa, HALF, finishing.WHITES[0])
    cost, shut, lacks, around, kept, steps = 0, [], set(), [], {}, []
    for door in stoop.of_doors(villa.doors, villa.height):
        one, *room = stoop.before(rects_of(villa.below), door)
        wall = {'north': room[3], 'south': room[2], 'west': room[0], 'east': room[1]}[door[0]]
        ways = [(other.side, other.middle) for name_, inner in lower.rooms.items() if same(name_, one) for other in inner.doors if getattr(other, 'outer', None) is None]
        made_ = stoop.foyer(door[0], door[1], wall, door[4], door[3], room, ways, None if single else flight.hole) if door is villa.doors[0] or raises_floor(one, room, door) else stoop.blocks(door[0], door[1], wall, door[4], door[3], room)
        steps.append((made_, door[0], look['floors'][one]))
        axis = 0 if door[0] in ('north', 'south') else 1     # what one stands on (doors.sills) is made from the doorway, long after this
        nearest_ = min((one for one in interior['doorways'] if one.get('raised')),
                       key=lambda one: abs((one['low'][axis] + one['high'][axis]) / 2 - interior['origin'][axis] - door[1]) + abs((one['low'][1 - axis] + one['high'][1 - axis]) / 2 - interior['origin'][1 - axis] - door[2]))
        nearest_['steps'] = [[float(v) for v in block] for block in made_]
        kept.setdefault(one, []).append((door[0], door[1], stoop.ground(steps[-1][0])))
    ways = [(lower, gen.inside_of(lower, lower_door(lower)), None if single else flight.foot())] + ([] if single else [(upper, flight.top(), None)])
    for number, (plan, begin, end) in enumerate(ways):
        home.storey(number)
        shut_doors.mark(plan, [])
        for way, first, last, at, middles in plan.walls:
            home.wall(way, first, last, at, middles)
        for one, room in plan.rooms.items():
            home.floor(look['floors'][one], room.x0 - HALF, room.x1 + HALF, room.y0 - HALF, room.y1 + HALF)
        holds = None if single else holding(plan.rooms, flight.hole) or nearest(plan.rooms, flight.top() if number else flight.foot())
        space = furnish.furnish(home, plan, look, rng, kept={} if number else kept, stairs={} if single else {holds: (flight.hole, flight.step_off if number else flight.step_on, [] if number else [one for rect in (flight.hole, *([] if number else flight.taken)) for one in storeys.shut_off(plan.rooms[holds], rect)])}, more=[] if single or number else [flight.hole, *flight.taken])
        finish.finish(home, plan, look.get('called'), name, 0)
        garage.doors(home, plan, name)
        shut_doors.hang(home, plan, name)
        inner_doors.hang(home, plan, space, look.get('called'), 0, name)
        away = furnish.cannot_reach(plan, space, begin, end)
        cost += gen.price_of(plan, space, away)
        shut += [('upstairs ' if number else '') + one for one in away]
        lacks |= {('upstairs ' if number else '') + what for one in space.values() for what in one.lacks}
        x0, x1, y0, y1 = home.space
        around.append(plans.Box(x0, x1, y0, y1, [door for room in plan.rooms.values() for door in room.doors if getattr(door, 'outer', None) is not None], [one for room in plan.rooms.values() for one in room.windows]))
    for room in voids.values():                          # over two storeys of hall
        lit = luxury.chandelier(home, (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2, villa.ceiling, room, villa.height, [] if single else [(b.x0, b.x1, b.y0, b.y1, b.top) for b, _ in flight.blocks])
        storeys.without_lamps(home, (room.x0, room.x1, room.y0, room.y1), villa.height)
        if not lit and min(room.wide, room.deep) > 1.5:
            luxury.high_lamps(home, room, villa.ceiling)
    if not single:
        storeys.without_lights(home, flight)
    home.storey(0)
    if not single:
        paint, wood = stairway.colours_for(look.get('called'), name)
        solid = grand.show(home, flight, paint, wood, flight.halls)
        home.interior['flight'] = [[float(v) for v in block] for block in (*(block for block, _ in flight.blocks), *solid)]
    for made, side, laid in steps:
        stoop.show(home, made, side, *stairway.colours_for(look.get('called'), name), laid)
    for side, a, b, c, d, foot, top in villa.outer_steps:
        home.base, stood = foot, home.base
        stoop.show(home, [stoop.Block(a, b, c, d, top - foot)], side, *stairway.colours_for(look.get('called'), name))
        home.base = stood
    home.gone = villa.gone
    home.soffits = [(x0, x1, y0, y1, villa.height + low, villa.height + villa.ceiling) for x0, x1, y0, y1, low in villa.soffits]
    home.interior['outer_steps'] = [[a, b, c, d, foot, top] for _, a, b, c, d, foot, top in villa.outer_steps]
    for side, middle, wall, foot, wide, _ in villa.falls:
        railing.add(home, 'x' if side in ('north', 'south') else 'y', middle - wide / 2, middle + wide / 2, wall, sum(WAY[side]), foot, reveals.PLASTER)
    if single:
        return cost, home, lower, shut, around[0], sorted(lacks)
    return cost, home, (lower, upper, flight), shut, tuple(around), sorted(lacks)


def nearest(rooms, point):
    """The room that somebody at that place is in, or that is the first to step into."""
    return min(rooms, key=lambda one: max(rooms[one].x0 - point[0], point[0] - rooms[one].x1, 0) + max(rooms[one].y0 - point[1], point[1] - rooms[one].y1, 0))


def lower_door(plan):
    return next(door for room in plan.rooms.values() for door in room.doors if getattr(door, 'outer', False))


def whole(plan):
    """The plan with a room of more than one part as one, for its description."""
    from types import SimpleNamespace
    return SimpleNamespace(rooms={one: room for one, room in plan.rooms.items() if base(one) == one})
