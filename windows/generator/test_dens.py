import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import dens, passions, story


class Dens(unittest.TestCase):
    def test_every_household_with_a_den_has_a_use_for_it(self):
        for called, one in story.HOUSEHOLDS.items():
            if 'den' not in one.without:
                self.assertIn(called, dens.FOR)

    def test_the_uses_are_there(self):
        for uses in (*dens.FOR.values(), dens.USUAL, dens.DARK):
            self.assertLessEqual(set(uses), set(dens.ROOMS))

    def test_who_has_a_hobby_room_has_a_hobby_for_it(self):
        for called, uses in dens.FOR.items():
            if 'hobby' in uses:
                self.assertTrue(set(story.HOUSEHOLDS[called].hobbies) - {'nursery'} & set(passions.SETS), called)


if __name__ == '__main__':
    unittest.main()
