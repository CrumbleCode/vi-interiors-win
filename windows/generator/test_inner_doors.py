import math
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import inner_doors


class Home:
    def __init__(self):
        self.put_ = None

    def put(self, model, x, y, z, facing):
        self.put_ = x, y, facing


class Doors(unittest.TestCase):
    def leaf_end(self, along, side, end, angle):
        home = Home()
        inner_doors.put(home, 'door', along, 5.0, 2.0, side, end, angle)
        x, y, facing = home.put_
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


if __name__ == '__main__':
    unittest.main()
