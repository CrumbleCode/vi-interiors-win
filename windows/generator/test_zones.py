"""The parts of a business.  python -m unittest windows.generator.test_zones"""
import random
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import plans, shops, zones


def planned(kind, wide, deep, doors):
    box = plans.Box(0, wide, 0, deep, [plans.Opening(*door) for door in doors], [])
    names = zones.program(kind, box.area)
    with zones.sized(kind, names):
        plan = plans.best_plan(box, random.Random(3), names, tries=6000, fits=lambda rooms: shops.fits(rooms) + zones.cost(kind, rooms))
    return plan, zones.open_up(plan, kind)


class Parts(unittest.TestCase):
    def test_a_doctor_is_not_seen_by_way_of_the_store(self):
        plan, _ = planned('clinic', 10.8, 17.4, [('east', 6.0, 7.9), ('south', 8.0, 9.9)])
        came_from = {inner: outer for outer, inner in plan.links}
        for room in ('exam', 'exam2'):
            way = [room]
            while way[-1] in came_from:
                way.append(came_from[way[-1]])
            self.assertFalse({'store', 'office'} & set(way), plan.links)
        self.assertLess(plan.rooms['store'].area, 34)

    def test_an_animal_doctor_has_room_for_a_table(self):
        plan, _ = planned('vet', 10.9, 14.0, [('north', 1.9, 3.4), ('south', 8.8, 10.5), ('south', 0.4, 2.1), ('north', 7.5, 9.1)])
        self.assertGreater(min(plan.rooms['exam'].area, plan.rooms['exam2'].area), 9.0)
        self.assertGreater(min(plan.rooms['exam'].wide, plan.rooms['exam'].deep, plan.rooms['exam2'].wide, plan.rooms['exam2'].deep), 2.4)

    def test_a_large_pawn_shop_is_no_hall(self):
        plan, _ = planned('pawnbroker', 16.5, 14.3, [('west', 6.6, 7.8)])
        self.assertLess(plan.rooms['shop'].area, 125)
        self.assertGreater(plan.rooms['store'].area, 25)

    def test_the_pool_table_of_a_bar_is_seen_from_the_hall(self):
        plan, opened = planned('bar', 14.2, 11.3, [('south', 3, 4.2)])
        self.assertIn(('shop', 'games'), [pair[:2] for pair in opened])
        for along, first, last, at, middles in plan.walls:           # no doorway is left in what is gone
            self.assertTrue(all(first < middle < last for middle in middles))

    def test_one_walks_through_an_opening_without_a_door(self):
        from windows.generator import furnish
        plan, opened = planned('bar', 14.2, 11.3, [('south', 3, 4.2)])
        spaces = {name: type('Empty', (), {'room': room, 'taken': []}) for name, room in plan.rooms.items()}
        self.assertEqual(furnish.cannot_reach(plan, spaces, (3.6, 0.8)), [])

    def test_a_counter_needs_a_wall(self):
        from windows.generator import plans as p
        bare = p.Room('shop', 0, 8, 0, 9)
        glass = p.Room('shop', 0, 8, 0, 9, windows=[p.Opening(side, a, a + 2, 1, 2) for side in p.OPPOSITE for a in (1, 5)])
        self.assertEqual(zones.counter_wall('coffee', bare), 0)
        self.assertGreater(zones.counter_wall('coffee', glass), 20)

    def test_sharing_the_floor_leaves_the_homes_as_they_were(self):
        before = dict(plans.KINDS)
        with zones.sized('bar', ('shop', 'store')):
            self.assertNotEqual(plans.KINDS['shop'].share, before['shop'].share)
        self.assertEqual(plans.KINDS, before)


class Decent(unittest.TestCase):
    def test_what_does_not_belong_in_a_shop(self):
        self.assertEqual(len(shops.decent([{'model': 'prop_am_magazine_erotic_01b'}, {'model': 'prop_am_till_01a'}])), 1)


if __name__ == '__main__':
    unittest.main()
