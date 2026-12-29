"""Shops: rooms filled with pieces of the game's own shops (blocks.py), each its own choice of them.

    furnish(home, plan, look, rng, ceiling)      look: with that of look(kind, name, rooms)

A customer comes in and sees the counter, not too near the door and not behind anything. The walls are full, with the aisles free: 1.1 m between what
stands free, which is what a shop needs for two who pass. One shop of the game's gives most of the pieces, so that they go together; others of its kind
fill what is left.
"""
import functools
import math
import pickle
import random
import re
import sys
from pathlib import Path

import rooms as walls

from . import aisles, areas, blocks, colours, corner, counters as counters_, furnish as homes, decor, icecream, outdoors, plans, reception, row, special, strip, taproom, trades, water, zones

AISLE, BEFORE = 1.05, 0.95                               # metres between what stands free, and before a wall
MOST_THINGS = 420                                        # in a shop of 100 m2; a larger one has more, but not as many for each metre
# What a kind takes its pieces from, what its rooms look like, and which rooms it has besides the shop.
KINDS = {
    'gun': {'name': 'gun shop', 'from': ('gun',), 'floors': ('tiles', 'ceramic', 'wood'), 'paints': (9, 5, 49, 13, 3), 'back': ('gun', 'cnv')},
    'corner': {'name': 'corner shop', 'from': ('cnv', 'gas', 'grc'), 'floors': ('ceramic', 'diamond', 'tiles'), 'paints': (14, 0, 37, 48, 24), 'back': ('cnv', 'gas')},
    'liquor': {'name': 'liquor store', 'from': ('lqr',), 'floors': ('ceramic', 'tiles', 'wood'), 'paints': (9, 7, 38, 22, 6), 'back': ('lqr', 'cnv')},
    'clothes': {'name': 'clothes shop', 'from': ('clt',), 'floors': ('wood', 'grey', 'walnut'), 'paints': (23, 25, 28, 39, 6), 'back': ('clt', 'cnv')},
    'jeweller': {'name': 'jeweller', 'from': ('jwl',), 'floors': ('grey', 'wood'), 'paints': (6, 36, 7, 34), 'back': ('jwl',)},
    'electronics': {'name': 'electronics shop', 'from': ('elc',), 'floors': ('tiles', 'ceramic'), 'paints': (0, 36, 41, 1), 'back': ('elc', 'cnv')},
    'pawn': {'name': 'pawn shop', 'from': ('pwn',), 'floors': ('tiles', 'ceramic', 'wood'), 'paints': (8, 56, 18, 49), 'back': ('pwn', 'cnv')},
    'food': {'name': 'fast food', 'from': ('ffd',), 'floors': ('diamond', 'tiles', 'ceramic'), 'paints': (14, 17, 11, 39), 'back': ('ffd', 'cnv')},
    'tattoo': {'name': 'tattoo parlour', 'from': ('tat',), 'floors': ('diamond', 'tiles'), 'paints': (5, 21, 0, 50), 'back': ('tat',)},
}
KINDS['bar'] = {'name': 'bar', 'from': ('bar',), 'floors': ('wood', 'cherry', 'walnut'), 'paints': (11, 13, 22, 46, 42, 50, 10), 'back': ('lqr', 'cnv')}
# What only a shop with food and drinks has, in front or at the back.
SOLD = re.compile(r'fridge_com|chiller|freezer|water_raine|soda|drinks_disp|ecola|sprunk|beer|liquor|wine_|spirits|pisswasser|247|alien|grocery|crisps|candy|sweet_|lottery|stock_|cigar')
# Shops that sell only a part of what others have. goods: what a piece should have; never: what it may not have.
KINDS.update({
    'gifts': {'name': 'gift shop', 'from': ('clt',), 'floors': ('wood', 'ceramic', 'tiles'), 'paints': (44, 23, 28, 39, 14, 52), 'back': ('clt', 'cnv'),
              'goods': re.compile(r'towel_beach|surfboard|inflatable|postcard|summer_hat|leaflets_tourism|tshirt|tank_casual|sunglass|snorkel|ornament|_orn_|hat_')},
    'tackle': {'name': 'tackle shop', 'from': ('gun',), 'floors': ('wood',), 'paints': ('boards', 'panels'), 'back': ('cnv', 'gas'),
               'goods': re.compile(r'bait|tackle|rod_|fish|cooler|trophy|crate_ice|gmt_|hat_|boots?_'), 'never': re.compile(r'gun|ammo|bullet|target|rifle|pistol|holster|weapon|shell_box|silencer|scope_|knife|crossbow|bow_|guitar|violin|trumpet')},
    'salon': {'name': 'hair salon', 'from': ('har',), 'floors': ('diamond', 'tiles', 'ceramic', 'wood'), 'paints': (17, 30, 25, 36, 6), 'back': ('har', 'cnv')},
    'cafe': {'name': 'cafe', 'from': ('del',), 'floors': ('diamond', 'tiles', 'wood'), 'paints': (39, 25, 17, 28, 14, 52), 'back': ('del', 'cnv')},
    'clinic': {'name': 'clinic', 'from': ('hsp',), 'floors': ('grey', 'ceramic'), 'paints': (0, 1, 36, 6, 43), 'back': ('hsp', 'cnv'), 'never': SOLD},
    'agency': {'name': 'office', 'from': ('off',), 'floors': ('grey', 'wood', 'walnut'), 'paints': (6, 36, 7, 47), 'back': ('off', 'cnv'), 'never': SOLD},
})
KINDS['vet'] = {**KINDS['clinic'], 'name': 'animal clinic'}
KINDS['outdoor'] = {**KINDS['tackle'], 'name': 'outfitter', 'back': ('cnv', 'clt')}         # boats and tents to hire, and what one wears there
KITCHENWARE = re.compile(r'grill|fryer|sink|fridge_com|prep_|oven|hood|flattop|dough|kitchen|cooker|stove|tray_rack|rack_tray|mop|broom|bucket|dish|knife|chopping|dispenser_soap|dispenser_towel|flyer|food_box|bin_|storage_shelf|mat_rubber|box_cardboard|gate_retail')
for _kind in ('food', 'cafe'):
    KINDS[_kind]['never'] = KITCHENWARE
# What stands about in the back rooms of the game too, and is no good in the middle of a shop.
TOILET, WASHROOM = re.compile(r'(^|_)(to|toilets?|wc|bath|bathroom|restroom)(_|\d|$)'), re.compile(r'mirror|basin|toilet|urinal|dryer|vanity|sink_wall|sink_bath|sink_ceramic|wall_sink')
PRIVY = re.compile(r'public_toilet|_toilet_\d|urinal|sink_workshop|mint_sink_\d|toiletroll_hold')        # some rooms of the game have these behind a wall that does not come along
MOTOR = re.compile(r'motor_oil|oil_container|car_|tyre|antifreeze|wiper')
LOOSE = re.compile(r'extinguisher|bucket|mop|broom|ladder|cooler_water|water_cooler|watercooler|water_disp|_bin_|trash|wet_floor|sack_truck|hand_truck|dolly|fan_|box_card|vacuum')
# How a kind is lit: the lamp, metres between them, metres below the ceiling.
LAMPS = {'panel': ('prop_am_light_panel_fluoro_01b', 3.0, 0.012), 'tube': ('prop_am_light_utility_fluoro_02g', 3.0, 0.0), 'spot': ('prop_am_light_ceiling_recessed_02a', 1.9, 0.004),
         'bowl': (walls.LIGHT, 2.6, 0.01)}
LIT = {'gifts': 'tube', 'tackle': 'tube', 'outdoor': 'tube', 'pawn': 'tube', 'clothes': 'spot', 'jeweller': 'spot', 'cafe': 'spot', 'bar': 'bowl', 'salon': 'tube', 'tattoo': 'tube'}
COUNTERS = {'cafe': ('ffd',)}         # where a kind gets its counter from
MORE = {'gifts': ('cnv', 'gas'), 'tackle': ('gas', 'cnv'), 'outdoor': ('clt',)}
MORE_GOODS = {'outdoor': KINDS['gifts']['goods']}    # and what of theirs only
STOCK = re.compile(r'(^|_)(sr|st|store|storage|store_room|storeroom|stock|wh|back_area)(_|\d|$)')
OFFICE = re.compile(r'(^|_)(of|off|office)(_|\d|$)')
NOT_SALE = re.compile(r'(^|_)(sr|st|store_room|storeroom|storage|of|off|office|to|toilet|wc|cd|cor|corridor|corridor1|sv|service|stairs?|elevator|lift|kt|ktn|kitchen|garage|workshop|cw|roofaccess|back_area|employee|wh|bn|freezer|'
                      r'safe|ut|utility|stock|liv|foh|hall|entrance|ent|boh)(_|\d|$)')


@functools.lru_cache(maxsize=None)
def pieces(lists, kinds):
    """The shops of these kinds in pieces, kept between runs until blocks.py changes."""
    made = Path(blocks.__file__)
    kept = blocks.HERE / 'work' / ('blocks_%s_%d.pickle' % ('_'.join(kinds), made.stat().st_mtime))
    if not kept.exists():
        found = blocks.shops(lists, kinds)
        for old in kept.parent.glob('blocks_%s_*.pickle' % '_'.join(kinds)):
            old.unlink(missing_ok=True)
        kept.write_bytes(pickle.dumps(found))
        return found
    return pickle.loads(kept.read_bytes())


def rooms_for(lists, kinds, wanted):
    return [(shop, room) for shop in pieces(lists, kinds) for room in shop.rooms if wanted(room.role)]


def only(options, look, enough=0.2):
    """The pieces that fit what the shop sells, [(shop, piece)]. A piece is cut where something is that it may never have."""
    goods, never = look.get('goods'), look.get('never')
    out = []
    for name, piece in options:
        runs = [[]]
        for part in piece.parts:
            if never and any(never.search(thing[0]) for thing in part[2]):
                runs.append([])
            else:
                runs[-1].append(part)
        for parts in runs if len(runs) > 1 else [piece.parts]:
            things = [thing[0] for part in parts for thing in part[2]]
            if things and (not goods or sum(bool(goods.search(thing)) for thing in things) >= enough * len(things)):
                out.append((name, piece if len(runs) == 1 else blocks.Piece(parts, piece.deep, piece.high, piece.source)))
    return out


def is_sale(role):
    return not NOT_SALE.search(role)


class Stand:
    """Where a piece goes: against a wall, from start to end along it."""

    def __init__(self, space, side, start, end):
        self.space, self.side, self.start, self.end = space, side, start, end

    def put(self, things, left, away=0.0):
        """left: where in the piece the start of its run is; away: metres from the wall."""
        room, home = self.space.room, self.space.home
        turn = math.radians({'south': 0, 'east': 90, 'north': 180, 'west': 270}[self.side])
        half = (0, 0, math.sin(turn / 2), math.cos(turn / 2))
        for model, x, y, z, *q in things:
            along = self.start + x - left if self.side in ('south', 'east') else self.end - (x - left)
            y += away
            at = {'south': (along, room.y0 + y), 'north': (along, room.y1 - y), 'east': (room.x1 - y, along), 'west': (room.x0 + y, along)}[self.side]
            home.add(model, *at, z, [round(v, 6) for v in blocks.times(half, q)])


def free_parts(space, side, deep):
    """[(start, end)] of a wall where nothing stands within that depth, and no door is."""
    low, high = space.room.along(side)
    busy = [(d.start - 0.12, d.end + 0.12) for d in space.room.doors if d.side == side]
    band = space.strip(side, low, high, deep)
    for rect in (*space.taken, *space.clear):
        if homes.meets(rect, band):
            busy.append((rect[0], rect[1]) if side in ('north', 'south') else (rect[2], rect[3]))
    out, at = [], low
    for start, end in sorted(busy):
        if start > at:
            out.append((at, start))
        at = max(at, end)
    if high > at:
        out.append((at, high))
    return [(a, b) for a, b in out if b - a > 0.5]


def under_windows(space, side, start, end, things, high):
    """Whether what stands there is below the windows."""
    return not any(w.low < high - 0.03 for w in space.windows(side, start, end))


def bar(rng, units, ceiling):
    """A bar of so many pieces of 1.2 m, with its stools, and behind it fridges with shelves of bottles over them."""
    wide = units * 1.2 + 0.75
    out = []

    def put(model, x, y, z=0.0, turn=0):
        out.append([model, round(x, 3), round(y, 3), round(z, 3), 0, 0, round(math.sin(math.radians(turn) / 2), 5), round(math.cos(math.radians(turn) / 2), 5)])
    # Behind it: fridges as far as they go, a high one at the end.
    x, end = 0.05, wide - 0.05
    if units > 2:
        put('prop_am_bar_fridge_02a', end - 0.43, 0.03, turn=180)
        end -= 0.9
    lows = {'prop_am_bar_fridge_01a': 1.24, 'prop_am_bar_fridge_05a': 1.11, 'prop_am_bar_fridge_04a': 0.91, 'prop_am_bar_ice_01a': 0.62}
    while True:
        fits = [m for m, w in lows.items() if x + w <= end + 0.01]
        if not fits:
            break
        model = rng.choice(fits[:2]) if len(fits) > 2 else fits[0]
        put(model, x + lows[model] / 2, 0.02, turn=180)
        if rng.random() < 0.7:
            put(rng.choice(('prop_am_bar_display_bitters_01a', 'prop_am_glass_stack_02a', 'prop_am_glass_stack_01a', 'prop_am_ice_cooler_01a')), x + lows[model] / 2 + rng.uniform(-0.2, 0.2), 0.2, 0.93 if '04a' in model or 'ice' in model else 0.855)
        x += lows[model]
    shelves = max(1, int((end - 0.1) / 2.2))
    first = (end - 2.2 * shelves) / 2 + 1.1
    for k in range(shelves):
        for z in (1.32, 1.74):
            put('prop_am_shelving_single_03a', first + 2.2 * k, 0.03, z, 180)
            for off in (-0.55, 0.45):
                put('prop_am_bar_display_spirits_01b', first + 2.2 * k + off, 0.19, z + 0.035, 180)
    # The bar itself, with the room to stand behind it.
    middle, top = 1.72, 1.052
    model = rng.choice(('mint_bar_01b', 'mint_bar_01c', 'mint_bar_01a'))
    for k in range(units):
        put(model, 0.6 + 1.2 * k, middle)
    put('prop_am_bar_pump_01a', 0.6 + 1.2 * (units // 2), middle - 0.1, top)
    small = ['prop_am_coaster_bar_02a', 'prop_am_bowl_nuts_01a', 'prop_am_napkin_disp_03a', 'prop_am_ashtray_01a', 'prop_am_beer_patriot_bottle_01a_open', 'prop_am_beer_barracho_bottle_01a_open', 'prop_am_glass_01a', 'prop_am_menu_table_bar_01a', 'prop_am_glass_03a']
    for k in range(units * 2):
        if rng.random() < 0.75 and k // 2 != units // 2:
            put(rng.choice(small), 0.35 + 0.6 * k + rng.uniform(-0.1, 0.1), middle + rng.uniform(0.05, 0.4), top, rng.randrange(360))
    put('prop_am_till_01a', 0.35, middle + 0.07, top, 180)     # its body goes from its origin to who stands behind the bar
    stool = 'prop_am_chair_stool_04a'                    # seen in the game: at 180 its back is to the bar
    count = int(units * 1.2 / 0.68)
    for k in range(count):
        put(stool, (k + 0.5) * units * 1.2 / count, middle + 0.9, 0, rng.uniform(-25, 25))
    put('mint_mat_rubber_beer_01a', units * 0.6, 0.85)
    return blocks.Piece([(0.0, wide, out)], 2.95, 2.15, 'made')


NEON = ['prop_am_sign_neon_' + n for n in ('bar_01a', 'barracho_01a', 'barracho_02a', 'benedict_01a', 'blarneys_01a', 'cocktail_01a', 'dreich_01a', 'fish_01a', 'logger_01a', 'patriot_01a', 'patriot_02a',
                                           'patriotbeer_01a', 'piswasser_01a', 'pool_01a', 'pride_01a')]
POSTERS = ['mint_poster_alcohol_' + n for n in ('01a', '02a', '03a', '05a', '06a', '07a', '08a', '09a', '10a', '11a', '11b', '12a', '13a', '14a', '15a', '16a', '17a')] + [
    'mint_poster_music_' + n for n in ('01a', '03a', '05a', '06a')]
WALL_THINGS = ['mint_am_mirror_beer_01a', 'mint_sign_beer_01a', 'mint_sign_beer_04a', 'prop_am_trophy_fish_07a', 'prop_am_trophy_deer_01a', 'prop_am_trophy_fish_03a', 'prop_am_trophy_alligator_01a', 'mint_surfboard_wall_01a',
               'prop_am_sign_surfboard_01a', 'prop_am_trophy_deer_skull_01a', 'prop_am_tv_04b', 'mint_decoration_bonnet_sports_01d']


def nooks(rng, count):
    """What stands and hangs along the walls of a bar: benches with a table under a neon sign, posters, games; no two alike."""
    neon, posters, things = (rng.sample(some, len(some)) for some in (NEON, POSTERS, WALL_THINGS))
    out = []
    back = (0, 0, 1, 0)                                  # to the wall, as they are made

    def hung(some, x, z):
        if not some:
            return []
        return [[some.pop(), x, 0.03, z, *back]]
    for k in range(count):
        kind = ('bench', 'posters', 'bench', 'games', 'bench', 'things')[k % 6]
        if kind == 'bench':
            parts = [['mint_ffl_tables_04b', 1.08, 0.80, 0, 0, 0, 0, 1], *hung(neon, 1.08, 1.75)]
            parts += [[m, round(1.08 + rng.uniform(-0.2, 0.2), 3), round(0.8 + rng.uniform(-0.45, 0.45), 3), 0.755, 0, 0, 0, 1] for m in rng.sample(
                ['prop_am_beer_patriot_bottle_01a_open', 'prop_am_glass_01a', 'prop_am_napkin_disp_03a', 'prop_am_bottle_sauce_01a', 'prop_am_ashtray_01a', 'prop_am_beer_stronzo_bottle_01a_open'], 3)]
            out.append(blocks.Piece([(0.0, 2.16, parts)], 1.58, 2.2, 'bench %d' % k))
        elif kind == 'posters':
            parts = hung(posters, 0.35, 1.55) + hung(posters, 0.95, 1.62) + hung(posters, 1.55, 1.5) + [['prop_am_chair_stool_16a', 0.5, 0.35, 0, 0, 0, 0, 1], ['prop_am_chair_stool_16a', 1.4, 0.35, 0, 0, 0, 0, 1]]
            out.append(blocks.Piece([(0.0, 1.9, parts)], 0.6, 2.05, 'posters %d' % k))
        elif kind == 'things':
            parts = hung(things, 0.75, 1.65) + hung(posters, 1.85, 1.55) + [['prop_am_barrel_wood_01a', 0.8, 0.42, 0, 0, 0, 0, 1], ['prop_am_glass_03a', 0.7, 0.4, 0.905, 0, 0, 0, 1], ['prop_am_ashtray_01a', 0.92, 0.5, 0.905, 0, 0, 0, 1]]
            out.append(blocks.Piece([(0.0, 2.2, parts)], 0.85, 2.1, 'things %d' % k))
        else:
            parts = [['prop_am_jukebox_01a', 0.55, 0.40, 0, *back], *hung(neon, 1.65, 1.7)] if k < 6 else [['prop_am_arcade_game_hunting_01a', 0.62, 0.46, 0, *back], *hung(posters, 1.55, 1.6)]
            out.append(blocks.Piece([(0.0, 2.1, parts)], 0.95, 2.1, 'games %d' % k))
    return out


def table(rng):
    """A high table with stools and what is left on it."""
    out, seats = [], rng.choice((2, 3, 4))
    out.append(['prop_am_table_16a', 0.95, 0.95, 0, 0, 0, 0, 1])
    turn = rng.choice((0, 45))
    for k in range(seats):
        a = math.radians(turn + 360 / seats * k)
        t = a + math.pi / 2
        out.append(['prop_am_chair_stool_16a', round(0.95 + 0.72 * math.cos(a), 3), round(0.95 + 0.72 * math.sin(a), 3), 0, 0, 0, round(math.sin(t / 2), 5), round(math.cos(t / 2), 5)])
    for model in rng.sample(['prop_am_beer_patriot_bottle_01a_open', 'prop_am_ashtray_01b', 'prop_am_glass_01a', 'prop_am_beer_dreich_bottle_01a_open', 'prop_am_coaster_bar_02a', 'prop_am_bowl_nuts_01a', 'prop_am_napkin_disp_03a'], 4):
        out.append([model, round(0.95 + rng.uniform(-0.28, 0.28), 3), round(0.95 + rng.uniform(-0.28, 0.28), 3), 1.05, 0, 0, 0, 1])
    return blocks.Piece([(0.0, 1.9, out)], 1.9, 1.2, 'made')


SERVED = ['prop_am_plate_food_01a', 'prop_am_plate_food_l_01a', 'prop_am_plate_food_l_02a', 'prop_am_plate_food_empty_01a', 'prop_am_cup_coffee_01a', 'prop_am_cup_coffee_01b', 'prop_am_plate_cake_01a',
          'prop_am_cup_paper_01b', 'prop_am_cup_paper_ecola_01a', 'prop_am_food_burger_01a']
ALWAYS = ['prop_am_napkin_disp_01a', 'prop_am_bottle_sauce_01a', 'prop_am_menu_table_08a', 'prop_am_menu_table_10a', 'prop_am_menu_table_11a', 'prop_am_napkin_disp_02a']
EAT_POSTERS = ['mint_poster_' + n for n in ('conv_01a', 'conv_02a', 'conv_03a', 'conv_04a', 'map_01a', 'map_02a', 'marine_02a', 'marine_02b', 'shorefront_01a', 'shorefront_01b', 'independent_01a',
                                           'independent_01b', 'independent_01c', 'hispmid_01a', 'hispmid_01b', 'hispmid_01c', 'sport_01a', 'sport_01b')]


TABLELESS, TABLE = ('mint_ffl_tables_04a', 'mint_ffl_tables_05a'), 'mint_table_diner_01a'            # the benches that come without their table


def booths(rng, count, bench=None):
    """The same for who sells food: benches with a table, each with other pictures over it."""
    posters, bench = rng.sample(EAT_POSTERS, len(EAT_POSTERS)), bench or rng.choice(('mint_ffl_tables_04b', 'mint_ffl_tables_04a', 'mint_ffl_tables_05a'))
    out = []
    for k in range(count):
        parts = [[bench, 1.08, 0.80, 0, 0, 0, *((1, 0) if bench.endswith('04a') else (0, 1))]]           # that one has a screen, for the wall side
        parts += [[TABLE, 1.08, 0.80, 0, 0, 0, 0, 1]] if bench in TABLELESS else []
        parts += [[posters[(2 * k + i) % len(posters)], x, 0.03, 1.72, 0, 0, 1, 0] for i, x in enumerate((0.62, 1.5))]
        parts += [[m, round(1.08 + x, 3), round(0.8 + y, 3), 0.755, 0, 0, 0, 1] for m, (x, y) in zip(rng.sample(ALWAYS, 2) + rng.sample(SERVED, 2), ((-0.04, -0.52), (0.08, -0.45), (-0.2, 0.1), (0.2, -0.05)))]
        out.append(blocks.Piece([(0.0, 2.16, parts)], 1.58, 2.2, 'booth %d' % k))
    return out


def booth_rows(rng, booth, long):
    """The benches of a booth in the middle of a large hall: two rows with their ends together, and no pictures over them."""
    bench, out = booth.parts[0][2][0][0], []
    for k in range(long):
        for back in (0, 1):
            x, y, turn = 1.08 + 2.16 * k, 0.78 + 1.56 * back, bool(back) == bench.endswith('04a')
            out.append([bench, x, y, 0, 0, 0, *((1, 0) if turn else (0, 1))])
            out += [[TABLE, x, y, 0, 0, 0, 0, 1]] if bench in TABLELESS else []
            for m, (a, b) in zip(rng.sample(ALWAYS, 2) + rng.sample(SERVED, 2 if rng.random() < 0.6 else 0), ((-0.04, 0.5), (0.08, 0.43), (-0.2, -0.1), (0.2, 0.05))):
                out.append([m, round(x + a, 3), round(y + (b if back == 0 else -b), 3), 0.755, 0, 0, 0, 1])
    return blocks.Piece([(0.0, 2.16 * long, out)], 3.12, 1.1, 'made')


def dining(rng):
    """A table with chairs, laid or left."""
    seats, turn, chair = rng.choice((2, 4, 4)), rng.choice((0, 45)), rng.choice(('prop_am_chair_metal_03a', 'prop_am_chair_wood_09b', 'prop_am_chair_metal_16a'))
    out = [['prop_am_table_05b', 1.0, 1.0, 0, 0, 0, math.sin(math.radians(turn / 2)), math.cos(math.radians(turn / 2))]]
    for k in range(seats):
        a = math.radians(turn + 360 / seats * k)
        t = a + 1.5 * math.pi + math.radians(rng.uniform(-10, 10))
        out.append([chair, round(1.0 + 0.72 * math.cos(a), 3), round(1.0 + 0.72 * math.sin(a), 3), 0, 0, 0, round(math.sin(t / 2), 5), round(math.cos(t / 2), 5)])
        if rng.random() < 0.6:
            out.append([rng.choice(SERVED), round(1.0 + 0.3 * math.cos(a), 3), round(1.0 + 0.3 * math.sin(a), 3), 0.755, 0, 0, 0, 1])
    out += [[m, round(1.0 + x, 3), 1.0, 0.755, 0, 0, 0, 1] for m, x in zip(rng.sample(ALWAYS, 2), (-0.07, 0.07))]
    return blocks.Piece([(0.0, 2.0, out)], 2.0, 1.1, 'made')


def desk(piece, rng, away=0.0, visitors=2):
    """A real desk so far from the wall behind it, with chairs before it for who comes in."""
    things = [[model, x, y + away, *rest] for model, x, y, *rest in piece.parts[0][2]]
    deep = piece.deep + away
    if visitors and not any('chair_' in t[0] and t[2] > deep - 0.6 for t in things):
        chair = rng.choice(('prop_am_chair_waiting_02a', 'prop_am_chair_waiting_01a', 'prop_am_chair_modern_24a'))
        spots = [piece.wide / 2] if piece.wide < 1.6 or visitors == 1 else [piece.wide / 2 - 0.42, piece.wide / 2 + 0.42]
        for x in spots:
            turn = math.radians(rng.uniform(-14, 14))
            things.append([chair, round(x, 3), round(deep + 0.42, 3), 0, 0, 0, round(math.sin(turn / 2), 5), round(math.cos(turn / 2), 5)])
        deep += 0.8
    return blocks.Piece([(0.0, piece.wide, things)], deep, piece.high, piece.source)


def at_wall(piece):
    """A real desk turned round, so that it stands against the wall and who works there looks at that."""
    return blocks.Piece([(0.0, piece.wide, [[model, round(piece.wide - x, 3), round(piece.deep - y, 3), z, -qy, qx, qw, -qz, *rest] for model, x, y, z, qx, qy, qz, qw, *rest in piece.parts[0][2]])],
                        piece.deep, piece.high, piece.source)


def to_the_wall(piece):
    """A desk with its chair on the side of the room, whichever way it was taken from the game."""
    things = piece.parts[0][2]
    chairs = [thing[2] for thing in things if 'chair_' in thing[0]]
    desks = [thing[2] for thing in things if 'desk_' in thing[0] and 'light' not in thing[0] and 'clutter' not in thing[0] and thing[3] < 0.2]
    return piece if chairs and desks and sum(chairs) / len(chairs) > sum(desks) / len(desks) else at_wall(piece)


def at_work(space, rng, lists):
    """The desk of whoever does the books: an office is none without."""
    from . import special
    real = [one for one in blocks.desks(lists) if not any('chair_' in thing[0] and 'office' not in thing[0] for thing in one.parts[0][2])]
    for one in sorted(rng.sample(real, min(len(real), 24)), key=lambda one: one.wide * one.deep > 0.3 * space.room.area):
        if not special.along(sys.modules[__name__], space, [to_the_wall(one)], rng):
            return
    space.lacks['desk'] = 8


# What stands on the counter and hangs behind it, in shops whose own ones in the game have none that suits.
AT_TILL = {'tackle': ([['prop_am_tips_jar_01a', 0], ['prop_am_fishing_box_tackle_01a', 170], ['prop_am_books_nautical_01a', 165]],
                      [['mint_nautical_map_01a', 0.65, 0.02, 1.7, 180], ['mint_chart_diving_01a', 1.85, 0.02, 1.7, 180], ['prop_am_coolbox_01a', 0.6, 0.32, 0, 183], ['prop_am_fishing_tacklebox_01a', 0.62, 0.3, 0.505, 171], ['prop_am_coolbox_01b', 1.85, 0.3, 0, 177]])}


BACK_TO_DOOR = 18                                        # what it costs when who sells has the door behind them: only when there is no other wall


def counter(space, options, rng, main, ceiling, loose=0.0):
    """The counter with what is behind it. Gives whether there is one. loose: metres that it had better stay off the corners, as a desk does: against the wall
    beside it, or the window, who sits there cannot get out."""
    room, best = space.room, None
    door = next((d for d in room.doors if getattr(d, 'outer', False)), room.doors[0] if room.doors else None)
    x, y = plans.spot(room, door.side, door.middle)
    for source, piece in options:
        (_, _, things), wide = piece.parts[0], piece.wide
        if piece.high > ceiling - 0.05 or wide * piece.deep > 0.3 * room.area:
            continue
        for side in plans.OPPOSITE:
            low, high = room.along(side)
            across = room.deep if side in ('north', 'south') else room.wide
            if wide > high - low or piece.deep + BEFORE + 0.3 > across:
                continue
            for start in [low, high - wide, *(low + 0.25 * i for i in range(1, int((high - low - wide) / 0.25)))]:
                rect = space.strip(side, start, start + wide, piece.deep)
                if not space.is_free(rect) or not under_windows(space, side, start, start + wide, things, piece.high):
                    continue
                beside = min(start - low, high - start - wide)
                if 0.05 < beside < 0.7 and max(start - low, high - start - wide) < 0.7:
                    continue                             # nobody could get behind it
                a, b = plans.spot(room, side, start + wide / 2)
                away = math.hypot(a - x, b - y)
                price = abs(away - 3.4) + (2.5 if side == plans.OPPOSITE[door.side] else 0 if side != door.side else BACK_TO_DOOR) - (1.6 if source == main else 0) - 0.02 * len(things) - 0.5 * min(wide, 0.5 * (high - low)) * (piece.source == 'made') + min(beside, 0.6) + rng.random() * 0.8
                price += 12 * max(0.0, loose - beside)
                if best is None or price < best[0]:
                    best = price, side, start, piece, rect
    if best is None:
        return False
    _, side, start, piece, rect = best
    Stand(space, side, start, start + piece.wide).put(piece.parts[0][2], piece.parts[0][0])
    space.take(rect)
    space.clear.append(space.strip(side, start, start + piece.wide, BEFORE, piece.deep))
    space.on_wall.append((side, start, start + piece.wide))
    return True


def most_things(room):
    return MOST_THINGS + max(0, room.area - 70) * 2.4


ONCE = re.compile(r'jukebox|atm_conv|arcade|dartboard|pool_rack|water_cooler|_tv_0|clock_wall')


def fill_walls(space, options, rng, main, ceiling, deepest=1.0, most=MOST_THINGS, repeats=9):
    """Runs of wall pieces along every wall, the best that fits first. Gives how many metres of it are filled."""
    room, filled, used, once = space.room, 0.0, {}, set()
    deepest = min(deepest, (min(room.wide, room.deep) - 1.15) / 2 if min(room.wide, room.deep) < 3.4 else deepest)
    for side in sorted(plans.OPPOSITE, key=lambda s: -(room.along(s)[1] - room.along(s)[0])):
        for start, end in free_parts(space, side, deepest):
            todo = [(start, end)]
            while todo and len(space.home.items) < most:
                a, b = todo.pop()
                if b - a < 0.55:
                    continue
                best = None
                for source, piece in options:
                    if piece.deep > deepest or piece.high < 0.7:
                        continue
                    least = min(0.5, b - a)
                    for wide, left, first, last, count in piece.runs:
                        if not least <= wide <= b - a:
                            continue
                        worth = wide * (1.0 + 0.25 * min(count / wide, 12) / 12 + (0.35 if source == main else 0) + (2 if piece.deep > 1.6 else 0)) * (0.75 if piece.high < 1.3 else 1)
                        if best is not None and worth * 1.08 <= best[0]:
                            continue
                        key = source, piece.source, round(left, 2), id(piece)
                        before = sum(times * over(key, one) for one, times in used.items())
                        if before >= repeats:
                            continue
                        gain = worth / (1 + 1.5 * before) * (0.92 + 0.16 * rng.random())
                        if best is not None and gain <= best[0] or source == 'made' and key in used:
                            continue
                        things = piece.things(first, last)
                        if any(t[0] in once for t in things):
                            continue
                        for at in (a, b - wide):
                            if piece.high <= ceiling - 0.05 and under_windows(space, side, at, at + wide, things, piece.high):
                                best = gain, at, wide, left, things, piece, key
                                break
                if best is None:
                    # A window: try what is beside it on its own.
                    windows = [w for w in space.windows(side, a, b)]
                    if windows and any(w.start > a + 0.55 or w.end < b - 0.55 for w in windows):
                        edges = sorted([a, b, *(v for w in windows for v in (w.start - 0.05, w.end + 0.05) if a < v < b)])
                        parts = [(p, q) for p, q in zip(edges, edges[1:]) if q - p > 0.55]
                        if len(parts) > 1 or (parts and parts[0] != (a, b)):
                            todo += parts
                    continue
                _, at, wide, left, things, piece, key = best
                Stand(space, side, at, at + wide).put(things, left)
                once |= {t[0] for t in things if ONCE.search(t[0])}
                space.take(space.strip(side, at, at + wide, piece.deep), space.strip(side, at, at + wide, BEFORE, piece.deep))
                space.on_wall.append((side, at, at + wide))
                used[key] = used.get(key, 0) + 1
                filled += wide
                todo += [(a, at), (at + wide, b)]
    return filled


def over(one, other):
    """1 when two runs are of the same stretch of the same piece."""
    return one[3] == other[3] and abs(one[2] - other[2]) < 1.5


def fill_middle(space, options, rng, main, ceiling, most=MOST_THINGS, aisle=None):
    """Rows of what stands free, along the longest way of what is left of the floor. Gives how many."""
    room, count, used = space.room, 0, set()
    along_x = room.wide >= room.deep
    turns = (0, 90) if along_x else (90, 0)
    order = sorted(options, key=lambda one: (one[0] != main) + rng.random() * 0.9 - 0.15 * min(one[1].wide, 4))
    for turn in turns:
        for source, piece in order:
            if len(space.home.items) > most or id(piece) in used or piece.high > ceiling - 0.4 or piece.wide > 0.6 * max(room.wide, room.deep):
                continue
            wide, deep = (piece.wide, piece.deep) if turn == 0 else (piece.deep, piece.wide)
            spots = []
            for i in range(int((room.wide - wide - 1.2) / 0.2) + 1):
                for k in range(int((room.deep - deep - 1.2) / 0.2) + 1):
                    x, y = room.x0 + 0.6 + 0.2 * i, room.y0 + 0.6 + 0.2 * k
                    rect = x, x + wide, y, y + deep
                    grown = homes.shrunk(rect, -(AISLE if aisle is None else aisle))
                    if any(homes.meets(grown, other) for other in space.taken) or any(homes.meets(rect, other) for other in space.clear):
                        continue
                    # Close to what is there already: rows, not things here and there.
                    near = min((gap(rect, other) for other in space.taken), default=0)
                    spots.append((near + rng.random() * 0.05, x, y, rect))
            if not spots:
                continue
            _, x, y, rect = min(spots)
            half = (0, 0, math.sin(math.radians(turn) / 2), math.cos(math.radians(turn) / 2))
            for model, a, b, z, *q in piece.parts[0][2]:
                at = (x + a, y + b) if turn == 0 else (x + piece.deep - b, y + a)
                space.home.add(model, *at, z, [round(v, 6) for v in blocks.times(half, q)])
            space.taken.append(rect)
            used.add(id(piece))
            count += 1
    return count

NOT_HERE = re.compile(r'cd_disc|erotic|pinup|fish_rod_display|rod_rack')                         # what some back rooms of the game have on their walls and tables


def decent(items):
    """The things without what does not belong in a shop that anybody walks into."""
    return [item for item in items if not NOT_HERE.search(item['model'])]


KINDS.update({**special.KINDS, **row.KINDS, **strip.KINDS, **water.KINDS, **trades.KINDS, **corner.KINDS, **taproom.KINDS, **reception.KINDS, **decor.KINDS, **icecream.KINDS, **outdoors.KINDS})


def gap(a, b):
    return math.hypot(max(a[0] - b[1], b[0] - a[1], 0), max(a[2] - b[3], b[2] - a[3], 0))


def lights(space, kind='panel'):
    """A shop is lit evenly, with the lamps that shops of the game have."""
    room, (model, apart, below) = space.room, LAMPS[kind]
    across, along = max(1, round(room.wide / apart)), max(1, round(room.deep / apart))
    for i in range(across):
        for k in range(along):
            space.home.put(model, room.x0 + room.wide * (i + 0.5) / across, room.y0 + room.deep * (k + 0.5) / along, space.home.ceiling - below, 0 if room.wide >= room.deep else 90)


def program(area, kind=None):
    """The rooms of a shop so large."""
    if parts := zones.program(kind, area):
        return parts
    if 'rooms' in KINDS.get(kind, ()):
        return KINDS[kind]['rooms']
    return ('shop',) if area < 30 else ('shop', 'bath') if area < 45 else ('shop', 'store', 'bath') if area < 110 else ('shop', 'store', 'office', 'bath')


def fits(rooms):
    """What a plan costs besides: the windows are for the customers, and nobody wants to be seen on the toilet."""
    cost = 0
    for name, room in rooms.items():
        for window in room.windows if name != 'shop' and not name.startswith('guest') else ():
            cost += (window.end - window.start) * (9 if name == 'bath' else 2 if name == 'office' else 4) * (1 if window.low < 1.3 else 0.15)
        cost += 30 * len(room.doors) * (name in ('bath', 'office'))
        if name == 'bath':                               # one toilet and a basin: no hall
            cost += 2.5 * max(0, room.area - 4.5)
    return cost


# Tiles on the walls and on the floor of the toilets behind a shop.
TOILETS = 'white_tiles/diamond white_tiles/stone small_tiles/squares cream_tiles/terrazzo cream_tiles/old_tiles large_tiles/dark tiles/tiles small_tiles/stone'.split()


def look(kind, name, rooms):
    """What the rooms look like: always the same for one shop. rooms: what makes the walls, which learns the paints."""
    rng = random.Random('shop ' + name)
    floor, paint, plain = rng.choice(KINDS[kind]['floors']), rng.choice(KINDS[kind]['paints']), rng.choice((0, 1, 6, 14))
    behind, desks = rng.choice(('ceramic', 'garage', 'garage', 'grey', 'tiles')), rng.choice(('ceramic', 'grey', 'grey', 'wood', 'walnut'))
    tiles, wet = rng.choice(TOILETS).split('/')
    papers = {}
    for room, number in (('shop', paint), ('store', plain), ('office', rng.choice((7, 36, 47, 6))), *KINDS[kind].get('papers', {}).items()):
        if isinstance(number, str):                      # boards or panels, as in a home
            papers[room] = number
            continue
        papers[room] = 'paint %d' % number
        rooms.WALLPAPERS[papers[room]] = '%s%s%d' % (colours.PLASTER, colours.SIGN, number)
    return {'papers': {**papers, **{name: tiles for name in ('bath', 'bath2', 'gents', 'ladies')}, 'cook': 'white_tiles', 'kennel': 'white_tiles', **{name: papers['shop'] for name in ('nook', 'games', 'party', 'hall', 'exam', 'exam2')}, **{name: papers['office'] for name in ('desks', 'desks2', 'meeting')}, 'bench': papers['store']}, 'floors': {'shop': floor, 'store': behind, 'office': 'grey' if kind in ('agency', 'clinic', 'jeweller') else desks, **{name: wet for name in ('bath', 'bath2', 'gents', 'ladies')}, **{name: floor for name in ('nook', 'games', 'party', 'hall', 'desks', 'desks2', 'meeting')}, **{name: 'tiles' for name in ('exam', 'exam2', 'kennel')}, 'cook': 'ceramic', 'bench': 'garage', **KINDS[kind].get('more_floors', {})}}


DOORS = ['prop_am_door_com_' + n for n in ('03f_l', '06c_l', '05a_l', '09a_l', '09c_l', '25a_l')]          # as wide as that of a home, and hung on the same side


# The same for the leaves of a pair, by the ones of a home that hang there first.
LEAVES = {'prop_am_door_res_08a': ('03b', '06d', '01a', '18a'), 'prop_am_door_res_13a': ('06a_nrrw', '19a_nrrw'), 'prop_am_door_res_10a': ('13a_tall', '23a')}


def shop_door(items, rng):
    """Hangs a door as shops have in place of that of a home."""
    model, leaf = rng.choice(DOORS), {old: rng.choice(new) for old, new in LEAVES.items()}
    for item in items:
        if item.get('door'):
            old, side = item['model'][:-2], item['model'][-2:]
            item['model'] = 'prop_am_door_com_' + leaf[old] + side if old in leaf else model


def furnish(home, plan, style, rng, ceiling):
    """Furnishes a shop. Gives {name: Space}."""
    look, lists = KINDS[style['shop']], style['lists']
    sale = rooms_for(lists, look['from'], is_sale)
    rich = [(shop, room) for shop, room in sale if sum(w.wide for w in room.walls) > 8] or sale
    if look.get('goods'):                                # one that sells much of it
        rich = sorted(rich, key=lambda one: -sum(w.wide for _, w in only([(0, w) for w in one[1].walls], look)))[:4]
    main = rng.choice(rich)[0].name
    shop_door(home.items, rng)
    spaces = {name: homes.Space(home, room, rng) for name, room in plan.rooms.items()}
    home.sale, home.main, home.lists, home.look = sale, main, lists, style           # the real shops that it may take from
    if look.get('made'):

        for name, space in spaces.items():
            if name == 'bath':
                space.lights()
            elif name in ('store', 'office') or name == 'shop' and look['lamp']:
                lights(space, look['lamp'] if name == 'shop' else 'panel')
            if name == 'bath':
                homes.bathing(space, style, tub=False)
        look['made'](sys.modules[__name__], home, spaces, rng, ceiling)
        areas.furnish(sys.modules[__name__], home, spaces, style, rng, ceiling)
        areas.doors_of_toilets(home, plan)
        if 'store' in spaces and style['shop'] != 'clinic':    # that has things of its own there
            cooks = look.get('kitchen') and 'cook' not in spaces                         # else the kitchen is a room of its own, and this holds what it uses
            if cooks:
                stock = only([(s.name, w) for s, r in rooms_for(lists, ('ffd', 'del'), lambda role: not TOILET.search(role)) for w in r.walls], {'goods': KITCHENWARE, 'never': WASHROOM}, 0.15)
            else:
                stock = [(s.name, w) for s, r in rooms_for(lists, look['back'] + (('cnv',) if look.get('kitchen') else ()), STOCK.search) for w in r.walls]
                stock = only(stock, {'never': MOTOR if look.get('kitchen') else look['no_stock']}, 0) if look.get('kitchen') or 'no_stock' in look else stock
            if cooks:
                areas.made_ready(spaces['store'])
            fill_walls(spaces['store'], stock, rng, main, ceiling, 1.05 if cooks else 0.8, len(home.items) + 60 + max(30 if cooks else 0, int(3 * spaces['store'].room.area)))
            if not cooks:
                areas.racks(sys.modules[__name__], spaces['store'], stock, rng, ceiling)
        if 'office' in spaces:
            at_work(spaces['office'], rng, lists)
            office = [(s.name, w) for s, r in rooms_for(lists, look['back'] + ('gas',), OFFICE.search) for w in r.walls]
            fill_walls(spaces['office'], only(office, {'never': SOLD}), rng, main, ceiling, 1.1 if min(spaces['office'].room.wide, spaces['office'].room.deep) > 3.2 else 0.55, len(home.items) + 70)
        return spaces

    areas.furnish(sys.modules[__name__], home, spaces, style, rng, ceiling)
    areas.doors_of_toilets(home, plan)
    behind = SOLD if style['shop'] in ('agency', 'clinic', 'vet') else MOTOR if style['shop'] in ('food', 'cafe') else look.get('never') if look.get('goods') else None
    for name, space in spaces.items():
        if name in zones.OTHERS_OF:
            continue
        lights(space, LIT.get(style['shop'], 'panel') if name == 'shop' else 'tube' if name == 'store' else 'panel') if name != 'bath' else space.lights()
        if name == 'shop':
            counters, stands = [(s.name, c) for s, r in sale for c in r.counters], [(s.name, i) for s, r in sale for i in r.islands]
            if style['shop'] == 'bar':
                counters = [(main, bar(rng, units, ceiling)) for units in (3, 4, 5, 6) if units * 1.2 < 0.62 * max(space.room.wide, space.room.deep)]
                stands = [one for one in stands if 'pool_table' in str(one[1].parts)] + [(main, table(rng)) for _ in range(int(space.room.area / 13))]
            if style['shop'] in ('agency', 'clinic', 'vet'):
                real = rng.sample(blocks.desks(lists), 14)
                counters = [(main, desk(one, rng, 0.35, 1 if style['shop'] in ('clinic', 'vet') else 2)) for one in real[:6]]
                if style['shop'] == 'agency':
                    stands = [one for one in stands if not re.search('trolley|turnstile|server|bin_|crate|cleaner|ladder|cone_|wetfloor|paint|barrier', str(one[1].parts))] + [(main, desk(one, rng)) for one in real[6:6 + int(space.room.area / 14)]]
            if not counters:                             # its rooms have none that stands by itself
                counters = [(shop.name, c) for shop, r in rooms_for(lists, COUNTERS.get(style['shop'], ('clt', 'har')), is_sale) for c in r.counters]
            stands = only([one for one in stands if not all(LOOSE.search(thing[0]) for part in one[1].parts for thing in part[2])], look)
            if style['shop'] in ('food', 'cafe'):         # somewhere to sit
                stands = [one for one in stands if re.search('table_|booth|tables', str(one[1].parts)) and 'broom' not in str(one[1].parts)] + [(main, dining(rng)) for _ in range(int(space.room.area / 7.5))]
            if look.get('goods'):
                stands += only([(s.name, i) for s, r in rooms_for(lists, MORE[style['shop']], is_sale) for i in r.islands], {'never': look.get('never'), 'goods': MORE_GOODS.get(style['shop'])})
            counters = only(counters, {'never': look.get('never')}, 0) or only([(shop.name, c) for shop, r in rooms_for(lists, ('clt', 'har', 'elc'), is_sale) for c in r.counters], {'never': look.get('never')}, 0)
            on, hung = AT_TILL.get(style['shop'], ((), ()))
            if not (hung and counters_.stand(sys.modules[__name__], space, rng, ceiling, ('long', 'small'), on, hung)) and not counter(space, counters, rng, main, ceiling):
                space.lacks['counter'] = 25
            if style['shop'] == 'bar':                   # more of them than one real bar has
                filled = fill_walls(space, [('made', one) for one in nooks(rng, int((space.room.wide + space.room.deep) * 2 / 2.6))], rng, 'made', ceiling, 1.6, most_things(space.room))
            else:
                shelves = only([(s.name, w) for s, r in sale for w in r.walls], {'never': PRIVY}, 0)
                deepest = 2.8 if style['shop'] == 'salon' else 1.0
                if style['shop'] in ('food', 'cafe'):
                    along = booths(rng, 1)[0]
                    if space.room.area > 110:
                        stands += [(main, booth_rows(rng, along, 3 if space.room.area > 180 else 2)) for _ in range(int(space.room.area / 60))]
                    fill_walls(space, [('made', one) for one in booths(rng, int((space.room.wide + space.room.deep) * 0.9 / 2.6), along.parts[0][2][0][0])], rng, 'made', ceiling, 1.6, 0.4 * most_things(space.room))
                filled = fill_walls(space, only(shelves, look), rng, main, ceiling, deepest, 0.75 * most_things(space.room), 2 if look.get('goods') else 9)
                if look.get('goods'):                    # what others sell too, where there is room left
                    more = [(s.name, w) for s, r in rooms_for(lists, MORE[style['shop']], is_sale) for w in r.walls]
                    filled += fill_walls(space, only(more, {'never': look.get('never'), 'goods': MORE_GOODS.get(style['shop'])}), rng, main, ceiling, 1.0, 0.85 * most_things(space.room), 2)
            free = sum(b - a for a, b in ((r[0], r[1]) for r in ())) or 2 * (space.room.wide + space.room.deep)
            if filled < 0.35 * free:
                space.lacks['things at the walls'] = 12 * (0.35 - filled / free) / 0.35
            # A large hall with a few tables looks deserted.
            if style['shop'] in aisles.STOCK:
                aisles.stock(sys.modules[__name__], home, space, rng, style['shop'])
            stands = [(source, blocks.both_sides(one)) for source, one in stands]
            fill_middle(space, stands, rng, main, ceiling, most_things(space.room) + (0.9 * space.room.area if style['shop'] in ('food', 'cafe') else 0))
        elif name == 'store':
            if style['shop'] in ('food', 'cafe') and 'cook' not in spaces:        # where they cook
                stock = only([(s.name, w) for s, r in rooms_for(lists, ('ffd', 'del'), lambda role: not TOILET.search(role)) for w in r.walls], {'goods': KITCHENWARE, 'never': WASHROOM}, 0.15)
            else:
                stock = [(s.name, w) for s, r in rooms_for(lists, look['back'], STOCK.search) for w in r.walls]
            stock = only(stock, {'never': behind})
            if style['shop'] in ('food', 'cafe') and 'cook' not in spaces:
                areas.made_ready(space)
            fill_walls(space, stock, rng, main, ceiling, 1.05 if style['shop'] in ('food', 'cafe') and 'cook' not in spaces else 0.8, len(home.items) + 90)
            if 'cook' in spaces:
                areas.racks(sys.modules[__name__], space, stock, rng, ceiling)
        elif name == 'office':
            at_work(space, rng, lists)
            office = rooms_for(lists, look['back'] + ('gas',), OFFICE.search)
            fill_walls(space, only([(s.name, w) for s, r in office for w in r.walls], {'never': behind}), rng, main, ceiling, 1.1, len(home.items) + 70)
        elif name == 'bath':
            homes.bathing(space, style, tub=False)
    return spaces
