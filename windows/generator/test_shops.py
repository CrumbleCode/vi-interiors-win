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
    boxed = {'cabinet'}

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


if __name__ == '__main__':
    unittest.main()
