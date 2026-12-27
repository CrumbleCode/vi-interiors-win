import unittest

import numpy as np

from windows.generator import generate

OFF = generate.start_interior.OFF_WALLS


def outline(*corners):
    """Points on the walls between these corners, one after another."""
    out = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        n = round(max(abs(x1 - x0), abs(y1 - y0)) / 0.05)
        out += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
    return np.array(out)


class Largest(unittest.TestCase):
    def box(self, walls, spot, held=None):
        low, high = walls.min(axis=0) + OFF, walls.max(axis=0) - OFF
        return generate.largest(low, high, np.array(spot, float), walls, held)

    def test_an_empty_building_is_used_whole(self):
        low, high = self.box(outline((0, 0), (10, 0), (10, 8), (0, 8)), (5, 1))
        np.testing.assert_allclose(low, [OFF, OFF], atol=0.051)
        np.testing.assert_allclose(high, [10 - OFF, 8 - OFF], atol=0.051)

    # An L: the front door is in the part that sticks out to the south.
    ELL = outline((0, 0), (11, 0), (11, 1), (19, 1), (19, 9), (0, 9))

    def test_the_largest_part_of_an_l(self):
        low, high = self.box(self.ELL, (5, 2))
        self.assertGreater(low[1], 1)
        self.assertGreater(high[0], 18)

    def test_or_the_part_with_the_door(self):
        low, high = self.box(self.ELL, (5, 1.2), held=(1, -1, 0.7))
        self.assertLessEqual(low[1], 0.7)
        self.assertLess(high[0], 11 - generate.OFF_BITS + 0.03)
        self.assertGreater(high[0], 11 - OFF - 0.06)
        self.assertGreater(high[1], 8.5)

    def test_nothing_is_nearer_than_that_to_a_post(self):
        rng = np.random.default_rng(3)
        for _ in range(60):
            posts = rng.uniform(0.6, 9.4, (rng.integers(1, 9), 2))
            spot = np.array([5.0, 5.0])
            found = self.box(np.vstack([outline((0, 0), (10, 0), (10, 10), (0, 10)), posts]), spot)
            if found is None:
                self.assertTrue((np.abs(posts - spot) < OFF + 0.051).all(axis=1).any())
                continue
            low, high = found
            self.assertTrue((low < spot).all() and (high > spot).all())
            near = generate.OFF_BITS - 0.026
            self.assertFalse(((posts > low - near) & (posts < high + near)).all(axis=1).any())


if __name__ == '__main__':
    unittest.main()
