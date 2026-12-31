"""How what is in the way of an outer door goes; needs nothing of the game.  python -m unittest windows.generator.test_doors"""
import types
import unittest

import numpy as np

from . import doors


def pieces(*those):
    """those: (kind, its corners); a corner that two have at the same place is one."""
    places, owned = [], []
    for _, corners in those:
        for corner in corners:
            if corner not in places:
                places.append(corner)
        owned.append([places.index(corner) for corner in corners])
    return types.SimpleNamespace(layout={'heading': 0, 'origin': [0, 0, 0]}, kinds=[kind for kind, _ in those], owned=owned, flat=np.concatenate(owned), places=np.array(places, float),
                                 stored=np.array(places) * 100, transform=np.eye(4), scale=np.full(3, 0.01), that_have=None)


WAY = types.SimpleNamespace(along=0, across=1, middle=np.array([2.0, 0.0, 1.1]), post=0.5, level=0.0, top=2.2, room=(-1.0, 6.0), doorway={'aside': [1.6, 0, 0]})
WALL = [[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [0.0, 0.04, 3.0], [4.0, 0.04, 3.0]]


class InTheWay(unittest.TestCase):
    def after(self, those, moves):
        at = those.places.copy()
        for corners, shift in moves:
            at[corners] += np.array(shift) * 0.01
        return at

    def test_a_rail_across_the_glass_goes_under_the_floor(self):
        for kind in (doors.CAPSULE, doors.CYLINDER):
            those = pieces((kind, [[0.7, 0.0, 1.2], [3.3, 0.0, 1.2]]))
            self.assertLess(self.after(those, doors.cleared(those, WAY, 0))[:, 2].max(), -0.5)

    def test_a_wall_that_shares_its_top_folds_up_and_stands_again_beside_the_door(self):
        those = pieces((doors.BOX, WALL), (doors.BOX, [WALL[2], [0.0, 3.0, 0.0], [0.04, 3.0, 3.0], [0.04, 0.0, 0.0]]), (doors.BOX, [WALL[3], [4.0, 3.0, 0.0], [4.04, 3.0, 3.0], [4.04, 0.0, 0.0]]))
        moves, boxes, gone = doors.built_again(those, [WAY], WAY, 0)
        self.assertGreater(self.after(those, moves)[those.owned[0]][:, 2].min(), 2.9)
        self.assertEqual((len(boxes), gone), (3, [0]))
        self.assertFalse(any(box['low'][0] < 2.0 < box['high'][0] and box['low'][2] < 1.0 for box in boxes), 'one of them stands in the door')

    def test_a_flight_down_is_no_drop(self):
        self.assertTrue(doors.stairs_down([-0.37, -0.37, -0.46, -0.61]))
        self.assertFalse(doors.stairs_down([-0.1, -0.1, -0.7, -0.7]))
        self.assertFalse(doors.stairs_down([-0.7, -0.7, -0.7, -0.7]))

    def test_tiles_of_a_landing_become_few_boxes(self):
        flat = {(c, r): -0.02 for c in range(4) for r in range(10)}
        self.assertEqual(len(doors.tiles_to_boxes(flat, 0.2)), 1)
        low, high = doors.tiles_to_boxes(flat, 0.2)[0]
        self.assertTrue(np.allclose((low, high), ((0, 0, -0.14), (0.8, 2.0, -0.02))))
        stairs = {(c, 0): -0.2 * c for c in range(4)}
        self.assertEqual(len(doors.tiles_to_boxes(stairs, 0.2)), 4)
        self.assertEqual(len(doors.tiles_to_boxes({(0, 0): 0.0, (0, 1): 0.0, (0, 3): 0.0}, 0.2)), 2, 'a gap stays a gap')

    def test_the_doors_of_the_map_itself_go(self):
        layout = {'origin': [0.0, 0.0, 0.0], 'heading': 0, 'rooms': [{'low': [-3.0, 0.1, 0.0], 'high': [3.0, 5.0, 3.0]}], 'doorways': [{'low': [-0.9, -0.2, -0.1], 'high': [0.9, 0.3, 2.4], 'aside': [2.0, 0, 0]}]}
        things = np.array(['prop_am_door_res_13a_l', 'prop_am_vase_08a']), np.array([0, 1, 0]), np.array([[-0.8, 0.0, 0.0], [0.0, 0.0, 0.0], [5.0, 0.0, 0.0]])
        self.assertEqual([one['position'][0] for one in doors.put_away(layout, things)], [-0.8])

    def test_the_hole_under_a_door_mat_is_filled(self):
        tiles = {(c, r): 0.0 for c in range(3) for r in (0, 1, 4, 5)}
        self.assertEqual(len(doors.closed(tiles)), 18)
        self.assertEqual(len(doors.closed({(0, 0): 0.0, (0, 3): 1.0})), 2, 'not one ground')

    def test_an_old_door_lands_in_the_next_doorway(self):
        way = types.SimpleNamespace(low=np.array([2.0, -0.3, 0.3]), high=np.array([3.4, 0.7, 1.75]))
        self.assertTrue(doors.lands_in(np.array([[2.5, 0.0, 0.0], [4.2, 0.05, 2.2]]), way))
        self.assertFalse(doors.lands_in(np.array([[0.9, 0.0, 0.0], [1.02, 0.05, 2.2]]), way))
