"""python -m unittest windows.generator.test_kitchens windows.generator.test_mansion"""
import random
import unittest

import numpy as np

from windows.generator import mansion, shape, villa


def plane(*rects):
    mask = np.zeros((260, 260), bool)
    for a, b, c, d in rects:
        mask[int(round((a + 3) * 10)):int(round((b + 3) * 10)), int(round((c + 3) * 10)):int(round((d + 3) * 10))] = True
    return shape.Plane(-3.0, -3.0, mask)


class Mansion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lower, cls.upper = plane((0, 14, 0, 11), (14, 20, 3, 9)), plane((0, 14, 0, 11))
        windows = [('window', side, a, a + 1.4, at) for side, at in (('south', -0.3), ('north', 11.3)) for a in (1, 4.2, 10.5)] + [('window', 'east', 5, 7, 20.3)]
        cls.found = mansion.design(cls.lower, cls.upper, ('south', 7.5, -0.25), [('door', 'south', 6.6, 8.4, -0.25), *windows], windows[:-1], False, random.Random(4), tries=14, halls_=2)

    def test_there_is_a_plan_with_all_that_a_villa_needs(self):
        cost, draft = self.found[0][:2]
        self.assertLess(cost, 150)
        self.assertLessEqual({'hall', 'living', 'kitchen'}, set(draft.below.rooms))
        self.assertLessEqual({'hall', 'bed', 'void'}, set(draft.above.rooms))

    def test_its_rooms_are_in_the_house_and_not_in_each_other(self):
        for _, draft in self.found:
            for storey, where in ((draft.below, self.lower), (draft.above, self.upper)):
                rects = list(villa.rects_of(storey).values())
                for n, a in enumerate(rects):
                    self.assertTrue(mansion.Table(where).full(a, 0.95), a)
                    for b in rects[n + 1:]:
                        self.assertFalse(a[0] < b[1] - 0.01 and b[0] < a[1] - 0.01 and a[2] < b[3] - 0.01 and b[2] < a[3] - 0.01, (a, b))

    def test_one_gets_into_every_room(self):
        _, draft = self.found[0][:2]
        for storey in (draft.below, draft.above):
            reached, more = {'hall'}, True
            while more:
                more = {name for one, other, *_ in (*storey.ways, *storey.open) for name in map(villa.base, (one, other)) if {villa.base(one), villa.base(other)} & reached} - reached
                reached |= more
            self.assertEqual(set(storey.rooms), reached)


if __name__ == '__main__':
    unittest.main()
