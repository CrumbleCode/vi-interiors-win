"""The higher ceiling over a living room.  python -m unittest windows.generator.test_raised"""
import unittest

import numpy as np

from windows.generator import generate                   # puts the tools on the path
from windows.generator import plans, raised

ROOM = plans.Room('living', 0, 6, 0, 4.4, [])
NOTHING = np.zeros((0, 3))


def roof(eaves, ridge, wide=4.4, long=6):
    """A roof with its ridge over the middle of the room, along x."""
    return np.array([[x, y, eaves + (ridge - eaves) * (1 - abs(y - wide / 2) / (wide / 2))] for x in np.arange(0, long, 0.1) for y in np.arange(0, wide, 0.1)])


class Finding(unittest.TestCase):
    def test_as_high_as_it_may_with_nothing_over_it(self):
        found = raised.find(NOTHING, ROOM, 2.5, 'pointed')
        self.assertEqual((found.kind, found.along), ('pointed', 'x'))
        self.assertAlmostEqual(found.at(3, 2.2), 2.5 + found.rise)
        self.assertAlmostEqual(found.at(3, found.y0), 2.5)
        self.assertEqual(found.at(3, 0.1), 2.5)

    def test_lower_under_a_low_roof(self):
        free = raised.find(NOTHING, ROOM, 2.5, 'pointed')
        under = raised.find(roof(2.95, 3.5), ROOM, 2.5, 'pointed')
        self.assertEqual(under.kind, 'pointed')
        self.assertLess(under.rise, free.rise)

    def test_none_under_a_floor(self):
        self.assertIsNone(raised.find(roof(2.62, 2.62), ROOM, 2.5, 'pointed'))

    def test_flat_where_a_pointed_one_does_not_fit(self):
        self.assertEqual(raised.find(roof(3.0, 3.0), ROOM, 2.5, 'pointed').kind, 'flat')

    def test_not_in_a_small_room_or_where_nobody_wants_it(self):
        self.assertIsNone(raised.find(NOTHING, plans.Room('living', 0, 3.5, 0, 3, []), 2.5, 'flat'))
        self.assertIsNone(raised.find(NOTHING, ROOM, 2.5, None))

    def test_a_trailer_has_none(self):
        self.assertIsNone(raised.wish('tw3_06_trailer_056', 90))


if __name__ == '__main__':
    unittest.main()
