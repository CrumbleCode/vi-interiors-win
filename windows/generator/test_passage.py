import unittest

import numpy as np

from windows.generator import generate, passage  # noqa: F401  (generate first: it says where the tools are)

WALL, CHAIR, HEAP, BED = 'prefab_am_wall_partition_04c', 'prop_am_chair_wood_04a', 'prop_am_rub_litter_05a', 'prop_am_bed_queen_02a'
FLOOR = 'int_brm_2_floor_tile'


def block(x0, x1, y0, y1, z0, z1):
    """The triangles of a box, closed enough for points all over it."""
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], dtype=float)
    return c[np.array([[0, 1, 3], [0, 3, 2], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 3, 7], [1, 7, 5]])]


class Shapes:
    def ready(self, models):
        pass

    def placed(self, item, origin):
        return block(*item['box'])


def layout(*things):
    """Two rooms of 4 by 4 with a wall between them, open from 1.5 to 2.5; the front door is in the west."""
    items = [(FLOOR, (0, 8, 0, 4, -0.02, 0)), (WALL, (3.95, 4.05, 0, 1.5, 0, 2.6)), (WALL, (3.95, 4.05, 2.5, 4, 0, 2.6)), *things]
    return {'origin': [0, 0, 0], 'heading': 0, 'rooms': [{'low': [0, 0, 0], 'high': [8, 4, 2.6]}], 'openings': [{'room': 0, 'side': 'west', 'low': [0, 1.5, 0], 'high': [0, 2.5, 2.2]}],
            'items': [{'model': model, 'position': [(box[0] + box[1]) / 2, (box[2] + box[3]) / 2, box[4]], 'rotation': [0, 0, 0, 1], 'box': box} for model, box in things and items or items]}


class Passage(unittest.TestCase):
    def test_an_open_way_costs_nothing(self):
        one = layout()
        self.assertEqual((passage.shut_off(one, Shapes()), passage.clear(one, Shapes())), ([], []))

    def test_a_chair_in_the_doorway_goes_with_what_is_on_it(self):
        one = layout((CHAIR, (3.7, 4.3, 1.7, 2.3, 0, 0.9)), ('prop_am_cushion_04a', (3.8, 4.2, 1.8, 2.2, 0.45, 0.6)))
        self.assertEqual(len(passage.shut_off(one, Shapes())), 1)
        self.assertCountEqual(passage.clear(one, Shapes()), [CHAIR, 'prop_am_cushion_04a'])
        self.assertEqual(passage.shut_off(one, Shapes()), [])

    def test_the_cheapest_goes(self):
        # Two ways round a table that stays: past a heap of litter, or past a chair.
        one = layout((BED, (3.5, 4.5, 1.9, 2.1, 0, 0.6)), (HEAP, (3.7, 4.3, 1.5, 1.85, 0, 0.3)))
        self.assertNotIn(BED, passage.clear(one, Shapes()))

    def test_a_bed_stays_and_it_is_told(self):
        one = layout((BED, (3.2, 4.8, 1.5, 2.5, 0, 0.6)))
        self.assertEqual(passage.clear(one, Shapes()), [])
        self.assertEqual(len(passage.shut_off(one, Shapes())), 1)

    def test_walls_and_kitchens_have_no_price(self):
        for model in (WALL, BED, 'prop_am_fridge_01c', 'int_con_1_gfa_kitchen_counter', 'mint_sink_steel_01a'):
            self.assertIsNone(passage.weight(model))
        self.assertLess(passage.weight(HEAP), passage.weight(CHAIR))


if __name__ == '__main__':
    unittest.main()
