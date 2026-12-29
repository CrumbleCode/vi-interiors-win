"""Steps before a door over the ground.  python -m unittest windows.generator.test_kitchens windows.generator.test_doorstep"""
import unittest

from windows.generator import doorstep


def home(side='south'):
    low, high = {'south': ([-0.6, -3.0, 5.0], [0.6, -3.0, 7.3]), 'east': ([4.0, 1.4, 5.0], [4.0, 2.6, 7.3])}[side]
    return {'origin': [0.0, 0.0, 5.0], 'items': [{'model': 'chair', 'position': [0, 0, 5]}], 'openings': [{'side': side, 'low': low, 'high': high}, {'side': 'north', 'low': [0, 3, 6], 'high': [1, 3, 7], 'window': True}]}


class Steps(unittest.TestCase):
    def test_an_easy_step_and_steps_of_the_building_get_none(self):
        for heights in ([-0.1] * 6, [-0.28] * 6, [-0.2, -0.4, -0.6, -0.8, -0.8, -0.8], [-0.1, -0.1, -0.1, -0.1, -0.1, -3.7]):
            self.assertEqual(doorstep.flight(heights), [], heights)

    def test_no_step_is_high_after_it(self):
        for drop in (0.32, 0.45, 0.55, 0.59, 0.8, 1.0, 1.2):
            tops = {}
            for far, up in doorstep.flight([-drop] * 6):
                tops[far] = max(tops.get(far, -9), up + doorstep.HIGH)
            way = [0.0, *(tops[far] for far in sorted(tops)), -drop]
            self.assertTrue(all(0.0 < a - b <= doorstep.EASY for a, b in zip(way, way[1:])), (drop, way))

    def test_boxes_stand_on_the_ground_before_the_door(self):
        made = home()
        self.assertEqual(doorstep.add(made, 'a', {'a': {'south 0.0 -3.0': [-0.45, -0.45, -0.42, -0.39, -0.38, None]}}), 1)
        box = made['items'][-1]
        self.assertEqual((box['position'][0], round(box['position'][2], 2)), (0.0, 4.55))
        self.assertTrue(-3.5 < box['position'][1] < -3.2 and box['outside'])
        self.assertEqual(doorstep.add(made, 'a', {'a': {'south 0.0 -3.0': [-0.45] * 6}}), 1)
        self.assertEqual(len(made['items']), 2, 'not twice')

    def test_a_door_in_another_wall(self):
        made = home('east')
        self.assertEqual(doorstep.add(made, 'a', {'a': {'east 4.0 2.0': [-0.59] * 6}}), 3)
        self.assertTrue(all(item['position'][0] > 4.2 and item['position'][1] == 2.0 for item in made['items'][1:]))


if __name__ == '__main__':
    unittest.main()
