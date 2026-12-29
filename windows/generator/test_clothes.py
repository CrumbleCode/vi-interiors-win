import unittest

from windows.generator import clothes

BOXES = {'gmt_rail_stand_high_02b': ((-0.46, -0.46, 0), (0.46, 0.47, 1.2)), 'gmt_rail_wall_low_01a': ((-0.5, -0.3, -1), (0.5, 0, 0.05))}


def at(model, x, y, z):
    return {'model': model, 'position': [x, y, z], 'rotation': [0, 0, 0, 1]}


class Clothes(unittest.TestCase):
    def test_a_shirt_comes_up_to_its_rail_and_one_without_is_gone(self):
        rail, low, right, lone = at('gmt_rail_stand_high_02b', 5, 5, 0), at('gmt_tshirt_crew_u_hang_01a', 5.3, 5, 0.83), at('gmt_pants_u_hang_01a', 4.7, 5, 1.17), at('gmt_tshirt_crew_u_hang_01a', 9, 5, 0.83)
        out, up, gone = clothes.hung([rail, low, right, lone], BOXES.get)
        self.assertEqual((len(out), up, gone), (3, 1, 1))
        self.assertAlmostEqual(out[1]['position'][2], 1.17)
        self.assertIs(out[2], right)

    def test_a_low_rail_comes_up_to_what_hangs_over_it(self):
        boxes = {**BOXES, 'gmt_rail_wall_low_01a': ((-0.46, -0.38, -0.04), (0.43, 0, 0.04))}
        rail = at('gmt_rail_wall_low_01a', 0, 0, 0.92)
        shirts, stray = [at('gmt_sweatshirt_crew_u_hang_01a', x, -0.36, 1.31) for x in (-0.3, 0, 0.3)], at('gmt_sweatshirt_crew_u_hang_01a', 0.55, -0.3, 0.89)
        items = [rail, *shirts, stray]
        clothes.to_the_hangers(items, boxes.get)
        self.assertAlmostEqual(rail['position'][2], 1.30)
        self.assertEqual(len(items), 4)

    def test_the_lower_row_of_a_wall_stays_where_it_is(self):
        out, up, gone = clothes.hung([at('gmt_rail_wall_low_01a', 0, 0, 1.6), at('gmt_tshirt_crew_u_hang_01a', 0, -0.1, 1.2)], BOXES.get)
        self.assertEqual((len(out), up, gone), (2, 0, 0))


if __name__ == '__main__':
    unittest.main()
