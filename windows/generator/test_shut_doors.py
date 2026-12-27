"""Doors of a building that do not open, seen from inside.  python -m unittest windows.generator.test_shut_doors"""
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import finish, plans, shut_doors


def plan(name='living', **more):
    return plans.Plan({name: plans.Room(name, 0, 5, 0, 4, **more)}, [], 0, [])


def door(start, end, side='south', at=0):
    out = plans.Opening(side, start, end)
    out.at, out.up = at, 0
    return out


class Shut(unittest.TestCase):
    def test_it_takes_the_place_of_the_pane_in_it(self):
        made = plan(windows=[plans.Opening('south', 1.8, 2.4, 0.9, 2.0), plans.Opening('south', 3.4, 4.4, 0.9, 2.0)])
        shut_doors.mark(made, [door(1.5, 2.7)])
        self.assertEqual((len(made.rooms['living'].shut), len(made.rooms['living'].windows)), (1, 1))
        side = next(s for s in finish.sides_of(made.rooms['living']) if s.along == 'x' and s.at == 0)
        self.assertEqual(len(finish.shut_holes(made, side)), 1)

    def test_not_in_a_bathroom_nor_where_a_wall_comes_against_it(self):
        for made, one in ((plan('bath'), door(1.5, 2.7)), (plan(), door(4.2, 5.4)), (plan(), door(1.5, 2.7, 'north', 9))):
            shut_doors.mark(made, [one])
            self.assertEqual(next(iter(made.rooms.values())).shut, [])


if __name__ == '__main__':
    unittest.main()
