"""What the shop generator has to keep right; needs nothing of the game.  python -m unittest windows.generator.test_shops"""
import unittest

import numpy as np

from . import settle


def box(x0, x1, y0, y1, z0, z1):
    """Its top and bottom, as triangles."""
    return np.array([t for z in (z0, z1) for t in ([(x0, y0, z), (x1, y0, z), (x1, y1, z)], [(x0, y0, z), (x1, y1, z), (x0, y1, z)])], dtype=float)


class Shapes:
    """Of three pieces: a table, a shelf that only has a plank high on the wall, and a small box."""
    models = {'table': box(-0.5, 0.5, -0.5, 0.5, 0, 0.75), 'shelf_wall': box(-0.5, 0.5, -0.2, 0.2, 1.4, 1.45), 'crate': box(-0.1, 0.1, -0.1, 0.1, 0, 0.2), 'cabinet': box(-0.5, 0.5, -0.5, 0.5, 0, 2)}
    models |= {'lava_lamp': box(-0.3, 0.3, -0.3, 0.3, 0, 1.0), 'shelving_single_01a': box(-0.5, 0.5, -0.2, 0.2, 0, 0.05), 'rack': box(-0.6, 0.6, -0.3, 0.3, 0, 2.0),
               'mint_wall_partition_01a': box(-2, 2, -0.05, 0.05, 0, 3.0)}
    boxed = {'cabinet', 'lava_lamp', 'rack'}

    def ready(self, models):
        pass

    def placed(self, item, origin):
        return self.models[item['model']] + item['position'] - origin


def floats(*items):
    return [(item['model'], round(high, 2)) for item, high, _ in settle.floating([{'model': m, 'position': np.array(p, dtype=float)} for m, p in items], np.zeros(3), Shapes())]


class Floating(unittest.TestCase):
    def test_what_is_on_a_table_or_the_floor_stays(self):
        self.assertEqual(floats(('table', (0, 0, 0)), ('crate', (0, 0, 0.75)), ('crate', (3, 0, 0))), [])

    def test_what_is_under_a_shelf_on_the_wall_goes_with_what_is_on_it(self):
        shelf = 'shelf_wall', (0, 0, 0)
        self.assertEqual(floats(shelf, ('crate', (0, 0, 0.75)), ('crate', (0, 0, 0.95)), ('crate', (0, 0, 1.45))), [('crate', 0.75), ('crate', 0.95)])

    def test_in_a_cabinet_of_which_only_the_box_is_known_things_stand(self):
        self.assertEqual(floats(('cabinet', (0, 0, 0)), ('crate', (0, 0, 0.9))), [])

    def test_on_another_thing_of_which_only_the_box_is_known_they_stand_on_top(self):
        lamp = 'lava_lamp', (0, 0, 0)
        self.assertEqual(floats(lamp, ('crate', (0, 0, 0.5))), [('crate', 0.5)])
        self.assertEqual(floats(lamp, ('crate', (0, 0, 1.0))), [])

    def test_a_board_without_legs_hangs_on_a_wall_or_in_a_rack(self):
        board = 'shelving_single_01a', (0, 0, 1.2)
        self.assertEqual(floats(board, ('crate', (0, 0, 1.25)), ('mint_wall_partition_01a', (0, 3, 0))), [('shelving_single_01a', 1.2), ('crate', 1.25)])
        self.assertEqual(floats(board, ('mint_wall_partition_01a', (0, 0.25, 0))), [])
        self.assertEqual(floats(board, ('rack', (0, 0, 0))), [])


if __name__ == '__main__':
    unittest.main()
