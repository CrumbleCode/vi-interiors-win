"""What the cut of the doorways has to keep right; needs nothing of the game.  python -m unittest windows.generator.test_fakes"""
import unittest

import numpy as np

from . import fakes

DOOR = [{'low': [-0.6, -0.25, 0.0], 'high': [0.6, 0.25, 2.3]}]


def panel(left, right, y, bottom, top):
    a, b, c, d = [left, y, bottom], [right, y, bottom], [right, y, top], [left, y, top]
    return [[a, b, c], [a, c, d]]


class LeftOver(unittest.TestCase):
    def test_what_the_box_takes_is_left_alone(self):
        self.assertEqual(fakes.left_over(np.array(panel(-0.5, 0.5, 0.0, 0.0, 2.2)), DOOR), ([], []))

    def test_a_blind_wider_than_the_door_goes(self):
        more, told = fakes.left_over(np.array(panel(-0.5, 0.5, 0.0, 0.0, 2.2) + panel(-0.68, 0.68, 0.1, 1.0, 2.0)), DOOR)
        self.assertEqual((told, len(more)), ([], 1))
        self.assertTrue(more[0]['low'][0] < -0.68 and more[0]['high'][0] > 0.68 and more[0]['low'][2] > 0.9)

    def test_a_blind_that_hangs_far_over_one_side_goes_too(self):
        more, told = fakes.left_over(np.array(panel(-0.63, 1.14, 0.13, 0.6, 2.36)), DOOR)
        self.assertEqual((told, len(more)), ([], 1))

    def test_a_blind_goes_and_the_wall_behind_it_is_told(self):
        more, told = fakes.left_over(np.array(panel(-0.63, 1.14, 0.13, 0.6, 2.36) + panel(-3.0, 3.0, 0.2, 0.0, 2.6)), DOOR)
        self.assertEqual((len(told), len(more)), (1, 1))
        self.assertLess(more[0]['high'][1], 0.2)

    def test_a_wall_through_the_doorway_is_told_and_not_taken(self):
        more, told = fakes.left_over(np.array(panel(-3.0, 3.0, 0.1, 0.0, 2.6)), DOOR)
        self.assertEqual((more, told[0][0]), ([], 0))
        self.assertGreater(told[0][1], 5)

    def test_what_hangs_beside_the_door_stays(self):
        self.assertEqual(fakes.left_over(np.array(panel(0.9, 1.4, 0.0, 0.5, 2.0)), DOOR), ([], []))


if __name__ == '__main__':
    unittest.main()
