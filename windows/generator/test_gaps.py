import random
import unittest

from windows.generator import gaps

BOXES = {'prop_am_chair_arm_08a': ((-0.4, -0.45, 0), (0.4, 0.45, 0.9)), 'prop_am_sofa_34a_1s': ((-0.45, -0.45, 0), (0.45, 0.45, 0.9)), 'prop_am_table_side_02a': ((-0.3, -0.3, 0), (0.3, 0.3, 0.55)),
         'mint_rug_18a': ((-1, -1, 0), (1, 1, 0.02)), 'prop_am_books_02a': ((-0.2, -0.1, 0), (0.2, 0.1, 0.3)), 'prop_am_vase_08a': ((-0.1, -0.1, 0), (0.1, 0.1, 0.3)),
         'cupboard': ((-0.5, -0.5, 0), (0.5, 0.5, 2))}


class Fill(unittest.TestCase):
    def layout(self, wide, items=()):
        return {'origin': [100.0, 200.0, 5.0], 'rooms': [{'low': [100.0, 200.0, 5.0], 'high': [100.0 + wide, 205.0, 7.6]}], 'items': list(items)}

    def test_a_bare_room_gets_a_place_to_sit(self):
        layout = self.layout(5.0)
        self.assertEqual(gaps.fill(layout, BOXES.__getitem__, random.Random(1)), 1)
        chairs = [item['position'] for item in layout['items'] if gaps.SEAT.search(item['model'])]
        self.assertEqual(len(chairs), 2)
        self.assertLess(max(abs(p[0] - 102.5) + abs(p[1] - 202.5) for p in chairs), 1.8)
        self.assertGreater(gaps.bare(layout, BOXES.__getitem__, (0, 0), (5, 5))[0], 0.5)

    def test_a_furnished_one_stays_as_it_is(self):
        cupboard = {'model': 'cupboard', 'position': [102.5, 202.5, 5.0], 'rotation': [0, 0, 0, 1]}
        layout = self.layout(5.0, [cupboard])
        self.assertEqual((gaps.fill(layout, BOXES.__getitem__, random.Random(1)), len(layout['items'])), (0, 1))


    def test_nobody_sits_down_in_a_laundry(self):
        layout = self.layout(5.0)
        self.assertEqual(gaps.fill(layout, BOXES.__getitem__, random.Random(1), {'laundry': (0, 5, 0, 5)}), 0)

    def test_a_place_to_sit_is_in_one_room(self):
        layout = self.layout(9.0)
        self.assertGreater(gaps.fill(layout, BOXES.__getitem__, random.Random(1), {'laundry': (0, 4, 0, 5), 'living': (4, 9, 0, 5)}), 0)
        self.assertGreater(min(item['position'][0] for item in layout['items']), 104.4)

    def test_a_blanket_lies_on_the_seat(self):
        seat = {'model': 'prop_am_sofa_33a_1s', 'position': [102.0, 202.0, 5.0], 'rotation': [0, 0, 0, 1]}
        high = {'model': 'prop_am_blanket_fold_01a', 'position': [102.2, 202.0, 5.8], 'rotation': [0, 0, 0, 1]}
        self.assertEqual(gaps.on_the_seat([seat, high]), 1)
        self.assertAlmostEqual(high['position'][2], 5.43)

    def test_a_house_of_parts_gets_nothing_outside_them(self):
        layout = self.layout(9.0)
        low, high = layout['rooms'][0]['low'], layout['rooms'][0]['high']
        layout['rooms'][0]['boxes'] = [{'low': low, 'high': [102.0, *high[1:]]}, {'low': [102.0, 204.0, 5.0], 'high': high}]     # an L that is narrow all along
        gaps.fill(layout, BOXES.__getitem__, random.Random(1))
        for item in layout['items']:
            x, y = item['position'][0] - 100, item['position'][1] - 200
            self.assertTrue(x < 2.4 or y > 3.6, item)


class OffTheBack(unittest.TestCase):
    def test_only_what_is_over_the_back_goes(self):
        sofa = {'model': 'prop_am_sofa_40a_2s', 'position': [2.0, 3.0, 0.0], 'rotation': [0, 0, 0, 1]}
        thing = lambda model, x, y, z: {'model': model, 'position': [x, y, z], 'rotation': [0, 0, 0, 1]}
        layout = {'items': [sofa, thing('prop_am_laptop_02a', 2.6, 2.75, 0.71), thing('prop_am_magazine_hunting_01b', 2.0, 2.6, 0.45), thing('prop_am_cushion_02b', 2.2, 2.7, 0.7),
                            thing('prop_am_laptop_02a', 2.0, 1.5, 0.75)]}
        self.assertEqual(gaps.off_the_back(layout), 1)
        self.assertEqual([item['position'][1] for item in layout['items']], [3.0, 2.6, 2.7, 1.5])


if __name__ == '__main__':
    unittest.main()
