"""Where furniture stands from the wall.  python -m unittest windows.generator.test_furnish"""
import random
import unittest
from types import SimpleNamespace as Any

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import furnish, plans


def room(wide, deep):
    walls = {'west': 0.0, 'east': wide, 'south': 0.0, 'north': deep}
    return Any(x0=0.0, x1=wide, y0=0.0, y1=deep, wide=wide, deep=deep, doors=[], windows=[], wall=walls.get, along=lambda side: (0.0, deep) if side in ('west', 'east') else (0.0, wide))


class Home:
    base = 0.0

    def __init__(self):
        self.stood = []

    def box_of(self, model):
        return (-1.0, -0.9, 0.0), (1.0, 0.0, 0.8)

    def is_reversed(self, model):
        return False

    def stand(self, side, wall, along, model, backwards=False):
        self.stood.append((side, wall, along, model))
        return self.stood[-1]


class FromTheWall(unittest.TestCase):
    def away(self, model, wide, deep):
        out = []
        for seed in range(20):
            space = furnish.Space(Home(), room(wide, deep), random.Random(seed))
            _, side, _ = space.add([model], 0.6)
            out.append(abs(space.home.stood[0][1] - space.room.wall(side)))
            self.assertTrue(all(space.inside(rect) for rect in space.taken))
        return out

    def test_a_sofa_has_air_behind_it_where_there_is_room(self):
        large, small = self.away('prop_am_sofa_03a_3s', 5.0, 4.5), self.away('prop_am_sofa_03a_3s', 3.4, 3.0)
        self.assertTrue(all(0.07 <= one <= 0.17 for one in large) and all(one <= 0.05 for one in small))
        self.assertGreater(len({round(one, 3) for one in large}), 10)

    def test_a_bath_stays_at_the_wall(self):
        self.assertEqual(set(self.away('mint_bath_01a', 5.0, 4.5)), {0.0})


class Lengthwise(unittest.TestCase):
    def test_a_bicycle_goes_along_the_wall(self):
        placed = []
        home = Any(items=[], box_of=lambda model: ((-0.39, -1.02, 0), (0.39, 0.81, 1.14)), put=lambda *thing: placed.append(thing))
        room = plans.Room('garage', 0, 6, 0, 5)
        space = furnish.Space(home, room, random.Random(1))
        side, _ = space.lengthwise('bicycle')
        x0, x1, y0, y1 = space.taken[0]
        self.assertAlmostEqual(max(x1 - x0, y1 - y0), 1.83)
        self.assertLess(min(x1 - x0, y1 - y0), 0.9)
        self.assertEqual((x1 - x0 > 1) == (side in ('north', 'south')), True)
        self.assertEqual(placed[0][4] == 90, side in ('north', 'south'))


if __name__ == '__main__':
    unittest.main()
