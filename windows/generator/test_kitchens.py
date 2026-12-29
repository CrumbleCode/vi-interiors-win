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


class Solid(unittest.TestCase):
    def test_the_units_are_solid_where_they_were_put(self):
        main, turn = ['units', 0.0, 0.0, 0.0, 0, 0, 0, 1], [0, 0, 0.70710678, 0.70710678]
        kitchen = kitchens.Kitchen([main, ['prop_am_cooker_01a', 1.3, 0.3, 0.0, 0, 0, 0, 1], ['prop_am_kettle_01a', 0.4, 0.3, 0.9, 0, 0, 0, 1]],
                                   [[0.0, 1.0, 0.0, 0.6], [1.0, 1.6, 0.0, 0.6]], [], [], ['south'], [0, 1.6, 0, 0.6], 2.2, ['cooker'])
        layout = {'origin': [100, 200, 5], 'rooms': [{'low': [90, 190, 5], 'high': [110, 210, 8]}, {'low': [50, 190, 5], 'high': [60, 210, 8]}],
                  'items': [{'model': 'units', 'position': [103, 204, 5], 'rotation': turn}]}
        self.assertEqual(kitchens.make_solid(layout, {'one': kitchen}), 1)                # not where the cooker is
        box = layout['rooms'][0]['floors'][0]
        np.testing.assert_allclose(box['low'], [102.45, 204.05, 5], atol=1e-3)            # a quarter turn to the left
        np.testing.assert_allclose(box['high'], [102.95, 204.95, 5.895], atol=1e-3)


if __name__ == '__main__':
    unittest.main()
