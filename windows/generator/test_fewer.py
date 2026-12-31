"""Sharing models may not move or resize what is seen."""
import itertools
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..')]

import build_layout_pack as layout_pack  # noqa: E402
import fewer  # noqa: E402
import panel as panel_maker  # noqa: E402
import rooms  # noqa: E402

TURNED = [0.0, 0.0, math.sqrt(0.5), math.sqrt(0.5)]
LYING = [0.5, 0.5, 0.5, 0.5]


def box(item, low=(-0.5, -0.5, 0), high=(0.5, 0.5, 1)):
    scale = [item['scale'][0], item['scale'][0], item['scale'][1]] if 'scale' in item else [1, 1, 1]
    size = [a * b for a, b in zip(scale, item['stretch'])]
    points = [[p + t for p, t in zip(item['position'], layout_pack.rotated(item['rotation'], [c * s for c, s in zip(corner, size)]))]
              for corner in itertools.product(*zip(low, high))]
    return [min(axis) for axis in zip(*points)] + [max(axis) for axis in zip(*points)]


def panel(stretch, rotation=(0, 0, 0, 1), position=(5, 6, 7)):
    return {'model': fewer.PLASTER, 'stretch': list(stretch), 'rotation': list(rotation), 'position': list(position)}


class Panels(unittest.TestCase):
    def test_every_panel_keeps_its_place_and_size(self):
        old = [panel([along, 0.012, 0.09], turn) for along in (0.2, 0.9, 2.5, 6.1) for turn in ((0, 0, 0, 1), TURNED, LYING)]
        for one, two in zip(old, fewer.shared([dict(item) for item in old])):
            for a, b in zip(box(one), box(two)):
                self.assertAlmostEqual(a, b, delta=fewer.THICKER)

    def test_alike_panels_are_one_model(self):
        made = fewer.shared([panel([along, 0.2, 2.6]) for along in (2.0, 2.01, 2.02)])
        self.assertEqual(len({tuple(item['stretch']) for item in made}), 1)

    def test_a_slanting_panel_is_left_alone(self):
        old = panel([2, 0.2, 1], [math.sin(0.3), 0, 0, math.cos(0.3)])
        self.assertEqual(fewer.shared([dict(old)]), [old])


class InView(unittest.TestCase):
    def test_the_box_of_a_panel_has_room_for_the_most_that_it_is_made_larger(self):
        low, high = panel_maker.roomy([-2.43, -0.03, 0], [2.43, 0.03, 2.6])
        self.assertGreater(panel_maker.SCALED, fewer.MOST)
        self.assertGreater(high[0], 2.43 * fewer.MOST)
        self.assertGreaterEqual(high[2], 2.6 * 2)
        self.assertLessEqual(low[2], 0)


class Cores(unittest.TestCase):
    def test_the_pieces_cover_the_wall_and_no_more(self):
        for along, high in ((0.1, 2.5), (0.7, 0.4), (3.3, 2.6), (7.9, 1.1)):
            old = {'model': rooms.WALL, 'core': True, 'rotation': TURNED, 'position': [1, 2, 3], 'stretch': [along / rooms.WALL_LONG, 1, high / rooms.WALL_HIGH]}
            low, up = (-rooms.WALL_LONG / 2, -0.1, 0), (rooms.WALL_LONG / 2, 0.1, rooms.WALL_HIGH)
            boxes = [box(item, low, up) for item in fewer.shared([dict(old)])]
            whole = [min(axis) for axis in list(zip(*boxes))[:3]] + [max(axis) for axis in list(zip(*boxes))[3:]]
            for a, b in zip(whole, box(old, low, up)):
                self.assertLessEqual(abs(a - b), fewer.SHORTER + 1e-3)
            for low_or_high, sign in ((1, 1), (4, -1)):              # along the wall, which is turned: never past the painted wall
                self.assertGreaterEqual(sign * (whole[low_or_high] - box(old, low, up)[low_or_high]), -1e-3)
            spans = sorted((one[1], one[4]) for one in boxes)
            for one, two in zip(spans, spans[1:]):
                self.assertLessEqual(two[0], one[1] + 1e-3)


if __name__ == '__main__':
    unittest.main()
