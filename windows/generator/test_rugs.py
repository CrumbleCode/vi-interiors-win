"""One rug never lies over another."""
import math
import unittest

from windows.generator import generate  # noqa: F401, first: it sets up the tools
from windows.generator import loosen


def rug(x, y, turn=0, model='mint_rug_01a', z=0.0):
    return {'model': model, 'position': [x, y, z], 'rotation': [0, 0, math.sin(math.radians(turn) / 2), math.cos(math.radians(turn) / 2)]}


def box(model):
    half = 1.5 if model.endswith('02a') else 1.0
    return (-half, -half, 0), (half, half, 0.02)


class Rugs(unittest.TestCase):
    def left(self, *items):
        layout = {'items': list(items)}
        loosen.one_rug(layout, box)
        return [item['model'] for item in layout['items']]

    def test_the_smaller_goes(self):
        self.assertEqual(self.left(rug(0, 0), rug(2.0, 0, model='mint_rug_02a'), rug(0, 9)), ['mint_rug_02a', 'mint_rug_01a'])

    def test_beside_each_other_or_on_another_floor_they_stay(self):
        self.assertEqual(len(self.left(rug(0, 0), rug(2.05, 0), rug(0, 0, z=3.5))), 3)

    def test_turned_ones_go_by_their_corners(self):
        self.assertEqual(len(self.left(rug(0, 0, 45), rug(2.3, 0))), 1)      # the corner of the turned one goes into the other
        self.assertEqual(len(self.left(rug(0, 0, 45), rug(2.3, 2.3))), 2)


if __name__ == '__main__':
    unittest.main()
