import math
import unittest

from windows.generator import ground


class Places(unittest.TestCase):
    def test_every_room_is_covered_and_no_place_goes_far_past_it(self):
        boxes = [(0, 12, 0, 6), (8, 12, 6, 15)]
        spots = ground.places(boxes)
        for a, b, c, d in boxes:
            for x in (a, (a + b) / 2, b):
                for y in (c, (c + d) / 2, d):
                    self.assertTrue(any(math.hypot(x - u, y - v) <= ground.SIZES[size] + 0.2 for size, u, v in spots), (x, y))
        for size, x, y in spots:
            beside = min(math.hypot(max(a - x, x - b, 0), max(c - y, y - d, 0)) for a, b, c, d in boxes)
            self.assertLess(beside, ground.WAY_OUT + 0.3)
        self.assertLess(len(spots), 9)


if __name__ == '__main__':
    unittest.main()
