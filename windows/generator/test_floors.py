import unittest

import numpy as np

from windows.generator import generate                   # noqa: F401  puts the tools on the path
import floor_pattern


class Pattern(unittest.TestCase):
    places = np.array([[x, y, 0] for x in (0, 1.0, 3.0) for y in (0, 2.0, 4.0)])

    def test_a_pattern_is_found(self):
        np.testing.assert_allclose(floor_pattern.pattern_of(self.places, self.places[:, :2] / 1.5 + 0.3), np.eye(2) / 1.5, atol=1e-6)

    def test_what_is_no_pattern_is_left(self):
        self.assertIsNone(floor_pattern.pattern_of(self.places, self.places[:, :2] ** 2))
        self.assertIsNone(floor_pattern.pattern_of(self.places, np.zeros((9, 2))))


if __name__ == '__main__':
    unittest.main()
