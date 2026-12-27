import unittest

import numpy as np

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import kitchens


def upright(left, right, y, bottom, top):
    a, b, c, d = [left, y, bottom], [right, y, bottom], [right, y, top], [left, y, top]
    return [[a, b, c], [a, c, d]]


class Through(unittest.TestCase):
    fridge = [1.0, 0.0, 0.0], [1.9, 0.9, 1.7]

    def test_a_fridge_in_the_middle_of_the_units(self):
        self.assertGreater(kitchens.through(np.array(upright(0, 4, 0.5, 0, 0.9), float), self.fridge), kitchens.THROUGH)

    def test_a_fridge_at_the_end_of_the_units(self):
        self.assertEqual(kitchens.through(np.array(upright(-2, 1.0, 0.5, 0, 0.9), float), self.fridge), 0)


if __name__ == '__main__':
    unittest.main()
