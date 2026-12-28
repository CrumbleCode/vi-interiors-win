import unittest

from windows.generator import veils


class RoomFor(unittest.TestCase):
    window = 1.0, 2.0, 0.9, 2.1

    def test_nothing_there(self):
        self.assertEqual(veils.room_for([], *self.window), (1.0, 2.0, 0.9))
        self.assertEqual(veils.room_for([(2.1, 3.0, 0, 2.2), (0, 3, 2.2, 2.4), (1.2, 1.8, 0, 0.8)], *self.window), (1.0, 2.0, 0.9))

    def test_a_wardrobe_beside_it(self):
        self.assertEqual(veils.room_for([(0.0, 1.1, 0, 2.0)], *self.window), (1.11, 2.0, 0.9))
        self.assertEqual(veils.room_for([(1.9, 3.0, 0, 2.0)], *self.window), (1.0, 1.89, 0.9))

    def test_a_table_under_it(self):
        self.assertEqual(veils.room_for([(0.5, 2.5, 0, 0.95)], *self.window), (1.0, 2.0, 0.96))

    def test_a_cupboard_before_it(self):
        self.assertIsNone(veils.room_for([(1.2, 1.9, 0, 2.0)], *self.window))
        self.assertIsNone(veils.room_for([(0.5, 2.5, 1.3, 2.0)], *self.window))


if __name__ == '__main__':
    unittest.main()
