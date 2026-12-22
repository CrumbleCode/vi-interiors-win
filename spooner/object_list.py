"""Write Kerosene's objects.txt with every object of the game that can be placed, in the categories it already has.

usage: object_list.py MODELS.tsv OLD_objects.txt > objects.txt

A category comes from the first word of a name that the old list, or WORDS, knows. Pieces made for one room of the game
(int_*) are a category of their own.
"""
import collections
import re
import sys

PLACEABLE_KINDS = ('1', '3', '7')                      # plain, breakable, plants
PREFIXES = ('prop_', 'prefab_', 'mint_', 'int_', 'veg_pot')
STAND_INS = re.compile(r'_s?lod\d*$|batchlod|_occl|_shadow|_proxy|_col$')
WORDS = {'wall': 'Walls & Floors', 'partition': 'Walls & Floors', 'floor': 'Walls & Floors', 'ceiling': 'Walls & Floors',
         'doorframe': 'Doors & Windows', 'curtain': 'Doors & Windows', 'blind': 'Doors & Windows', 'window': 'Doors & Windows',
         'rug': 'Rugs & Carpets', 'carpet': 'Rugs & Carpets', 'rugfluffy': 'Rugs & Carpets', 'poster': 'Pictures & Posters',
         'picture': 'Pictures & Posters', 'art': 'Pictures & Posters', '2d': 'Pictures & Posters', 'mirror': 'Pictures & Posters',
         'pot': 'Garden & Outdoor', 'bed': 'Furniture', 'sofa': 'Furniture', 'kitchen': 'Kitchen & Bathroom', 'sink': 'Kitchen & Bathroom',
         'toilet': 'Kitchen & Bathroom', 'bath': 'Kitchen & Bathroom', 'bathroom': 'Kitchen & Bathroom', 'shower': 'Kitchen & Bathroom',
         'cooker': 'Kitchen & Bathroom', 'oven': 'Kitchen & Bathroom', 'fridge': 'Kitchen & Bathroom', 'stove': 'Kitchen & Bathroom'}
ONE_ROOM, OTHER = 'Pieces of the Game\'s Own Rooms', 'Other'
SKIPPED_WORDS = {'prop', 'prefab', 'mint', 'am', 'ld', 'cs', 'sqr'}


def words(name):
    return [w for w in name.split('_') if w not in SKIPPED_WORDS]


def learnt(old_path):
    """{word: category} by the first word of the names in the old list, where most of them agree."""
    votes = collections.defaultdict(collections.Counter)
    with open(old_path) as old:
        for line in old:
            category, _, name = line.strip().partition('|')
            if not line.startswith('#') and name:
                votes[words(name.split('|')[0])[0]][category] += 1
    return {word: counts.most_common(1)[0][0] for word, counts in votes.items()}


def category_of(name, known):
    if name.startswith('int_'):
        return ONE_ROOM
    for word in words(name):
        found = WORDS.get(word) or known.get(word)
        if found and found != OTHER:
            return found
    return OTHER


def main(models_path, old_path):
    known, listed = learnt(old_path), collections.defaultdict(set)
    with open(models_path) as models:
        for line in models:
            name, _, _, kind = line.split('\t')[:4]
            if kind in PLACEABLE_KINDS and name.startswith(PREFIXES) and not STAND_INS.search(name):
                listed[category_of(name, known)].add(name)
    with open(old_path) as old:                         # what the game had in memory that its files do not name
        for line in old:
            category, _, name = line.strip().partition('|')
            if not line.startswith('#') and name and not any(name in names for names in listed.values()):
                listed[category].add(name)
    print('# Kerosene Spooner objects: category|model name. Made by vi-interiors/spooner/object_list.py from the game\'s own files.')
    print('# The Spooner shows the ones that can be spawned where you are.')
    for category in sorted(listed, key=lambda c: (c in (ONE_ROOM, OTHER), c)):
        for name in sorted(listed[category]):
            print('%s|%s' % (category, name))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
