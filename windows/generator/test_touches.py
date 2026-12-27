"""What is outside a house comes back indoors.  python -m unittest windows.generator.test_touches"""
import random
import unittest

from windows.generator import generate                   # noqa: F401  puts the tools on the path
from windows.generator import furnish, touches
from windows.generator.test_furnish import Home, room


class House(Home):
    """As that of the furniture, but it keeps what stands in it as items."""

    def __init__(self):
        super().__init__()
        self.items = []

    def box_of(self, model):
        return (-0.3, -0.2, 0.0), (0.3, 0.2, 0.4)

    def stand(self, side, wall, along, model, backwards=False):
        self.items.append({'model': model})
        return super().stand(side, wall, along, model, backwards)

    def hang(self, side, wall, along, model, middle):
        self.items.append({'model': model})
        return True


class Touches(unittest.TestCase):
    def made(self, yard, signs):
        home, rng = House(), random.Random(2)
        spaces = {name: furnish.Space(home, room(4.0, 4.0), rng) for name in ('living', 'hall', 'kitchen')}
        touches.bring_in(spaces, yard, signs, rng)
        return [item['model'] for item in home.items]

    def test_a_fan_of_fish_with_a_dog_who_votes(self):
        yard = ['prop_am_orn_sugarfish_01a'] * 9 + ['prop_am_sign_election_krever_a_01a'] * 5 + ['prop_am_flag_nation_us_fix_02a', 'prop_am_bin_12a']
        found = self.made(yard, {'dog': 1})
        self.assertEqual(sorted(found), sorted(['prop_am_orn_sugarfish_01a'] * 2 + ['prop_am_sign_election_krever_a_01a', 'prop_am_flag_nation_us_fix_02a', *touches.DOG]))

    def test_a_bare_yard_brings_nothing(self):
        self.assertEqual(self.made(['prop_am_bin_12a', 'prop_am_orn_bowl_03a'], {}), [])


if __name__ == '__main__':
    unittest.main()
