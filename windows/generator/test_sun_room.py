import unittest

from windows.generator import sun_room


class SunRoom(unittest.TestCase):
    def layout(self, model):
        return {'cutout': {'model': model}, 'items': [{'model': 'prop_am_door_res_13a_l', 'door': True}]}

    def test_the_shut_door_to_the_garden_goes_and_ours_stays(self):
        layout = self.layout('ky_29b_bd_shell')
        self.assertEqual((sun_room.through(layout), sun_room.through(layout)), (2, 0))
        self.assertEqual((len(layout['hidden']), len(layout['items'])), (2, 1))

    def test_another_building_stays_as_it_is(self):
        layout = self.layout('ky_29_house01')
        self.assertEqual(sun_room.through(layout), 0)
        self.assertNotIn('hidden', layout)


if __name__ == '__main__':
    unittest.main()
