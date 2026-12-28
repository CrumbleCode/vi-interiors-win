"""The part of a house that sticks out.  python -m unittest windows.generator.test_annex"""
import unittest

import numpy as np

from windows.generator import generate                   # puts the tools on the path
from windows.generator import annex


def line(x0, y0, x1, y1):
    count = int(max(abs(x1 - x0), abs(y1 - y0)) / 0.05) + 1
    return np.c_[np.linspace(x0, x1, count), np.linspace(y0, y1, count)]


# A house of 10 by 8 metres with a porch of 4 by 3 against its east side, and nothing between the two.
HOUSE = np.vstack([line(0, 0, 10, 0), line(0, 8, 10, 8), line(0, 0, 0, 8), line(10, 0, 10, 2), line(10, 6, 10, 8), line(10, 2, 13, 2), line(10, 6, 13, 6), line(13, 2, 13, 6)])
BOX = 0.16, 9.84, 0.16, 7.84


class Finding(unittest.TestCase):
    def test_the_porch_with_the_front_door(self):
        found = annex.find(HOUSE, BOX, ((13.0, 4.0), 'east', 1.2), generate.largest)
        self.assertEqual(found.side, 'east')
        self.assertGreater(found.last - found.first, 3.3)
        x0, x1, y0, y1 = found.box(BOX)
        self.assertGreater(x0, BOX[1])
        self.assertLess(x1, 13.0)
        self.assertGreater(y0, 2.0)
        self.assertLess(y1, 6.0)

    def test_a_wall_between_the_two_keeps_them_apart(self):
        self.assertIsNone(annex.find(np.vstack([HOUSE, line(10, 2, 10, 6)]), BOX, ((13.0, 4.0), 'east', 1.2), generate.largest))

    def test_a_door_in_the_house_itself_needs_none(self):
        self.assertIsNone(annex.find(HOUSE, BOX, ((5.0, 0.0), 'south', 1.2), generate.largest))


class Beside(unittest.TestCase):
    def test_a_part_without_a_door_follows_the_shape_of_the_house(self):
        found = annex.beside(HOUSE, BOX, lambda rect: True, generate.largest)
        self.assertEqual((found.side, found.door), ('east', False))
        self.assertGreater(found.area, 7)

    def test_not_out_in_the_garden(self):
        self.assertIsNone(annex.beside(HOUSE, BOX, lambda rect: False, generate.largest))
        porch = np.vstack([line(0, 0, 10, 0), line(0, 8, 10, 8), line(0, 0, 0, 8), line(10, 0, 10, 2), line(10, 6, 10, 8), line(12.9, 2, 13, 2), line(12.9, 6, 13, 6)])
        self.assertIsNone(annex.beside(porch, BOX, lambda rect: True, generate.largest))


class Several(unittest.TestCase):
    def test_a_side_that_has_one_gets_no_second(self):
        self.assertIsNone(annex.beside(HOUSE, BOX, lambda rect: True, generate.largest, {'east'}))

    def test_who_comes_in_through_a_part_comes_from_there(self):
        door = generate.plans.Opening('south', 2, 3)
        front, back = annex.Annex('east', 2, 6, 3), annex.Annex('north', 1, 4, 2, False)
        doors, ways = generate.with_ways([door], [front, back])
        self.assertEqual([one.side for one in doors], ['east', 'south', 'north'])
        self.assertEqual([way.side for way in ways], ['east', 'north'])


class Doors(unittest.TestCase):
    def test_a_door_that_comes_out_in_a_bathroom_stays_shut(self):
        opening = lambda side, x, y: {'side': side, 'low': [x - 0.6 * (side in 'south north'), y - 0.6 * (side in 'west east'), 0], 'high': [x + 0.6 * (side in 'south north'), y + 0.6 * (side in 'west east'), 2.2]}
        start = {'origin': [0, 0, 0], 'openings': [opening('south', 3, 0), opening('west', 0, 5)], 'doorways': ['a', 'b'], 'cutout': {'boxes': ['a', 'b']}}
        door = generate.plans.Opening('west', 4.4, 5.6)
        door.outer = True
        plan = generate.plans.Plan({'bath': generate.plans.Room('bath', 0, 2, 4, 6, [door])}, [], 0, [])
        self.assertEqual(generate.wrong_door(plan, start), 1)
        self.assertEqual(generate.without_door(start, 1)['doorways'], ['a'])


class ShopFront(unittest.TestCase):
    STARTS = {None: ((226, 2, None, None, 3, [0, 1]), {}), 0: ((226, 2, None, None, 3, [0, 1]), {}), 1: ((226, 2, None, None, 3, [0, 1]), {}), 2: ((21, 1, None, None, 3, [2]), {}), 3: 'shut'}

    def test_not_through_a_porch(self):
        self.assertEqual(generate.with_shop_front([2.6, 1.0, 3.0, 2.9], self.STARTS.get)[0][0], 226)

    def test_not_what_can_be_no_shop(self):
        self.assertEqual(generate.with_shop_front([2.6, 1.0, 3.0, 2.9], self.STARTS.get, lambda found: found[0][0] < 100)[0][0], 21)

    def test_none_when_no_door_like_a_front_opens(self):
        self.assertIsNone(generate.with_shop_front([0.4, 0.2, 3.0, 2.9], self.STARTS.get))


class Niches(unittest.TestCase):
    # the wall of the house is at y -0.9, ours is at y 0; there is a post beside the windows
    WALLS = np.vstack([line(0, -0.9, 10, -0.9), line(0, 8, 10, 8), line(0, -0.9, 0, 8), line(10, -0.9, 10, 8), line(6, -0.9, 6, -0.1)])
    ROOM = 0.16, 9.84, 0.0, 7.84

    def test_a_room_goes_on_to_a_window_that_is_deep_in_the_wall(self):
        found = annex.niche(self.WALLS, self.ROOM, 'south', [(1.5, 2.5, -0.9), (3.5, 4.5, -0.9)])
        self.assertEqual((found.side, found.door), ('south', False))
        self.assertTrue(found.first < 1.5 and 4.5 < found.last < 6.0, found)
        low = found.box(self.ROOM)[2]
        self.assertTrue(-0.9 < low < -0.6, low)

    def test_it_stops_before_the_casing_of_the_window(self):
        walls = np.vstack([self.WALLS, line(1.5, -0.6, 2.5, -0.6)])
        low = annex.niche(walls, self.ROOM, 'south', [(1.5, 2.5, -0.9)]).box(self.ROOM)[2]
        self.assertTrue(-0.6 < low < -0.5, low)

    def test_none_where_the_window_is_near_or_a_post_is_before_it(self):
        self.assertIsNone(annex.niche(self.WALLS, self.ROOM, 'south', [(1.5, 2.5, -0.35)]))
        self.assertIsNone(annex.niche(self.WALLS, self.ROOM, 'south', [(5.5, 6.5, -0.9)]))


if __name__ == '__main__':
    unittest.main()
