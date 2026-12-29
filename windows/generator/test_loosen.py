"""What loosening has to keep right; needs nothing of the game.  python -m unittest windows.generator.test_kitchens windows.generator.test_loosen"""
import random
import unittest

import numpy as np

from . import loosen


def block(x, y, z):
    """A solid thing round its origin: the faces of a box."""
    out = []
    for axis, half in enumerate((x / 2, y / 2, z / 2)):
        a, b = [k for k in range(3) if k != axis]
        for sign in (-1, 1):
            corners = []
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                corner = [0.0, 0.0, 0.0]
                corner[axis], corner[a], corner[b] = sign * half, u * (x / 2, y / 2, z / 2)[a], v * (x / 2, y / 2, z / 2)[b]
                corners.append(corner)
            out += [corners[:3], [corners[0], corners[2], corners[3]]]
    return np.array(out) + [0, 0, z / 2]


class Shapes:
    models = {'prop_am_table_dining_01a': block(1.0, 1.6, 0.75), 'prop_am_chair_wood_04a': block(0.45, 0.45, 0.9), 'mint_wall_partition_01a': block(0.1, 6.0, 2.5),
              'veg_pot_birdofparadise_sml_01': block(0.6, 0.6, 1.0), 'int_con_1_gfa_bathroom_wall_1': block(0.02, 0.5, 0.09)}

    def ready(self, models):
        pass

    def placed(self, item, origin):
        turn = loosen.yaw(item['rotation'])
        c, s = np.cos(turn), np.sin(turn)
        return self.models[item['model']] @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + np.array(item['position']) - origin


def item(model, x, y):
    return {'model': model, 'position': [x, y, 0.0], 'rotation': [0, 0, 0, 1]}


class Loosen(unittest.TestCase):
    def test_a_table_does_not_go_out_of_the_room(self):
        """The wall in the west has a table against its chair; in the east there is a window, whose hole is no wall: the set went half through that."""
        items = [item('mint_wall_partition_01a', 0, 0), item('prop_am_chair_wood_04a', 0.35, 0), item('prop_am_table_dining_01a', 1.05, 0), item('prop_am_chair_wood_04a', 1.75, 0)]
        layout = {'origin': [0, 0, 0], 'rooms': [{'low': [0.05, -3, 0], 'high': [2.05, 3, 2.5]}], 'items': items}
        loosen.loosen(layout, Shapes(), random.Random(1))
        for one in items[1:]:
            self.assertLess(one['position'][0], 2.05 - 0.2)

    def test_with_room_it_comes_off_the_wall(self):
        items = [item('mint_wall_partition_01a', 0, 0), item('prop_am_chair_wood_04a', 0.35, 0), item('prop_am_table_dining_01a', 1.05, 0), item('prop_am_chair_wood_04a', 1.75, 0)]
        layout = {'origin': [0, 0, 0], 'rooms': [{'low': [0.05, -3, 0], 'high': [5.05, 3, 2.5]}], 'items': items}
        loosen.loosen(layout, Shapes(), random.Random(1))
        self.assertGreater(items[2]['position'][0], 1.1)

    def test_a_plant_under_a_window_does_not_take_the_sill_along(self):
        sill = {'model': 'int_con_1_gfa_bathroom_wall_1', 'position': [0.0, 0.1, 0.85], 'rotation': [0, 0, 0, 1], 'stretch': [1, 1, 1]}
        items = [item('veg_pot_birdofparadise_sml_01', 0, 0), sill]
        loosen.loosen({'origin': [0, 0, 0], 'rooms': [{'low': [-3, -3, 0], 'high': [3, 3, 2.5]}], 'items': items}, Shapes(), random.Random(1))
        self.assertNotEqual(items[0]['rotation'], [0, 0, 0, 1])
        self.assertEqual((sill['position'], sill['rotation']), ([0.0, 0.1, 0.85], [0, 0, 0, 1]))

    def test_what_hangs_on_a_wall_stays_as_it_is(self):
        self.assertIsNone(loosen.much('prop_am_fishing_buoys_02b'))
        self.assertIsNotNone(loosen.much('prop_am_chair_wood_04a'))


if __name__ == '__main__':
    unittest.main()
