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


if __name__ == '__main__':
    unittest.main()
