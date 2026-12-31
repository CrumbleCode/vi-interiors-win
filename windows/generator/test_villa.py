"""The rooms of a villa and its outline; needs nothing of the game.  python -m unittest windows.generator.test_kitchens windows.generator.test_villa"""
import collections
import unittest
from unittest import mock

from windows.generator import generate  # noqa: F401, first: it sets up the tools
import rooms as walls

import numpy as np

from windows.generator import villa

ELL = {'hall': (0.0, 5.0, 0.0, 4.0), 'living': (5.0, 9.0, 0.0, 8.0)}     # the hall is in the west, lower than the living room is long


class Outline(unittest.TestCase):
    def test_an_ell_has_six_walls(self):
        walls = villa.outline(ELL)
        self.assertEqual(len(walls), 6)
        round_ = sum(end - start for _, start, end, *_ in walls)
        self.assertAlmostEqual(round_, 2 * (9 + 8))

    def test_a_wall_goes_round_a_corner_that_sticks_out_only(self):
        walls = {(side, at): (begins, ends) for side, _, _, at, begins, ends, _ in villa.outline(ELL)}
        self.assertEqual(walls['north', 4.0], (True, False))             # it ends at the side of the living room
        self.assertEqual(walls['west', 5.0], (False, True))
        self.assertEqual(walls['south', 0.0], (True, True))

    def test_rooms_in_a_line_have_one_wall(self):
        south = [wall for wall in villa.outline(ELL) if wall[0] == 'south']
        self.assertEqual([(start, end) for _, start, end, *_ in south], [(0.0, 9.0)])

    def test_a_low_room_has_its_own_part(self):
        south = sorted((wall[1], wall[2], wall[6]) for wall in villa.outline(ELL, {'hall': 3.2}) if wall[0] == 'south')
        self.assertEqual(south, [(0.0, 5.0, 3.2), (5.0, 9.0, None)])


class Parts(unittest.TestCase):
    def area(self, rects):
        return sum((b - a) * (d - c) for a, b, c, d in rects)

    def test_what_nothing_is_above(self):
        above = {'bed': (5.0, 9.0, 0.0, 8.0)}
        self.assertAlmostEqual(self.area(villa.left_over(ELL, above)), 20.0)

    def test_a_hole_goes_out_of_a_floor(self):
        self.assertAlmostEqual(self.area(villa.holes_in((0, 10, 0, 10), [(2, 4, 3, 5), (8, 12, 8, 12)])), 100 - 4 - 4)

    def test_the_second_part_of_a_room(self):
        rects = villa.rects_of(villa.Storey({'hall': [(0, 1, 0, 1), (1, 2, 0, 1)], 'bed2': [(2, 3, 0, 1)]}, []))
        self.assertEqual(list(rects), ['hall', 'hall_2', 'bed2'])
        self.assertEqual([villa.base(name) for name in rects], ['hall', 'hall', 'bed2'])

    def test_the_ceiling_at_a_place(self):
        heights = villa.Ceilings(ELL, {'hall': 3.2}, 3.9)
        self.assertEqual((heights.at(1, 1), heights.at(7, 1)), (3.2, 3.9))


class Steps(unittest.TestCase):
    def test_the_room_at_the_top_of_the_stairs(self):
        from types import SimpleNamespace as Room
        rooms = {'hall': Room(x0=-5.2, x1=-3.2, y0=-5.0, y1=3.55), 'bath2': Room(x0=-3.2, x1=-0.6, y0=0.9, y1=3.55)}      # the middle of the bathroom is nearer
        self.assertEqual(villa.nearest(rooms, (-5.25, 2.8)), 'hall')


class Given(unittest.TestCase):
    def test_the_rooms_of_the_villas_do_not_overlap(self):
        from windows.homes.villas import VILLAS
        for name, one in VILLAS.items():
            for storey in (one.below, one.above):
                rects = list(villa.rects_of(storey).items())
                for number, (first, a) in enumerate(rects):
                    for second, b in rects[number + 1:]:
                        over = min(min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2]))
                        self.assertLess(over, 0.01, (name, first, second))

    def test_every_way_is_between_neighbours(self):
        from windows.homes.villas import VILLAS
        for name, one in VILLAS.items():
            for storey in (one.below, one.above):
                rects = villa.rects_of(storey)
                for first, second, *_ in [*storey.ways, *storey.open]:
                    self.assertTrue(any(villa.touching(rects[first], rects[second], side) for side in villa.WAY), (name, first, second))

    def test_every_doorway_fits_its_wall(self):
        from windows.homes.villas import VILLAS
        for name, house in VILLAS.items():
            for storey in (house.below, house.above):
                for way, start, end, at, middles in villa.plan_of(storey, [], []).walls:
                    for middle in middles:
                        self.assertTrue(start <= middle - 0.61 and middle + 0.61 <= end, (name, way, start, end, at, middle))

    def test_the_front_door_leads_in(self):
        """It is on the ground, and in one wall: at a seam between two parts of a hall it stayed shut, and the villa had no door left."""
        from windows.homes.villas import VILLAS
        for name, one in VILLAS.items():
            self.assertLess(one.doors[0][3], 1.0, name)
            self.assertTrue(villa.leads_in(one, one.doors[0]), name)

    def test_one_comes_out_of_the_stairs(self):
        """The part of the hall at the top step is open to the void that they come up in: in one there was a wall right before the last step."""
        from windows.homes.villas import VILLAS
        for name, one in VILLAS.items():
            if one.stairs is None:
                continue
            rects = villa.rects_of(one.above)
            x, y = villa.flight_of(one).top()
            there = next((part for part, (x0, x1, y0, y1) in rects.items() if x0 <= x <= x1 and y0 <= y <= y1), None)
            voids = [part for part in rects if villa.base(part) == 'void']
            self.assertIsNotNone(there, name)
            self.assertTrue(villa.base(there) == 'void' or any({there, void} == set(pair) for pair in one.above.open for void in voids), (name, there))


class Bands(unittest.TestCase):
    def test_the_edge_of_a_high_hall_is_closed(self):
        house = villa.Villa(model='x', floor=0, height=3.6, ceiling=2.5, below=villa.Storey({'hall': [(0, 5, 0, 5)], 'study': [(5, 9, 0, 5)]}, [], []),
                            above=villa.Storey({'void': [(0, 5, 0, 3)], 'hall': [(0, 5, 3, 5)]}, [], []), stairs=(1, 1, 'north'), doors=[], low={'study': 3.2})
        found = villa.bands(house, 3.45, 0.1)
        self.assertEqual({(way, at) for way, _, _, at, *_ in found}, {('y', 5), ('x', 3)})      # over the study's roof, and the floor of the landing
        self.assertTrue(all(low < 3.45 and high > 3.6 for *_, low, high in found))

    def test_a_room_open_to_a_lower_one(self):
        house = villa.Villa(model='x', floor=0, height=3.6, ceiling=2.5, below=villa.Storey({'living': [(0, 5, 0, 5)], 'kitchen': [(5, 9, 1, 5)]}, open=[('living', 'kitchen')], ways=[]),
                            above=villa.Storey({}, [], []), stairs=None, doors=[], low={'kitchen': 3.0})
        self.assertEqual([(way, *(round(v, 3) for v in rest)) for way, *rest in villa.bands(house, 3.45, 0.1)], [('y', 1, 5, 5, 3.0, 3.55)])


class Home:
    """What a belt needs of a home."""
    ceiling = 3.45

    def __init__(self):
        self.items = []

    def storey(self, number):
        self.number = number

    def add(self, model, x, y, z, turn, scale=(1, 1, 1), paper=None):
        self.items.append({'model': model, 'at': (x, y, z), 'scale': scale})


class Belt(unittest.TestCase):
    def test_it_goes_round_the_hall_but_not_over_the_landing(self):
        house = villa.Villa(model='x', floor=0, height=3.6, ceiling=2.5, below=villa.Storey({'hall': [(0, 5, 0, 5)]}, [], []),
                            above=villa.Storey({'void': [(0, 5, 0, 3)], 'hall': [(0, 5, 3, 5)]}, open=[('void', 'hall')], ways=[]), stairs=(1, 1, 'north'), doors=[], low={})
        home = Home()
        villa.belt(home, house, 0.05, 0)
        found = [one['at'] for one in home.items]
        self.assertTrue(any(x < 0.3 for x, *_ in found) and any(x > 4.7 for x, *_ in found) and any(y < 0.3 for _, y, _ in found))
        self.assertTrue(all(one['at'][2] + 0.095 < house.height for one in home.items if one['at'][1] > 2.7 and 0.3 < one['at'][0] < 4.7))      # under the edge of the landing, not on it
        self.assertTrue(all(home.ceiling < z < house.height for *_, z in found))
        self.assertTrue(all(isinstance(one['tint'], int) for one in home.items))

    def test_a_post_stands_at_a_corner_that_comes_out(self):
        house = villa.Villa(model='x', floor=0, height=3.6, ceiling=2.5, below=villa.Storey({'hall': [(0, 6, 0, 6)]}, [], []),
                            above=villa.Storey({'void': [(0, 4, 0, 3), (0, 6, 3, 6)], 'hall': [(4, 6, 0, 3)]}, open=[('void', 'hall')], ways=[]), stairs=(1, 1, 'north'), doors=[], low={})
        home = Home()
        villa.belt(home, house, 0.05, 0)
        self.assertTrue(any(one['at'][:2] == (4, 3) and one['scale'][:2] == (villa.POST, villa.POST) for one in home.items))


class Hall(unittest.TestCase):
    def test_no_lamp_hangs_in_the_air(self):
        from windows.generator import storeys
        home = Home()
        home.interior = {'origin': [10.0, 20.0, 1.0]}
        lamp = lambda x, y, z: {'model': 'prop_am_light_flush_circle_01a', 'position': [10 + x, 20 + y, 1 + z]}
        home.items = [lamp(2, 2, 3.7), lamp(2, 2, 6.0), lamp(7, 2, 3.7), {'model': 'prop_am_vase_01a', 'position': [12, 22, 1]}]
        storeys.without_lamps(home, (0, 5, 0, 5), 3.9)
        self.assertEqual([one['position'][0] - 10 + one['position'][2] - 1 for one in home.items], [8.0, 10.7, 2.0])

    def test_a_window_that_goes_on_past_the_ceiling_is_known(self):
        window = {'side': 'east', 'window': True, 'low': [5.0, 1.0, 4.6], 'high': [5.0, 2.0, 6.6]}
        start = {'origin': [0.0, 0.0, 0.0], 'openings': [window]}
        self.assertEqual(len(villa.openings_of(start, 4.0, 2.5)[1]), 1)
        self.assertEqual(villa.openings_of(start, 0.0, 3.8)[1], [])


class Holding(unittest.TestCase):
    def test_the_hall_has_the_stairs_that_end_at_its_edge(self):
        Room = collections.namedtuple('Room', 'x0 x1 y0 y1')
        rooms = {'living': Room(7.65, 10.45, -13.75, -5.75), 'hall': Room(3.05, 7.65, -13.75, -5.75)}
        self.assertEqual(villa.holding(rooms, (4.24, 7.665, -7.13, -5.93)), 'hall')
        self.assertIsNone(villa.holding(rooms, (0.0, 3.4, 0.0, 1.0)))


class OwnCeiling(unittest.TestCase):
    def test_no_ceiling_over_the_floor_upstairs(self):
        room, above = {'living': (0.0, 6.0, 0.0, 8.0)}, {'bed': (0.0, 6.0, 0.0, 5.0)}
        self.assertEqual(villa.own_ceiling(room, above, 3.0, 3.7), [(0.0, 6.0, 0.0, 8.0)])       # lower than the storey: over all of it
        self.assertEqual([tuple(map(float, one)) for one in villa.own_ceiling(room, above, 3.68, 3.7)], [(0.0, 6.0, 5.0, 8.0)])


class OpenSides(unittest.TestCase):
    def test_no_skirting_where_two_parts_of_a_room_meet(self):
        from types import SimpleNamespace

        from windows.generator import finish
        storey = villa.Storey({'hall': [(-6.6, -0.5, 0.7, 6.6), (-4.0, -0.5, 6.6, 8.3)]}, [], [])
        plan = villa.plan_of(storey, [], [])
        home = SimpleNamespace(interior={'origin': [0, 0, 0], 'openings': []}, base=0)
        found = {name: [finish.doorways(home, plan, side) for side in finish.sides_of(room)] for name, room in plan.rooms.items()}
        self.assertEqual(found['hall'][1], [(-4.0, -0.5, False)])
        self.assertEqual(found['hall_2'][0], [(-4.0, -0.5, False)])


class Falls(unittest.TestCase):
    def test_a_door_without_a_balcony(self):
        house = villa.Villa(model='x', floor=-1.0, height=3.6, ceiling=2.5, below=villa.Storey({'hall': [(0, 9, 0, 5)]}, [], []), above=villa.Storey({'bed': [(0, 9, 0, 5)]}, [], []),
                            stairs=(1, 1, 'north'), doors=[('south', 2.0, -0.1, 0.0, 1.0, 2.2), ('south', 2.0, -0.1, 3.6, 1.0, 2.2), ('south', 6.0, -0.1, 3.6, 1.0, 2.2)])
        balcony = np.array([[[4, -3, 2.5], [8, -3, 2.5], [8, 0, 2.5]], [[4, -3, 2.5], [8, 0, 2.5], [4, 0, 2.5]]], float)
        self.assertEqual(villa.falls(house, balcony), [house.doors[1]])
        self.assertEqual([round(z, 3) for z in villa.surfaces(balcony, 5.0, -1.0)], [2.5])



class Refined(unittest.TestCase):
    def test_no_beer_and_litter_but_in_the_garage(self):
        from . import luxury
        there = lambda model, x: {'model': model, 'position': [x, 0.0, 0.8]}
        layout = {'items': [there('prop_am_rub_litter_10a', 1.0), there('prop_am_oil_can_01a', 11.0), there('prop_am_vase_08a', 1.0), *(there('prop_am_beer_piswasser_bottle_01a', k / 100) for k in range(5))]}
        self.assertEqual(luxury.refined(layout, [((10, -1, 0), (12, 1, 3))]), 6)
        models = [one['model'] for one in layout['items']]
        self.assertIn('prop_am_oil_can_01a', models)
        self.assertIn('prop_am_vase_08a', models)
        self.assertEqual(sum('glass' in one for one in models), 3)
        self.assertFalse(any('beer' in one or 'litter' in one for one in models))

    def test_a_seat_before_a_garden_door_goes(self):
        from . import luxury
        chair = lambda x, y: {'model': 'prop_am_chair_arm_19a', 'position': [x, y, 0.0], 'rotation': [0, 0, 0, 1]}
        layout = {'items': [chair(0.2, 0.6), chair(0.2, 1.6), chair(2.4, 0.6)]}
        self.assertEqual(luxury.seats_off_the_doors(layout, [(1, 1, 0.0, -0.8, 0.8, 0.0)], lambda model: ((-0.4, -0.4, 0), (0.4, 0.4, 0.9))), 1)
        self.assertEqual([one['position'][:2] for one in layout['items']], [[0.2, 1.6], [2.4, 0.6]])


    def test_no_painting_in_a_garden_door(self):
        from . import luxury
        layout = {'doorways': [{'low': [-0.2, -1.0, 0.0], 'high': [0.3, 1.0, 2.5], 'aside': [0, 2, 0]}], 'items': []}
        art = lambda x, y: {'model': 'mint_wall_art_m_02g', 'position': [x, y, 1.0], 'rotation': [0, 0, 0.70710678, 0.70710678]}
        layout['items'] = [art(0.25, 0.0), art(0.25, 2.5), {**art(0.25, 0.0), 'model': 'prop_am_vase_08a'}]
        self.assertEqual(luxury.off_the_doorways(layout, lambda model: ((-0.46, -0.02, 0), (0.46, 0.03, 1.4))), 1)
        self.assertEqual(len(layout['items']), 2)



class Strips(unittest.TestCase):
    def test_no_sheet_ends_over_the_middle_of_a_room(self):
        from . import villa
        parts = [(0, 5, 0, 4), (0, 3, 4, 9), (3, 5, 4, 6), (7, 9, 0, 2)]
        made = villa.strips(parts)
        area = lambda rects: sum((b - a) * (d - c) for a, b, c, d in rects)
        self.assertEqual(area(made), area(parts))
        self.assertEqual(sorted(made), [(0, 3, 0, 9), (3, 5, 0, 6), (7, 9, 0, 2)])

    @staticmethod
    def sheets_of(parts):
        from . import villa
        made = []
        villa.ceilings(mock.Mock(add=lambda model, x, y, z, turn, size, paper: made.append((x, y, z, size))), parts, 3.0)
        return [(x - size[0] * walls.WALL_LONG / 2, x + size[0] * walls.WALL_LONG / 2, y, y + size[2] * walls.WALL_HIGH * walls.PLASTERED, z) for x, y, z, size in made]

    def test_a_sheet_is_not_longer_than_its_paper(self):
        made = self.sheets_of([(0, 25, -2, 26)])
        self.assertLess(max(max(b - a, d - c) for a, b, c, d, _ in made), 18.1)
        self.assertAlmostEqual(max(d for _, _, _, d, _ in made), 26)

    def test_a_sheet_begins_under_the_one_before_and_goes_on_under_the_one_beside(self):
        made = self.sheets_of([(0, 5, 0, 10), (5, 9, 0, 6)])
        for one in made:
            for other in made:
                if one is not other and min(one[1], other[1]) - max(one[0], other[0]) > 0.001 and min(one[3], other[3]) - max(one[2], other[2]) > 0.001:
                    self.assertGreater(abs(one[4] - other[4]), 0.0009)
        self.assertGreater(max(b for a, b, _, _, _ in made if a < 1), 5.01)


if __name__ == '__main__':
    unittest.main()
