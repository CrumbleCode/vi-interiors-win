import unittest

from windows.generator import stoop


class Foyer(unittest.TestCase):
    ROOM = (0.0, 6.0, 0.0, 8.0)

    def test_it_goes_from_wall_to_wall_and_down_in_low_steps(self):
        made = stoop.foyer('north', 2.0, 8.0, 1.2, 0.59, self.ROOM)
        self.assertEqual((made[0].x0, made[0].x1, made[0].y1, made[0].top), (0.0, 6.0, 8.0, 0.59))
        tops = [block.top for block in made] + [0.0]
        self.assertTrue(all(0 < a - b <= stoop.RISE + 1e-6 for a, b in zip(tops, tops[1:])))

    def test_a_doorway_beside_it_stays_free(self):
        made = stoop.foyer('north', 3.0, 8.0, 1.2, 0.59, self.ROOM, [('west', 7.0)])
        self.assertGreater(made[0].x0, 1.5)
        self.assertEqual(made[0].x1, 6.0)

    def test_a_doorway_further_on_does_not_matter(self):
        self.assertEqual(stoop.foyer('north', 3.0, 8.0, 1.2, 0.59, self.ROOM, [('west', 2.0)])[0].x0, 0.0)

    def test_it_stays_clear_of_the_stairs_and_behind_the_whole_door(self):
        made = stoop.foyer('north', 2.0, 8.0, 1.2, 0.59, self.ROOM, (), (4.0, 6.0, 4.0, 7.5))
        self.assertEqual(made[0].x1, 4.0)
        self.assertLess(made[0].x0, 1.4)

    def test_every_side(self):
        for side, wall in (('north', 8.0), ('south', 0.0), ('west', 0.0), ('east', 6.0)):
            made = stoop.foyer(side, 3.0, wall, 1.2, 0.36, self.ROOM)
            for block in made:
                self.assertTrue(0 <= block.x0 < block.x1 <= 6 and 0 <= block.y0 < block.y1 <= 8, (side, block))


if __name__ == '__main__':
    unittest.main()
