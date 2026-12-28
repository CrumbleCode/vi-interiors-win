import unittest

from windows.generator import beds


class Beds(unittest.TestCase):
    def test_a_frame_gets_its_mattress_and_two_pillows_once(self):
        bed = {'model': 'prop_am_furnset02_bed_queen_01a', 'position': [10.0, 5.0, 0.5], 'rotation': [0, 0, 0.7071068, 0.7071068]}
        lone = {'model': 'prop_am_pillow_queen_megarig_01a', 'position': [10.4, 5.4, 1.1], 'rotation': [0, 0, 0, 1]}
        other = {'model': 'prop_am_pillow_queen_megarig_01a', 'position': [18.0, 5.4, 1.1], 'rotation': [0, 0, 0, 1]}
        once = beds.made([bed, lone, other])
        self.assertEqual(sorted(item['model'][8:14] for item in once), ['furnse', 'mattre', 'pillow', 'pillow', 'pillow'])
        self.assertIn(other, once)
        self.assertEqual(len(beds.made(once)), len(once))
        mattress = next(item for item in once if 'mattress' in item['model'])
        self.assertAlmostEqual(mattress['position'][0], 10.1, 3)        # a quarter turn: what is towards the foot of the bed is to the east
        self.assertAlmostEqual(mattress['position'][1], 5.0, 3)

    def test_another_bed_stays_as_it_is(self):
        items = [{'model': 'prop_am_bed_queen_02a', 'position': [0, 0, 0], 'rotation': [0, 0, 0, 1]}]
        self.assertEqual(beds.made(items), items)


if __name__ == '__main__':
    unittest.main()
