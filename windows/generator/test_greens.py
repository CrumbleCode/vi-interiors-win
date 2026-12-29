"""Plants that take the place of the usual one.  python -m unittest windows.generator.test_kitchens windows.generator.test_greens"""
import unittest

from windows.generator import greens

BOXES = {greens.USUAL: ((-0.46, -0.32, 0), (0.31, 0.36, 0.84)), 'art': ((-0.5, -0.03, -0.4), (0.5, 0, 0.4)), 'rug': ((-1, -1, 0), (1, 1, 0.01))}
HIGH = {'veg_pot_snakeplant_int_01': 1.84, 'veg_pot_snakeplant_int_02': 1.33, 'veg_pot_corn_int_02': 1.2, 'veg_pot_birdsofpara_int_01': 1.03}
BOXES.update({one: ((-0.3, -0.25, 0), (0.3, 0.3, HIGH.get(one, 0.7))) for one in greens.OTHERS})


def at(model, x, y, z=0.0):
    return {'model': model, 'position': [100 + x, 50 + y, z], 'rotation': [0, 0, 0, 1]}


class Greens(unittest.TestCase):
    def layout(self, *more, openings=()):
        return {'origin': [100, 50, 0], 'items': [*(at(greens.USUAL, 3 * k, 0) for k in range(6)), *more], 'openings': list(openings)}

    def test_no_two_alike_until_all_had_a_turn(self):
        layout = self.layout(at('rug', 0, 0))
        greens.varied(layout, BOXES.get, 'a')
        models = [one['model'] for one in layout['items'][:6]]
        self.assertEqual(len(set(models)), 6)
        self.assertEqual(layout['items'][6]['model'], 'rug')

    def test_low_ones_under_a_painting_and_before_a_window(self):
        window = {'window': True, 'side': 'north', 'low': [102.4, 50.5, 0.7], 'high': [103.6, 50.5, 2.0]}
        for name in 'abcdefgh':
            layout = self.layout(*(at('art', 3 * k, 0.1, 1.5) for k in (0, 2, 3, 4, 5)), openings=[window])
            greens.varied(layout, BOXES.get, name)
            self.assertTrue(all(BOXES[one['model']][1][2] < 1.1 for one in layout['items'][:6]), [one['model'] for one in layout['items'][:6]])


if __name__ == '__main__':
    unittest.main()
