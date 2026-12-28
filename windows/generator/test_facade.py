import unittest

import numpy as np

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import facade


def board(x0, x1, z0, z1, y=0.0, deep=0.05):
    """A box of twelve triangles, with its front to the south."""
    corner = lambda i: (x1 if i & 1 else x0, y + deep if i & 2 else y, z1 if i & 4 else z0)
    sides = ((0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5), (0, 1, 3, 2), (4, 5, 7, 6))
    return np.array([[corner(a), corner(b), corner(c)] for q in sides for a, b, c in (q[:3], (q[0], q[2], q[3]))], dtype=float)


class Seen(unittest.TestCase):
    def test_a_loose_leaf_is_a_door_and_a_wall_is_not(self):
        found = facade.seen(np.concatenate([board(0, 8, 0, 3), board(2, 3, 0, 2.1, y=-0.1)]))
        self.assertEqual(len(found), 1)
        np.testing.assert_allclose(found[0][0], [2.5, -0.075, 1.05], atol=0.02)

    def test_a_frame_is_taken_off_a_single_door(self):
        (_, size, _), = facade.seen(board(0, 1.3, 0, 2.3))
        np.testing.assert_allclose(size, [1.0, 0.05, 2.13], atol=0.01)

    def test_a_window_is_no_door(self):
        self.assertEqual(facade.seen(board(0, 1.0, 1, 2)), [])

    def test_a_painted_board_is_no_door(self):
        self.assertEqual(facade.seen(board(0, 1.0, 0, 2.1, deep=0)[:2]), [])


class LikeAWall(unittest.TestCase):
    """What the survey calls a door by its collision only is none when the wall goes on there."""
    middle, size = np.array([4.0, 0.0, 1.05]), np.array([1.2, 0.1, 2.1])

    def like_wall(self, *boards):
        triangles = np.concatenate(boards)
        return facade.like_wall(triangles, np.repeat(np.arange(len(boards)), [len(b) for b in boards]), self.middle, self.size, 0, -1)

    def test_a_wall_that_goes_on(self):
        self.assertEqual(self.like_wall(board(0, 8, 0, 3)), (1.0, 1.0))

    def test_a_leaf_of_its_own_stuff(self):
        same, level = self.like_wall(board(0, 8, 0, 3), board(3.4, 4.6, 0, 2.1, y=-0.05))
        self.assertEqual((same, level), (0.0, 0.0))

    def test_a_leaf_of_the_same_stuff_lies_deeper(self):
        around = np.concatenate([board(0, 3.4, 0, 3), board(4.6, 8, 0, 3), board(3.4, 4.6, 0, 2.1, y=0.12)])
        same, level = self.like_wall(around)
        self.assertEqual((same, level), (1.0, 0.0))

    def test_an_open_doorway(self):
        self.assertEqual(self.like_wall(board(0, 3.4, 0, 3), board(4.6, 8, 0, 3)), (0.0, 0.0))


class RestOfTheGlass(unittest.TestCase):
    def pane(self, x0, x1, z0=1.0, z1=2.0, y=0.0):
        return [[[x0, y, z0], [x1, y, z0], [x1, y, z1]], [[x0, y, z0], [x1, y, z1], [x0, y, z1]]]

    def rest(self, *panes):
        return facade.rest_of_the_glass({'side': 'south', 'low': [1.0, 0, 1.0], 'high': [2.0, 0, 2.0]}, np.array([one for pane in panes for one in pane]))

    def test_glass_that_goes_on_beside_a_narrowed_window_goes_whole(self):
        box = self.rest(self.pane(0.7, 2.0))
        self.assertAlmostEqual(box['low'][0], 0.69)
        self.assertAlmostEqual(box['high'][0], 2.01)

    def test_glass_in_the_opening_and_that_of_the_next_window_are_left_alone(self):
        self.assertIsNone(self.rest(self.pane(1.0, 2.0), self.pane(2.0, 3.0), self.pane(0.7, 2.0, y=1.0)))


if __name__ == '__main__':
    unittest.main()
