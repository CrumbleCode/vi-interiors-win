"""python -m unittest windows.generator.test_shape"""
import unittest

import numpy as np

from windows.generator import shape


def wall(x0, y0, x1, y1, low=0.0, high=2.8):
    count = int(max(abs(x1 - x0), abs(y1 - y0)) / 0.05) + 1
    line = np.c_[np.linspace(x0, x1, count), np.linspace(y0, y1, count)]
    return np.vstack([np.c_[line, np.full(count, z)] for z in np.arange(low, high, 0.1)])


# An L of 12 by 8 metres and a wing of 5 by 6 to the north, with a door that is a hole, a terrace with posts, and a low rail before it.
HOUSE = np.vstack([wall(0, 0, 4, 0), wall(5, 0, 12, 0), wall(12, 0, 12, 8), wall(0, 0, 0, 14), wall(0, 14, 5, 14), wall(5, 14, 5, 8), wall(5, 8, 12, 8),
                   wall(3, -3, 3.2, -3), wall(9, -3, 9.2, -3), wall(0, -3, 12, -3, 0, 1.0)])
DOOR = [((4.5, 0.0, 1.05), (1.0, 0.05, 2.1))]


class Shape(unittest.TestCase):
    def test_the_inside_is_the_house_without_its_terrace(self):
        plane = shape.inside(HOUSE, DOOR, 1.3, 2.0)
        self.assertAlmostEqual(plane.area, 12 * 8 + 5 * 6, delta=6)

    def test_a_door_that_is_a_hole_lets_the_outside_in_when_it_is_not_told(self):
        self.assertLess(shape.inside(HOUSE, [], 1.3, 2.0).area, 20)

    def test_the_rectangles_cover_it_and_touch(self):
        rects = shape.rectangles(shape.within_walls(shape.inside(HOUSE, DOOR, 1.3, 2.0), 0.2))
        self.assertEqual(len(rects), 2)
        self.assertGreater(shape.area(rects), 11 * 7 + 4 * 5)
        for a in rects:
            for b in rects:
                if a is not b:
                    self.assertFalse(a[0] < b[1] - 1e-6 and b[0] < a[1] - 1e-6 and a[2] < b[3] - 1e-6 and b[2] < a[3] - 1e-6)

    def test_upstairs_only_where_there_is_something_below(self):
        low, high = shape.inside(HOUSE, DOOR, 1.3, 2.0), shape.inside(np.vstack([wall(0, 0, 20, 0), wall(20, 0, 20, 8), wall(20, 8, 0, 8), wall(0, 8, 0, 0)]), [], 1.3, 2.0)
        self.assertAlmostEqual(shape.under_roof(high, low).area, 12 * 8, delta=5)


if __name__ == '__main__':
    unittest.main()
