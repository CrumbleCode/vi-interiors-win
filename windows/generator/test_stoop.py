"""The steps behind a high front door, and the shape of rooms under a roof."""
import unittest

import numpy as np

from windows.generator import generate  # noqa: F401, first: it sets up the tools
from windows.generator import mansion, shape, stoop


class Stoop(unittest.TestCase):
    def test_every_step_is_low_enough_and_the_last_one_too(self):
        for foot in (0.22, 0.3, 0.58, 0.8, 1.2):
            for side in stoop.IN:
                made = stoop.blocks(side, 3.0, 5.0, 1.2, foot)
                self.assertAlmostEqual(made[0].top, foot, places=3)
                tops = [block.top for block in made] + [0]
                self.assertLessEqual(max(a - b for a, b in zip(tops, tops[1:])), stoop.RISE + 1e-3)

    def test_they_go_into_the_house_and_touch(self):
        made = stoop.blocks('north', 0.0, 4.0, 1.2, 0.58)
        self.assertEqual(made[0].y1, 4.0)
        for one, other in zip(made, made[1:]):
            self.assertAlmostEqual(one.y0, other.y1)
        x0, x1, y0, y1 = stoop.ground(made)
        self.assertAlmostEqual(4.0 - y0, stoop.LANDING + 2 * stoop.DEEP)
        self.assertGreater(x1 - x0, 1.2)

    def test_they_stay_in_the_room(self):
        made = stoop.blocks('west', 0.5, 0.0, 1.2, 0.4, (0, 6, 0, 5))
        self.assertGreaterEqual(min(block.y0 for block in made), 0)

    def test_which_doors_have_them(self):
        self.assertFalse(stoop.is_high(0.12, 3.6))
        self.assertTrue(stoop.is_high(0.58, 3.6))
        self.assertFalse(stoop.is_high(3.6, 3.6))


class Rooms(unittest.TestCase):
    def test_no_room_where_a_roof_goes_through_it(self):
        plane = shape.Plane(0.0, 0.0, np.ones((60, 60), bool))
        roof = np.array([[[0, 0, 0.0], [3, 0, 3.0], [0, 6, 0.0]], [[3, 0, 3.0], [3, 6, 3.0], [0, 6, 0.0]]], float)
        left = shape.without_slopes(plane, roof, 0.4, 2.4)
        self.assertFalse(left.mask[10, 30])              # one metre in, where the roof is a metre high
        self.assertTrue(left.mask[28, 30])               # there it is over one's head
        self.assertTrue(left.mask[45, 30])
        wall = np.array([[[1, 0, 0], [1, 6, 0], [1, 6, 3]]], float)
        self.assertTrue(shape.without_slopes(plane, wall, 0.4, 2.4).mask.all())

    def test_strips_become_one_large_floor(self):
        self.assertEqual(mansion.largest_first([(0, 8, 0, 4), (0, 8, 4, 6), (8, 9, 0, 2)])[0], (0, 8, 0, 6))
        rects = mansion.largest_first([(0, 8, 0, 4), (0, 10, 4, 6)])
        self.assertAlmostEqual(sum((b - a) * (d - c) for a, b, c, d in rects), 52)


if __name__ == '__main__':
    unittest.main()
