"""The doors between the rooms of a home. They swing both ways and are never locked; some are open, some stand ajar, and some are shut. Rooms that people live in
together are open to each other. A door hangs 55 cm beside the middle of its frame and has its hinge at its own zero, as the game hangs them."""
import math
import random

import rooms as walls

from . import plans

LEAF_WIDE, LEAF_THICK = 1.1, 0.12
NARROW = 1.75                                            # metres: in such a hall an open door leaves no way past it, so none starts open or ajar into it
BEFORE_WINDOW = 0.6                                      # metres: an open door so near a wall stands before the window in it
SHUT = plans.known({'bed': 0.25, 'bed2': 0.35, 'bed3': 0.35, 'bath': 0.3, 'bath2': 0.45, 'laundry': 0.5, 'closet': 0.5, 'garage': 0.85, 'study': 0.3, 'den': 0.15})     # how often
AJAR = 0.2
# Of a business: who works there leaves the doors open, those of the toilets fall shut.
AT_WORK = {'gents': 0.9, 'ladies': 0.9, 'bath': 0.9, 'bath2': 0.9, 'office': 0.35, 'store': 0.3, 'archive': 0.4, 'workshop': 0.3, 'bench': 0.3, 'meeting': 0.3, 'exam': 0.3, 'exam2': 0.4, 'kennel': 0.6, 'closet': 0.8}
OPEN, HALF = (82, 98), (25, 60)                          # degrees
DOORS = {name: ['mint_door_%s_1m1_xx_b' % one for one in kinds.split()] for name, kinds in {
    'havana': '28a 31a', 'modern': '42a 41a 15a', 'patio': '27a 31a', 'family': '26a 31a', 'lodge': '17a 16a 37a', 'cottage': '39a 28a', 'grandma': '26a 28a',
    'shop': '41a 44a 15a', 'riviera': '30a 41a', 'gallery': '41a 42a', 'panelled': '30a 44a', 'faded': '44a 26a', 'worn': '25a 44a'}.items()}               # as one saw them in the game: of wood, with panels, plain, worn
MISSING = 0.45                                           # of the doors of a squat


def private(name, often=SHUT):
    return name in often


def hang(home, plan, spaces, called, state, name, often=SHUT):
    """After the furniture: a door that would hit some swings the other way, or stays shut."""
    rng = random.Random(f'inner doors {name} {home.base}')
    model = random.Random('inner doors ' + name).choice(DOORS.get(called, (walls.LEAF,)))
    model = 'mint_door_25a_1m1_xx_b' if state == 3 else model
    made = []
    for along, _, _, at, middles in plan.walls:
        for middle in middles:
            beside = {}                                  # the room on each side: -1 the west or south, 1 the east or north
            for room_name, space in spaces.items():
                room = space.room
                low, high, near, far = (room.x0, room.x1, room.y0, room.y1) if along == 'x' else (room.y0, room.y1, room.x0, room.x1)
                if low < middle < high:
                    for side, face in ((1, near), (-1, far)):
                        if abs(face - at) < plans.THICK:
                            beside[side] = room_name
            wanted = [side for side in beside if private(beside[side], often)]
            if len(beside) < 2 or not wanted or (state == 3 and rng.random() < MISSING):
                continue
            inner = max(wanted, key=lambda side: often[beside[side]])
            shut = rng.random() < often[beside[inner]]
            ways = [(side, end) for side in (inner, -inner) for end in rng.sample((-1, 1), 2)]
            narrow = {side: across(spaces[beside[side]].room, along) for side in beside if across(spaces[beside[side]].room, along) < NARROW}
            if narrow:                                   # its hinge is at the end of the hall, so that it opens towards that and not before who wants to go on
                ends = spaces[beside[min(narrow, key=narrow.get)]].room
                good = max((-1, 1), key=lambda end: corner(ends, along, middle, end))
                ways = sorted((way for way in ways if way[1] == good), key=lambda way: way[0] in narrow)
            angle = 0.0
            side, end = ways[0]
            if not shut:
                chosen = next((way for way in sorted((way for way in ways if way[0] not in narrow), key=lambda way: (way[0] in narrow, way[0] != inner, -corner(spaces[beside[way[0]]].room, along, middle, way[1]))) if free(spaces[beside[way[0]]], along, at, middle, *way)), None)
                if chosen:
                    side, end = chosen
                    angle = rng.uniform(*(HALF if rng.random() < AJAR else OPEN))
            put(home, model, along, at, middle, side, end, angle)
            made.append((beside[inner], round(angle)))
    return made


def across(room, along):
    """How far it is from the wall with the door to the one opposite."""
    return room.y1 - room.y0 if along == 'x' else room.x1 - room.x0


def corner(room, along, middle, end):
    """How near the hinge is to a corner of the room: there the open door stands before a wall, out of the way."""
    low, high = (room.x0, room.x1) if along == 'x' else (room.y0, room.y1)
    return -min(3.0, high - middle if end > 0 else middle - low)


def free(space, along, at, middle, side, end):
    """Whether nothing stands where the door opens: a quarter of a circle, taken as its square. Nor does it open before a window."""
    hinge = middle + end * walls.LEAF_HINGE
    a, b = sorted((hinge + end * LEAF_THICK, hinge - end * 0.55))
    c, d = sorted((at + side * plans.THICK / 2, at + side * (plans.THICK / 2 + LEAF_WIDE)))
    rect = (a, b, c, d) if along == 'x' else (c, d, a, b)
    room = space.room
    beside, away = (('east', room.x1 - hinge) if end > 0 else ('west', hinge - room.x0)) if along == 'x' else (('north', room.y1 - hinge) if end > 0 else ('south', hinge - room.y0))
    if away < BEFORE_WINDOW and space.windows(beside, c, d):
        return False
    return not any(rect[0] < o[1] and rect[1] > o[0] and rect[2] < o[3] and rect[3] > o[2] for o in space.taken)


def put(home, model, along, at, middle, side, end, angle):
    """end: at which end of the doorway its hinge is; side: which way it opens, so many degrees. The game lets a door swing as far to each side from where it is
    placed, so one placed open goes on into the wall beside it. So it is placed shut, and says how far the mod opens it: degrees, against the clock."""
    hinge = middle + end * walls.LEAF_HINGE
    if along == 'x':                                     # shut it goes from its hinge to the other end
        home.put(model, hinge, at, 0, 0 if end < 0 else 180)
    else:
        home.put(model, at, hinge, 0, 90 if end < 0 else 270)
    if angle:
        home.items[-1]['open'] = round(angle * side * (-end if along == 'x' else end))
