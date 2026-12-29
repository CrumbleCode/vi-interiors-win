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


class Rail(unittest.TestCase):
    def test_nothing_hangs_over_the_rail_along_a_void(self):
        import random
        from types import SimpleNamespace

        from windows.generator import furnish
        sides = {'west': (0, 4), 'east': (0, 4), 'south': (0, 5), 'north': (0, 5)}
        room = SimpleNamespace(x0=0, x1=5, y0=0, y1=4, doors=[], windows=[], shut=[], along=sides.get, wall={'west': 0, 'east': 5, 'south': 0, 'north': 4}.get)
        home = SimpleNamespace(base=furnish.walls.STOREY, void_edges=[(1, 'east', 0.0, 4.0, 5.05)])
        space = furnish.Space(home, room, random.Random(1))
        self.assertEqual(space.on_wall, [('east', 0.0, 4.0)])
        self.assertFalse(space.is_free((4.8, 5.0, 1.0, 2.0)))
        home.base = 0.0
        self.assertEqual(furnish.Space(home, room, random.Random(1)).on_wall, [])


class Panes(unittest.TestCase):
    def test_a_wall_goes_behind_the_window_that_came_through_it(self):
        from windows.generator import villa
        above = villa.Storey({'bed': [(6.0, 11.9, 2.0, 8.0)], 'bath': [(6.0, 11.9, 8.0, 12.0)], 'hall': [(0.0, 6.0, 2.0, 12.0)]}, [], [])
        house = villa.Villa(model='x', floor=0.0, height=3.5, ceiling=2.5, below=villa.Storey({}, [], []), above=above, stairs=None, doors=[], panes=[('east', (11.89, 3.1, 4.3), (11.89, 3.9, 5.4))])
        self.assertEqual(villa.behind_panes(house), [(1, 'east', 0.09)])
        self.assertEqual((above.rooms['bed'][0][1], above.rooms['bath'][0][1], above.rooms['hall'][0][1]), (11.81, 11.81, 6.0))
        self.assertEqual(villa.behind_panes(house), [])

    def test_glass_from_floor_to_ceiling_is_a_window_too(self):
        """It goes a little under the floor or over the ceiling: the part in between counts, on each storey that it is on."""
        from types import SimpleNamespace

        from windows.generator import villa
        window = {'window': True, 'side': 'south', 'low': [0, 0, 9.9], 'high': [2, 0, 12.6]}
        home = SimpleNamespace(interior={'origin': [0, 0, 10.0]}, base=0.0, ceiling=2.5)
        self.assertEqual([villa.in_storey(home, window)[end][2] for end in ('low', 'high')], [10.05, 12.48])
        self.assertIsNone(villa.in_storey(home, {**window, 'low': [0, 0, 10.8], 'high': [2, 0, 12.0]}))         # is whole as it is
        self.assertIsNone(villa.in_storey(home, {**window, 'low': [0, 0, 12.2], 'high': [2, 0, 14.0]}))         # only its foot is in this storey

    def test_glass_in_the_face_of_the_wall_goes_before_it(self):
        from types import SimpleNamespace

        import rooms as walls
        from windows.generator import villa
        window = {'window': True, 'side': 'west', 'low': [-3.01, 0, 10.8], 'high': [-3.01, 1, 12.0]}
        home = SimpleNamespace(interior={'origin': [0, 0, 10.0]}, base=0.0, ceiling=2.5)
        moved = villa.in_storey(home, villa.before_wall(home, window, -3.0))
        self.assertLess(moved['low'][0], -3.0 - walls.OFF_GLASS)
        self.assertNotIn('moved', moved)
        self.assertIsNone(villa.in_storey(home, villa.before_wall(home, window, -2.5)))                         # stands before the wall already


class Gates(unittest.TestCase):
    def test_a_gate_is_in_the_part_of_the_garage_that_comes_out_furthest(self):
        from types import SimpleNamespace

        from windows.generator import plans, villa
        rooms = {'garage': plans.Box(3, 10, 9.5, 21, [], []), 'garage_2': plans.Box(10, 12, 7, 14, [], []), 'living': plans.Box(3, 10, 0, 9.5, [], [])}
        rooms = {name: plans.Room(name, one.x0, one.x1, one.y0, one.y1, [], []) for name, one in rooms.items()}
        villa.with_gates(SimpleNamespace(rooms=rooms), SimpleNamespace(gates=[('east', 10.5, 13.5, 2.2), ('east', 15.0, 18.0, 2.2), ('west', 15.0, 18.0, 2.2)]))
        self.assertEqual([(g.side, g.start) for g in rooms['garage'].gates], [('east', 15.0), ('west', 15.0)])
        self.assertEqual([(g.side, g.start) for g in rooms['garage_2'].gates], [('east', 10.5)])


if __name__ == '__main__':
    unittest.main()
