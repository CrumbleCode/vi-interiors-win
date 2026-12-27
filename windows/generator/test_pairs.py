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


if __name__ == '__main__':
    unittest.main()
