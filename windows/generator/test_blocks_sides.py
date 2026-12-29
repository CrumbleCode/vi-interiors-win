"""Shelves with a bare back stand back to back in the middle of a shop."""
import unittest

from windows.generator import generate  # noqa: F401, first: it sets up the tools
from windows.generator import blocks

SHELF = 'prop_am_shelf_supermarket_01b'
UP, ROUND = (0, 0, 0, 1), (0, 0, 1, 0)


def piece(turn, back, goods):
    return blocks.Piece([(0.0, 2.04, [[SHELF, 1.02, back, 0, *turn], ['prop_am_can_01a', 0.5, goods, 1.2, *turn]])], 0.55, 2.3, 'x')


class Sides(unittest.TestCase):
    def test_goods_on_both_sides(self):
        for turn, back, goods in ((UP, 0.55, 0.3), (ROUND, 0.0, 0.25)):
            made = blocks.both_sides(piece(turn, back, goods))
            things = made.parts[0][2]
            self.assertEqual(len(things), 4)
            backs = {thing[2] for thing in things if thing[0] == SHELF}
            self.assertEqual(len(backs), 1)
            ways = {round(thing[2] - min(backs), 3) for thing in things if thing[0] != SHELF}
            self.assertEqual(len(ways), 2)
            self.assertAlmostEqual(sum(ways), 0)
            self.assertAlmostEqual(made.deep, 1.1)
            self.assertGreaterEqual(min(thing[2] for thing in things), 0)
            self.assertLessEqual(max(thing[2] for thing in things), made.deep)

    def test_other_pieces_stay_as_they_are(self):
        table = blocks.Piece([(0.0, 1.0, [['mint_table_01a', 0.5, 0.5, 0, *UP]])], 1.0, 0.8, 'x')
        self.assertIs(blocks.both_sides(table), table)
        double = blocks.Piece([(0.0, 2.04, [[SHELF, 1.02, 0.55, 0, *UP], [SHELF, 1.02, 0.55, 0, *ROUND]])], 1.1, 2.3, 'x')
        self.assertIs(blocks.both_sides(double), double)


if __name__ == '__main__':
    unittest.main()
