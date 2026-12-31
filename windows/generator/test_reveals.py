import unittest

import numpy as np

from windows import copied_game

box = lambda *ends: (np.array(ends[0], float), np.array(ends[1], float))


class Reveals(unittest.TestCase):
    def test_the_hole_is_in_the_wall_behind_the_door(self):
        boxes = [box((-6.2, 3.5, 4.03), (0.25, 6.5, 6.63)), box((-4.6, 0.9, 4.03), (0.7, 3.5, 6.63))]
        for y0, y1 in ((3.66, 4.51), (4.51, 5.36)):
            self.assertEqual(copied_game.box_at(boxes, (0, True, *box((0.93, y0, 4.03), (0.93, y1, 6.48)))), 0)

    def test_the_ceiling_is_under_the_next_floor(self):
        seen = []

        def real(donor, rooms):
            for parts, _ in rooms:
                for low, high, openings in parts:
                    seen.append(max(b[2] for a, b, _ in copied_game.room_collision.plates(low, high, openings) if b[0] - a[0] > 1 and b[1] - a[1] > 1))
        copied_game.collision_file(b'', [([(*box((0, 0, 0), (4, 4, 4)), [])], []), ([(*box((0, 0, 4), (3, 4, 6.6)), [])], [])], real=real)
        self.assertAlmostEqual(seen[0], 4.0)                 # under the storey above it
        self.assertAlmostEqual(seen[1], 6.8)                 # and nothing above the highest


if __name__ == '__main__':
    unittest.main()
