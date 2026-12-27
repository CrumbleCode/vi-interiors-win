import math
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import inner_doors


class Home:
    def __init__(self):
        self.put_, self.items = None, []

    def put(self, model, x, y, z, facing):
        self.put_ = x, y, facing
        self.items.append({})


class Doors(unittest.TestCase):
    def leaf_end(self, along, side, end, angle):
        home = Home()
        inner_doors.put(home, 'door', along, 5.0, 2.0, side, end, angle)
        x, y, facing = home.put_
        self.placed, facing = facing, facing + home.items[-1].get('open', 0)
        return x + 1.1 * math.cos(math.radians(facing)), y + 1.1 * math.sin(math.radians(facing))

    def test_a_shut_door_fills_its_frame(self):
        for along in 'xy':
            for end in (-1, 1):
                x, y = self.leaf_end(along, 1, end, 0)
                wall, on = (y, x) if along == 'x' else (x, y)
                self.assertAlmostEqual(wall, 5.0)
                self.assertAlmostEqual(on, 2.0 - end * 0.55)

    def test_an_open_door_is_on_the_side_that_was_asked(self):
        for along in 'xy':
            for end in (-1, 1):
                for side in (-1, 1):
                    x, y = self.leaf_end(along, side, end, 90)
                    self.assertAlmostEqual((y if along == 'x' else x) - 5.0, side * 1.1)

    def test_every_door_is_placed_shut(self):
        for along in 'xy':
            for end in (-1, 1):
                self.leaf_end(along, 1, end, 0)
                shut = self.placed
                self.leaf_end(along, 1, end, 85)
                self.assertEqual(self.placed, shut)

    def test_a_door_does_not_open_before_a_window(self):
        from types import SimpleNamespace as Any
        space = Any(taken=[], room=Any(x0=0.0, x1=3.0, y0=5.06, y1=9.0), windows=lambda side, start, end: side == 'east' and start < 7 and end > 5)
        self.assertFalse(inner_doors.free(space, 'x', 5.0, 2.3, 1, 1))
        self.assertTrue(inner_doors.free(space, 'x', 5.0, 2.3, 1, -1))


if __name__ == '__main__':
    unittest.main()
