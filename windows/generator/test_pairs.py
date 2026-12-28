"""The doors of which only the glass is found.  python -m unittest windows.generator.test_pairs"""
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import pairs


class Glass(unittest.TestCase):
    def test_the_glass_of_a_shop_door_becomes_the_whole_door(self):
        """That of the petrol station's shop: 0.979 wide, 11 cm above its porch."""
        (at, size), = pairs.whole([([0.0, 0.0, 5.5], [0.979, 0.02, 2.014])])
        self.assertAlmostEqual(max(size[:2]), pairs.FRAMED[0])
        self.assertAlmostEqual(at[2] - size[2] / 2, 5.5 - 2.014 / 2 - pairs.FRAMED[2])

    def test_a_whole_door_and_two_leaves_stay_as_they_are(self):
        doors = [([0.0, 0.0, 1.13], [1.22, 0.02, 2.26]), ([5.0, 0.0, 1.1], [0.83, 0.02, 2.0]), ([6.0, 0.0, 1.1], [0.83, 0.02, 2.0])]
        self.assertEqual([tuple(size) for _, size in pairs.whole(doors)], [tuple(size) for _, size in doors])

    def test_the_two_panels_of_a_sliding_door_are_one_door(self):
        """Those of a balcony of ky_27b_build_05, one behind the other; and two leaves in one line are not."""
        (at, size), = pairs.whole([([-31.63, -56.17, 6.07], [0.0, 0.88, 1.94]), ([-31.58, -57.17, 6.07], [0.0, 0.88, 1.94])])
        self.assertAlmostEqual(at[1], -56.67)
        self.assertGreater(size[1], pairs.WIDE)
        self.assertEqual(len(pairs.whole([([0.0, 0.0, 6.07], [0.0, 0.88, 1.94]), ([0.0, 1.0, 6.07], [0.0, 0.88, 1.94])])), 2)


class FrameOf(unittest.TestCase):
    def doorway(self, wide, high=2.42):
        return {'side': 'east', 'low': [6.5, 5.5, 0.0], 'high': [6.5, 5.5 + wide, high], 'pair': True}

    def test_a_doorway_a_little_smaller_than_a_frame_gets_that_frame(self):
        self.assertEqual([pairs.frame_of(self.doorway(wide))[2] for wide in (1.74, 1.84, 1.94, 2.1, 2.7)],
                         ['mint_doorframe_1m65_01a', 'mint_doorframe_1m65_01a', 'mint_doorframe_2m_01a', 'mint_doorframe_2m_01a', 'mint_doorframe_2m6_01a'])

    def test_what_it_leaves_open_is_closed(self):
        over, = pairs.left_open(self.doorway(1.94), 0.0)
        self.assertAlmostEqual(over[0], 5.5)
        self.assertAlmostEqual(over[1], 7.44)
        self.assertAlmostEqual(over[3], 2.42)
        self.assertEqual(pairs.left_open(self.doorway(1.94, 2.2), 0.0), [])
        self.assertEqual(len(pairs.left_open(self.doorway(1.84), 0.0)), 3)


if __name__ == '__main__':
    unittest.main()
