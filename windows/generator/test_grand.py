"""The broad stairs of a villa; needs nothing of the game.  python -m unittest windows.generator.test_grand"""
import unittest
from collections import namedtuple

from . import grand, luxury

HALL, VOID, LANDING = (0.0, 8.0, 0.0, 10.0), (0.0, 8.0, 0.0, 8.0), (0.0, 8.0, 8.0, 10.0)
Room = namedtuple('Room', 'x0 x1 y0 y1')


class Fits(unittest.TestCase):
    def setUp(self):
        self.flight = grand.fitting([HALL], [VOID], [[LANDING]], 4.0, [], [], None)

    def test_easy_steps_up_to_the_floor(self):
        tops = [block.top for block, _ in self.flight.blocks]
        self.assertEqual(tops, sorted(tops))
        steps = [b - a for a, b in zip([0.0, *tops], [*tops, 4.0])]
        self.assertTrue(all(0 <= one <= 0.21 for one in steps), steps)

    def test_it_ends_at_the_landing_and_stands_in_the_hall(self):
        x, y = self.flight.top()
        self.assertTrue(LANDING[0] < x < LANDING[1] and LANDING[2] < y < LANDING[3], (x, y))
        for block, _ in self.flight.blocks:
            self.assertTrue(block.x0 >= HALL[0] and block.x1 <= HALL[1] and block.y0 >= HALL[2] and block.y1 <= HALL[3], block)

    def test_the_chandelier_is_over_nobody(self):
        treads = [(b.x0, b.x1, b.y0, b.y1, b.top) for b, _ in self.flight.blocks]
        spot = luxury.free_of_stairs(4.0, 4.0, 2.9, 0.8, Room(*VOID), treads)
        self.assertIsNotNone(spot)
        for a, b, c, d, high in treads:
            self.assertFalse(2.9 - high < 2.1 and a - 0.8 < spot[0] < b + 0.8 and c - 0.8 < spot[1] < d + 0.8)


if __name__ == '__main__':
    unittest.main()
