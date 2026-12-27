import random
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import passions, plans, story, styles


class Households(unittest.TestCase):
    def test_everything_that_a_household_names_is_there(self):
        looks = {look for some in styles.LOOKS.values() for look in some}
        for called, one in story.HOUSEHOLDS.items():
            self.assertLessEqual(set(one.looks), looks, called)
            self.assertLessEqual(set(one.hobbies), set(passions.SETS), called)
            self.assertLessEqual(set(one.signs), set(story.SIGNS), called)
            self.assertLessEqual(set(one.without), set(plans.KINDS), called)

    def test_every_decided_home_has_a_household(self):
        self.assertLessEqual(set(story.KNOWN.values()), set(story.HOUSEHOLDS))

    def test_what_lies_outside_decides(self):
        many = [story.of(f'home_ky_{n}', 'ky_house', 'suburb', {'fishing': 5, 'boats': 3}).called for n in range(60)]
        self.assertGreater(sum('fish' in one for one in many), 30)

    def test_a_family_gets_bedrooms(self):
        family = story.Story('family', story.HOUSEHOLDS['family'])
        sets = [('great', 'bed', 'study'), ('living', 'bed', 'bed2', 'bed3')]
        self.assertEqual(family.rooms(sets, random.Random(1)), sets[1])

    def test_little_cuba_has_its_own_people_and_nobody_elses(self):
        for name in ('home_ss_20_house_05', 'home_new'):
            told = story.of(name, 'ss_20_house_05', 'suburb', {'cuba': 11})
            self.assertIn('cuba', told.household.homes)
        others = {story.of('home_%d' % n, 'house', 'suburb', {'garden': 3}).called for n in range(200)}
        self.assertFalse([called for called in others if 'cuba' in story.HOUSEHOLDS[called].homes])

    def test_the_yard_tells_how_tidy_it_is_inside(self):
        junk = {'rubbish': 6, 'cars': 3, 'nowhere': 1}
        fisher, family = (story.Story(called, story.HOUSEHOLDS[called], junk) for called in ('fisher', 'family'))
        clean = story.Story('friends', story.HOUSEHOLDS['artist'], {'garden': 4})
        self.assertGreater(fisher.mess, 1.4)
        self.assertLess(family.mess, 0.5)
        self.assertEqual(clean.mess, 0)


if __name__ == '__main__':
    unittest.main()
