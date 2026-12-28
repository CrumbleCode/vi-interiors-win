"""The rooms of a villa and its outline; needs nothing of the game.  python -m unittest windows.generator.test_kitchens windows.generator.test_villa"""
import unittest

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


if __name__ == '__main__':
    unittest.main()
