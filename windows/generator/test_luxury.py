"""Needs nothing of the game but the sizes of its models.  python -m unittest windows.generator.test_kitchens windows.generator.test_luxury"""
import random
import unittest

from windows.generator import furnish, luxury, plans

BOXES = {luxury.UNIT: ((-0.75, 0.0, 0), (0.75, 0.82, 0.9)), luxury.P + 'piano_01a': ((-0.86, -1.13, 0), (0.83, 1.13, 1.91)), luxury.P + 'piano_bench_01a': ((-0.45, -0.2, 0), (0.45, 0.2, 0.5))}


class Home:
    def __init__(self):
        self.items = []

    def box_of(self, model):
        return BOXES.get(model, ((-0.25, -0.25, 0), (0.25, 0.25, 0.9)))

    def put(self, model, x, y, z, angle):
        self.items.append((model, x, y, z, angle))


def space(wide, deep, doors=(), windows=()):
    room = plans.Room('kitchen', 0.0, wide, 0.0, deep) if not isinstance(plans.Room, type(None)) else None
    room.doors, room.windows = list(doors), list(windows)
    return furnish.Space(Home(), room, random.Random(3))


class Luxury(unittest.TestCase):
    def test_an_island_stands_free_and_its_stools_are_away_from_the_cook(self):
        one = space(6.0, 7.0, [plans.Opening('north', 2.5, 3.5)])
        one.taken.append((0.5, 5.0, 0.0, 0.7))           # the kitchen along the south wall
        self.assertTrue(luxury.island(one))
        units = [i for i in one.home.items if i[0] == luxury.UNIT]
        stools = [i for i in one.home.items if i[0] in luxury.STOOLS]
        self.assertEqual((len(units), len(stools)), (4, 4))
        self.assertGreater(min(i[2] for i in stools), max(i[2] for i in units))
        x0, x1, y0, y1 = one.taken[-1]
        self.assertTrue(x0 >= 0.89 and x1 <= 5.11 and y0 >= 0.7 + 0.89 and y1 <= 7 - 0.89, one.taken[-1])

    def test_a_large_hall_has_a_table_that_one_can_walk_round(self):
        one = space(6.0, 7.0, [plans.Opening('north', 2.5, 3.5)])
        one.bare_wall = lambda *_, **__: None
        self.assertTrue(luxury.entrance(one))
        x0, x1, y0, y1 = one.taken[-1]
        self.assertTrue(x0 >= 0.99 and x1 <= 5.01 and y0 >= 0.99 and y1 <= 6.01)
        table, vase = one.home.items[0], one.home.items[1]
        self.assertEqual(table[1:3], vase[1:3])
        self.assertGreater(vase[3], 0.5)

    def test_no_island_in_a_small_kitchen(self):
        one = space(3.2, 3.2, [plans.Opening('north', 1.0, 2.0)])
        one.taken.append((0.0, 3.2, 0.0, 0.7))
        self.assertFalse(luxury.island(one))
        self.assertEqual(one.home.items, [])

    def test_the_bench_is_before_the_keys(self):
        one = space(9.0, 7.0, [plans.Opening('north', 2.5, 3.5)])
        self.assertTrue(luxury.piano(one))
        (_, px, py, _, angle), (_, bx, by, _, _) = one.home.items
        self.assertAlmostEqual(((bx - px) ** 2 + (by - py) ** 2) ** 0.5, 1.42, places=2)
        x, y = luxury.turned(px, py, angle, 0, -1.42)
        self.assertAlmostEqual(abs(x - bx) + abs(y - by), 0, places=6)

    def test_the_chandelier_leaves_air_under_it(self):
        BOXES.update({luxury.P + 'light_chandelier_02a': ((-1.5, -1.9, -3.46), (1.5, 1.9, 0)), luxury.P + 'light_chandelier_04a': ((-0.8, -0.8, -2.54), (0.8, 0.8, 0))})
        one = space(6.0, 6.0)
        self.assertTrue(luxury.chandelier(one.home, 3, 3, 6.95, one.room))
        self.assertIn('02a', one.home.items[0][0])


class Dressing(unittest.TestCase):
    def test_both_have_a_rack_that_is_full(self):
        BOXES[luxury.RACK] = ((-0.76, -0.38, 0), (0.76, 0.40, 1.42))
        one, hung = space(3.6, 3.6, [plans.Opening('north', 1.5, 2.5)]), []

        class Spot:
            def __init__(self, model):
                self.model = model

            def on(self, model, right=0, front=0, turn=0, z=None):
                hung.append((self.model, model, right, z))

        one.home.is_reversed = lambda model: False
        one.home.stand = lambda side, wall, middle, model, backwards=False: Spot(model)
        self.assertEqual(luxury.dressing(one, ['wardrobe'], ['drawers']), 2)
        clothes = [each for each in hung if each[0] == luxury.RACK]
        self.assertTrue(18 <= len(clothes) <= 24)
        self.assertTrue(all(abs(right) < 0.7 and z == luxury.HANGERS for _, _, right, z in clothes))
        self.assertTrue({model for _, model, _, _ in clothes} & set(luxury.HERS) and {model for _, model, _, _ in clothes} & set(luxury.HIS))


if __name__ == '__main__':
    unittest.main()
