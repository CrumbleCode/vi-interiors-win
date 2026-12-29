"""What stops the game is in no layout that is saved."""
import types
import unittest

from windows.generator import generate


class Crashes(unittest.TestCase):
    def test_they_are_gone_from_what_is_saved(self):
        items = [{'model': name} for name in ('prop_am_vase_01a', 'prop_am_cs_photo_01a', 'prop_am_cd_disc_01a')]
        home = types.SimpleNamespace(items=list(items), interior={'items': list(items)})
        generate.without_crashes(home)
        self.assertEqual(['prop_am_vase_01a'], [item['model'] for item in home.items])
        self.assertEqual(home.items, home.interior['items'])


if __name__ == '__main__':
    unittest.main()
