"""The boxes that the game has behind windows: which ones are known as such, and which go out of the building."""
import unittest

import numpy as np

from windows.generator import facade

PANE = (np.array([-0.45, -0.02, 1.0]), np.array([0.45, 0.02, 2.0]), 1)      # in a wall along x


class Pockets(unittest.TestCase):
    def test_a_box_that_starts_at_the_glass(self):
        self.assertTrue(facade.is_pocket(np.array([-0.5, -0.01, 0.95]), np.array([0.5, 0.75, 2.05]), PANE))
        self.assertTrue(facade.is_pocket(np.array([-0.5, -0.75, 0.95]), np.array([0.5, 0.01, 2.05]), PANE), 'on the other side of the wall')

    def test_other_things_near_a_window(self):
        self.assertFalse(facade.is_pocket(np.array([-0.5, -0.05, 0.95]), np.array([0.5, 0.05, 2.05]), PANE), 'its frame')
        self.assertFalse(facade.is_pocket(np.array([-0.5, 0.5, 0.95]), np.array([0.5, 1.2, 2.05]), PANE), 'what stands half a metre from it')
        self.assertFalse(facade.is_pocket(np.array([-3.0, 0.0, 0.0]), np.array([3.0, 1.0, 2.6]), PANE), 'a part of the house')
        self.assertFalse(facade.is_pocket(np.array([-0.2, 0.0, 0.2]), np.array([0.2, 0.6, 1.1]), PANE), 'an air conditioner under it')

    def test_only_those_at_our_rooms_are_cut(self):
        layout = {'origin': [0, 0, 0], 'rooms': [{'low': [-4, 0.2, 0], 'high': [4, 5, 2.5]}], 'cutout': {'boxes': []},
                  'openings': [{'window': True, 'side': 'south', 'low': [-0.45, 0, 1.0], 'high': [0.45, 0, 2.0]}]}
        far, ours, no_opening = (([-0.5, 9.0, 1.0], [0.5, 9.7, 2.0])), ([-0.5, 0.0, 0.95], [0.5, 0.7, 2.05]), ([2.0, 0.0, 0.95], [3.0, 0.7, 2.05])
        self.assertEqual(facade.without_pockets(layout, [far, ours, no_opening]), (2, [[2.5, 0.3, 1.5]]))
        self.assertEqual(layout['cutout']['boxes'][0], {'low': [-0.51, -0.01, 0.94], 'high': [0.51, 0.71, 2.06]})
        self.assertEqual(facade.without_pockets(layout, []), (0, []))


if __name__ == '__main__':
    unittest.main()
