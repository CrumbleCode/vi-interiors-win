"""Rooms with things on the furniture: what our furnished versions of upstream's houses are written with.

    house = Home('orchard_house')                    # upstream's building, doors and windows
    ...                                              # rooms.py: papers, shell, walls, floors
    table = house.stand('north', 6.71, 1.2, 'prop_am_table_console_08a')
    table.on('prop_am_vase_01a', -0.3)               # on it, 0.3 m to the west of its middle
    house.save()                                     # to windows/interiors/

Metres and sides are as in rooms.py. A thing's front is to the south at facing 0, to the east at 90.
"""
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
for name in ('OPENVI', 'RPF9_GAME', 'RPF9_EXE', 'RPF9_KEYBANK', 'RPF9_CRYPT_CFG', 'VI_MAPDUMP'):
    os.environ.setdefault(name, str(HERE))               # rooms.py wants them set; only the lists are used, VI_MAPDUMP
sys.path.insert(0, str(HERE))
import copied_game  # noqa: E402, F401: does without what only upstream's tools need
import interior_files  # noqa: E402
from rooms import BACK_TO, FLOOR_LIFT, FLOORS, OFF_WALL, STOREY, WALL_THICK, Rooms, around, upright  # noqa: E402
import floor_pattern  # noqa: E402
import rooms as walls  # noqa: E402
from windows.generator import kept  # noqa: E402

NORTH, EAST, SOUTH, WEST = 180, 90, 0, 270
HOLED = ('int_con_3b_bathroom_floor_3', 'int_brm_2_floor_tile', 'int_con_1_gfa_bathroom_floor_1', 'int_con_1_gfa_bathroom_floor_6', 'int_con_1_gfa_bed_floor_carpet',
         'int_hse_2_gfa_bathroom_floor', 'int_hse_5_gfa_grg_1_floor_1')      # floors that are open where the game has a vent; the first in the middle
HIGHEST_OVER_DOOR = 1.4                                  # metres of wall over a door that can be one piece under another storey
LAP = 0.15                                               # metres that parts of a floor go under each other: a carpet of the game has a notch of 7 cm in its edge
INNER_WALL = 0.12                                        # metres: boards on both sides of a stud
HALF_WALL = INNER_WALL / 2
RUG = 0.03


MADE_REVERSED = {'mint_toy_teddy_large_01a', 'mint_toy_teddy_large_01b'}          # seen in the game; its box does not tell


class Spot:
    """Where a piece of furniture stands, to put things on it."""

    def __init__(self, house, x, y, z, facing, box):
        self.house, self.x, self.y, self.z, self.facing, (self.low, self.high) = house, x, y, z, facing, box

    def at(self, right, front):
        """The place so many metres to the right and to the front of the middle, for somebody who looks at its front."""
        turn = math.radians(self.facing)
        middle = [(a + b) / 2 for a, b in zip(self.low, self.high)]
        x, y = middle[0] + right, middle[1] - front
        return self.x + x * math.cos(turn) - y * math.sin(turn), self.y + x * math.sin(turn) + y * math.cos(turn)

    def on(self, model, right=0.0, front=0.0, turn=0, z=None):
        """Puts a thing on top, or z metres above the floor that the furniture stands on."""
        low, high = self.house.box_of(model)
        x, y = self.at(right, front)
        return self.house.set(model, x, y, self.z + (self.high[2] if z is None else z) - (low[2] if low[2] > -0.5 else 0), self.facing + turn)


class Home(Rooms):
    def __init__(self, name):
        super().__init__(name)
        self.path = str(HERE / 'interiors' / (name + '.json'))
        self.thinner, self.outer, self.papered_linings = 1, WALL_THICK, []

    def paper_of(self, storey, name, *part):
        """As paper, for a storey that is not there yet: the shell already wants to know."""
        self.base = STOREY * storey
        self.paper(name, *part)
        self.base = 0

    def landing(self, kind, x0, x1, y0, y1, over=0.2):
        """As floor, round the hole of the stairs: pieces made to size that go over each other, as their edges have notches."""
        hole = self.holes[round(self.base / STOREY)]
        for a, b, c, d in around(x0, x1, y0, y1, hole):
            self.fit(kind, a - over * (a != hole[1]), b + over * (b != hole[0]), c - over * (c != hole[3]), d + over * (d != hole[2]))
        for a, b, c, d in ((x0, hole[0], y0, y1), (hole[1], x1, y0, y1)):
            self.fit(kind, a - over * (a == x0), b + over * (b == x1), c - over, d + over)

    def pierced(self, along, start, end, at, holes):
        for hole in holes:                               # in a low trailer the frame of a door goes up to the ceiling
            if self.ceiling < hole.high < self.ceiling + 0.08:
                hole.high = self.ceiling
        super().pierced(along, start, end, at, holes)

    def way(self, side, middle, width, high):
        super().way(side, middle, width, high)
        self.every_way = [*getattr(self, 'every_way', ()), (side, self.ways[side])]

    def outer_wall_with(self, side, start, end, inner, deepest, corner):
        """As the builder's, but as thick as this home has them."""
        along, half, kept = 'x' if side in ('north', 'south') else 'y', self.outer / 2, []
        ways = [self.ways[side]] if side in self.ways else []
        if not self.room_number:                         # of the first part, that can have more than one in a wall
            ways = [way for other, way in getattr(self, 'every_way', ()) if other == side]
        holes = ways if not self.base else []            # the way to another part is on the ground floor
        for opening in sorted((o for o in self.candidates if o['side'] == side), key=lambda o: bool(o.get('window'))):
            hole = self.opened(opening, along, start, end, inner, holes, deepest)
            if hole:
                holes.append(hole)
                kept.append(opening)
        corner = self.outer if corner else 0
        self.thinner = self.outer / WALL_THICK
        self.pierced(along, start - corner, end + corner, inner + (half if side in ('north', 'east') else -half), self.pairs_as_one(holes + self.lift_doors(side, inner)))
        self.thinner = 1
        return kept

    def lining(self, along, hole, inner, glass, sill=True, only_sill=False):
        """As the builder's, in the paper of the room. Whoever finishes the home puts painted boards in their place."""
        before = len(self.items)
        super().lining(along, hole, inner, glass, sill, only_sill)
        if not only_sill:
            self.papered_linings += [(self.base, item) for item in self.items[before:]]

    def frame_of_way(self, lengthwise, hole, face, near):
        """As the builder's; these linings stay when the home is finished."""
        before = len(self.papered_linings)
        super().frame_of_way(lengthwise, hole, face, near)
        del self.papered_linings[before:]

    def wall(self, *where, **how):
        """An inner wall, as thin as in an American house: boards on both sides of a stud. The builder makes them as thick as the outer ones."""
        self.thinner = INNER_WALL / WALL_THICK
        super().wall(*where, **how)
        self.thinner = 1

    def box_of(self, model):
        """As the builder's, that reads the whole list again for each home."""
        boxes = kept.boxes(os.environ['VI_MAPDUMP'])
        if model not in boxes:
            raise ValueError('there is no model %s' % model)
        return boxes[model]

    def panel(self, along, start, end, at, low, high, hanging=False, thin=1):
        # Its bare end goes on above it. Under another storey a high one would come up through that floor: then it is two, whose bare ends are in each other.
        if not hanging and round(self.base / walls.STOREY) < self.storeys - 1 and high >= self.ceiling - 0.01 and high - low > HIGHEST_OVER_DOOR:
            middle = (low + high) / 2
            super().panel(along, start, end, at, low, middle, False, thin * self.thinner)
            super().panel(along, start, end, at, middle, high, True, thin * self.thinner)
            return
        super().panel(along, start, end, at, low, high, hanging, thin * self.thinner)

    def parapets(self, hole, up):
        """As the builder's, and it remembers where they are: their tops and ends are bare (finish.py)."""
        super().parapets(hole, up)
        self.low_walls = [(self.base, side, *hole) for side in ('west', 'east', 'south', 'north') if side != up]

    def floor(self, kind, x0, x1, y0, y1):
        """As the builder's, but the parts beside the hole of the stairs go a little under each other: there was a line of light between them."""
        hole = self.holes.get(round(self.base / walls.STOREY))
        x0, x1, y0, y1 = x0 - walls.UNDER_WALL, x1 + walls.UNDER_WALL, y0 - walls.UNDER_WALL, y1 + walls.UNDER_WALL
        for a, b, c, d in walls.around(x0, x1, y0, y1, hole) if hole else [(x0, x1, y0, y1)]:
            if hole and (a, b) == (max(x0, hole[0]), min(x1, hole[1])):
                a, b = max(x0, a - LAP), min(x1, b + LAP)
            self.cover(kind, a, b, c, d)

    def cover(self, kind, x0, x1, y0, y1):
        """One floor from wall to wall, whose tiles or planks keep their size. In place of the builder's, which lays pieces of a fixed size over each other: there
        the pattern jumped at every seam. A long room gets more than one, side by side, and the pattern goes on from one to the next."""
        model, middle, size = FLOORS[kind][0]
        wide, long = x1 - x0, y1 - y0
        turned = (long > wide) != (size[1] > size[0])
        across, along = (math.ceil(length / floor_pattern.LARGEST) for length in (wide, long))
        self.floors += 1
        for i in range(across):
            for k in range(along):
                own = (long / along, wide / across) if turned else (wide / across, long / along)
                factors = own[0] / size[0], own[1] / size[1]
                off = middle[0] * factors[0], middle[1] * factors[1]
                off = (-off[1], off[0]) if turned else off
                self.add(model, x0 + wide * (i + 0.5) / across - off[0], y0 + long * (k + 0.5) / along - off[1], FLOOR_LIFT * self.floors, upright(90 * turned), (*factors, 1))
                self.items[-1]['laid'] = True
                if model in HOLED:                       # the same under it, turned round, so that its holes are elsewhere: the pattern is the same there
                    halves = 2 if model == HOLED[0] else 1
                    for half in range(halves):
                        part = own[0] / halves
                        aside = (half + 0.5) * part - own[0] / 2
                        aside = (0.0, aside) if turned else (aside, 0.0)
                        around = 180 if halves == 1 else 0
                        shift = (middle[0] * factors[0] / halves, middle[1] * factors[1])
                        shift = (-shift[1], shift[0]) if turned else shift
                        shift = (-shift[0], -shift[1]) if around else shift
                        self.add(model, x0 + wide * (i + 0.5) / across + aside[0] - shift[0], y0 + long * (k + 0.5) / along + aside[1] - shift[1],
                                 FLOOR_LIFT * self.floors - 0.001, upright(90 * turned + around), (factors[0] / halves, factors[1], 1))
                        self.items[-1]['laid'] = True
                        self.items[-1]['under'] = True

    fit = cover

    def patch(self, kind, x0, x1, y0, y1):
        """A piece of floor over a place that check.py finds bare."""
        self.fit(kind, x0, x1, y0, y1)

    def books(self, spot, heights, rows=('prop_am_books_01a', 'prop_am_books_construction_01a', 'prop_am_books_cars_01a')):
        """Rows of books on the boards of a bookcase."""
        for i, height in enumerate(heights):
            spot.on(rows[(i + len(self.items)) % len(rows)], 0, 0, z=height)

    def set(self, model, x, y, z=0.0, facing=0):
        self.put(model, x, y, z, facing % 360)
        return Spot(self, x, y, z, facing, self.box_of(model))

    def is_reversed(self, model):
        """Whether it is made with its front to the north: then all of it is on that side of its own zero, where the back of the others is."""
        low, high = self.box_of(model)
        return model in MADE_REVERSED or (low[1] > -0.02 and high[1] > 0.03 and high[0] - low[0] > high[1] - low[1])

    def stand(self, side, wall, along, model, backwards=False):
        """Furniture with its back to a wall, as rooms.py's against."""
        backwards = backwards or self.is_reversed(model)
        self.against(side, wall, along, model, backwards=backwards)
        x, y, z = (v - o for v, o in zip(self.items[-1]['position'], self.interior['origin']))
        return Spot(self, x, y, z - self.base, BACK_TO[side] + 180 * backwards, self.box_of(model))

    def hang(self, side, wall, along, model, middle):
        """A thing on a wall, its middle so many metres above the floor."""
        low, high = self.box_of(model)
        if high[0] - low[0] < high[1] - low[1]:          # made to hang on a wall to the side
            turn, (x, y) = BACK_TO[side] - 90, (along, along)
            face = wall - (low[0] and OFF_WALL * (1 if side in ('north', 'east') else -1))
            place = [x, y]
            place[1 if side in ('north', 'south') else 0] = face
            self.put(model, *place, middle - (low[2] + high[2]) / 2, turn % 360)
        else:
            self.against(side, wall, along, model, z=middle - (low[2] + high[2]) / 2, backwards=self.is_reversed(model))
        return True

    def lamp(self, x, y, model):
        """One that hangs from the ceiling."""
        self.put(model, x, y, self.ceiling - 0.01)

    def bed(self, side, wall, along, model, table=None, light=None, apart=0.12):
        """A bed with its head to a wall, and tables beside it."""
        spot = self.stand(side, wall, along, model)
        if table:
            wide = (self.box_of(model)[1][0] - self.box_of(model)[0][0] + self.box_of(table)[1][0] - self.box_of(table)[0][0]) / 2 + apart
            spot.tables = [self.stand(side, wall, along + way * wide, table) for way in (-1, 1)]
            for one in spot.tables if light else ():
                one.on(light, 0, -0.08)
        return spot

    def dining(self, x, y, table, chair, ends=(), sides=(), facing=0, plates=None, tucked=0.18):
        """A table with chairs: at its long sides, so many metres from its middle, and at its ends."""
        spot = self.set(table, x, y, facing=facing)
        half_wide, half_deep = (spot.high[0] - spot.low[0]) / 2, (spot.high[1] - spot.low[1]) / 2
        deep = (self.box_of(chair)[1][1] - self.box_of(chair)[0][1]) / 2
        for right in sides:
            for way in (1, -1):
                self.set(chair, *spot.at(right, way * (half_deep + deep - tucked)), facing=facing + (180 if way > 0 else 0))
                if plates:
                    spot.on(plates, right, way * (half_deep - 0.2))
        for way in ends:
            self.set(chair, *spot.at(way * (half_wide + deep - tucked), 0), facing=facing + (270 if way > 0 else 90))
            if plates:
                spot.on(plates, way * (half_wide - 0.2), 0)
        return spot

    def save(self):
        # A wall that ends where a window begins leaves a piece without width.
        self.items = [item for item in self.items if min(item.get('stretch', (1, 1, 1))) > 0.002]
        self.interior['items'] = self.items
        self.interior.pop('tested', None)
        Path(self.path).parent.mkdir(exist_ok=True)
        with open(self.path, 'w', encoding='utf-8', newline='\n') as out:
            out.write(interior_files.text_of(self.interior))
        print('%s: %d items' % (self.path, len(self.items)))
