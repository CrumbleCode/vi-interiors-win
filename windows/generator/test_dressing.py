"""What the dressing of furniture has to keep right; needs nothing of the game.  python -m unittest windows.generator.test_dressing"""
import random
import unittest

from .dressing import Dressing, to_the_chair

FLAT = [0, 0, 0, 1]


def dressing(*things):
    one = Dressing.__new__(Dressing)
    one.known, one.sets = {}, {'prop_am_table_side_01a': [[[name, *at, *FLAT] for name, at in things]]}
    one.boxes = {'prop_am_table_side_01a': [-0.3, -0.5, 0, 0.3, 0, 0.6], 'prop_am_table_side_02a': [-0.3, -0.5, 0, 0.3, 0, 0.65],
                 'cup': [-0.04, -0.04, 0, 0.04, 0.04, 0.1], 'book': [-0.15, -0.1, 0, 0.15, 0.1, 0.03], 'can': [-0.03, -0.03, 0, 0.03, 0.03, 0.12]}
    return one


class On(unittest.TestCase):
    def lies(self, *things, model='prop_am_table_side_01a'):
        return {t[0]: t[1] for t in dressing(*things).on(model, random.Random(1))}

    def test_what_sticks_out_over_the_edge_is_left_out(self):
        self.assertEqual(set(self.lies(('cup', (0, -0.2, 0.6)), ('book', (0.25, -0.2, 0.6)))), {'cup'})

    def test_no_two_things_on_one_place(self):
        self.assertEqual(len(self.lies(('cup', (0, -0.2, 0.6)), ('can', (0.01, -0.2, 0.6)))), 1)

    def test_nothing_hangs_in_the_air(self):
        self.assertEqual(self.lies(('cup', (0, -0.2, 0.68))), {})

    def test_a_thing_can_lie_on_another(self):
        self.assertEqual(set(self.lies(('book', (0, -0.2, 0.6)), ('cup', (0, -0.2, 0.63)))), {'book', 'cup'})

    def test_a_piece_of_the_same_size_lends_its_things_at_its_own_height(self):
        self.assertEqual(self.lies(('cup', (0, -0.2, 0.6)), model='prop_am_table_side_02a'), {'cup': (0, -0.2, 0.65)})

    def test_a_laptop_looks_at_the_chair(self):
        box = [-0.2, -0.1, 0, 0.2, 0.2, 0.25]
        at, turned = to_the_chair(box, (0.1, -0.3, 0.75), (0, 0, 1, 0))
        self.assertAlmostEqual(abs(turned[3]), 1)
        self.assertAlmostEqual(at[1], -0.4)                  # its middle stays where it was
        self.assertEqual(to_the_chair(box, (0.1, -0.3, 0.75), (0, 0, 0, 1)), ((0.1, -0.3, 0.75), (0, 0, 0, 1)))


if __name__ == '__main__':
    unittest.main()
