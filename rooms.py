"""Make an interior's rooms and furniture from a script, instead of by hand in the Spooner.

    from rooms import Rooms
    house = Rooms('ID')                                  # interiors/ID.json, as start_interior.py wrote it
    house.paper('tiles', 1, 3, 1, 4)                     # what is on the walls round x 1 to 3 and y 1 to 4: one of WALLPAPERS
    house.shell(-4, 3, -2.7, 4, ceiling=2.6)             # outer walls round x -4 to 3 and y -2.7 to 4, floor, ceiling
    house.floor('wood', -4, 3, -2.7, 4)
    house.wall('x', -4, 3, at=1, doors=[-2])             # along x, from -4 to 3, at y 1, with a doorway at x -2
    house.against('north', 4, 1.5, 'prop_am_sofa_11a_3s')     # its back to the wall whose face is at y 4, at x 1.5
    house.put('prop_am_table_coffee_01a', 1.5, 2.2, facing=90)
    house.save()

Metres from the interior's origin, its floor at 0, x and y along the building's walls. The outer doors stay as they are, and
shell keeps every window of the building that is in one of its walls. An inner wall must not end in a window.
With shell(..., storeys=2) there is a floor above, STOREY metres up. Everything goes into the storey that was named last:
    house.stairs(x, y, 'north')                          # the floor above, a hole in it, and stairs up to x, y, going north
    house.storey(1)                                      # from here on upstairs, again with its floor at 0
A large building has a hall beyond the first room, high and with a pointed ceiling when it has a ridge:
    house.way('west', middle=0, width=3, high=2.8)       # before shell: an open way through that wall
    house.shell(-6, 2.7, -6, 6, ceiling=3.2)
    house.hall('west', -3.7, 3.7, length=27, eaves=6, ridge=8)       # its floor from -3.7 to 3.7 across, 27 metres on
A building can have rooms that are not joined, each with an outer door, as a motel has: after the shell of the first,
    house.room(3, 8, -2.7, 4, ceiling=2.6)               # its walls must be 0.43 metres from the next room's
A tall one can have a lift and fire stairs, with rooms on several floors: lifts.py and stairwell.py.
A floor of any shape, whose walls the script makes itself, one above the other as near as 2.6 metres:
    house.floor_at(6.05, [(-5, 5, 0, 2), (-5, 0, 2, 8)], ceiling=2.35)       # what it covers: x0, x1, y0, y1 of each part, side by side
    house.outer_wall('north', -5, 0, 8)                  # the wall whose face is at y 8, from x -5 to 0, with the building's windows
    house.wall('x', -5, 5, at=2.1, doors=[-3], leaves=True)      # with doors that can be opened
Name the papers before the walls. Walls without one get PLAIN. A wall between two rooms has a paper on each side.
facing: degrees counterclockwise from how the model is made, which for nearly all is with the front to the south.
"""
import itertools
import json
import math
import os

import interior_files
import settings

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interiors')
WALL, WALL_LONG, WALL_THICK, WALL_HIGH = 'prefab_am_wall_partition_04c', 6.0, 0.212, 3.6
PLASTERED = 0.8835                       # share of its height; bare studs above, which must not be seen
# What walls can look like: walls of the game's own rooms, whose look they get.
WALLPAPERS = {
    'plain': 'int_con_1_gfa_bed_walls_04',
    'living': 'int_brm_2_wall',
    'kitchen': 'int_con_1_gfa_living_wall_05',
    'bedroom': 'int_hse_8_gfa_bed_2_wall_001',
    'hall': 'int_brm_3_cor_wall',
    'tiles': 'int_con_3b_bathroom_tiles_1',
}
FLOORING = {'house': 'int_hse_5_gfa_bed_1_floor_1'}     # what the floor of floor_at looks like by itself: models, as above
PLAIN, CEILING_PAPER = 'plain', 'int_hse_1_gfa_bedroom_1_ceiling'
LONGEST_CEILING = 19.0                   # and of one sheet of a ceiling
LONGEST_PAPERED = 9.0                    # metres of one piece of wall: a paper cannot be laid on much more
SLAB, SLAB_THICK, SLAB_WIDE, SLAB_LONG = 'prefab_sqr_concretewall_square', 0.308, 4.258, 4.101
FRAME, DOOR_WIDE, DOOR_HIGH = 'mint_doorframe_1m1_01a', 1.22, 2.26
LEAF, LEAF_HINGE = 'mint_door_28a_1m1_xx_b', 0.55        # an inner door, and metres from the middle of its frame to its hinge
FLOORS = {                               # kind: [(model, the middle of it from its origin, its size)], larger ones first
    'wood': [('int_man_7_roomtv_floor_wood_01', (0, 0), (8.28, 3.954)), ('int_brm_3_ba_floor_wood', (0, 0), (5.174, 4.2))],
    'carpet': [('int_pot1b_floor_carpet', (0, 0), (9.668, 4.23)), ('int_con_1_gfa_bed_floor_carpet', (0, 0), (4.05, 2.55))],
    'tiles': [('int_hse_2_gfa_bathroom_floor', (0.3375, 0), (3.075, 2.25)),
              ('int_con_1_gfa_bathroom_floor_1', (0, 0), (1.95, 2.474))],
}
MADE_TO_SIZE = {                         # kind: (model, its size); without collision of their own, and with their middle at their origin
    'carpet': ('int_con_1_gfa_bed_floor_carpet', (4.05, 2.55)),
    'tiles': ('int_con_3b_bathroom_floor_1', (2.25, 1.95)),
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
STAIRS, STOREY = 'prefab_am_int_stairs_02', 3.31      # its origin is the middle of the top step's far edge; metres it climbs
STAIRS_LONG, STAIRS_HALF, STAIRS_END = 3.36, 0.6, 0.06   # metres of its hole: back from the origin, to each side, and ahead
UP = {'east': 0, 'north': 90, 'west': 180, 'south': 270}  # how it is turned; as made it climbs east
THIN = 0.1                               # metres of a floor or a ceiling between two rooms one above the other
UNDER_UPPER_FLOOR = 0.01                 # metres the sheets of an upper floor are below what covers them
BETWEEN = STOREY - WALL_THICK - 0.03     # the ceiling of a storey with another above
PARAPET_HIGH, PARAPET_THICK = 1.0, 0.08
LEAST_PIECE, BESIDE = 0.05, 0.05         # metres: the shortest piece of wall; how far off a wall its room is looked up
THRESHOLD = 0.08                         # metres beyond the glass that the boards round a way to a balcony reach
BALCONY_FRAME, BALCONY_DOOR_WIDE, BALCONY_HINGE = 'mint_doorframe_1m65_01a', 1.77, 0.825       # its middle to the hinge of each leaf
BALCONY_LEAVES = 'prop_am_door_com_06a_nrrw_l', 'prop_am_door_com_06a_nrrw_r'
CASING, CASING_WIDE, CASING_THICK, CASING_HIGH = 'mint_doorframe_2m6_01a', 2.72, 0.066, 2.261      # what window frames are made of
CASING_BEFORE, CASING_BEHIND = 0.015, 0.06               # metres it stands before the wall, and goes into it at the sides: its door must clear it
BALCONY_BELOW = 0.12                     # the same, below the floor and above the frame
BALCONY_DEEP = 0.25                      # metres before and behind the glass in which the building's own panes are taken away
BOARD_THICK, OFF_GLASS, TINY = 0.02, 0.03, 1e-6
LONGEST_SHEET = 18.0                     # metres of one sheet of a ceiling: its paper cannot be laid on more
OVER_EAVES = 0.5                         # metres of a pointed ceiling that still count as in the room
THROUGH = 2 * WALL_THICK                 # metres between two rooms: each has a wall of its own, or it would vanish with the other
BESIDE_LEAF = 0.03                       # metres left free beside a pair of doors
OPPOSITE = {'west': 'east', 'east': 'west', 'north': 'south', 'south': 'north'}
DEEPEST_WINDOW = 0.9                     # metres from the wall's inner face to the glass: further, it is in another wall
UNIT = {'x': (1, 0, 0), 'y': (0, 1, 0)}
HALF = math.sqrt(0.5)
FLAT_SLAB = [0, HALF, 0, HALF]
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


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def around(x0, x1, y0, y1, hole):
    """The rectangles [(x0, x1, y0, y1)] of a rectangle that a hole leaves: the whole sides first, then what is before and behind."""
    a, b, c, d = max(x0, hole[0]), min(x1, hole[1]), max(y0, hole[2]), min(y1, hole[3])
    if a >= b or c >= d:
        return [(x0, x1, y0, y1)]
    parts = [(x0, a, y0, y1), (b, x1, y0, y1), (a, b, y0, c), (a, b, d, y1)]
    return [part for part in parts if part[1] - part[0] > TINY and part[3] - part[2] > TINY]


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
        self.candidates = [opening for opening in self.interior['openings'] if 'to' not in opening]       # the rest is made anew
        self.ways, self.sill = {}, SILL
        self.room_number = 0                             # of the room that is being made
        self.lifts = []                                  # as lifts.py adds them
        self.paper_shift = 0                             # as floor_at has it
        self.has_balcony = False                         # as outer_wall has it
        self.over_another = False                        # whether bare ends of walls must go down, not up
        self.papered = []                                # (storey's height, x0, x1, y0, y1, paper), the last one counts
        self.base, self.space, self.top_ceiling, self.storeys, self.holes = 0, None, None, 1, {}

    def hang_doors(self, sill):
        """Hang the outer doors, with their frames, this many metres above the step: lower than SILL where the old doorway is low. Before shell."""
        self.sill = sill
        for item in self.items:
            if item.get('door'):
                item['position'][2] = self.place(0, 0, sill)[2]

    def place(self, x, y, z):
        return [round(o + v, 4) for o, v in zip(self.interior['origin'], (x, y, z))]

    def paper(self, name, x0, x1, y0, y1):
        """What the walls round a part of this storey look like from there: one of WALLPAPERS."""
        if name not in WALLPAPERS:
            raise ValueError('no wallpaper %s: there are %s' % (name, ', '.join(WALLPAPERS)))
        self.papered.append((self.base, x0, x1, y0, y1, name))

    def paper_at(self, x, y):
        for base, x0, x1, y0, y1, name in reversed(self.papered):
            if base == self.base and x0 <= x <= x1 and y0 <= y <= y1:
                return name
        return PLAIN

    def add(self, model, x, y, z, rotation, stretch=None, paper=None):
        item = {'model': model, 'position': self.place(x, y, z + self.base), 'rotation': rotation}
        if paper:
            item['paper'] = paper
        if paper and self.paper_shift:
            item['paper_at'] = self.place(x, y, z + self.base - self.paper_shift)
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
            settings.load()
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

    def storey(self, number):
        """Everything from here on goes into this storey; 0 is the ground."""
        if not 0 <= number < self.storeys:
            raise ValueError('the shell has %d storeys' % self.storeys)
        self.base, self.floors = STOREY * number, 0
        self.ceiling = self.top_ceiling if number == self.storeys - 1 else BETWEEN

    def floor(self, kind, x0, x1, y0, y1):
        """Cover a part of the floor, wall to wall, with 'wood', 'carpet' or 'tiles'; not the hole of the stairs."""
        x0, x1, y0, y1 = x0 - UNDER_WALL, x1 + UNDER_WALL, y0 - UNDER_WALL, y1 + UNDER_WALL
        hole = self.holes.get(round(self.base / STOREY))
        for part in around(x0, x1, y0, y1, hole) if hole else [(x0, x1, y0, y1)]:
            self.cover(kind, *part)

    def cover(self, kind, x0, x1, y0, y1):
        wide, long = x1 - x0, y1 - y0
        fitting = [(model, middle, size, turned) for model, middle, size in FLOORS[kind] for turned in (False, True)
                   if size[turned] <= wide and size[not turned] <= long]
        if not fitting:
            self.fit(kind, x0, x1, y0, y1)
            return
        model, (off_x, off_y), size, turned = fitting[0]
        if turned:
            off_x, off_y = -off_y, off_x
        for x, y in itertools.product(starts(x0, wide, size[turned], FLOOR_OVERLAP), starts(y0, long, size[not turned], FLOOR_OVERLAP)):
            self.floors += 1
            self.put(model, x + size[turned] / 2 - off_x, y + size[not turned] / 2 - off_y, FLOOR_LIFT * self.floors, 90 * turned)

    def fit(self, kind, x0, x1, y0, y1):
        """Cover a part that every piece is too large for with one made to its size."""
        if kind not in MADE_TO_SIZE:
            raise ValueError('no piece of %s fits %.2f x %.2f metres, the edges under the walls included: they are %s. It cannot be made to size' % (
                kind, x1 - x0, y1 - y0, ' and '.join('%.2f x %.2f' % size for _, _, size in FLOORS[kind])))
        model, size = MADE_TO_SIZE[kind]
        self.floors += 1
        self.add(model, (x0 + x1) / 2, (y0 + y1) / 2, FLOOR_LIFT * self.floors, upright(0), ((x1 - x0) / size[0], (y1 - y0) / size[1], 1))

    def sheets(self, x0, x1, start, end, z, thin=1, paper=CEILING_PAPER):
        """Plaster lying flat from start to end along y, its top and bottom half a wall from z, or that share of it. Its bare end is over a last short
        sheet, whose own goes on a little beyond the end: into a wall."""
        if x1 - x0 > LONGEST_SHEET:
            middle = (x0 + x1) / 2
            self.sheets(x0, middle, start, end, z, thin, paper)
            self.sheets(middle, x1, start, end, z, thin, paper)
            return
        way = math.copysign(1, end - start)
        first = way * min(abs(end - start) * (1 - LAST_SHEET), LONGEST_CEILING)
        for at, length, lift in ((start, abs(first), SHEET_LIFT), (start + first, abs(end - start - first), 0)):
            across, along = (way, 0, 0), (0, way, 0)
            self.add(WALL, (x0 + x1) / 2, at, z + lift, turn_of(across, cross(along, across), along),
                     ((x1 - x0) / WALL_LONG, thin, length / PLASTERED / WALL_HIGH), paper)

    def slope(self, along, start, end, foot, ridge, low, high):
        """One side of a pointed ceiling from start to end, up from a height at one coordinate to another at the ridge's. Its bare
        end goes on above the other side."""
        count = math.ceil((end - start) / LONGEST_PAPERED)
        length, way = math.hypot(ridge - foot, high - low), math.copysign(1, ridge - foot)
        rise, across = (high - low) / length, abs(ridge - foot) / length
        up_along = (0, way * across, rise) if along == 'x' else (way * across, 0, rise)
        right = tuple(way * v for v in UNIT[along]) if along == 'x' else tuple(-way * v for v in UNIT[along])
        outwards = cross(up_along, right)
        half = WALL_THICK / 2 * math.copysign(1, outwards[2])
        for i in range(count):
            middle = start + (end - start) * (i + 0.5) / count
            x, y = (middle, foot) if along == 'x' else (foot, middle)
            self.add(WALL, x + outwards[0] * half, y + outwards[1] * half, low + outwards[2] * half, turn_of(right, outwards, up_along),
                     ((end - start) / count / WALL_LONG, 1, length / PLASTERED / WALL_HIGH), CEILING_PAPER)

    def ground(self, x0, x1, y0, y1):
        """What one stands on. Where slabs are too large it is sheets, as upstairs: a slab would reach into a room or a shaft beside this one."""
        if x1 - x0 < SLAB_LONG or y1 - y0 < SLAB_WIDE:
            self.sheets(x0, x1, y0, y1, -WALL_THICK / 2 - UNDER_UPPER_FLOOR - SHEET_LIFT)
            return
        depth = -SLAB_THICK / 2 - UNDER_FLOOR
        for number, (x, y) in enumerate(itertools.product(starts(x0, x1 - x0, SLAB_LONG), starts(y0, y1 - y0, SLAB_WIDE))):
            self.add(SLAB, x, y + SLAB_WIDE / 2, depth - UNDER_FLOOR * (number % 16), FLAT_SLAB)      # each a little lower: they overlap

    def way(self, side, middle, width, high):
        """An open way through that wall of the next room that is made, to a hall behind it."""
        self.ways[side] = Hole(middle - width / 2, middle + width / 2, 0, high)

    def room(self, x0, x1, y0, y1, ceiling, deepest=DEEPEST_WINDOW):
        """A further room by itself, with the outer doors and windows that are in its walls."""
        openings = self.room_at(0, x0, x1, y0, y1, ceiling, deepest)
        if all(opening.get('window') for opening in openings):
            raise ValueError('there is no outer door in the walls of the room from %.2f, %.2f to %.2f, %.2f' % (x0, y0, x1, y1))

    def room_at(self, height, x0, x1, y0, y1, ceiling, deepest=DEEPEST_WINDOW):
        """A further room, its floor so many metres above the interior's, with the windows that are in its walls. Gives its openings.
        Everything from here on goes into it. One without an outer door needs a lift (lifts.py)."""
        self.room_number, half = len(self.interior['rooms']), WALL_THICK / 2
        self.base, self.floors = height, 0
        self.space, self.ceiling = (x0, x1, y0, y1), ceiling
        self.interior['rooms'].append({'low': self.place(x0, y0, height), 'high': self.place(x1, y1, height + ceiling)})
        openings = [{**opening, 'room': self.room_number} for opening in self.outer_walls({}, deepest)]
        self.ways = {}
        self.interior['openings'] += openings
        self.sheets(x0 - half, x1 + half, y0 - half, y1 + half, ceiling + half)
        self.ground(x0 - half, x1 + half, y0 - half, y1 + half)
        return openings

    def floor_at(self, height, parts, ceiling, flooring='house', paper_shift=0):
        """A further room, its floor so many metres above the interior's, of parts that lie side by side: x0, x1, y0, y1 of each. It has
        a floor and a ceiling, both thin; its walls are the script's. Everything from here on goes into it. paper_shift: metres it is above
        a floor of the same shape: what they have alike is made once."""
        self.room_number, self.base, self.floors, self.paper_shift = len(self.interior['rooms']), height, 0, paper_shift
        self.space, self.ceiling, self.over_another = tuple(pick(part[k] for part in parts) for k, pick in enumerate((min, max, min, max))), ceiling, True
        x0, x1, y0, y1 = self.space
        self.interior['rooms'].append({'low': self.place(x0, y0, height), 'high': self.place(x1, y1, height + ceiling), 'boxes': [
            {'low': self.place(a, c, height), 'high': self.place(b, d, height + ceiling)} for a, b, c, d in parts]})
        for part in parts:
            self.sheets(*part, -THIN / 2 - UNDER_UPPER_FLOOR - SHEET_LIFT, THIN / WALL_THICK, FLOORING[flooring])
            self.sheets(*part, ceiling + THIN / 2, THIN / WALL_THICK)

    def hall(self, side, start, end, length, eaves, ridge=None, deepest=DEEPEST_WINDOW):
        """A further room, through the way in a side of the last one: from start to end along that wall, and length metres on. Its
        ceiling is flat at the eaves' height, or rises from there to a ridge."""
        x0, x1, y0, y1 = self.space
        face, onwards = {'west': (x0, -1), 'east': (x1, 1), 'south': (y0, -1), 'north': (y1, 1)}[side]
        near, plane = face + onwards * THROUGH, face + onwards * WALL_THICK
        low, high = sorted((near, near + onwards * length))
        hole, before, self.room_number = self.ways[side], self.room_number, len(self.interior['rooms'])
        lengthwise = 'x' if side in ('west', 'east') else 'y'
        self.space = (low, high, start, end) if lengthwise == 'x' else (start, end, low, high)
        x0, x1, y0, y1 = self.space
        self.interior['rooms'].append({'low': self.place(x0, y0, 0), 'high': self.place(x1, y1, eaves + (OVER_EAVES if ridge else 0))})
        ends = [(plane, hole.start), (plane, hole.end)] if lengthwise == 'x' else [(hole.start, plane), (hole.end, plane)]
        self.interior['openings'].append({'room': before, 'to': self.room_number, 'side': side,
                                          'low': self.place(*ends[0], 0), 'high': self.place(*ends[1], hole.high)})
        self.ways = {OPPOSITE[side]: hole, **{other: way for other, way in self.ways.items() if other != side}}
        top = ridge or eaves
        heights = {wall: eaves if (wall in ('north', 'south')) == (lengthwise == 'x') else top for wall in OPPOSITE}
        self.interior['openings'] += [{**opening, 'room': self.room_number} for opening in self.outer_walls(heights, deepest)]
        self.ways, self.ceiling, self.floors = {}, top, 0
        half = WALL_THICK / 2
        self.frame_of_way(lengthwise, hole, face, near)
        self.ground(x0 - THROUGH, x1 + THROUGH, y0 - half, y1 + half)
        if ridge is None:
            self.sheets(x0 - half, x1 + half, y0 - half, y1 + half, eaves + half)
            return
        middle = (start + end) / 2
        for foot in (start, end):
            self.slope(lengthwise, low - half, high + half, foot, middle, eaves, ridge)

    def frame_of_way(self, lengthwise, hole, face, near):
        """Boards at the sides and the top of a way, over the edges of the walls that it goes through."""
        beyond = near + math.copysign(OFF_GLASS, near - face)
        self.lining('y' if lengthwise == 'x' else 'x', hole, face, beyond, sill=False)

    def stairs(self, x, y, up):
        """The floor of the storey above, and stairs to it: they end at x, y, going up to the 'north', 'east', 'south' or 'west'."""
        number, half = round(self.base / STOREY) + 1, WALL_THICK / 2
        if number >= self.storeys:
            raise ValueError('there is no storey above')
        turn = math.radians(UP[up])
        ahead, aside = (round(math.cos(turn)), round(math.sin(turn))), (-round(math.sin(turn)), round(math.cos(turn)))
        corners = [(x + ahead[0] * a + aside[0] * b, y + ahead[1] * a + aside[1] * b)
                   for a in (-STAIRS_LONG, STAIRS_END) for b in (-STAIRS_HALF, STAIRS_HALF)]
        hole = (min(c[0] for c in corners), max(c[0] for c in corners), min(c[1] for c in corners), max(c[1] for c in corners))
        x0, x1, y0, y1 = self.space
        if hole[0] < x0 or hole[1] > x1 or hole[2] < y0 or hole[3] > y1:
            raise ValueError('the stairs do not fit in the shell: their hole is x %.2f to %.2f, y %.2f to %.2f' % hole)
        self.storey(number)
        self.holes[number] = hole
        for part in around(x0 - half, x1 + half, y0 - half, y1 + half, hole):
            start, end = part[2:]
            if abs(end - hole[2]) < TINY:
                start, end = end, start                  # the bare end belongs in the wall, not in the hole
            self.sheets(part[0], part[1], start, end, -half - UNDER_UPPER_FLOOR - SHEET_LIFT)
        self.put(STAIRS, x, y, 0, UP[up])
        self.parapets(hole, up)
        self.storey(number - 1)

    def parapets(self, hole, up):
        """Low walls round the hole of the stairs, but where one steps off them and where there is a wall already."""
        x0, x1, y0, y1 = self.space
        half, thin = PARAPET_THICK / 2, PARAPET_THICK / WALL_THICK
        edges = {'west': ('y', hole[2], hole[3], hole[0] - half, hole[0] - x0), 'east': ('y', hole[2], hole[3], hole[1] + half, x1 - hole[1]),
                 'south': ('x', hole[0], hole[1], hole[2] - half, hole[2] - y0), 'north': ('x', hole[0], hole[1], hole[3] + half, y1 - hole[3])}
        for side, (along, start, end, at, beside) in edges.items():
            if side != up and beside > PARAPET_THICK:
                self.panel(along, start - PARAPET_THICK, end + PARAPET_THICK, at, 0, PARAPET_HIGH, hanging=True, thin=thin)

    def panel(self, along, start, end, at, low, high, hanging=False, thin=1):
        """A plastered wall from low to high, papered as the rooms on its two sides are."""
        cuts = {start, end}
        for base, x0, x1, y0, y1, _ in self.papered:
            across = (y0, y1) if along == 'x' else (x0, x1)
            if base == self.base and across[0] - WALL_THICK < at < across[1] + WALL_THICK:
                cuts.update(cut for cut in ((x0, x1) if along == 'x' else (y0, y1)) if start + LEAST_PIECE < cut < end - LEAST_PIECE)
        cuts = sorted(cuts)
        for a, b in zip(cuts, cuts[1:]):
            count = math.ceil((b - a) / LONGEST_PAPERED)
            for i in range(count):
                self.papered_panel(along, a + (b - a) * i / count, a + (b - a) * (i + 1) / count, at, low, high, hanging, thin)

    def papered_panel(self, along, start, end, at, low, high, hanging, thin):
        """One piece, or two back to back when its sides differ."""
        middle, half = (start + end) / 2, WALL_THICK * thin / 2
        papers = [self.paper_at(*((middle, at + side) if along == 'x' else (at + side, middle))) for side in (-half - BESIDE, half + BESIDE)]
        if self.space and not self.inside(along, at - half - BESIDE):
            papers[0] = papers[1]
        if self.space and not self.inside(along, at + half + BESIDE):
            papers[1] = papers[0]
        if papers[0] == papers[1]:
            self.piece(along, start, end, at, low, high, hanging, thin, papers[0])
            return
        for side, paper in zip((-1, 1), papers):
            self.piece(along, start, end, at + side * half / 2, low, high, hanging, thin / 2, paper)

    def inside(self, along, at):
        low, high = self.space[2:] if along == 'x' else self.space[:2]
        return low < at < high

    def piece(self, along, start, end, at, low, high, hanging, thin, paper):
        """Its bare end goes on above high, or below low for one that hangs."""
        middle, tall = (start + end) / 2, (high - low) / PLASTERED + OVER
        x, y = (middle, at) if along == 'x' else (at, middle)
        stretch = ((end - start) / WALL_LONG, thin, tall / WALL_HIGH)
        if hanging:
            self.add(WALL, x, y, high, turn_of([-v for v in UNIT[along]], UNIT['y' if along == 'x' else 'x'], (0, 0, -1)), stretch, WALLPAPERS[paper])
            return
        self.add(WALL, x, y, low, upright(0 if along == 'x' else 90), stretch, WALLPAPERS[paper])

    def whole(self, along, start, end, at):
        """A wall from floor to ceiling. With a storey above, its bare end goes into the ground: it would come up through that floor."""
        if self.ceiling == BETWEEN or self.over_another:
            self.panel(along, start, end, at, 0, self.ceiling + OVER, hanging=True)
            return
        self.panel(along, start, end, at, 0, self.ceiling)

    def pierced(self, along, start, end, at, holes):
        """A wall along 'x' or 'y' from floor to ceiling, its middle at the other coordinate, with holes in it."""
        first = start
        lintel = holes[0].high if self.over_another and len(holes) > 1 else 0
        if lintel and all(hole.high == lintel and not hole.low for hole in holes):      # one piece over all of them
            for hole in sorted(holes, key=lambda hole: hole.start):
                if hole.start > start + TINY:
                    self.panel(along, start, hole.start, at, 0, lintel, hanging=True)
                start = hole.end
            if start < end - TINY:
                self.panel(along, start, end, at, 0, lintel, hanging=True)
            self.panel(along, first, end, at, lintel, self.ceiling)
            return
        for hole in sorted(holes, key=lambda hole: hole.start):
            if hole.start < start - TINY or hole.end > end + TINY or hole.high > self.ceiling:
                raise ValueError('a hole from %.2f to %.2f does not fit the wall from %.2f to %.2f' % (hole.start, hole.end, start, end))
            if hole.start > start + TINY:
                self.whole(along, start, hole.start, at)
            self.panel(along, hole.start, hole.end, at, hole.high, self.ceiling)
            if hole.low > 0:
                self.panel(along, hole.start, hole.end, at, 0, hole.low, hanging=True)
            start = hole.end
        if start < end - TINY:
            self.whole(along, start, end, at)

    def wall(self, along, start, end, at, doors=(), frames=True, leaves=False):
        """A wall along 'x' or 'y', its middle at the other coordinate, with doorways round the given places, and those of a lift that
        stops at one of its sides. leaves: with doors in them, that open both ways."""
        half = WALL_THICK / 2
        sides = (('north', at - half), ('south', at + half)) if along == 'x' else (('east', at - half), ('west', at + half))
        self.pierced(along, start, end, at, [*(doorway(middle) for middle in doors), *(hole for side, face in sides for hole in self.lift_doors(side, face))])
        for middle in doors if frames else ():
            self.put(FRAME, *((middle, at) if along == 'x' else (at, middle)), facing=0 if along == 'x' else 90)
        for middle in doors if leaves else ():
            self.put(LEAF, *((middle - LEAF_HINGE, at) if along == 'x' else (at, middle - LEAF_HINGE)), facing=0 if along == 'x' else 90)

    def lift_doors(self, side, face):
        """Hangs the doors of the lifts that stop at a wall of the room that is being made. Gives their holes."""
        holes = []
        for lift in self.lifts:
            if not lift.stops_at(side, face, self.base):
                continue
            start, end, high = lift.ends()
            holes.append(Hole(start, end, 0, high))
            lift.hang_door(self, BACK_TO[side])
        return holes

    def lining(self, along, hole, inner, glass, sill=True, only_sill=False):
        """Boards round a window, from the inner face of the wall to just before the glass."""
        depth = (abs(glass - inner) - OFF_GLASS) / WALL_LONG
        middle = (inner + glass - math.copysign(OFF_GLASS, glass - inner)) / 2
        across, up, half = UNIT[along], (0, 0, 1), BOARD_THICK / 2
        beside = inner - math.copysign(BESIDE, glass - inner)
        paper = WALLPAPERS[self.paper_at(*(((hole.start + hole.end) / 2, beside) if along == 'x' else (beside, (hole.start + hole.end) / 2)))]

        def board(side, z, long_way, flat_way, length):
            # Its depth lies along the model's length; its bare end runs on into the wall.
            x, y = (side, middle) if along == 'x' else (middle, side)
            self.add(WALL, x, y, z, turn_of(cross(flat_way, long_way), flat_way, long_way), (depth, BOARD_THICK / WALL_THICK, length / PLASTERED / WALL_HIGH), paper)

        for side in () if only_sill else (hole.start + half, hole.end - half):
            board(side, hole.low, up, across, hole.high - hole.low)
        for z in (hole.low + half,) if only_sill else (hole.low + half, hole.high - half)[not sill:]:
            board(hole.start, z, across, up, hole.end - hole.start)

    def shell(self, x0, x1, y0, y1, ceiling, storeys=1, deepest=DEEPEST_WINDOW):
        """Outer walls round the space, open at the outer doors and windows, with a floor to stand on and a ceiling: that of the
        top storey. The floors between the storeys come with stairs. deepest: metres from the wall to the glass of a window in it."""
        if storeys not in (1, 2):
            raise ValueError('for now a house has one storey or two')
        self.space, self.top_ceiling, self.storeys = (x0, x1, y0, y1), ceiling, storeys
        self.interior['rooms'] = [{'low': self.place(x0, y0, 0), 'high': self.place(x1, y1, STOREY * (storeys - 1) + ceiling)}]
        for lift in self.lifts:
            lift.dig(self)
        self.interior['openings'], kept = [], []
        for number in range(storeys):
            self.storey(number)
            kept += self.outer_walls({}, deepest)
        self.interior['openings'] += [opening for opening in self.candidates if opening in kept]
        half = WALL_THICK / 2
        low_x, low_y, wide, long = x0 - half, y0 - half, x1 - x0 + 2 * half, y1 - y0 + 2 * half
        self.sheets(low_x, low_x + wide, low_y, low_y + long, ceiling + half)
        self.storey(0)
        self.ground(low_x, low_x + wide, low_y, low_y + long)

    def outer_walls(self, heights, deepest):
        """The outer walls of the storey, each to its height or the ceiling's. Gives the openings that are in them."""
        x0, x1, y0, y1 = self.space
        half, kept = WALL_THICK / 2, []
        faces = {'north': (x0, x1, y1), 'south': (x0, x1, y0), 'west': (y0, y1, x0), 'east': (y0, y1, x1)}
        for side, (start, end, inner) in faces.items():
            self.ceiling = heights.get(side, self.ceiling)
            corner = 2 * half if side in ('north', 'south') else 0
            kept += self.outer_wall_with(side, start, end, inner, deepest, corner)
        return kept

    def outer_wall(self, side, start, end, face, deepest=DEEPEST_WINDOW, corners=True, balcony=True):
        """An outer wall of the room that floor_at made, with the windows of the building that are in it. balcony: whether there is one,
        for the windows that reach down to the floor to have doors."""
        self.has_balcony = balcony
        found = self.outer_wall_with(side, start, end, face, deepest, WALL_THICK if corners else 0)
        self.interior['openings'] += [{**opening, 'room': self.room_number} for opening in found]

    def outer_wall_with(self, side, start, end, inner, deepest, corner):
        along, half, kept = 'x' if side in ('north', 'south') else 'y', WALL_THICK / 2, []
        holes = [self.ways[side]] if side in self.ways else []
        for opening in sorted((o for o in self.candidates if o['side'] == side), key=lambda o: bool(o.get('window'))):
            hole = self.opened(opening, along, start, end, inner, holes, deepest)
            if hole:
                holes.append(hole)
                kept.append(opening)
        holes = self.pairs_as_one(holes + self.lift_doors(side, inner))
        self.pierced(along, start - corner, end + corner, inner + (half if side in ('north', 'east') else -half), holes)
        return kept

    def pairs_as_one(self, holes):
        """The holes, with the two of a pair of doors as one."""
        joined = []
        for hole in sorted(holes, key=lambda hole: hole.start):
            if joined and not hole.low and hole.start < joined[-1].end + TINY:
                hole = Hole(joined.pop().start, hole.end, 0, hole.high)
            joined.append(hole)
        return joined

    def opened(self, opening, along, start, end, inner, holes, deepest):
        """The hole for an opening, with its frame or lining; None when it is not in this wall of this storey."""
        side, axis = opening['side'], 'xy'.index(along)
        low, high = ([v - o for v, o in zip(opening[end_of], self.interior['origin'])] for end_of in ('low', 'high'))
        glass, low[2], high[2] = low[1 - axis], round(low[2] - self.base, 6), round(high[2] - self.base, 6)
        if not opening.get('window'):
            if abs(low[2]) > 0.8 or abs(glass - inner) > DEEPEST_WINDOW:
                return None
            if opening.get('pair'):
                return Hole(low[axis] - BESIDE_LEAF, high[axis] + BESIDE_LEAF, 0, high[2])
            middle = (low[axis] + high[axis]) / 2
            if not start < middle < end:
                return None
            self.put(FRAME, *((middle, glass) if along == 'x' else (glass, middle)), self.sill, WALL_TURN[side])
            return doorway(middle)
        hole = Hole(low[axis], high[axis], low[2], high[2])
        outwards = (glass - inner) * (1 if side in ('north', 'east') else -1)
        if not OFF_GLASS < outwards < deepest or hole.start < start or hole.end > end or hole.low < 0 or hole.high > self.ceiling - OVER:
            return None
        if any(hole.start < other.end and other.start < hole.end for other in holes):
            return None
        if not self.over_another and not opening.get('glass'):
            self.lining(along, hole, inner, glass)
            return hole
        self.casing(along, hole, inner, glass)
        opening.pop('way', None)
        if self.over_another and self.has_balcony and not hole.low:
            self.balcony_door(opening, along, hole, glass)
            hole_of_pane = Hole(hole.start, hole.end - BALCONY_DOOR_WIDE, hole.low, hole.high)
        else:
            hole_of_pane = hole
        self.pane_frame(along, hole_of_pane, glass)
        return hole

    def casing(self, along, hole, inner, glass):
        """A frame as deep as the wall, from a little before it to the glass, over a board to step on or to put things on."""
        way = math.copysign(1, glass - inner)
        depth = abs(glass - inner) + CASING_BEFORE - OFF_GLASS
        self.lining(along, hole, inner, glass + way * (0 if hole.low else THRESHOLD), only_sill=True)
        self.framed(along, Hole(hole.start - CASING_BEHIND, hole.end + CASING_BEHIND, hole.low, hole.high + CASING_BEHIND / 2),
                    inner + way * (depth / 2 - CASING_BEFORE), depth)

    def pane_frame(self, along, hole, glass):
        """A frame in the glass, for a pane that stays shut; its bottom rail is a second one upside down."""
        self.framed(along, hole, glass, CASING_THICK)
        if hole.low:
            self.framed(along, hole, glass, CASING_THICK, upside_down=True)

    def framed(self, along, hole, at, depth, upside_down=False):
        """The game's door frame, made to the size of a hole."""
        middle = (hole.start + hole.end) / 2
        x, y = (middle, at) if along == 'x' else (at, middle)
        stretch = ((hole.end - hole.start) / CASING_WIDE, depth / CASING_THICK, (hole.high - hole.low) / CASING_HIGH)
        if upside_down:
            self.add(CASING, x, y, hole.high, turn_of([-v for v in UNIT[along]], UNIT['y' if along == 'x' else 'x'], (0, 0, -1)), stretch)
            return
        self.add(CASING, x, y, hole.low, upright(0 if along == 'x' else 90), stretch)

    def balcony_door(self, opening, along, hole, glass):
        """Glass doors in the last part of a window that reaches down to the floor; its other panes stay shut."""
        middle, facing = hole.end - BALCONY_DOOR_WIDE / 2, 0 if along == 'x' else 90
        def spot(at):
            return (at, glass) if along == 'x' else (glass, at)
        self.put(BALCONY_FRAME, *spot(middle), facing=facing)
        for leaf, hinge in zip(BALCONY_LEAVES, (middle - BALCONY_HINGE, middle + BALCONY_HINGE)):
            self.put(leaf, *spot(hinge), facing=facing)
        half = BALCONY_DOOR_WIDE / 2 + BESIDE_LEAF
        ends = ((middle - half, glass - BALCONY_DEEP), (middle + half, glass + BALCONY_DEEP))
        low, high = (end if along == 'x' else end[::-1] for end in ends)
        opening['way'] = {'low': self.place(*low, self.base - BALCONY_BELOW), 'high': self.place(*high, self.base + hole.high + BALCONY_BELOW)}

    def save(self):
        self.interior['items'] = self.items
        self.interior.pop('tested', None)                # whoever walked through it saw something else
        with open(self.path, 'w') as out:
            out.write(interior_files.text_of(self.interior))
        print('%s: %d items' % (self.path, len(self.items)))
