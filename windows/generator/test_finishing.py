import math
import unittest
from types import SimpleNamespace as Any

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import bathrooms, finish, furnish, kitchens

import build_room_pack as room_pack                       # noqa: E402
import building_cut                                      # noqa: E402


def room(wide=4.0, deep=3.0, doors=(), windows=()):
    walls = {'west': 0.0, 'east': wide, 'south': 0.0, 'north': deep}
    return Any(x0=0.0, x1=wide, y0=0.0, y1=deep, wide=wide, deep=deep, doors=list(doors), windows=list(windows), wall=walls.get,
               along=lambda side: (0.0, deep) if side in ('west', 'east') else (0.0, wide))


def door(side, start, end):
    return Any(side=side, start=start, end=end)


class Way(unittest.TestCase):
    DOORS = door('west', 1.0, 2.0), door('east', 1.0, 2.0)

    def space(self, taken=()):
        return Any(room=room(doors=self.DOORS), taken=list(taken), goals=[])

    def test_an_empty_room_can_be_crossed(self):
        self.assertTrue(kitchens.leaves_a_way(self.space(), []))

    def test_cabinets_across_the_room_are_refused(self):
        self.assertFalse(kitchens.leaves_a_way(self.space(), [(1.8, 2.4, 0.0, 3.0)]))
        self.assertTrue(kitchens.leaves_a_way(self.space(), [(1.8, 2.4, 0.0, 1.9)]))

    def test_the_front_of_a_cooker_must_be_reached(self):
        behind = [(2.6, 2.8, 0.0, 3.0)]
        only_one = Any(room=room(doors=self.DOORS[:1]), taken=[], goals=[])
        self.assertTrue(kitchens.leaves_a_way(only_one, behind, [(1.6, 2.0, 1.2, 1.6)]))
        self.assertFalse(kitchens.leaves_a_way(only_one, behind, [(3.2, 3.6, 1.2, 1.6)]))


class Turns(unittest.TestCase):
    def test_four_quarters_are_none(self):
        box = -1.0, 2.0, -0.5, 0.25
        self.assertEqual(kitchens.turned(box, 4), box)

    def test_a_side_turns_with_the_box(self):
        west_edge = kitchens.turned((-1.0, -0.9, -0.5, 0.5), 1)          # what was at the west
        self.assertEqual(kitchens.TURNED['west'], 'south')
        self.assertLess(west_edge[3], -0.8)


class Baths(unittest.TestCase):
    def dressed(self, middle, model='mint_bath_01a'):
        home = Any(items=[], base=0.0, ceiling=2.6, place=lambda x, y, z: (x, y, z))
        home.items.append({'model': model, 'position': [middle, 3.0, 0.0], 'rotation': [0, 0, 0, 1]})
        home.add = lambda model, x, y, z, turn, scale=None: home.items.append({'model': model, 'position': [x, y, z], 'rotation': list(turn), 'stretch': scale})
        space = Any(home=home, room=room(), taken=[], rng=generate.random.Random(1), inside=lambda rect: True)
        bathrooms.dress(space, 'bath')
        return home.items[1:]

    def test_every_rotation_has_length_one(self):
        for item in self.dressed(0.87) + self.dressed(2.0):
            self.assertAlmostEqual(math.hypot(*item['rotation']), 1, places=4)

    def test_tap_and_shower_are_at_the_end_that_has_a_wall(self):
        for middle, wall in ((0.87, 0.0), (4 - 0.87, 4.0)):
            things = self.dressed(middle)
            showers = [i for i in things if 'shower' in i['model']]
            self.assertTrue(showers)
            for item in showers:
                self.assertAlmostEqual(item['position'][0], wall, places=2)

    def test_a_bath_without_a_wall_at_its_ends_has_no_shower_but_two_sides(self):
        things = self.dressed(2.0)
        self.assertFalse([i for i in things if 'shower' in i['model']])
        self.assertGreaterEqual(len([i for i in things if i.get('stretch')]), 2)


class Showers(unittest.TestCase):
    def made(self, seed):
        home = Any(items=[], base=0.0, place=lambda x, y, z: (x, y, z))

        def add(model, x, y, z, turn, size=None):
            home.items.append({'model': model, 'position': [x, y, z], 'rotation': list(turn), 'stretch': size})
        home.add, home.stand = add, lambda side, wall, middle, model: add(model, 0, 0, 0, (0, 0, 0, 1)) or home.items[-1]
        space = furnish.Space(home, room(), generate.random.Random(seed))
        return home, bathrooms.shower(space)

    def test_everything_of_it_is_on_its_tray(self):
        for seed in range(12):
            home, found = self.made(seed)
            self.assertIsNotNone(found)
            (base, rect), = home.wet
            self.assertEqual(sum(item['model'] == bathrooms.GLASS for item in home.items), 1)
            for item in home.items[:-1]:
                x, y, _ = item['position']
                self.assertTrue(rect[0] - 0.01 < x < rect[1] + 0.01 and rect[2] - 0.01 < y < rect[3] + 0.01, (seed, item, rect))

    def test_no_wood_along_the_floor_in_it_and_no_socket_near_it(self):
        home, (_, side, _) = self.made(3)
        (_, rect), = home.wet
        sides = [finish.Side('y', 0.0, 0.0, 3.0, 1), finish.Side('y', 4.0, 0.0, 3.0, -1), finish.Side('x', 0.0, 0.0, 4.0, 1), finish.Side('x', 3.0, 0.0, 4.0, -1)]
        self.assertEqual(sum(len(finish.in_shower(home, one)) for one in sides), 2)
        home.items = [{'model': 'mint_shower_01a', 'position': [0.4, 0.0, 0.0]}]
        self.assertEqual((finish.is_dry(home, 1.2, 0.0), finish.is_dry(home, 2.4, 0.0)), (False, True))


class Panes(unittest.TestCase):
    GLASS, PAINTED = Any(streams=set(building_cut.PLAIN_GLASS)), Any(streams={building_cut.PAINTED_ROOM_STREAM, 'colour0'})
    WALL = Any(streams={'colour0', 'normal', 'texcoord0'})

    def boxes(self, side, **more):
        low, high = ([3.0, -0.5, 1.0], [3.0, 0.5, 2.0]) if side in ('east', 'west') else ([-0.5, 3.0, 1.0], [0.5, 3.0, 2.0])
        return room_pack.cut_boxes({'cutout': {'boxes': []}, 'doorways': [], 'rooms': [], 'openings': [{'room': 0, 'side': side, 'low': low, 'high': high, 'window': True, **more}]})

    def test_only_painted_glass_goes_from_an_ordinary_window(self):
        (_, _, wanted), = self.boxes('east')
        self.assertEqual([wanted(m) for m in (self.PAINTED, self.GLASS, self.WALL)], [True, False, False])

    def test_glass_that_stays_is_not_cut(self):
        self.assertEqual(self.boxes('east', glass=True), [])

    def test_a_plain_pane_goes_with_what_is_behind_it_but_not_the_wall_round_it(self):
        for side, axis, way in (('east', 0, -1), ('west', 0, 1), ('north', 1, -1), ('south', 1, 1)):
            pane, behind = self.boxes(side, plain=True)
            self.assertEqual([pane[2](m) for m in (self.PAINTED, self.GLASS, self.WALL)], [True, True, False])
            self.assertIs(behind[2], room_pack.whatever_is_there)
            near, far = sorted((behind[0][axis] - 3.0, behind[1][axis] - 3.0), key=abs)
            self.assertGreater(near * way, 0)                                       # inside of the pane
            self.assertAlmostEqual(far * way, room_pack.BEHIND_GLASS)


if __name__ == '__main__':
    unittest.main()
