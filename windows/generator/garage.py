"""The garage of a home: a room behind the garage door that the building shows. That door stays shut, and is there on the inside too. What stands in the garage
goes with who lives there; what lies on its shelves and benches is what the game itself puts there (dressing.py)."""
import math
import re

from . import finish, plans

P, M = 'prop_am_', 'mint_'
CAR, CAR_WIDE, CAR_LONG = P + 'covered_sedan_gen_01a', 2.27, 5.27       # under its cloth; its origin is at the middle of its width, 2.53 from its front
CAR_FRONT, ROUND_CAR, BEHIND_CAR = 2.53, 0.62, 0.45
SHELVES = [M + 'garage_shelf_01a', M + 'garage_shelf_02a', M + 'garage_shelf_03a', P + 'shelf_metal_16a', P + 'shelf_metal_11a']
BENCHES = [P + 'workbench_wood_04a', P + 'workbench_wood_02a', P + 'workbench_metal_01a', P + 'workbench_wood_01a']
USUAL = [P + 'toolbox_05a', P + 'stepladder_04a', P + 'box_cardboard_pile_01a', P + 'bin_06a', P + 'lawnmower_03a', P + 'crate_plastic_07b', P + 'barrel_metal_01a', P + 'coolbox_01a']
# What else they keep there, by what lies round the house.
MORE = {'cars': [P + 'rub_tyre_pile_05a', P + 'tool_trolley_01a', P + 'jerrycan_01a', P + 'tool_cabinet_01a', P + 'oil_container_05a', P + 'car_jack_02a'],
        'bikes': [M + 'pawn_bike_01a', P + 'tool_trolley_01a', P + 'racing_stand_mxbike_01a'], 'fishing': [P + 'coolbox_02a', P + 'fish_rod_display_01a', P + 'fishing_bucket_01a', P + 'lobstertrap_01a'],
        'diving': [P + 'tank_scuba_01b', P + 'crate_plastic_01a'], 'surf': [P + 'surfboard_03a', P + 'surfboard_01a'], 'garden': [P + 'wheelbarrow_01a', P + 'compost_01a', P + 'lawnmower_01a'],
        'golf': [P + 'golf_bag_01a'], 'children': [M + 'pawn_bike_01a', P + 'paddlingpool_01a'], 'boats': [P + 'outboard_motor_01a', P + 'crate_plastic_01a'], 'tools': [P + 'tool_tablesaw_01a', P + 'tool_drawer_01b'],
        'drink': [P + 'crate_beer_patriot_01a', P + 'binbag_01a'], 'rubbish': [P + 'binbag_02a', P + 'rub_cardboard_01a']}
BICYCLE = M + 'pawn_bike_01a'
POSTERS = [M + 'poster_garage_01a', M + 'poster_garage_02a', M + 'poster_garage_02b', M + 'poster_garage_03a', M + 'poster_garage_04a', M + 'poster_garage_05a', M + 'licenceplates_wall_01a']
LEAST_HOUSE = 68                                         # square metres of a floor that has a garage in it
LARGEST = 95                                             # square metres; what is larger is no garage
BOARD, BOARD_THICK = 0.52, 0.035                         # metres of each board of the door, and how far it comes from the wall
DOOR_PAINTS = (0, 23, 31, 14, 36)


def before_gate(space):
    """The floor that has to stay free of furniture, and the wall where nothing hangs."""
    for gate in space.room.gates:
        space.clear.append(space.strip(gate.side, gate.start, gate.end, 0.7))
        space.on_wall.append((gate.side, gate.start - 0.1, gate.end + 0.1))


def furnish(space, style):
    rng, story = space.rng, style.get('story')
    before_gate(space)
    parked = park(space)
    benches, shelves, posters = list(BENCHES), list(SHELVES), list(POSTERS)
    for some in (benches, shelves, posters):
        rng.shuffle(some)
    bench = space.add(benches, 0.6)
    if bench and space.size(space.home.items[-1]['model'])[2] < 1.2:
        space.hang([P + 'tool_pegboard_01a'], bench[1], bench[2], 1.6)
        space.hang([P + 'light_workbench_01a'], bench[1], bench[2], 2.2)
    if not bench:
        space.lacks['a bench'] = 1
    for shelf in shelves[:2 if space.room.area < 24 else 3]:
        space.add([shelf], 0.6)
    signs = sorted((story.signs if story else {}).items(), key=lambda one: -one[1])
    things = [model for sign, _ in signs[:4] for model in rng.sample(MORE.get(sign, []), min(2, len(MORE.get(sign, []))))]
    things += rng.sample(USUAL, 4 if parked else 6)
    for model in dict.fromkeys(things):
        space.lengthwise(model) if model == BICYCLE else space.add([model], 0.35)
    space.bare_wall(posters, 1.7, count=2)


def park(space):
    """A car under a cloth, its nose or its tail to the garage door, when there is room to walk round it."""
    for gate in space.room.gates:
        room, sideways = space.room, gate.side in ('west', 'east')
        across, along = (room.deep, room.wide) if sideways else (room.wide, room.deep)
        if along < CAR_LONG + BEHIND_CAR + ROUND_CAR or across < CAR_WIDE + 2 * ROUND_CAR:
            continue
        low, high = room.along(gate.side)
        # To the side of the garage where no door is, so that one can walk past.
        best = None
        for middle in (max(low + CAR_WIDE / 2 + 0.35, min(high - CAR_WIDE / 2 - 0.35, at)) for at in (gate.middle, gate.middle - 0.5, gate.middle + 0.5)):
            rect = space.strip(gate.side, middle - CAR_WIDE / 2, middle + CAR_WIDE / 2, CAR_LONG, BEHIND_CAR)
            hits = sum(meets(rect, other) for other in space.clear if other != space.strip(gate.side, gate.start, gate.end, 0.7))
            if not hits and (best is None or abs(middle - gate.middle) < best[0]):
                best = abs(middle - gate.middle), middle, rect
        if best is None:
            continue
        _, middle, rect = best
        away = BEHIND_CAR + CAR_FRONT                    # its nose to the door
        wall = room.wall(gate.side)
        x, y = {'west': (wall + away, middle), 'east': (wall - away, middle), 'south': (middle, wall + away), 'north': (middle, wall - away)}[gate.side]
        space.taken.append(rect)
        space.home.set(CAR, x, y, 0, {'south': 0, 'north': 180, 'west': 270, 'east': 90}[gate.side])
        return True
    return False


def meets(a, b):
    return a[0] < b[1] and a[1] > b[0] and a[2] < b[3] and a[3] > b[2]


def doors(home, plan, name):
    """The garage doors as one sees them from inside: boards over each other in a rim."""
    import random
    paint = random.Random('garage ' + name).choice(DOOR_PAINTS)
    for room in plan.rooms.values():
        for gate in getattr(room, 'gates', ()):
            side = next(s for s in finish.sides_of(room) if (s.along == 'x') == (gate.side in ('south', 'north')) and abs(s.at - room.wall(gate.side)) < 0.01)
            high = min(gate.high, home.ceiling - 0.12)
            count = max(4, round(high / BOARD))
            each = high / count
            for n in range(count):
                finish.board(home, *side.place(gate.start, BOARD_THICK / 2), each * (n + 0.5), side.way, side.facing, gate.end - gate.start, each - 0.018, BOARD_THICK, paint)
            for at in (gate.start - 0.05, gate.end + 0.05):
                finish.board(home, *side.place(at, 0.03), 0, finish.UP, side.facing, high + 0.08, 0.1, 0.06, paint)
            finish.board(home, *side.place(gate.start - 0.1, 0.03), high + 0.05, side.way, side.facing, gate.end - gate.start + 0.2, 0.1, 0.06, paint)
            home.add(finish.PAINTED, *side.place(gate.middle, BOARD_THICK + 0.012), 0.85, finish.walls.turn_of(finish.walls.cross(side.facing, side.way), side.facing, side.way), (0.03, 0.02, 0.25))
            home.items[-1]['tint'] = 2


def gates_in(room, gates, box):
    return plans.openings_in(room, gates, box)


def is_garage(name):
    return bool(re.match('garage', name))


def opening_of(middle, size, x0, x1, y0, y1, reach=0.9):
    """A garage door as an opening in the wall of a box that it is behind, or None. middle: from the origin of the box."""
    axis = int(size[1] > size[0])                        # along the wall
    half = size[axis] / 2
    for side, wall, through, low, high in (('west', x0, 0, y0, y1), ('east', x1, 0, y0, y1), ('south', y0, 1, x0, x1), ('north', y1, 1, x0, x1)):
        if through == axis or abs(middle[through] - wall) > reach:
            continue
        start, end = max(middle[axis] - half, low + 0.12), min(middle[axis] + half, high - 0.12)
        if end - start > 2 * half - 0.5:
            return plans.Opening(side, float(start), float(end), 0.0, float(size[2]))
    return None


def fits(middle, size, box):
    """Whether a car could go in from that door: there is so much floor behind it."""
    return min(box[1] - box[0], box[3] - box[2]) > 2.9 and math.prod((box[1] - box[0], box[3] - box[2])) > 14


def beside(place, room):
    """Whether a garage door is in or just outside the walls of a room."""
    return all(low - 1.0 < v < high + 1.0 for v, low, high in zip(place[:2], room['low'], room['high']))
