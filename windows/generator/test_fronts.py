"""How the front of a shop is read: glass that is too wide for one window, and windows that the survey takes for doors."""
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

from windows.generator import facade, generate


class Glass(unittest.TestCase):
    def test_what_one_window_can_be_stays_one(self):
        self.assertEqual(facade.parted([(np.zeros(3), np.array([4.0, 0, 2]))], 0, 0.0, 4.0), [(0.0, 4.0)])

    def test_a_wide_front_is_parted_where_its_panes_are(self):
        panes = [(np.array([2.0 * k, 0, 0.2]), np.array([2.0 * k + 2, 0, 2])) for k in range(5)]
        out = facade.parted(panes, 0, 0.0, 10.0)
        self.assertEqual(len(out), 5)
        for first, last in out:
            self.assertAlmostEqual((first - facade.PIER) / 2, round((first - facade.PIER) / 2), places=5)
            self.assertLess(last - first, facade.WIDEST)

    def test_one_pane_that_is_too_wide_is_several_windows(self):
        out = facade.parted([(np.zeros(3), np.array([9.0, 0, 2]))], 0, 0.0, 9.0)
        self.assertEqual(len(out), 3)
        self.assertTrue(all(b[0] - a[1] > 0.1 for a, b in zip(out, out[1:])))


class NotDoors(unittest.TestCase):
    def read(self, sill, count):
        doors = [(np.array([0.0, 0, 1.1]), np.array([1.0, 0.05, 2.2]))]
        doors += [(np.array([2.0 + 2 * k, 0, sill + 1.05]), np.array([0.95, 0.05, 2.1])) for k in range(count)]
        panes = [{'side': 'south', 'low': [at[0] - 0.39, 0, sill + 0.11], 'high': [at[0] + 0.39, 0, sill + 2.0]} for at, _ in doors[1:]]
        with mock.patch.object(facade.survey, 'windows_of', lambda building, layout: panes):
            return len(facade.not_doors(SimpleNamespace(layout=None), doors))

    def test_a_row_of_them_over_knee_height_is_of_windows(self):
        self.assertEqual(self.read(0.7, 4), 1)

    def test_doors_to_a_terrace_stay_doors(self):
        self.assertEqual(self.read(0.1, 4), 5)

    def test_what_hangs_right_beside_a_door_is_a_window(self):
        """A clinic had its entrance in a window 0.7 m up, with the real door beside it: no steps fit there."""
        real, window = (np.array([0.0, 0, 1.13]), np.array([1.11, 0.08, 2.27])), (np.array([1.3, 0.09, 1.8]), np.array([1.22, 0.01, 2.15]))
        self.assertEqual(facade.hung_up([real, window]), {1})
        self.assertEqual(facade.hung_up([real, (np.array([3.0, 0.09, 1.8]), window[1])]), set())       # room for steps
        self.assertEqual(facade.hung_up([real, (np.array([1.3, 0.09, 1.2]), window[1])]), set())       # as good as level

    def test_two_are_no_row(self):
        self.assertEqual(self.read(0.7, 2), 3)


class Wings(unittest.TestCase):
    def test_parts_that_are_in_one_another_touch(self):
        self.assertTrue(generate.touch((0, 2, 0, 2), (1, 3, 1, 3)))
        self.assertTrue(generate.touch((0, 2, 0, 2), (2.1, 3, 0, 2)))
        self.assertFalse(generate.touch((0, 2, 0, 2), (3, 4, 0, 2)))


if __name__ == '__main__':
    unittest.main()
