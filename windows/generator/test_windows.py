"""What hangs before windows fits them, and their openings have boards.  python -m unittest windows.generator.test_windows"""
import random
import unittest
from types import SimpleNamespace as Any

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import finish


class Hangs(unittest.TestCase):
    def test_what_has_one_size_only_goes_where_it_fits(self):
        self.assertEqual(finish.that_fits('lamellae', 1.1, 1.25)[1], 1.12)
        self.assertEqual(finish.that_fits('lamellae', 1.85, 1.2)[1], 1.93)
        self.assertIsNone(finish.that_fits('lamellae', 0.7, 1.25))
        self.assertIsNone(finish.that_fits('broken', 1.1, 1.8))

    def test_what_takes_a_size_goes_anywhere(self):
        for wide, tall in ((0.5, 0.7), (1.3, 1.3), (2.6, 1.8)):
            self.assertIsNotNone(finish.that_fits('roller', wide, tall))
            self.assertIsNotNone(finish.that_fits('curtain', wide, tall))

    def test_a_home_has_a_kind_that_most_of_its_windows_can_have(self):
        small = [(0.7, 1.3)] * 4
        kinds = {finish.kind_for(small, ('lamellae', 'roller', None), random.Random(seed)) for seed in range(30)}
        self.assertEqual(kinds, {'roller', None})
        self.assertEqual(finish.kind_for(small, ('lamellae',), random.Random(1)), 'roller')
        self.assertEqual(finish.kind_for([(1.1, 1.25)] * 3 + small[:1], ('lamellae',), random.Random(1)), 'lamellae')


class Lining(unittest.TestCase):
    def made(self, glass):
        home = Any(items=[], base=0.0)
        home.add = lambda model, x, y, z, turn, size=None: home.items.append({'model': model, 'position': [x, y, z], 'rotation': list(turn), 'stretch': size})
        finish.lining(home, finish.Side('x', 3.0, 0.0, 4.0, -1), 1.0, 2.0, 1.0, 2.0, glass, 0)
        return home.items

    def test_all_four_sides_have_boards_that_stay_in_the_wall(self):
        things = self.made(3.4)
        self.assertEqual(len(things), 4)
        for item in things:
            self.assertGreater(item['position'][1] - item['stretch'][0] / 2, 3.0 - 0.001)
            self.assertLess(item['position'][1] + item['stretch'][0] / 2, 3.4)

    def test_a_window_level_with_the_wall_has_none(self):
        self.assertEqual(self.made(3.05), [])


if __name__ == '__main__':
    unittest.main()
