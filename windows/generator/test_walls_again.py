import unittest

from windows.generator import doors


def area(parts):
    return sum((high[0] - low[0]) * (high[1] - low[1]) for low, high in parts)


class Filled(unittest.TestCase):
    def test_a_wall_with_a_door_keeps_the_rest(self):
        parts = doors.filled((0, -1), (10, 6), [((4, 0), (5, 2.2))])
        self.assertAlmostEqual(area(parts), 70 - 2.2)
        self.assertEqual(len(parts), 4)

    def test_two_doors_over_each_other(self):
        parts = doors.filled((0, 0), (6, 6), [((2, 0), (3, 2)), ((2.5, 3), (3.5, 5))])
        self.assertAlmostEqual(area(parts), 36 - 2 - 2)
        for low, high in parts:
            for a, b in (((2, 0), (3, 2)), ((2.5, 3), (3.5, 5))):
                self.assertFalse(low[0] < b[0] - 1e-6 and high[0] > a[0] + 1e-6 and low[1] < b[1] - 1e-6 and high[1] > a[1] + 1e-6)

    def test_a_door_at_the_end_or_outside(self):
        self.assertAlmostEqual(area(doors.filled((0, 0), (4, 3), [((-1, 0), (1, 2)), ((7, 0), (8, 2))])), 12 - 2)


if __name__ == '__main__':
    unittest.main()
