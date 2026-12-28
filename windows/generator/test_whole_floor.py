import unittest
from types import SimpleNamespace

import numpy as np

from windows import copied_game  # noqa: F401  puts the tools in the path
import check
import whole_floor


def mesh(points, triangles, up=1.0):
    return SimpleNamespace(positions=np.array(points, float), triangles=np.array(triangles), streams={'normal': np.tile([0, 0, up], (len(points), 1))})


class Whole(unittest.TestCase):
    def test_the_largest_two_triangles_side_by_side_are_taken(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (5, 0, 0), (5, 1, 0)]
        kept, quad = whole_floor.two_beside(mesh(points, [(0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2)]))
        self.assertEqual(kept, (2, 3))
        self.assertEqual(set(quad), {1, 2, 4, 5})

    def test_which_way_round_a_shape_with_a_dent_goes(self):
        places = np.array([(0, 0, 0), (2, 0.5, 0), (4, 0, 0), (2, 3, 0)], float)            # the first three alone would say the other way
        self.assertFalse(whole_floor.turns_back(np.array([(0, 0, 0), (2, 1, 0), (4, 0, 0), (2, 3, 0)], float), [0, 1, 2, 3]))
        self.assertTrue(whole_floor.turns_back(places, [3, 2, 1, 0]))

    def test_what_faces_down_is_no_floor(self):
        with self.assertRaises(ValueError):
            whole_floor.two_beside(mesh([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 1, 2), (0, 2, 3)], up=-1.0))

    def test_a_floor_that_is_laid_is_as_large_as_its_room_and_no_larger(self):
        model = 'int_hse_kitchen_floor_pattern_01'
        (x, y), size = whole_floor.rectangle_of(model)
        shapes = check.Shapes(None)
        shapes.known[model] = np.array([[(-9, -9, 0), (9, -9, 0), (9, 9, 0)]], float)       # far larger
        item = {'model': model, 'position': [-2 * x, -3 * y, 0], 'stretch': [2, 3, 1], 'laid': True}
        shape = shapes.placed(item, np.zeros(3)).reshape(-1, 3)
        np.testing.assert_allclose(shape.max(axis=0)[:2], [size[0], size[1] * 1.5])
        np.testing.assert_allclose(shape.min(axis=0)[:2], [-size[0], -size[1] * 1.5])
        del item['laid']
        self.assertGreater(shapes.placed(item, np.zeros(3)).max(), 17)


if __name__ == '__main__':
    unittest.main()
