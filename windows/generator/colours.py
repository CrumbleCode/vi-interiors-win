"""The colours of a home: one scheme for its walls, its cloth and its wood, that goes with its look.

The game has one table of 64 paints and cloths, in which a number is the same colour for a wall, a sofa or a door frame, and others for wood.
colours.json has which numbers the game itself uses for each model, and how often: a thing never gets one that the game does not give it.
"""
import json
import random
import re
from pathlib import Path

GIVEN = {model: {int(number): count for number, count in numbers.items()} for model, numbers in json.loads((Path(__file__).parent / 'colours.json').read_text()).items()}
PLASTER = 'int_con_1_gfa_bathroom_wall_1'                # the wall that takes colours: panel.py
PLAIN_PAPERS = {'plain', 'living', 'bedroom', 'hall', 'kitchen'}      # of a look: these are painted; the others have a pattern of their own
SIGN = '#'                                               # between the model of a paper and its colour, until the home is done

# What the numbers look like, as measured in the game on a wall: red, green, blue.
PAINTS = [(230, 230, 230), (193, 198, 198), (151, 154, 150), (134, 133, 129), (92, 86, 86), (65, 67, 71), (244, 236, 227), (226, 205, 183),
          (199, 179, 159), (123, 107, 86), (74, 64, 59), (248, 211, 168), (138, 104, 77), (101, 71, 62), (255, 247, 219), (255, 255, 155),
          (254, 189, 105), (195, 91, 89), (123, 69, 66), (255, 255, 132), (255, 126, 54), (167, 26, 45), (114, 38, 53), (255, 255, 255),
          (255, 241, 217), (237, 176, 170), (237, 157, 188), (82, 51, 67), (255, 184, 141), (255, 145, 113), (239, 115, 162), (255, 250, 247),
          (237, 208, 235), (189, 117, 215), (112, 88, 147), (254, 252, 242), (170, 177, 180), (196, 219, 242), (77, 87, 92), (163, 205, 208),
          (118, 193, 251), (69, 102, 184), (51, 86, 138), (221, 245, 240), (123, 216, 217), (70, 172, 192), (35, 95, 114), (247, 254, 223),
          (184, 213, 181), (92, 122, 97), (53, 71, 64), (233, 255, 255), (140, 221, 177), (63, 159, 126), (255, 255, 255), (181, 196, 142),
          (90, 129, 87), (226, 232, 138), (145, 194, 116), (71, 120, 73), (255, 255, 255), (255, 255, 255), (255, 255, 255), (255, 255, 255)]

CLOTH = r'sofa|chair_arm|chair_rocking'
WOOD = r'drawers|wardrobe|table_|tv_stand|chair_wood|shelf_book|desk'
OWN = r'cushion|bed_|rug|mat_entrance|basket|mug|plate|bowl|teddy|towel|bin|radio|kettle|toilet_brush|pot_|lamp|light_|laptop|knife|utensils|dishrack|microwave|frame_photo|skull'


def scheme(living, kitchen, beds, bath, cloth, accents, bedding, wood):
    return {'great': living, 'living': living, 'studio': living, 'study': living, 'hall': living, 'kitchen': kitchen, 'laundry': kitchen,
            'bed': beds[0], 'bed2': beds[1], 'bed3': beds[2], 'bath': bath, 'bath2': bath, 'dining': kitchen, 'den': beds[1], 'closet': beds[0], 'garage': 0, 'cloth': cloth, 'accents': accents, 'bedding': bedding, 'wood': wood}


SCHEMES = {
    'havana': [scheme(11, 44, (25, 39, 14), 43, 46, (16, 29, 14), (25, 14), 6), scheme(28, 14, (44, 11, 37), 51, 12, (45, 16, 24), (14, 16), 13),
               scheme(39, 24, (28, 43, 25), 24, 17, (15, 46, 14), (11, 14), 14)],
    'modern': [scheme(36, 0, (37, 7, 1), 0, 4, (46, 16, 1), (5, 6), 9), scheme(6, 1, (36, 48, 8), 1, 8, (49, 3, 14), (6, 14), 0), scheme(8, 6, (6, 36, 39), 43, 5, (17, 8, 1), (9, 14), 5)],
    'patio': [scheme(24, 47, (48, 11, 39), 43, 55, (17, 15, 14), (14, 11), 14), scheme(25, 24, (48, 28, 14), 39, 13, (45, 24, 11), (31, 25), 8), scheme(48, 14, (11, 37, 25), 24, 12, (17, 49, 14), (13, 14), 11)],
    'family': [scheme(39, 14, (26, 37, 48), 43, 3, (17, 11, 1), (25, 6), 6), scheme(7, 48, (37, 25, 24), 37, 42, (15, 14, 1), (6, 14), 0), scheme(37, 24, (7, 48, 26), 0, 11, (22, 38, 14), (9, 14), 10)],
    'lodge': [scheme(9, 7, (49, 12, 8), 7, 22, (15, 10, 9), (9, 13), 10), scheme(12, 8, (7, 56, 18), 8, 59, (17, 11, 14), (5, 9), 13)],
    'cottage': [scheme(48, 14, (24, 37, 32), 43, 17, (14, 49, 25), (14, 25), 0), scheme(37, 6, (25, 48, 24), 6, 8, (45, 14, 17), (6, 32), 14)],
    'grandma': [scheme(24, 48, (32, 25, 43), 25, 18, (14, 26, 11), (32, 14), 11), scheme(43, 25, (24, 26, 48), 26, 57, (17, 25, 14), (25, 11), 6)],
    'panelled': [scheme(8, 7, (55, 9, 7), 7, 13, (15, 10, 9), (9, 5), 5), scheme(55, 8, (8, 49, 9), 48, 10, (17, 11, 18), (13, 9), 9)],
    'faded': [scheme(7, 47, (25, 8, 39), 47, 9, (18, 14, 8), (5, 14), 2), scheme(39, 8, (48, 7, 24), 39, 14, (9, 1, 25), (13, 6), 7)],
    'riviera': [scheme(14, 0, (24, 35, 6), 0, 14, (12, 45, 10), (0, 23), 9), scheme(24, 35, (47, 14, 43), 0, 6, (46, 14, 12), (0, 14), 10)],
    'gallery': [scheme(0, 0, (1, 35, 36), 0, 2, (5, 1, 46), (0, 6), 5), scheme(35, 0, (6, 1, 0), 0, 0, (10, 36, 5), (0, 1), 10)],
    'worn': [scheme(8, 39, (7, 55, 3), 39, 5, (18, 9, 1), (9, 5), 4), scheme(47, 7, (39, 25, 8), 7, 12, (3, 14, 22), (5, 13), 1)],
}


def far(one, other):
    return sum((a - b) ** 2 for a, b in zip(PAINTS[one], PAINTS[other]))


def nearest(model, number):
    """The number that looks most like it of those that the game has for a model."""
    return min(GIVEN[model], key=lambda one: far(one, number) if one < len(PAINTS) else 1e9)


def paint(look, called, name, rooms):
    """The look with painted walls: (it, its scheme). rooms: what makes the walls; it learns the paints as papers."""
    chosen = random.Random('colours ' + name).choice(SCHEMES[called])
    papers = {}
    for room, paper in look['papers'].items():
        if paper in PLAIN_PAPERS:
            paper = 'paint %d' % chosen[room]
            rooms.WALLPAPERS[paper] = '%s%s%d' % (PLASTER, SIGN, chosen[room])
        papers[room] = paper
    return {**look, 'papers': papers}, chosen


def colour(items, chosen, name):
    """Gives the things of a home their colours. Things of one kind in one home are alike, but for the small ones."""
    rng = random.Random('things ' + name)
    alike = {}
    for item in items:
        if SIGN in item.get('paper', ''):
            item['paper'], number = item['paper'].split(SIGN)
            item['tint'] = int(number)
        model = item['model']
        if model not in GIVEN or 'tint' in item:
            continue
        if model not in alike or re.search('cushion|mug|plate|frame_photo', model):
            numbers = GIVEN[model]
            if re.search(CLOTH, model):
                number = nearest(model, chosen['cloth'])
            elif 'cushion' in model:
                number = nearest(model, rng.choice(chosen['accents']))
            elif 'bed_' in model:
                number = nearest(model, rng.choice(chosen['bedding']))
            elif re.search(WOOD, model):
                number = chosen['wood'] if chosen['wood'] in numbers else 0 if 0 in numbers else rng.choice(sorted(numbers))
            elif re.search(OWN, model):
                number = rng.choices(sorted(numbers), [min(numbers[one], 12) for one in sorted(numbers)])[0]
            else:
                number = 0
            alike[model] = number
        if alike[model]:
            item['tint'] = alike[model]
