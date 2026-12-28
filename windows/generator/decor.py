"""Gifts and exotic things for the home, as the Red Lotus sells: shelves of bamboo and dark wood with on each board one kind of thing, as a shop lays them out,
tables on a rug with vases, wind chimes and lanterns over them, and a corner with what stands on the floor."""
import functools

from . import aisles, plans
from .corner import outer
from .special import M, P, along, piece
from .taproom import under_ceiling

# On which heights something can stand: measured on the game's own pieces. (model, turn, its middle from the wall, half its length, boards)
BAMBOO = P + 'shelf_bamboo_02a', 90, 0.0, 0.30, (0.05, 0.37, 0.69, 1.01, 1.34), 0.20
DARK = M + 'shelf_wood_03a', 90, 0.24, 0.36, (0.07, 0.34, 0.84, 1.33), 0.24
CLOTH, CLOTH_HIGH = P + 'table_display_cloth_01a', 0.75
# Kinds of things: (its models, metres that one takes along a board, how high the tallest is)
SMALL = [(['orn_spiritual_01a', 'orn_elephant_01a'], 0.26, 0.24), (['lamp_salt_01a', 'lamp_salt_01b'], 0.20, 0.28), (['candle_dandee_01a', 'candle_dandee_01b', 'candle_dandee_01c', 'candle_dandee_01d'], 0.12, 0.20),
         (['orn_crystal_02a', 'orn_crystal_02b'], 0.30, 0.17), (['orn_spiritual_bowl_singing_01a'], 0.22, 0.11), (['candle_voodoo_01a', 'candle_voodoo_01b', 'candle_voodoo_01c', 'candle_voodoo_01d', 'candle_voodoo_01e'], 0.10, 0.20),
         (['orn_cat_01a'], 0.17, 0.18), (['light_glass_candle_lantern_01a', 'light_glass_candle_lantern_01b'], 0.15, 0.21), (['orn_crystal_ball_01a'], 0.20, 0.17), (['orn_glasspot_01a', 'orn_jars_01a'], 0.30, 0.27),
         (['orn_figure_01a', 'orn_girl_01a'], 0.17, 0.25), (['orn_skull_02a'], 0.19, 0.18), (['books_spiritual_01a', 'books_spiritual_01b'], 0.17, 0.04), (['orn_pyramid_01a'], 0.22, 0.15), (['orn_shell_02a'], 0.13, 0.09)]
TALL = [(['vase_02b', 'vase_04a'], 0.28, 0.42), (['orn_figurine_01a', 'orn_figurine_02a'], 0.22, 0.46), (['vase_12a', 'vase_08a', 'vase_11a'], 0.20, 0.37), (['orn_obelisk_01a'], 0.16, 0.45), (['candlestick_01b', 'candlestick_02c'], 0.24, 0.48),
        (['vase_18c', 'vase_19b', 'vase_19c'], 0.31, 0.43), (['orn_horse_01b'], 0.33, 0.30)]
ON_TABLE = [['vase_02a', 'vase_17a', 'vase_04a', 'vase_10a'], ['orn_flamingo_01a', 'orn_figurine_03a', 'orn_figurine_04a', 'orn_dancer_01a'], ['orn_bowl_02a', 'orn_bowl_01a', 'art_vase_01a', 'vase_16a'], ['lamp_candle_02a', 'candles_01a', 'candlestick_01a', 'candles_03a']]
ON_FLOOR = [('vase_06a', 0.5), ('vase_bamboo_01a', 0.4), ('basket_wicker_02a', 0.56), ('art_vase_01a', 0.42), ('lamp_candle_01a', 0.45)]
RUGS = [M + 'rug_12a', M + 'rug_11a', M + 'rug_14a']
CHIMES = [P + 'wind_chimes_%s' % one for one in ('01a', '02a', '04a', '05a')]
# The same for a shop of things from the sea, as The Pelican's Prize: what stands on its boards, tables and floor, and what hangs on its walls.
SEA_SMALL = [(['mint_boat_model_01a'], 0.45, 0.16), (['orn_shell_02a'], 0.13, 0.09), (['book_diving_row_01a', 'book_diving_row_01b'], 0.42, 0.24), (['books_nautical_01a'], 0.45, 0.04), (['light_glass_candle_lantern_01a', 'light_glass_candle_lantern_01b'], 0.15, 0.21),
             (['orn_glasspot_01a', 'orn_jars_01a'], 0.30, 0.27), (['orn_figure_01a', 'orn_girl_01a'], 0.17, 0.25), (['book_yacht_01a'], 0.3, 0.05), (['candle_dandee_01b', 'candle_dandee_01d'], 0.12, 0.20)]
SEA_TALL = [(['anchor_01b'], 0.38, 0.42), (['vase_02b', 'vase_04a'], 0.28, 0.42), (['orn_figurine_01a', 'orn_figurine_02a'], 0.22, 0.43)]
SEA_TABLE = [['mint_boat_model_01a', 'orn_shell_02a', 'mint_boat_model_01a', 'orn_shell_02a'], ['anchor_01b', 'book_yacht_01a', 'anchor_01b', 'books_nautical_01a'], ['orn_flamingo_01a', 'orn_figurine_03a', 'orn_flamingo_01a', 'orn_figurine_04a']]
SEA_FLOOR = [('anchor_02a', 0.62), ('barrel_wood_01a', 0.7), ('buoy_dock_02a', 0.56), ('basket_wicker_02a', 0.56), ('buoy_dock_01a_norope', 0.58)]
SEA_WALL = [([['art_anchor_01a', 0.75, 1.75]], 1.5), ([['nautical_map_01a', 0.7, 1.7]], 1.4), ([['poster_ship_shapes_01a', 0.9, 1.75]], 1.8), ([['nautical_map_02a', 0.6, 1.7]], 1.2), ([['decor_oar_01a', 0.8, 1.55], ['decor_oar_01b', 0.8, 1.85]], 1.6)]
BUOYS = [P + 'buoy_decoration_%s' % one for one in ('01a', '02a', '03a', '04a', '05a')]
ACROSS, LIFT = {'mint_boat_model_01a', 'anchor_01b'}, {'mint_boat_model_01a': 0.08}        # that are long from front to back; whose zero is in their middle
LANTERN, LAMP = P + 'light_chinese_lantern_01a', P + 'light_pendant_bowl_01a'


def put(model, x, y, z, turn):
    return [model if model.startswith('mint_') else P + model, x, y, z + LIFT.get(model, 0), turn + 90 * (model in ACROSS)]


def shelf(rng, kinds, tall, low=SMALL):
    """A shelf with one kind of thing on each board, a few of each, turned a little."""
    model, turn, off, half, boards, deep = kinds
    things, small = [[model, half + 0.08, off, 0, turn]], rng.sample(low, len(low))
    for number, z in enumerate(boards):
        above = (boards[number + 1] - z if number + 1 < len(boards) else 0.5) - 0.05
        choice = next((one for one in ([rng.choice(tall)] if above > 0.44 else []) + small if one[2] < above), None)
        if choice is None:
            continue
        if choice in small:
            small.remove(choice)
        models, wide, _ = choice
        count = min(6, int(2 * half / wide))
        things += [put(models[k % len(models)], 0.08 + 2 * half * (k + 0.5) / count, deep, z, 180 + rng.uniform(-14, 14)) for k in range(count)]
    return piece(things, 2 * half + 0.16, 0.48, 2.0)


def table(rng, number, rug, on_table=ON_TABLE):
    """A table with a cloth and one kind of large thing on it, in the middle of a rug."""
    models = on_table[number % len(on_table)]
    out = [[CLOTH, 0, 0.05, 0.03 if rug else 0, 0]] + ([[rug, 0, 0, 0.004, 0]] if rug else [])
    return out + [put(models[(k + row) % len(models)], -0.62 + 0.415 * k, 0.22 - 0.4 * row, CLOTH_HIGH + (0.03 if rug else 0), rng.uniform(0, 360)) for k in range(4) for row in range(2)]


def decor(shops, home, spaces, rng, ceiling, sea=False):
    hall = spaces['shop']
    room, door = hall.room, outer(hall.room)
    counters = [(shop.name, one) for shop, own in home.sale for one in own.counters]
    counters = shops.only(counters, {'never': shops.PRIVY}, 0)
    from . import counters as made
    at_wall = [[M + 'nautical_map_01a', 0.65, 0.02, 1.7, 180], [M + 'nautical_map_02a', 1.85, 0.02, 1.7, 180], [P + 'coolbox_01a', 0.6, 0.32, 0, 184]] if sea else []
    if not (at_wall and made.stand(shops, hall, rng, ceiling, ('shop', 'small'), [[P + 'tips_jar_01a', 0], [P + 'sunscreen_row_1m_a', 180], [P + 'books_nautical_01a', 165]], at_wall)) and not shops.counter(hall, counters, rng, home.main, ceiling):
        hall.lacks['counter'] = 25
    round_it = 2 * (room.wide + room.deep)
    before, laid = len(home.items), [(table(rng, number, RUGS[number % len(RUGS)] if number % 2 == 0 and not sea else None, SEA_TABLE if sea else ON_TABLE), 2.0, 1.35) for number in range(9)]
    if sea:                                              # and what one takes home from the beach
        laid = aisles.mixed((aisles.real(shops, home, **aisles.BEACHWEAR), 1), (laid, 2))
    shelves = [shelf(rng, DARK if sea or k % 3 == 2 else BAMBOO, SEA_TALL if sea else TALL, SEA_SMALL if sea else SMALL) for k in range(int(round_it / 1.5))]
    floor = [piece([[P + name, wide / 2 + 0.05, wide / 2 + 0.03, 0, rng.uniform(0, 360)]], wide + 0.1, wide + 0.1, 1.9) for name, wide in (SEA_FLOOR if sea else ON_FLOOR)]
    if sea:                                              # over what is low, and on what is left of the walls
        shelves = [one for pair in zip(shelves, [piece([[M + model, x, 0.03, z, 180] for model, x, z in things], wide, 0.25, 2.4) for things, wide in SEA_WALL] + [None] * len(shelves)) for one in pair if one]
    along(shops, hall, floor[:3], rng, door=plans.spot(room, door.side, door.middle))
    along(shops, hall, shelves + floor[3:], rng)
    aisles.rows(hall, laid, max(2, int(room.area / (10 if sea else 12))), 1.0)
    tables = [item for item in home.items[before:] if item['model'] == CLOTH]
    origin = home.interior['origin']
    for number, one in enumerate(tables):                # over the tables, out of the way of heads
        x, y = one['position'][0] - origin[0], one['position'][1] - origin[1]
        if number % 2 and not sea:
            under_ceiling(home, LANTERN, x, y)
        else:
            for k in range(3):
                under_ceiling(home, (BUOYS if sea else CHIMES)[(number + k) % 4], x + 0.45 * (k - 1), y + 0.1 * (k % 2))
    shops.lights(hall, 'spot')


KINDS = {'decor': {'name': 'gift shop', 'from': ('clt', 'har'), 'floors': ('cherry', 'walnut', 'wood'), 'paints': (33, 22, 25), 'back': ('cnv',), 'made': decor, 'lamp': None},
         'nautical': {'name': 'things from the sea', 'from': ('clt', 'har'), 'floors': ('wood', 'walnut'), 'paints': (25, 39), 'back': ('cnv',), 'made': functools.partial(decor, sea=True), 'lamp': None}}
