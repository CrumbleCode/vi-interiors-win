"""Make an interior's rooms and furniture from a script, instead of by hand in the Spooner.

    from rooms import Rooms
    house = Rooms('ID')                                  # interiors/ID.json, as start_interior.py wrote it
    house.shell(-4, 3, -2.7, 4, ceiling=2.6)             # outer walls round x -4 to 3 and y -2.7 to 4, floor, ceiling
    house.floor('wood', -4, 3, -2.7, 4)
    house.wall('x', -4, 3, at=1, doors=[-2])             # along x, from -4 to 3, at y 1, with a doorway at x -2
    house.against('north', 4, 1.5, 'prop_am_sofa_11a_3s')     # its back to the wall whose face is at y 4, at x 1.5
    house.put('prop_am_table_coffee_01a', 1.5, 2.2, facing=90)
    house.save()

Metres from the interior's origin, its floor at 0, x and y along the building's walls. The outer doors stay as they are, and
shell keeps every window of the building that is in one of its walls. An inner wall must not end in a window.
facing: degrees counterclockwise from how the model is made, which for nearly all is with the front to the south.
"""
import itertools
import json
import math
import os

import interior_files

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interiors')
WALL, WALL_LONG, WALL_THICK, WALL_HIGH = 'prefab_am_wall_partition_04c', 6.0, 0.212, 3.6
PLASTERED = 0.8835                       # share of its height; bare studs above, which must not be seen
SLAB, SLAB_THICK, SLAB_WIDE, SLAB_LONG = 'prefab_sqr_concretewall_square', 0.308, 4.258, 4.101
FRAME, DOOR_WIDE, DOOR_HIGH = 'mint_doorframe_1m1_01a', 1.22, 2.26
FLOORS = {                               # kind: [(model, the middle of it from its origin, its size)], larger ones first
    'wood': [('int_man_7_roomtv_floor_wood_01', (0, 0), (8.28, 3.954)), ('int_brm_3_ba_floor_wood', (0, 0), (5.174, 4.2))],
    'carpet': [('int_pot1b_floor_carpet', (0, 0), (9.668, 4.23)), ('int_con_1_gfa_bed_floor_carpet', (0, 0), (4.05, 2.55))],
    'tiles': [('int_hse_2_gfa_bathroom_floor', (0.3375, 0), (3.075, 2.25)),
              ('int_con_1_gfa_bathroom_floor_1', (0, 0), (1.95, 2.474))],
}
FLOOR_OVERLAP, UNDER_WALL = 0.25, 0.1    # metres pieces share, and go under a wall: their edges have notches
FLOOR_LIFT = 0.002                       # metres each piece of floor is above the one before: they overlap
LIGHT = 'prop_am_light_flush_bowl_02a'
UNDER_FLOOR = 0.002                      # the slab's top is this much below 0, so that floor models show
OVER = 0.02                              # how far plaster goes on behind the ceiling
LAST_SHEET = 0.12                        # share of the ceiling's length in its second sheet, which hides the first's bare end
SHEET_LIFT = 0.005
BACK_TO = {'north': 0, 'west': 90, 'south': 180, 'east': 270}     # which way a thing with its back to it is turned
OFF_WALL = 0.02
BOARD_THICK, OFF_GLASS, TINY = 0.02, 0.03, 1e-6
DEEPEST_WINDOW = 0.9                     # metres from the wall's inner face to the glass: further, it is in another wall
UNIT = {'x': (1, 0, 0), 'y': (0, 1, 0)}
HALF = math.sqrt(0.5)
FLAT_SLAB, FLAT_WALL = [0, HALF, 0, HALF], [-HALF, 0, 0, HALF]
SILL = 0.05                              # metres the outer door and its frame are above the step
WALL_TURN = {'south': 0, 'east': 90, 'north': 180, 'west': 270}


def upright(facing):
    return [0, 0, round(math.sin(math.radians(facing) / 2), 8), round(math.cos(math.radians(facing) / 2), 8)]


def starts(low, length, piece, overlap=0):
    """Where to put pieces of one size, evenly, so that they cover the length and share at least the overlap."""
    count = max(1, math.ceil((length - overlap) / (piece - overlap)))
    if count == 1:
        return [low + (length - piece) / 2]
    return [low + i * (length - piece) / (count - 1) for i in range(count)]


def turn_of(x, y, z):
    """The rotation that lays a model's axes along these three."""
    m = [[x[i], y[i], z[i]] for i in range(3)]
    w = math.sqrt(max(0.0, 1 + m[0][0] + m[1][1] + m[2][2])) / 2
    if w > TINY:
        return [round(v, 8) for v in ((m[2][1] - m[1][2]) / (4 * w), (m[0][2] - m[2][0]) / (4 * w), (m[1][0] - m[0][1]) / (4 * w), w)]
    # Half a turn: the axis is what the turn leaves in place.
    axis = next(a for a in ([m[i][j] + (i == j) for i in range(3)] for j in range(3)) if math.hypot(*a) > TINY)
    return [round(v / math.hypot(*axis), 8) for v in axis] + [0]


class Hole:
    """A part of a wall left open: from start to end along it, from low to high above the floor."""

    def __init__(self, start, end, low, high):
        self.start, self.end, self.low, self.high = start, end, low, high


def doorway(middle):
    return Hole(middle - DOOR_WIDE / 2, middle + DOOR_WIDE / 2, 0, DOOR_HIGH)


class Rooms:
    def __init__(self, name):
        self.path = os.path.join(FOLDER, name + '.json')
        with open(self.path) as f:
            self.interior = json.load(f)
        self.items = [i for i in self.interior['items'] if i.get('outside')]
        self.ceiling, self.floors, self.boxes = None, 0, {}

    def place(self, x, y, z):
        return [round(o + v, 4) for o, v in zip(self.interior['origin'], (x, y, z))]

    def add(self, model, x, y, z, rotation, stretch=None):
        item = {'model': model, 'position': self.place(x, y, z), 'rotation': rotation}
        if stretch:
            item['stretch'] = [round(v, 5) for v in stretch]
        self.items.append(item)

    def put(self, model, x, y, z=0, facing=0):
        self.add(model, x, y, z, upright(facing))

    def against(self, side, wall, along, model, z=0, backwards=False):
        """Put a model with its back to a wall. side: which side of the room the wall is on; wall: the coordinate of its face;
        along: where on it. backwards: for a model that is made with its front to the north."""
        facing = BACK_TO[side] + 180 * backwards
        turn, (low, high) = math.radians(facing), self.box_of(model)
        corners = [(x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn))
                   for x, y in itertools.product((low[0], high[0]), (low[1], high[1]))]
        axis, last = (1 if side in ('north', 'south') else 0), (max if side in ('north', 'east') else min)
        place = [along, along]
        place[axis] = wall - last(corner[axis] for corner in corners) - OFF_WALL * (1 if last is max else -1)
        self.put(model, *place, z, facing)

    def box_of(self, model):
        if not self.boxes:
            with open(os.path.join(os.environ['VI_MAPDUMP'], 'levels.models.tsv')) as lines:
                next(lines)
                for line in lines:
                    name, *_, x0, y0, z0, x1, y1, z1 = line.split('\t', 11)[:11]
                    self.boxes.setdefault(name, [[float(v) for v in end] for end in ((x0, y0, z0), (x1, y1, z1))])
        if model not in self.boxes:
            raise ValueError('there is no model %s' % model)
        return self.boxes[model]

    def light(self, x, y):
        self.put(LIGHT, x, y, self.ceiling - 0.01)

    def floor(self, kind, x0, x1, y0, y1):
        """Cover a part of the floor, wall to wall, with 'wood', 'carpet' or 'tiles'."""
        x0, y0, wide, long = x0 - UNDER_WALL, y0 - UNDER_WALL, x1 - x0 + 2 * UNDER_WALL, y1 - y0 + 2 * UNDER_WALL
        fitting = [(model, middle, size, turned) for model, middle, size in FLOORS[kind] for turned in (False, True)
                   if size[turned] <= wide and size[not turned] <= long]
        if not fitting:
            raise ValueError('no piece of %s is as small as %.2f x %.2f' % (kind, wide, long))
        model, (off_x, off_y), size, turned = fitting[0]
        if turned:
            off_x, off_y = -off_y, off_x
        for x, y in itertools.product(starts(x0, wide, size[turned], FLOOR_OVERLAP), starts(y0, long, size[not turned], FLOOR_OVERLAP)):
            self.floors += 1
            self.put(model, x + size[turned] / 2 - off_x, y + size[not turned] / 2 - off_y, FLOOR_LIFT * self.floors, 90 * turned)

    def panel(self, along, start, end, at, low, high, hanging=False):
        """A plastered wall from low to high. Its bare end goes on above that, or below it for one that hangs from high."""
        middle, tall = (start + end) / 2, (high - low) / PLASTERED + OVER
        x, y = (middle, at) if along == 'x' else (at, middle)
        stretch = ((end - start) / WALL_LONG, 1, tall / WALL_HIGH)
        if hanging:
            self.add(WALL, x, y, high, turn_of([-v for v in UNIT[along]], UNIT['y' if along == 'x' else 'x'], (0, 0, -1)), stretch)
            return
        self.add(WALL, x, y, low, upright(0 if along == 'x' else 90), stretch)

    def pierced(self, along, start, end, at, holes):
        """A wall along 'x' or 'y' from floor to ceiling, its middle at the other coordinate, with holes in it."""
        for hole in sorted(holes, key=lambda hole: hole.start):
            if hole.start < start - TINY or hole.end > end + TINY or hole.high > self.ceiling:
                raise ValueError('a hole from %.2f to %.2f does not fit the wall from %.2f to %.2f' % (hole.start, hole.end, start, end))
            if hole.start > start + TINY:
                self.panel(along, start, hole.start, at, 0, self.ceiling)
            self.panel(along, hole.start, hole.end, at, hole.high, self.ceiling)
            if hole.low > 0:
                self.panel(along, hole.start, hole.end, at, 0, hole.low, hanging=True)
            start = hole.end
        if start < end - TINY:
            self.panel(along, start, end, at, 0, self.ceiling)

    def wall(self, along, start, end, at, doors=(), frames=True):
        """A wall along 'x' or 'y', its middle at the other coordinate, with doorways round the given places."""
        self.pierced(along, start, end, at, [doorway(middle) for middle in doors])
        for middle in doors if frames else ():
            self.put(FRAME, *((middle, at) if along == 'x' else (at, middle)), facing=0 if along == 'x' else 90)

    def lining(self, along, hole, inner, glass):
        """Boards round a window, from the inner face of the wall to just before the glass."""
        depth = (abs(glass - inner) - OFF_GLASS) / WALL_LONG
        middle = (inner + glass - math.copysign(OFF_GLASS, glass - inner)) / 2
        across, up, half = UNIT[along], (0, 0, 1), BOARD_THICK / 2

        def board(side, z, long_way, flat_way, length):
            # Its depth lies along the model's length; its bare end runs on into the wall.
            x_way = [a * b - c * d for a, b, c, d in ((flat_way[1], long_way[2], flat_way[2], long_way[1]),
                     (flat_way[2], long_way[0], flat_way[0], long_way[2]), (flat_way[0], long_way[1], flat_way[1], long_way[0]))]
            x, y = (side, middle) if along == 'x' else (middle, side)
            self.add(WALL, x, y, z, turn_of(x_way, flat_way, long_way), (depth, BOARD_THICK / WALL_THICK, length / PLASTERED / WALL_HIGH))

        for side in (hole.start + half, hole.end - half):
            board(side, hole.low, up, across, hole.high - hole.low)
        for z in (hole.low + half, hole.high - half):
            board(hole.start, z, across, up, hole.end - hole.start)

    def shell(self, x0, x1, y0, y1, ceiling):
        """Outer walls round the space, open at the outer doors and windows, with a floor to stand on and a ceiling."""
        self.ceiling = ceiling
        self.interior['rooms'] = [{'low': self.place(x0, y0, 0), 'high': self.place(x1, y1, ceiling)}]
        half, kept = WALL_THICK / 2, []
        faces = {'north': ('x', x0, x1, y1), 'south': ('x', x0, x1, y0), 'west': ('y', y0, y1, x0), 'east': ('y', y0, y1, x1)}
        for side, (along, start, end, inner) in faces.items():
            holes = []
            for opening in sorted((o for o in self.interior['openings'] if o['side'] == side), key=lambda o: bool(o.get('window'))):
                low, high = ([v - o for v, o in zip(opening[end_of], self.interior['origin'])] for end_of in ('low', 'high'))
                axis = 'xy'.index(along)
                if not opening.get('window'):
                    middle = (low[axis] + high[axis]) / 2
                    holes.append(doorway(middle))
                    glass = low[1 - axis]
                    self.put(FRAME, *((middle, glass) if along == 'x' else (glass, middle)), SILL, WALL_TURN[side])
                    kept.append(opening)
                    continue
                hole = Hole(low[axis], high[axis], low[2], high[2])
                outwards = (low[1 - axis] - inner) * (1 if side in ('north', 'east') else -1)
                if not OFF_GLASS < outwards < DEEPEST_WINDOW or hole.start < start or hole.end > end or hole.low < 0 or hole.high > ceiling - OVER or any(
                        hole.start < other.end and other.start < hole.end for other in holes):
                    continue
                holes.append(hole)
                self.lining(along, hole, inner, low[1 - axis])
                kept.append(opening)
            corner = 2 * half if along == 'x' else 0
            self.pierced(along, start - corner, end + corner, inner + (half if side in ('north', 'east') else -half), holes)
        self.interior['openings'] = [opening for opening in self.interior['openings'] if opening in kept]
        low_x, low_y, wide, long = x0 - half, y0 - half, x1 - x0 + 2 * half, y1 - y0 + 2 * half
        depth = -SLAB_THICK / 2 - UNDER_FLOOR
        for number, (x, y) in enumerate(itertools.product(starts(low_x, wide, SLAB_LONG), starts(low_y, long, SLAB_WIDE))):
            self.add(SLAB, x, y + SLAB_WIDE / 2, depth - UNDER_FLOOR * number, FLAT_SLAB)      # each a little lower: they overlap
        first = long * (1 - LAST_SHEET)
        for start, length, lift in ((low_y, first, SHEET_LIFT), (low_y + first, long - first, 0)):
            self.add(WALL, low_x + wide / 2, start, ceiling + half + lift, FLAT_WALL,
                     (wide / WALL_LONG, 1, length / PLASTERED / WALL_HIGH))

    def save(self):
        self.interior['items'] = self.items
        self.interior.pop('tested', None)                # whoever walked through it saw something else
        with open(self.path, 'w') as out:
            out.write(interior_files.text_of(self.interior))
        print('%s: %d items' % (self.path, len(self.items)))
