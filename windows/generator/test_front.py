import unittest
from unittest import mock

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import doors, front

LAYOUT = {'origin': [100.0, 200.0, 5.0], 'heading': 0.0}
SOUTH, NORTH = ([100.0, 195.0, 6.0], [1.0, 0.1, 2.1]), ([100.0, 205.0, 6.0], [1.0, 0.1, 2.1])


def there(*things):
    cells = {}
    for x, y, street, points in things:
        cells.setdefault((int(x // front.CELL), int(y // front.CELL)), []).append((x, y, 5.0, street, points))
    return mock.patch.object(front, 'signs', lambda lists: cells)


class Front(unittest.TestCase):
    def test_the_door_on_the_side_of_the_street(self):
        with there((95.0, 185.0, True, 0), (108.0, 184.0, True, 0)):
            self.assertEqual(front.best(LAYOUT, [NORTH, SOUTH], ''), 1)

    def test_a_mat_says_more_than_the_street(self):
        with there((95.0, 185.0, True, 0), (100.3, 206.0, False, 4)):
            self.assertEqual(front.best(LAYOUT, [SOUTH, NORTH], ''), 1)

    def test_no_access_is_no_front_door(self):
        with there((95.0, 185.0, True, 0), (100.5, 194.5, False, -6)):
            self.assertEqual(front.best(LAYOUT, [SOUTH, NORTH], ''), 1)

    def test_what_is_inside_behind_a_door_does_not_count(self):
        with there((100.0, 197.0, False, 4)):
            self.assertEqual(max(front.scores(LAYOUT, [SOUTH], '')), 0)


class InTheWay(unittest.TestCase):
    boxes = {'cup': [[-0.05, -0.05, 0], [0.05, 0.05, 0.12]], 'generator': [[-0.5, -0.6, 0], [0.4, 0.6, 0.94]], 'hose': [[-4, -1, 0], [3, 1, 0.08]]}

    def test_only_what_one_cannot_step_round(self):
        self.assertEqual([doors.in_the_way(name, self.boxes) for name in ('cup', 'generator', 'hose', 'unknown')], [False, True, False, True])


if __name__ == '__main__':
    unittest.main()
