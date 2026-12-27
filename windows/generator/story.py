"""Who lives in a home, and so what is in it. What lies round a house on the game's map tells much of that: rods and traps, a paddling pool, gnomes, a wreck,
bottles. The kind of house tells the rest. Everything else of a home follows from the household: its rooms, their look and state, what somebody does there."""
import csv
import json
import math
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

from .kept import kept

ROUND = 9.0                                              # metres round the walls that still belong to a house
SIGNS = {
    'fishing': r'fishing|rod_tripod|lobster|outboard|crab|_coolbox|decor_oar',
    'boats': r'kayak|_boat_|lifering|lifevest|mooring|ship_wheel|rope_pile|art_anchor',
    'diving': r'tank_scuba|fin_diving|mask_diving',
    'surf': r'surf|skateboard',
    'children': r'paddlingpool|soccerball|beachball|inflatable|trampoline|swing_|tricycle|basketball|_toy_',
    'dog': r'dog',
    'garden': r'gnome|birdbath|garden_ornament|wateringcan|compost|sprinkler|rake|flamingo|wind_chimes|veg_pot_floral|birdcage',
    'tools': r'_tool_|toolbox|sawhorse|paint_t|stepladder|wood_planks|wheelbarrow',
    'cars': r'scrap_car|tyre|jerrycan|fuel_can|oil_can|wreck|covered_sedan|impactbox',
    'bikes': r'covered_scooter|motorbike|helmet_scooter',
    'drink': r'_beer_|whiskey|crate_beer|rub_beer',
    'rubbish': r'_rub_|rubbish|binbag|clothpile|empty_container',
    'nowhere': r'homeless|rub_mattress|cart_shopping|spraypaint|cardboard_flat|_dmg|rub_sofa',
    'leisure': r'hottub|table_tennis|parasol|lounger|firepit|bbq|gazebo',
    'art': r'table_paints|paintbrush|easel|canvas_|magazine_artisan',
    'music': r'stereo|speaker|guitar|drum_',
    'golf': r'golf',
    'flags': r'flag_nation|magazine_hunting|logcluster|firewood|trophy_',
}
SIGNS = {name: re.compile(words) for name, words in SIGNS.items()}


@dataclass
class Household:
    """people: who is there, each a list to choose from; homes: how likely it is in each style of house, and in the Keys and in a villa; signs: how much each sign
    adds; looks: which looks go with it; hobbies: of passions.SETS; without: rooms that they have no use for; state: 0 for neat to 3 for a squat."""
    people: list
    homes: dict
    signs: dict
    hobbies: tuple
    looks: tuple = ()
    beds: int = 1                                        # bedrooms that are slept in; the others are for guests or something else
    without: tuple = ()
    state: int = 0
    manner: str = 'calm'                                 # calm, friendly, afraid, gruff or hostile to who comes in
    children: bool = False                               # rooms for them; they are at school


def who(*names):
    return ['a_' + name for name in names]


FARMERS = who('m_x_aa_genpopcountryrural_casual_mixed_mid_00', 'm_x_aa_genpoprural_mixed_mixed_mid_00', 'm_x_aa_genpoprural_casual_xxl_mid_00')
FARMERS_WIVES = who('f_x_aa_genpopcountryrural_casual_mixed_mid_00', 'f_x_aa_genpoprural_mixed_mixed_mid_00', 'f_x_aa_genpoprural_casual_xxl_mid_00')
FISHERS = who('m_x_aa_genpopfishing_casual_mixed_mid_00', 'm_x_aa_genpopfishingrural_casual_mixed_mid_00')
FISHERS_TOO = who('f_x_aa_genpopfishing_casual_mixed_mid_00', 'f_x_kl_fishing_casual_mixed_mid_00', 'f_x_aa_genpopfishingrural_casual_mixed_mid_00')
OLD_WOMEN = who('f_o_aa_genpopretireecasual_mixed_mixed_mid_00', 'f_o_aa_genpopruralretiree_mixed_mixed_mid_00', 'f_o_aa_retireebeachlocal_casual_mixed_mid_00', 'f_o_aa_genpopcuban_mixed_mixed_mid_00')
OLD_MEN = who('m_o_ca_touristsnowbird_mixed_mixed_mid_00')
MEN = who('m_x_aa_localdaywear_casual_mixed_mid_00', 'm_x_aa_genpop_casual_mixed_mid_00', 'm_x_aa_genpopcuban_casual_mixed_mid_00')
WOMEN = who('f_x_aa_localdaywear_casual_mixed_mid_00', 'f_x_aa_genpop_casual_mixed_mid_00', 'f_x_aa_genpopcuban_casual_mixed_mid_00', 'f_x_aa_daywear_casual_mixed_mid_00')
POOR_MEN = who('m_x_aa_trailerpark_mixed_mixed_low_00', 'm_x_aa_trailerparkcity_mixed_mixed_low_00', 'm_x_aa_genpopshabby_casual_mixed_low_00', 'm_x_aa_genpoprural_casual_xxl_low_00')
POOR_WOMEN = who('f_x_aa_trailerpark_mixed_mixed_low_00', 'f_x_aa_trailerparkcity_mixed_mixed_low_00', 'f_x_aa_genpopshabby_casual_mixed_low_00', 'f_x_aa_trailerpark_casual_xxl_low_00')
BEACH = who('m_x_aa_localbeachpop_mixed_mixed_mid_00', 'm_x_aa_localbeachpop_mixed_mixed_mid_01', 'f_x_aa_activewear_casual_mixed_mid_00')

HOUSEHOLDS = {
    'fisher': Household([FISHERS], {'keys': 3, 'poor': 1.5, 'farm': 1}, {'fishing': 3, 'boats': 1.5}, ('angler', 'lobsters', 'radio ham', 'chess'), ('lodge', 'panelled', 'faded', 'grandma'), manner='gruff', state=1),
    'fishing couple': Household([FISHERS, FISHERS_TOO], {'keys': 3, 'suburb': 0.5}, {'fishing': 2.5, 'boats': 2, 'garden': 0.5}, ('angler', 'lobsters', 'needlework'), ('havana', 'cottage', 'patio', 'family'), manner='friendly'),
    'divers': Household([BEACH, WOMEN], {'keys': 1.5}, {'diving': 5, 'boats': 1}, ('diver', 'surfer'), ('havana', 'modern', 'patio')),
    'surfers': Household([BEACH, BEACH], {'keys': 1.2, 'suburb': 0.7}, {'surf': 4, 'leisure': 0.5, 'drink': 0.7}, ('surfer', 'guitars', 'records', 'fitness'), ('havana', 'patio', 'faded'), 2, state=1, manner='friendly'),
    'retired couple': Household([OLD_WOMEN, OLD_MEN], {'keys': 1.5, 'suburb': 1.5, 'farm': 1.2, 'poor': 0.4}, {'garden': 2.5, 'golf': 2, 'leisure': 0.5}, ('golfer', 'chess', 'needlework', 'painter', 'records'),
                                ('grandma', 'cottage', 'patio', 'havana'), manner='afraid'),
    'widow': Household([OLD_WOMEN], {'suburb': 1, 'farm': 1.3, 'poor': 0.8, 'keys': 0.6}, {'garden': 3}, ('needlework', 'chess', 'painter'), ('grandma', 'cottage', 'faded'), manner='afraid'),
    'family': Household([WOMEN, MEN], {'suburb': 3, 'keys': 0.8, 'farm': 0.8}, {'children': 4, 'leisure': 0.7, 'dog': 0.8}, ('football', 'arcade', 'nursery', 'fitness', 'guitars'), ('family', 'havana', 'modern', 'cottage'), 3, ('closet',),
                        manner='afraid', children=True),
    'poor family': Household([POOR_WOMEN, POOR_MEN], {'poor': 2.5, 'farm': 0.6}, {'children': 4, 'dog': 0.7, 'rubbish': 0.3}, ('football', 'nursery', 'arcade', 'reptiles'), ('faded', 'worn', 'panelled'), 3, state=1, children=True, manner='gruff'),
    'farmers': Household([FARMERS, FARMERS_WIVES], {'farm': 3}, {'tools': 1, 'dog': 1, 'flags': 1}, ('hunter', 'needlework', 'radio ham'), ('lodge', 'cottage', 'grandma'), manner='gruff'),
    'hunter': Household([who('m_x_aa_genpoppatriots_casual_mixed_mid_00', 'm_x_aa_genpoprural_casual_xxl_mid_00')], {'farm': 1.5, 'poor': 1.5}, {'flags': 3, 'dog': 1, 'cars': 0.5}, ('hunter', 'radio ham', 'biker'), ('lodge', 'panelled'), state=1,
                        manner='hostile'),
    'mechanic': Household([POOR_MEN], {'poor': 1.5, 'suburb': 0.4, 'keys': 0.5}, {'cars': 2.5, 'bikes': 3, 'tools': 1.2}, ('biker', 'guitars', 'arcade'), ('worn', 'panelled', 'faded'), state=1, manner='gruff'),
    'drinker': Household([POOR_MEN], {'poor': 1.6, 'keys': 0.4}, {'drink': 2, 'rubbish': 1.2, 'nowhere': 0.6}, ('reptiles', 'records', 'hunter'), ('worn', 'faded'), state=2, manner='hostile'),
    'friends': Household([MEN, WOMEN, BEACH], {'suburb': 1, 'keys': 0.7}, {'drink': 1, 'music': 2, 'leisure': 1}, ('arcade', 'records', 'drums', 'guitars', 'fitness'), ('modern', 'havana', 'family'), 3, manner='friendly', state=1),
    'artist': Household([who('m_x_aa_entrepreneurbohemian_casual_mixed_mid_00', 'f_x_aa_entrepreneurbohemian_casual_mixed_mid_00', 'm_x_aa_newager_mixed_mixed_mid_00', 'f_x_aa_newager_mixed_mixed_mid_00')], {'keys': 0.8, 'suburb': 0.7, 'farm': 0.4},
                        {'art': 3, 'garden': 0.5, 'music': 1}, ('painter', 'records', 'guitars', 'needlework'), ('patio', 'havana', 'cottage'), manner='friendly'),
    'on holiday': Household([who('m_x_aa_genpop_casual_mixed_mid_00', 'm_x_aa_localdaywear_casual_mixed_mid_00'), who('f_x_aa_touristdaywear_casual_mixed_mid_00', 'f_x_aa_touristdaywear_mixed_mixed_mid_00')], {'keys': 1.3}, {'leisure': 1.5, 'boats': 1},
                            ('surfer', 'diver', 'golfer'), ('modern', 'havana', 'patio'), manner='afraid'),
    'well off': Household([who('f_x_aa_wealthymansion_casual_mixed_mid_00', 'f_x_aa_wealthyoldmoney_mixed_mixed_high_00'), MEN], {'villa': 12}, {'golf': 2, 'leisure': 1}, ('golfer', 'records', 'chess', 'painter'), ('modern', 'patio', 'havana'), 2, manner='calm'),
    'squatters': Household([who('m_x_aa_homelesseccentric_mixed_mixed_low_00'), who('f_x_aa_vagrant_mixed_mixed_low_00', 'f_x_aa_junkie_mixed_mixed_low_00')], {'poor': 0.1, 'suburb': 0.1}, {'nowhere': 1.6, 'rubbish': 0.3},
                           ('reptiles',), ('worn',), 2, ('dining', 'den', 'study', 'closet'), state=3, manner='hostile'),
}
# Those who live in Little Cuba. A quarter is what one sees in its streets, not only round the one house.
HOUSEHOLDS |= {
    'cuban couple': Household([who('f_o_aa_genpopcuban_mixed_mixed_mid_00'), who('m_x_aa_genpopcuban_casual_mixed_mid_00')], {'cuba': 3}, {'garden': 1.5, 'leisure': 0.5},
                              ('dominoes', 'congas', 'needlework', 'records'), ('havana', 'patio'), manner='friendly'),
    'cuban family': Household([who('f_x_aa_genpopcuban_casual_mixed_mid_00'), who('m_x_aa_genpopcuban_casual_mixed_mid_00'), who('f_o_aa_genpopcuban_mixed_mixed_mid_00')], {'cuba': 3},
                              {'children': 3, 'dog': 0.5, 'music': 1}, ('congas', 'dominoes', 'football', 'nursery'), ('havana', 'patio'), 3, children=True, manner='friendly'),
    'cuban grandmother': Household([who('f_o_aa_genpopcuban_mixed_mixed_mid_00')], {'cuba': 2}, {'garden': 3}, ('needlework', 'dominoes', 'records'), ('havana', 'patio'), manner='afraid'),
    'cuban musician': Household([who('m_x_aa_genpopcuban_casual_mixed_mid_00')], {'cuba': 1.5}, {'music': 4, 'drink': 0.7}, ('congas', 'records', 'dominoes'), ('havana', 'patio'), manner='friendly', state=1),
}
QUARTERS = {'cuba': (re.compile(r'flag_nation_cuba|domino_cuban'), 120.0, 9)}           # what tells one, within how many metres, and how many of it at least
KNOWN = json.loads(Path(__file__).with_name('households.json').read_text())     # those that are decided: they stay, also when the map is read in another way
JUNK = {'rubbish': 1.0, 'nowhere': 1.0, 'cars': 0.7, 'tools': 0.4, 'drink': 0.7}
TIDY = {'family', 'retired couple', 'widow', 'well off', 'on holiday', 'cuban grandmother', 'cuban couple', 'cuban family'}
MOST_OF_ONE = 5                                          # a sign counts so often at most


@kept('things_on_the_map', 'levels.placements.tsv')
def on_the_map(lists):
    """{(x, y) of a block of 32 metres: [(name, x, y, z)]} of the loose things on the map."""
    out = {}
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as lines:
        for row in csv.DictReader(lines, delimiter='\t'):
            if row['name'].startswith(('prop_', 'mint_', 'prefab_', 'veg_pot')):
                x, y, z = float(row['x']), float(row['y']), float(row['z'])
                out.setdefault((int(x // 32), int(y // 32)), []).append((row['name'], x, y, z))
    return out


def round_house(lists, origin, heading, low, high):
    """The names of all loose things round a house. low, high: its box, from the origin and square to its walls."""
    turn, out = math.radians(heading), []
    reach = max(math.hypot(x, y) for x in (low[0], high[0]) for y in (low[1], high[1])) + ROUND
    blocks = on_the_map(str(lists))
    for a in range(int((origin[0] - reach) // 32), int((origin[0] + reach) // 32) + 1):
        for b in range(int((origin[1] - reach) // 32), int((origin[1] + reach) // 32) + 1):
            for name, x, y, z in blocks.get((a, b), ()):
                dx, dy = x - origin[0], y - origin[1]
                u, v = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
                if low[0] - ROUND < u < high[0] + ROUND and low[1] - ROUND < v < high[1] + ROUND and -5 < z - origin[2] < 8:
                    out.append(name)
    return out


def beside(names):
    """{sign: how many kinds of things that tell it} among those round a house."""
    kinds = {name: set() for name in SIGNS}
    for name in names:
        for sign, words in SIGNS.items():
            if words.search(name):
                kinds[sign].add(re.sub(r'(_batchlod|_\d+[a-z]?)+$', '', name))
    return {sign: len(found) for sign, found in kinds.items() if found}


def quarter(lists, x, y):
    """{quarter: how many things tell it} of the part of the city that a place is in."""
    blocks, out = on_the_map(str(lists)), {}
    for called, (words, far, least) in QUARTERS.items():
        near = [thing for a in range(int((x - far) // 32), int((x + far) // 32) + 1) for b in range(int((y - far) // 32), int((y + far) // 32) + 1) for thing in blocks.get((a, b), ())]
        count = sum(bool(words.search(name)) and math.hypot(u - x, v - y) < far for name, u, v, _ in near)
        if count >= least:
            out[called] = count
    return out


@dataclass
class Story:
    called: str
    household: Household
    signs: dict = field(default_factory=dict)
    yard: tuple = ()                                     # the names of what lies round the house

    @property
    def state(self):
        return self.household.state

    @property
    def mess(self):
        """How much lies about indoors, from 0 to 2.5: as those who live there are, and as their yard is. Who has a yard full of junk has it inside too, but not
        all of it is their own, and some clean up indoors whatever the garden looks like."""
        junk = sum(weight * min(self.signs.get(sign, 0), 7) for sign, weight in JUNK.items())
        return min(2.5, 0.8 * self.state + junk / 8 * (0.35 if self.called in TIDY else 1.0))

    def rooms(self, programs, rng):
        """The one of these sets of rooms that fits those who live there best."""
        def cost(rooms):
            beds = sum(name.startswith('bed') for name in rooms)
            return 1.2 * max(0, self.household.beds - beds) + 0.8 * max(0, beds - max(self.household.beds, 1) - 1) + 2 * sum(name in self.household.without for name in rooms) + rng.random()
        return min(programs, key=cost)


def places_of(name, model, style):
    return [style, *(['keys'] if '_ky_' in name else []), *(['villa'] if re.search('lrghouse|mansion', model) else [])]


def of(name, model, style, signs, used=None):
    """The story of a home: the same every time for the same home. used: {household: how many there are already}, so that a street is not all of one kind."""
    here = [quarter for quarter in QUARTERS if quarter in signs]
    if name in KNOWN and (not here or any(quarter in HOUSEHOLDS[KNOWN[name]].homes for quarter in here)):
        return Story(KNOWN[name], HOUSEHOLDS[KNOWN[name]], signs)
    rng, places, used = random.Random('story ' + name), here or places_of(name, model, style), used or {}

    def worth(called):
        one = HOUSEHOLDS[called]
        likely = max(one.homes.get(place, 0) for place in places) * (3 if 'villa' in places and 'villa' in one.homes else 1)
        told = sum(weight * min(signs.get(sign, 0), MOST_OF_ONE) for sign, weight in one.signs.items())
        return likely * (1 + 0.35 * told) / (1 + 0.12 * used.get(called, 0))
    names = sorted(HOUSEHOLDS)
    weights = [worth(called) ** 2 for called in names]
    return Story(called := rng.choices(names, weights)[0], HOUSEHOLDS[called], signs)
