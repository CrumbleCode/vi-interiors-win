"""A door of a villa is of glass where that of the building is."""
import unittest

from windows.generator import generate  # noqa: F401, first: it sets up the tools
from windows.generator import villa as villas


class Glass(unittest.TestCase):
    def setUp(self):
        rooms = villas.Storey({'hall': [(-4, 4, 0, 5)]}, [], [])
        self.villa = villas.Villa(model='x', floor=-2.0, height=3.0, ceiling=2.5, below=rooms, above=villas.Storey({}, [], []), stairs=None,
                                  doors=[('south', 0.0, -0.3, 0.1, 2.0, 2.2), ('west', 3.0, -4.3, 0.0, 1.1, 2.2)])
        self.villa.panes = [('south', (-0.95, -0.3, -1.7), (0.95, -0.3, 0.2))]

    def test_how_much(self):
        self.assertGreater(villas.glass_in(self.villa, self.villa.doors[0]), 0.75)
        self.assertEqual(villas.glass_in(self.villa, self.villa.doors[1]), 0)

    def test_only_those(self):
        items = [{'model': 'prop_am_door_res_08a_l', 'door': True, 'position': [9.0, 19.7, 5.1]}, {'model': 'prop_am_door_res_08a_r', 'door': True, 'position': [11.0, 19.7, 5.1]},
                 {'model': 'one', 'door': True, 'position': [5.7, 23.5, 5.0]}, {'model': 'one', 'position': [10.0, 19.7, 5.0]}]
        self.assertEqual(villas.glass_doors(items, self.villa, (10, 20, 5), 'one'), 2)
        self.assertEqual([item['model'][-5:] for item in items], ['01a_l', '01a_r', 'one', 'one'])


if __name__ == '__main__':
    unittest.main()
