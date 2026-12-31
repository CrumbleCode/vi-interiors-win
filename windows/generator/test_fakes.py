"""What the cut of the doorways has to keep right; needs nothing of the game.  python -m unittest windows.generator.test_fakes"""
import json
import unittest
from pathlib import Path

import numpy as np

from . import fakes

DOOR = [{'low': [-0.6, -0.25, 0.0], 'high': [0.6, 0.25, 2.3]}]


def panel(left, right, y, bottom, top):
    a, b, c, d = [left, y, bottom], [right, y, bottom], [right, y, top], [left, y, top]
    return [[a, b, c], [a, c, d]]


class Curtains(unittest.TestCase):
    def test_a_curtain_goes_as_a_whole_but_a_post_and_a_leaf_stay(self):
        layout = {'rooms': [{'boxes': [{'low': [-3.0, -5.0, 0.0], 'high': [3.0, 0.0, 3.0]}]}], 'openings': [{'side': 'north', 'low': [-0.8, 0.3, 0.0], 'high': [0.8, 0.3, 2.3]}]}
        fold = lambda left, right, y, deep: panel(left, right, y, 0.0, 2.8) + [[[left, y, 0.0], [right, y + deep, 0.0], [right, y, 2.8]]]
        self.assertEqual(len(fakes.curtains(layout, np.array(fold(-1.0, -0.6, 0.0, 0.1)))), 1)
        self.assertEqual(fakes.curtains(layout, np.array(fold(-0.9, -0.84, 0.0, 0.1))), [], 'a post')
        self.assertEqual(fakes.curtains(layout, np.array(fold(-0.6, 0.6, 0.0, 0.1))), [], 'a leaf')


class Wings(unittest.TestCase):
    def test_a_wing_of_a_large_house_is_a_part_of_it_and_its_pool_is_not(self):
        real, fakes.of_buildings = fakes.of_buildings, lambda lists: dict.fromkeys(['x_mansion01', 'x_mansion01_a', 'x_mansion01_a_details', 'x_mansion01_02', 'x_mansion01_pool', 'x_mansion01_walls',
                                                                                    'y_house', 'y_house_a'], [])
        try:
            parts = fakes.parts_of({'model': 'x_mansion01'}, '')
            self.assertTrue({'x_mansion01_a', 'x_mansion01_a_details', 'x_mansion01_02'} <= set(parts))
            self.assertFalse({'x_mansion01_pool', 'x_mansion01_walls'} & set(parts))
            known = set(fakes.of_buildings(''))
            self.assertEqual(known & set(parts), known & set(fakes.parts_of({'model': 'x_mansion01_a'}, '')), 'found with a wing')
            self.assertNotIn('y_house_a', fakes.parts_of({'model': 'y_house'}, ''), 'an ordinary home stays as it is')
        finally:
            fakes.of_buildings = real


class LeftOver(unittest.TestCase):
    def test_a_step_before_a_door_stays(self):
        foot = np.array([7.29, 10.55, 0.23])
        self.assertTrue(fakes.is_step(np.array([7.21, 10.77, -0.31]), np.array([8.78, 11.88, 0.42]), foot, 1))
        self.assertFalse(fakes.is_step(np.array([7.3, 10.7, 0.2]), np.array([8.6, 10.9, 2.6]), foot, 1), 'the old door')
        self.assertFalse(fakes.is_step(np.array([7.3, 10.7, 0.2]), np.array([8.6, 10.9, 0.3]), foot, 1), 'its threshold')

    def test_a_pane_that_goes_on_over_the_door_goes_in_a_large_house_only(self):
        pane = np.array(panel(-0.58, 0.58, 0.0, 0.1, 3.2))
        self.assertEqual(len(fakes.left_over(pane, DOOR, True)[0]), 1)
        self.assertEqual(fakes.left_over(pane, DOOR)[0], [])
        self.assertEqual(fakes.left_over(np.array(panel(-1.6, 1.6, 0.0, 0.1, 3.2)), DOOR, True)[0], [], 'a wall')

    def test_a_box_inside_another_is_not_cut_twice(self):
        large, small = {'low': [-1, -0.1, 0], 'high': [1, 0.1, 3]}, {'low': [-0.5, -0.1, 0], 'high': [0.5, 0.1, 3]}
        self.assertEqual(fakes.that_cut(np.array(panel(-0.4, 0.4, 0.0, 0.1, 2.0)), [large, small]), [large])

    def test_what_the_box_takes_is_left_alone(self):
        self.assertEqual(fakes.left_over(np.array(panel(-0.5, 0.5, 0.0, 0.0, 2.2)), DOOR), ([], []))

    def test_a_blind_wider_than_the_door_goes(self):
        more, told = fakes.left_over(np.array(panel(-0.5, 0.5, 0.0, 0.0, 2.2) + panel(-0.68, 0.68, 0.1, 1.0, 2.0)), DOOR)
        self.assertEqual((told, len(more)), ([], 1))
        self.assertTrue(more[0]['low'][0] < -0.68 and more[0]['high'][0] > 0.68 and more[0]['low'][2] > 0.9)

    def test_a_blind_that_hangs_far_over_one_side_goes_too(self):
        more, told = fakes.left_over(np.array(panel(-0.63, 1.14, 0.13, 0.6, 2.36)), DOOR)
        self.assertEqual((told, len(more)), ([], 1))

    def test_a_blind_goes_and_the_wall_behind_it_is_told(self):
        more, told = fakes.left_over(np.array(panel(-0.63, 1.14, 0.13, 0.6, 2.36) + panel(-3.0, 3.0, 0.2, 0.0, 2.6)), DOOR)
        self.assertEqual((len(told), len(more)), (1, 1))
        self.assertLess(more[0]['high'][1], 0.2)

    def test_a_wall_through_the_doorway_is_told_and_not_taken(self):
        more, told = fakes.left_over(np.array(panel(-3.0, 3.0, 0.1, 0.0, 2.6)), DOOR)
        self.assertEqual((more, told[0][0]), ([], 0))
        self.assertGreater(told[0][1], 5)

    def test_what_hangs_beside_the_door_stays(self):
        self.assertEqual(fakes.left_over(np.array(panel(0.9, 1.4, 0.0, 0.5, 2.0)), DOOR), ([], []))



class AcrossRooms(unittest.TestCase):
    ROOMS = [(np.array([0.12, 0.12, 0.12]), np.array([3.88, 3.88, 2.88])), (np.array([4.12, 0.12, 0.12]), np.array([7.88, 3.88, 2.88]))]

    @staticmethod
    def sheet(x0, x1, y, top):
        a, b, c, d = (x0, y, 0), (x1, y, 0), (x1, y, top), (x0, y, top)
        return np.array([[a, b, c], [a, c, d]], float)

    def test_a_face_right_through_two_rooms_goes(self):
        self.assertEqual(len(fakes.across_rooms(self.sheet(1, 7, 2, 3), self.ROOMS)), 1)

    def test_what_is_seen_outside_as_well_stays(self):
        self.assertEqual(fakes.across_rooms(self.sheet(6, 14, 2, 3), self.ROOMS), [])



class SweptAway(unittest.TestCase):
    def test_a_door_where_the_map_has_the_same_one_becomes_another(self):
        door = {'model': 'prop_am_door_res_13a_l', 'position': [12.0, 20.0, 5.0], 'door': True}
        layout = {'origin': [10.0, 20.0, 5.0], 'heading': 90.0, 'items': [door, {**door, 'position': [16.0, 20.0, 5.0]}],
                  'hidden': [{'model': 'prop_am_door_res_13a_l', 'position': [10.0, 22.0, 5.0]}]}
        self.assertEqual(fakes.other_doors(layout, {'prop_am_door_res_13a': 'prop_am_door_res_12c'}), 1)
        self.assertEqual([item['model'][-4:] for item in layout['items']], ['2c_l', '3a_l'.rjust(4)])
        self.assertEqual(fakes.swept_away(layout), [])

    def test_no_door_of_ours_is_hidden_with_the_maps(self):
        for path in (Path(fakes.__file__).parents[1] / 'interiors').glob('*.json'):
            with self.subTest(path.stem):
                self.assertEqual([item['model'] for item in fakes.swept_away(json.loads(path.read_text(encoding='utf-8'))) if item.get('door')], [])


if __name__ == '__main__':
    unittest.main()
