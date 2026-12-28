import unittest

from windows.generator import sun_room


class SunRoom(unittest.TestCase):
    def layout(self, model):
        x, y, z = -1908.9894, -5390.0222, 3.9066
        inner = {'model': 'prop_am_door_res_13a_l', 'position': [x + 3.0, y - 0.83, z], 'rotation': [0, 0, 0.7, 0.7], 'outside': True, 'door': True}
        other = {'model': 'prop_am_door_res_13a_l', 'position': [x + 6.55, y + 5.6, z], 'rotation': [0, 0, 0.7, 0.7], 'outside': True, 'door': True}
        return {'origin': [x, y, z], 'heading': -29.9979, 'cutout': {'model': model}, 'items': [inner, other]}

    def test_the_door_to_the_garden_opens_and_the_one_behind_it_is_gone(self):
        layout = self.layout('ky_29b_bd_shell')
        self.assertEqual((sun_room.through(layout), sun_room.through(layout)), (2, 0))
        self.assertEqual([item['model'].split('_door_')[1] for item in layout['items']], ['res_13a_l', 'ky29_01a_l', 'ky29_01a_r'])
        left, right = (item['position'] for item in layout['items'][1:])
        self.assertAlmostEqual(left[0], right[0], 1)     # both in one wall, two leaves of a metre apart
        self.assertAlmostEqual(right[1] - left[1], 2.0, 1)
        self.assertEqual(len(layout['hidden']), 2)

    def test_another_building_stays_as_it_is(self):
        layout = self.layout('ky_29_house01')
        self.assertEqual((sun_room.through(layout), len(layout['items'])), (0, 2))
        self.assertNotIn('hidden', layout)


if __name__ == '__main__':
    unittest.main()
