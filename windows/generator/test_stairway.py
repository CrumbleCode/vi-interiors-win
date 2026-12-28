"""The wooden stairs round the steel ones.  python -m unittest windows.generator.test_stairway"""
import math
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import finish, stairway

walls = generate.start_interior.rooms


class Home:
    def __init__(self, facing, tall=1.0, height=3.31):
        self.base, self.items = height, []
        self.add(walls.STAIRS, 2.0, 1.0, 0.0, walls.upright(facing), (1, 1, tall))

    def place(self, x, y, z):
        return 100.0 + x, 200.0 + y, 5.0 + z

    def add(self, model, x, y, z, turn, stretch=None, paper=None):
        self.items.append({'model': model, 'position': [100.0 + x, 200.0 + y, 5.0 + z + self.base], 'rotation': list(turn), 'stretch': stretch})


def corners(item):
    x, y, z, w = item['rotation']
    turn = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    wide, thick, long = item['stretch']
    for a in (-wide / 2, wide / 2):
        for b in (-thick / 2, thick / 2):
            for c in (0, long):
                yield [item['position'][k] + turn[k][0] * a + turn[k][1] * b + turn[k][2] * c for k in range(3)]


class Wood(unittest.TestCase):
    def test_it_stays_in_the_hole_of_the_stairs_and_above_the_floor(self):
        for facing, ahead in ((0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (270, (0, -1))):
            home = Home(facing)
            count = stairway.of_wood(home, 'family', 'x')
            self.assertGreater(count, 60)
            self.assertLess(count, 190)
            for item in home.items[1:]:
                for x, y, z in corners(item):
                    x, y, z = x - 102.0, y - 201.0, z - 5.0 - home.base
                    along, aside = x * ahead[0] + y * ahead[1], abs(-x * ahead[1] + y * ahead[0])
                    self.assertLess(aside, walls.STAIRS_HALF, (facing, item))
                    self.assertTrue(-walls.STAIRS_LONG - 0.12 < along < walls.STAIRS_END + 0.06, (facing, along, item))
                    self.assertTrue(-3.31 - 0.12 < z < 1.2, (facing, z, item))

    def test_treads_are_on_the_steps_however_high_the_storey_is(self):
        for tall in (1.0, 1.12):
            home = Home(0, tall, 3.31 * tall)
            stairway.of_wood(home, 'lodge', 'x')
            tops = sorted(item['position'][2] + stairway.TREAD / 2 - 5.0 for item in home.items[1:] if item['stretch'][1] == stairway.TREAD)
            self.assertEqual(len(tops), stairway.STEPS)
            for low, high in zip(tops, tops[1:]):
                self.assertAlmostEqual(high - low, stairway.RISE * tall, places=3)
            self.assertAlmostEqual(tops[-1], home.base + 0.02 * tall, places=1)

    def test_walls_under_them_reach_into_the_low_walls_but_not_over_them(self):
        for facing, room, count in ((0, (-2, 8, -3, 5), 2), (90, (-3, 8, -4, 6), 2), (180, (0, 9, 0.4, 5), 1)):         # the last is along a wall
            home, panels = Home(facing, 1.1, 3.31 * 1.1), []
            home.panel = lambda *where, **how: panels.append((home.base, *where))
            stairway.of_wood(home, 'family', 'x', type('Room', (), dict(zip(('x0', 'x1', 'y0', 'y1'), room))))
            self.assertEqual({one[0] for one in panels}, {0.0})
            self.assertAlmostEqual(home.base, 3.31 * 1.1)
            slope = stairway.RISE / stairway.RUN * 1.1
            sides = [one for one in panels if abs(one[3] - one[2] - 2 * stairway.SIDE) > 1e-6]
            self.assertEqual(len({one[4] for one in sides}), count)
            for _, along, start, end, at, low, high in sides:
                ends = [(v - (2.0 if along == 'x' else 1.0)) * (1 if facing < 180 else -1) for v in (start, end)]
                self.assertGreater(high, 3.31 * 1.1 + slope * max(ends) + stairway.UNDER * 1.1)
                self.assertLess(high, 3.31 * 1.1 + slope * min(ends) + stairway.TOP * 1.1)
                self.assertLess(high, 3.31 * 1.1)

    def test_steel_only_where_it_belongs(self):
        self.assertTrue(stairway.keeps_steel('worn', 3, 'x'))
        self.assertFalse(any(stairway.keeps_steel('grandma', 0, str(n)) for n in range(20)))
        self.assertEqual({stairway.keeps_steel('modern', 0, str(n)) for n in range(20)}, {True, False})


if __name__ == '__main__':
    unittest.main()
