"""Shops that are like no other: each is made by hand for one building, with the furniture that belongs to it.

    KINDS[kind]['made'](home, spaces, rng, ceiling)      furnishes all its rooms

shops.py asks this for a kind that is here. A thing is [model, x, y, z, turn], x and y from the south-west corner of its room or along a wall.
"""
import math
import re

from . import blocks, furnish as homes, kitchens, plans


def quarter(turn):
    half = math.radians(turn) / 2
    return [0, 0, round(math.sin(half), 6), round(math.cos(half), 6)]


def piece(things, wide, deep, high):
    """A blocks.Piece of [model, x, y, z, turn]: x along the wall, y into the room."""
    return blocks.Piece([(0.0, wide, [[m, x, y, z, *quarter(turn)] for m, x, y, z, turn in things])], deep, high, 'made')


MACHINE = re.compile(r'jukebox|arcade|vending|atm_conv|water_?cooler|pinball|claw_machine|photo_booth')


def by_itself(space, one, places, rng):
    """A machine stands by itself: as far as it can from the others, with some wall free on both sides of it."""
    origin = space.home.interior['origin']
    others = [(item['position'][0] - origin[0], item['position'][1] - origin[1]) for item in space.home.items if MACHINE.search(item['model'])]
    spots = []
    for room, side, start, end in places:
        slack = min(0.45, room / 2)
        for at in (start + slack, (start + end - one.wide) / 2, end - one.wide - slack):
            x, y = plans.spot(space.room, side, at + one.wide / 2)
            spots.append((min((math.dist((x, y), other) for other in others), default=0.0) + slack * 2 + rng.uniform(0, 0.6), side, at))
    return [(side, at) for _, side, at in sorted(spots, reverse=True)]


def along(shops, space, pieces, rng, high=2.2, door=None):
    """Puts these, in this order, on the walls with the most room; with a door, as near to that as they can be. What does not fit is left out."""
    left = []
    for one in pieces:
        places = []
        for side in ('north', 'south', 'east', 'west'):
            for start, end in shops.free_parts(space, side, one.deep):
                room = end - start - one.wide
                if room >= 0.04 and shops.under_windows(space, side, start, start + one.wide, one, one.high):
                    places.append((room, side, start, end))
        if not places:
            left.append(one)
            continue
        ends = [(room, side, at) for room, side, start, end in places for at in (start + 0.02, end - one.wide - 0.02)]
        if door:
            _, side, at = min(ends, key=lambda p: math.dist(plans.spot(space.room, p[1], p[2] + one.wide / 2), door))
        else:
            _, side, start, end = min(places, key=lambda p: (p[0] > 3, rng.random()))
            at = start + 0.02 if rng.random() < 0.5 else end - one.wide - 0.02
        fits = lambda side, at: kitchens.leaves_a_way(space, [space.strip(side, at, at + one.wide, one.deep)], [])
        if any(MACHINE.search(thing[0]) for thing in one.parts[0][2]):
            side, at = next(((side, at) for side, at in by_itself(space, one, places, rng)[:12] if fits(side, at)), (side, at))
        if not fits(side, at):                           # it would shut off a door, or a part of the room
            side, at = next(((side, at) for _, side, at in sorted(ends, key=lambda end: end[0]) if fits(side, at)), (None, None))
            if side is None:
                left.append(one)
                continue
        shops.Stand(space, side, at, at + one.wide).put(one.things(0, 0), 0.0)
        space.taken.append(space.strip(side, at, at + one.wide, one.deep))
    return left


def middle(space, things, wide, deep, at=None):
    """Things round the middle of a room, or round a place in it; x and y from there."""
    room = space.room
    x, y = at or ((room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2)
    for model, dx, dy, z, turn in things:
        space.home.add(model, x + dx, y + dy, z, quarter(turn))
    space.taken.append((x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2))


P, M = 'prop_am_', 'mint_'


def psychic(shops, home, spaces, rng, ceiling):
    """Readings, tarot, tea leaves: a table with a cloth and a crystal ball under a low lamp, candles, curtains, skulls and crystals."""
    space = spaces['shop']
    cards = [[P + 'card_tarot_single_01' + c, -0.22 + 0.11 * k, -0.27, 0.757, rng.uniform(-8, 8)] for k, c in enumerate('abcd')]
    middle(space, [
        [M + 'rug_18a', 0, 0, 0.022, 0], [P + 'table_spiritual_01a', 0, 0, 0, 0], [P + 'orn_crystal_ball_01b', 0, 0.02, 0.755, 0], *cards, [P + 'card_tarot_deck_01a', 0.31, -0.2, 0.755, 15],
        [P + 'candle_voodoo_01a', -0.36, 0.28, 0.755, 0], [P + 'candle_voodoo_01c', 0.38, 0.24, 0.755, 0], [P + 'candle_voodoo_01e', -0.28, 0.37, 0.755, 0],
        [P + 'chair_arm_12a', 0, 1.05, 0, 0], [P + 'chair_wood_09b', -0.35, -0.98, 0, 170], [P + 'chair_wood_09b', 0.45, -0.95, 0, 195],
        [P + 'light_glass_candle_lantern_01a', 0.12, 0.42, 0.755, 0]], 2.4, 2.9)
    altar = piece([[P + 'table_console_05a', 0.9, 0.32, 0, 180], [P + 'candle_ritual_row_01a', 0.9, 0.3, 0.8, 0], [P + 'orn_skull_01a', 0.35, 0.3, 0.8, 170], [P + 'orn_cat_01a', 1.5, 0.3, 0.8, 190],
                   [P + 'candlestick_02a', 0.18, 0.3, 0.8, 0], [P + 'candlestick_02a', 1.66, 0.3, 0.8, 0], [P + 'jar_specimen_01b', 1.27, 0.38, 0.8, 0], [P + 'orn_spiritual_01a', 0.62, 0.45, 0.8, 180], [P + 'orn_spiritual_incence_01a', 1.05, 0.52, 0.8, 90],
                   [P + 'mask_decor_joh_01a', 0.9, 0.06, 1.75, 180], [P + 'dream_catcher_01a', 0.2, 0.12, 2.45, 180], [P + 'dream_catcher_01a', 1.62, 0.12, 2.35, 180],
                   [P + 'candlestick_worn_01a', 2.05, 0.3, 0, 0], [P + 'candlestick_worn_01c', 2.3, 0.38, 0, 0]], 2.45, 0.75, 2.5)
    shelf = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], [P + 'orn_crystal_02c', 0.35, 0.22, 0.92, 0], [P + 'orn_crystal_02a', 0.8, 0.22, 0.92, 30],
                   [P + 'orn_spiritual_crystal_grid_01a', 1.24, 0.2, 0.92, 180], [P + 'orn_skull_02a', 1.6, 0.22, 0.92, 175], [P + 'orn_crystal_02b', 1.9, 0.2, 0.92, 80],
                   [M + 'shelf_wall_01b', 1.05, 0.02, 1.75, 180], [P + 'jar_herb_01a', 0.55, 0.2, 1.76, 0], [P + 'jar_specimen_01c', 0.8, 0.2, 1.76, 0], [P + 'jar_herb_03a', 1.05, 0.2, 1.76, 0],
                   [P + 'jar_specimen_01a', 1.28, 0.2, 1.76, 0], [P + 'jar_herb_02a', 1.48, 0.2, 1.76, 0]], 2.15, 0.5, 2.2)
    seat = piece([[P + 'sofa_32a_2s', 1.0, 0.55, 0, 180], [P + 'table_side_15a', 2.25, 0.4, 0, 0], [P + 'candles_01a', 2.25, 0.4, 0.62, 0], [P + 'books_spiritual_01a', 2.08, 0.55, 0.62, 25],
                  [P + 'books_spiritual_01b', 2.42, 0.56, 0.62, -20], [P + 'sign_neon_psychic_01a', 1.0, 0.03, 2.5, 180]], 2.6, 1.1, 2.2)
    candles = piece([[P + 'table_console_08a', 0.65, 0.02, 0, 180], [P + 'candles_03a', 0.3, 0.2, 0.755, 0], [P + 'candles_05a', 0.68, 0.2, 0.755, 0], [P + 'orn_spiritual_02a', 1.0, 0.2, 0.755, 180],
                     [P + 'orn_spiritual_03a', 0.48, 0.26, 0.755, 180], [P + 'mask_decor_ecl_01a', 1.15, 0.03, 1.7, 180]], 2.3, 0.55, 2.2)
    beads = [piece([[M + 'beads_wall_01a', 1.3, 0.16, 1.24, 180]], 2.62, 0.32, 2.5) for _ in range(2)]
    drape = [piece([[P + 'curtain_ky27b_bar_01a', 0.65, 0.14, 0, 180]], 1.3, 0.28, 2.2) for _ in range(6)]
    from . import counters
    behind = [[M + 'shelf_wall_01b', 1.25, 0.02, 1.75, 180], *[[P + jar, 0.75 + 0.24 * k, 0.2, 1.76, 0] for k, jar in enumerate(('jar_herb_01a', 'jar_specimen_01c', 'jar_herb_03a', 'jar_herb_02a'))]]
    if not counters.stand(shops, space, rng, ceiling, ('shop', 'small'), [[P + 'tips_jar_01a', 0], [P + 'candle_memorial_01a', 0], [P + 'orn_crystal_02a', 0]], behind):
        space.lacks['counter'] = 25
    along(shops, space, [altar, seat, shelf, *beads[:1], candles, *drape], rng)
    room = space.room
    if room.area > 80:                                   # a large hall: things for sale on tables with a cloth, and a corner to sit in a ring
        from . import decor
        magic = [['candle_voodoo_01a', 'candle_voodoo_01c', 'candle_voodoo_01e', 'candles_03a'], ['orn_crystal_02a', 'orn_crystal_ball_01a', 'orn_crystal_02c', 'orn_crystal_02b'], ['orn_skull_01a', 'orn_cat_01a', 'orn_skull_02a', 'orn_pyramid_01a'],
                 ['orn_spiritual_01a', 'orn_spiritual_02a', 'orn_spiritual_03a', 'orn_elephant_01a']]
        ring = [[M + 'rug_12a', 0, 0, 0.004, 0], [P + 'table_coffee_12a', 0, 0, 0, 0], [P + 'candles_01a', 0, 0, 0.45, 0], [P + 'card_tarot_deck_01a', 0.25, 0.15, 0.45, 20], *[[P + 'chair_arm_12a', 1.25 * math.sin(math.radians(a)), 1.25 * math.cos(math.radians(a)), 0, -a] for a in (0, 120, 240)]]
        flat = room.wide > room.deep
        free_middle(space, ring, 3.4, 3.4, (0.85, 0.5) if flat else (0.5, 0.85))
        for number, (a, b) in enumerate(((0.28, 0.3), (0.28, 0.7), (0.14, 0.5), (0.68, 0.3), (0.68, 0.7), (0.4, 0.2))[:max(2, int(room.area / 26))]):
            cloth = decor.table(rng, number, decor.RUGS[number % len(decor.RUGS)] if number % 2 == 0 else None, magic)
            if flat:
                free_middle(space, [[m, -y, x, z, t + 90] for m, x, y, z, t in cloth], 2.0, 2.8, (a, b))
            else:
                free_middle(space, cloth, 2.8, 2.0, (b, a))
    for x, y in ((room.x0 + 0.3 * room.wide, room.y0 + 0.3 * room.deep), (room.x0 + 0.7 * room.wide, room.y0 + 0.7 * room.deep)):
        home.put(P + 'light_chandelier_semiflush_13a', x, y, ceiling, 0)
    if 'yoga' in spaces:                                 # the studio next door, in the same building
        shops.lights(spaces['yoga'], 'spot')
        yoga(shops, home, spaces['yoga'], rng, ceiling)


def yoga(shops, home, space, rng, ceiling):
    """Mats in rows before a wall of mirrors, plants, a shelf with rolled mats, a gong corner with candles, and a desk to sign in."""
    room = space.room
    wide, deep = room.wide, room.deep
    rows, each = max(1, int((deep - 1.7) / 2.2)), max(2, int((wide - 1.6) / 1.05))
    if wide < deep:
        rows, each = max(1, int((wide - 1.7) / 2.2)), max(2, int((deep - 1.6) / 1.05))
    for i in range(rows):
        for k in range(each):
            a, b = (k - (each - 1) / 2) * 1.05, (i - (rows - 1) / 2) * 2.2
            x, y = (b, a) if wide < deep else (a, b)
            home.add(M + 'yogamat_unrolled_01a', (room.x0 + room.x1) / 2 + x, (room.y0 + room.y1) / 2 + y, 0.02, quarter((0 if wide < deep else 90) + rng.uniform(-2, 2)))
    space.taken.append(((room.x0 + room.x1) / 2 - 1.2 * (rows if wide < deep else each * 0.45), (room.x0 + room.x1) / 2 + 1.2 * (rows if wide < deep else each * 0.45),
                        (room.y0 + room.y1) / 2 - 1.2 * (each * 0.45 if wide < deep else rows), (room.y0 + room.y1) / 2 + 1.2 * (each * 0.45 if wide < deep else rows)))
    mirrors = [piece([[M + 'mirror_wall_l_07a', 1.62, 0.03, 1.3, 180]], 3.25, 0.1, 2.52) for _ in range(2)]
    mats = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], *[[P + 'yogamat_01a', 0.25 + 0.2 * k, 0.35, 0.92, 90] for k in range(4)], [P + 'orn_spiritual_bowl_singing_01a', 1.35, 0.3, 0.02, 0], ['veg_pot_bamboo_int_02', 1.7, 0.4, 0, 0]], 2.0, 0.6, 2.2)
    desk = piece([[P + 'table_console_05a', 0.85, 0.35, 0, 180], [P + 'laptop_01a', 0.65, 0.35, 0.8, 180], [P + 'candles_03a', 1.3, 0.3, 0.8, 0], [P + 'orn_cat_01a', 0.2, 0.3, 0.8, 180], [M + 'poster_office_01a', 0.85, 0.03, 1.7, 180]], 1.7, 0.75, 2.2)
    balls = piece([[P + 'gym_mat_01a', 1.26, 0.64, 0.02, 0], ['veg_pot_corn_int_02', 2.8, 0.4, 0, 0]], 3.1, 1.0, 1.9)
    along(shops, space, [*mirrors, mats, desk, balls], rng)


def renu(shops, home, spaces, rng, ceiling):
    """Dermatology and cosmetic surgery: a cool front with design chairs and creams for sale, rooms to be treated in, and one to be operated in."""
    from . import areas                                  # that begins with this file
    front = spaces['shop']
    desk = piece([[M + 'reception_desk_03a', 1.62, 1.35, 0, 0], [P + 'monitor_lcd_01a', 1.15, 1.3, 0.9, 0], [P + 'pc_keyboard_01a', 1.15, 1.02, 0.9, 0], [P + 'phone_desk_01a', 1.9, 1.05, 0.9, 0],
                  [P + 'vase_18a', 0.45, 1.68, 1.05, 0], [P + 'leaflet_medical_02a', 2.1, 1.68, 1.05, 180], [P + 'chair_office_03a', 1.4, 0.55, 0, 186], [M + 'wall_art_l_01h', 1.62, 0.02, 0.6, 180]], 3.3, 2.0, 2.65)
    along(shops, front, [desk], rng)
    group = [[M + 'rug_08a', 0, 0, 0.022, 0], [P + 'table_coffee_12a', 0, 0, 0, 0], [P + 'vase_18d', 0.08, 0.1, 0.45, 0], [P + 'magazine_fashion_01b', -0.25, -0.2, 0.45, 20],
             [P + 'chair_modern_14b', 0, 1.25, 0, 0], [P + 'chair_modern_14b', 0, -1.25, 0, 180], [P + 'chair_modern_14a', -1.55, 0.15, 0, 90], [P + 'chair_modern_14a', 1.55, -0.15, 0, 270]]
    # The rug is wider than what stands on it: where it does not fit, or would lie over another, it is left out.
    around = lambda near: free_middle(front, group, 6.8, 4.1, near) or free_middle(front, group[1:], 4.4, 3.6, near)
    if not around((0.5, 0.5)):
        free_middle(front, group[1:7], 2.6, 3.4)
    if front.room.area > 60:                             # and one at the other end
        ends = ((0.2, 0.5), (0.8, 0.5)) if front.room.wide > front.room.deep else ((0.5, 0.2), (0.5, 0.8))
        used = front.taken[-1]
        off = lambda end: abs(front.room.x0 + end[0] * front.room.wide - (used[0] + used[1]) / 2) + abs(front.room.y0 + end[1] * front.room.deep - (used[2] + used[3]) / 2)
        around(max(ends, key=off))
    row = piece([[P + 'chair_modern_14b', 0.85, 0.5, 0, 180], [P + 'table_side_15a', 1.95, 0.4, 0, 0], [P + 'vase_18b', 1.95, 0.4, 0.61, 0], [P + 'chair_modern_14b', 3.05, 0.5, 0, 180],
                 [M + '2d_poster_hair_beauty_03a', 0.85, 0.02, 1.7, 180], [M + '2d_poster_hair_beauty_04c', 3.05, 0.02, 1.7, 180]], 3.9, 1.0, 2.1)
    creams = piece([[M + 'shelf_medical_02a', 1.05, 0.02, 0, 180], *[[P + 'lotion_body_pharaoh_01a', 0.25 + 0.13 * k, 0.22, z, 180] for z in (0.62, 1.02) for k in range(12)]], 2.1, 0.5, 2.15)
    stand = [piece([[P + 'sun_lotion_display_01a', 0.35, 0.03, 0, 180]], 0.7, 0.4, 1.6), piece([['veg_pot_bamboo_int_02', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9), piece([['veg_pot_corn_int_02', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9)]
    mirrors = [piece([[M + 'mirror_wall_l_07a', 1.65, 0.05, 1.3, 180]], 3.25, 0.12, 2.55)]
    along(shops, front, [creams, row, *mirrors, *stand, piece([[P + 'vase_06a', 0.3, 0.3, 0, 0]], 0.6, 0.6, 1.1)], rng)
    if front.room.area > 60:                             # a large front has more of all that
        lotions = piece([[M + 'shelf_medical_02a', 1.05, 0.02, 0, 180], *[[P + rng.choice(('lotion_body_pharaoh_01a', 'box_cardboard_medical_01a')) if k % 3 == 0 else P + 'lotion_body_pharaoh_01a', 0.25 + 0.2 * k, 0.22, z, 180] for z in (0.67, 0.96, 1.25) for k in range(8)]], 2.1, 0.5, 2.15)
        water = piece([[P + 'watercooler_01a', 0.3, 0.02, 0, 180], [P + 'magazine_rack_02a', 1.0, 0.2, 0, 180]], 1.4, 0.45, 1.6)
        sofa = piece([[P + 'chair_modern_14b', 0.7, 0.5, 0, 180], [P + 'table_side_15a', 1.55, 0.4, 0, 0], [P + 'chair_modern_14b', 2.4, 0.5, 0, 180], [M + 'wall_art_l_01h', 1.55, 0.02, 0.6, 180]], 3.1, 1.0, 2.5)
        along(shops, front, [sofa, lotions, water, sofa, areas.health(rng, 3), *stand[1:]], rng)
    shops.lights(front, 'spot')
    for name, space in spaces.items():
        if name.startswith('treat'):
            shops.lights(space, 'panel')
            bed = [P + 'table_massage_01a', 0, 0, 0, 0] if name == 'treat' else [P + 'bed_medical_01b', 0, 0, 0, 0]
            cart = [P + 'cart_medical_02a', -0.92, 0.85, 0, 90]
            across = space.room.wide > space.room.deep
            around = [bed, cart, [P + 'surgical_tray_01a', -0.92, 0.85, 1.035, 90]]
            free_middle(space, [[m, -y, x, z, t + 90] for m, x, y, z, t in around] if across else around, 2.5, 2.5)
            along(shops, space, [piece([[M + 'sink_unit_medical_01a', 1.14, 0.02, 0, 180]], 1.7, 0.7, 2.25), piece([[M + 'storage_medical_01a', 0.57, 0.3, 0, 180]], 1.15, 0.6, 2.1),
                                 piece([*([[P + 'chair_waiting_01a', 0.4, 0.4, 0, 180]] if name == 'treat' else []), [M + 'wall_poster_medical_01' + ('a' if name == 'treat' else 'b'), 0.4, 0.02, 1.65, 180]], 0.8, 0.75, 2.0),
                                 piece([[M + '2d_poster_hair_beauty_0' + ('6a' if name == 'treat' else '7a'), 0.3, 0.02, 1.6, 180]], 0.6, 0.1, 2.0), piece([[P + 'bin_medical_01a', 0.3, 0.3, 0, 0]], 0.6, 0.6, 0.6),
                                 areas.medical_shelf(rng, 0.5), areas.health(rng, 3), areas.health(rng, 2)], rng)
        elif name == 'surgery':
            shops.lights(space, 'panel')
            across = space.room.wide > space.room.deep
            around = [[P + 'bed_medical_01a', 0, 0, 0, 0], [P + 'lamp_surgery_01a', 0.95, 0.35, 0, 0], [P + 'stand_iv_01a', -0.95, 0.85, 0, 0], [P + 'cart_medical_03b', 1.35, -0.7, 0, 270],
                      [P + 'cart_medical_02a', -1.2, -0.3, 0, 90], [P + 'medical_ecg_01a', -1.2, -0.3, 1.035, 90], [P + 'chair_stool_08a', -0.2, -1.55, 0, 0]]
            placed = free_middle(space, [[m, -y, x, z, t + 90] for m, x, y, z, t in around] if across else around, 3.3 if across else 3.4, 3.4 if across else 3.3)
            group = len(space.taken) - 1
            along(shops, space, [piece([[M + 'shelf_medical_01a', 1.0, 0.02, 0, 180], *supplies(0.1, 1.9, 0.3, (0.4, 0.59, 0.78, 0.98, 1.17, 1.36, 1.55), SMALL, rng)], 2.0, 0.6, 2.35), piece([[M + 'sink_surgeon_01a', 0.4, 0.05, 0, 180]], 0.8, 0.65, 1.4), piece([[P + 'defibrillator_02a', 0.3, 0.02, 0.9, 180]], 0.6, 0.3, 1.9),
                                 piece([[P + 'cart_medical_01a', 0.6, 0.35, 0, 180]], 1.15, 0.7, 1.1), piece([[M + 'bin_medical_01a', 0.3, 0.38, 0, 180]], 0.6, 0.75, 1.0), piece([[M + 'shelf_medical_02a', 1.05, 0.02, 0, 180], *supplies(0.12, 1.98, 0.24, (0.38, 0.67, 0.96, 1.25, 1.54), LARGE, rng)], 2.1, 0.5, 2.15),
                                 piece([[M + 'wall_poster_medical_01c', 0.3, 0.02, 1.65, 180]], 0.6, 0.1, 2.0)], rng)
            if placed:                                   # one can walk between what stands round the bed
                x0, x1, y0, y1 = space.taken[group]
                space.taken[group] = x0 + 0.7, x1 - 0.7, y0 + 0.5, y1 - 0.5
        elif name == 'hall':
            shops.lights(space, 'spot')
            along(shops, space, [piece([[M + 'wall_art_m_01a', 0.75, 0.02, 0.8, 180]], 1.5, 0.1, 2.3), piece([[M + 'wall_art_l_01a', 1.1, 0.02, 0.4, 180]], 2.2, 0.1, 2.6), piece([[M + 'wall_art_l_01h', 0.8, 0.02, 0.6, 180]], 1.6, 0.1, 2.6),
                                 *[piece([[M + 'wall_poster_medical_01' + one, 0.3, 0.02, 1.65, 180]], 0.6, 0.1, 2.0) for one in 'abc'], piece([[P + 'vase_06a', 0.25, 0.25, 0, 0]], 0.5, 0.5, 1.1)], rng)


def community(shops, home, spaces, rng, ceiling):
    """The hall of a community centre that was a church: a lectern, a piano and a screen before rows of chairs, coffee, a table to play at, and what
    the painting class made."""
    hall = spaces['shop']
    shops.lights(hall, 'spot')
    rows, step, seat = (5 if hall.room.deep > 11 and hall.room.wide > 10 else 4), 0.98, P + rng.choice(('chair_plastic_04a', 'chair_plastic_07a', 'chair_plastic_06a'))

    def chairs(each, rows, left, aisle):                 # with a way between them and along the walls; people move them, and some stand empty and askew
        return [[seat, x + rng.uniform(-0.05, 0.05), 3.6 + step * row + rng.uniform(-0.08, 0.08), 0, rng.gauss(0, 7) if rng.random() < 0.85 else rng.uniform(-24, 24)]
                for row in range(rows) for x in (*(left + 0.7 * k for k in range(each)), *(left + 0.7 * (each - 1 + k) + aisle for k in range(each)))]

    def piano(x, y, turn):
        a = math.radians(turn)                           # its keys are at its own -y, and who plays has the hall at the right hand
        return [[P + 'piano_01a', x, y, 0, turn], [P + 'piano_bench_01a', x + 1.42 * math.sin(a), y - 1.42 * math.cos(a), 0, turn + rng.uniform(-6, 6)]]
    stage = piece([[M + 'rug_08a', 3.8, 2.1, 0.022, 0], [P + 'lectern_01a', 3.45, 1.6, 0, 172], [M + 'projector_screen_01a', 2.2, 0.36, 2.42, 180], [P + 'speaker_stage_02a', 0.45, 0.45, 0, 160], [P + 'speaker_stage_02a', 7.05, 0.45, 0, 200],
                   *piano(5.2, 1.6, 102), [P + 'flag_leonida_state_seal_02a', 0.35, 0.04, 1.95, 90], [P + 'music_stand_01a', 6.75, 0.75, 0, 215], [P + 'guitar_acoustic_01a', 4.0, 0.2, 0.02, 180], *chairs(3, rows, 1.35, 2.0)], 7.5, 3.6 + step * rows, 2.65)
    # In a hall that is long and not wide it is at an end, with more rows of fewer chairs.
    narrow = [piece([[P + 'lectern_01a', 0.95, 1.55, 0, 188], [M + 'projector_screen_01a', 2.55, 0.36, 2.42, 180], [P + 'speaker_stage_02a', 0.45, 0.45, 0, 160], [P + 'speaker_stage_02a', 4.45, 0.45, 0, 200],
                     [P + 'flag_leonida_state_seal_02a', 0.35, 0.04, 1.95, 90], *chairs(2, count, 1.0, 1.5)], 4.9, 3.6 + step * count, 2.65) for count in (6, 5, 4)]
    if along(shops, hall, [stage], rng) and all(along(shops, hall, [one], rng) for one in narrow):
        hall.lacks['a stage'] = 60
    if not any('piano_01a' in item['model'] for item in home.items):       # no room for it beside the screen: somewhere else in the hall
        along(shops, hall, [piece(piano(1.75, 1.5, 98), 3.9, 2.7, 2.0)], rng)
    coffee = piece([[P + 'table_plastic_04a', 0.95, 0.52, 0, 0], [P + 'table_plastic_04a', 2.7, 0.52, 0, 0], [P + 'kettle_urn_01a', 0.4, 0.4, 0.76, 180], [P + 'kettle_urn_01a', 0.85, 0.4, 0.755, 180], [P + 'cup_paper_stack_pw_01a', 1.25, 0.4, 0.755, 0],
                    [P + 'food_box_donut_rb_01a', 2.1, 0.5, 0.755, 175], [P + 'food_box_donut_rb_01a', 2.52, 0.45, 0.755, 190], [P + 'cake_stand_01a', 2.95, 0.5, 0.755, 0], [P + 'juice_jug_tuckers_01a', 3.3, 0.42, 0.76, 180],
                    [P + 'wall_board_bulletin_01a', 1.8, 0.02, 1.65, 180]], 3.65, 1.05, 2.2)
    paint = piece([[P + 'painting_easel_02a', 0.5, 0.5, 0, 170], [P + 'painting_easel_02a', 1.45, 0.45, 0, 185], [P + 'table_drawing_01a', 2.7, 0.5, 0, 180], [P + 'chair_plastic_04a', 2.65, 1.25, 0, 0], [P + 'wall_board_cork_01a', 2.7, 0.02, 0.3, 180]], 3.6, 1.6, 2.4)
    games = piece([[P + 'table_plastic_02a', 1.4, 1.05, 0, 4], [P + 'chess_01a', 1.4, 1.05, 0.755, 7], [seat, 0.55, 1.0, 0, 82], [seat, 2.28, 1.12, 0, 281]], 2.85, 1.75, 2.0)
    darts = piece([[P + 'dartboard_01a', 0.7, 0.02, 1.73, 180]], 1.4, 2.4, 2.0)          # with room before it to throw
    along(shops, hall, [coffee, paint], rng)
    if not free_middle(hall, [[P + 'table_tennis_01a', 0, 0, 0, 0]], 2.9, 4.2):
        free_middle(hall, [[P + 'table_tennis_01a', 0, 0, 0, 90]], 4.2, 2.9)
    along(shops, hall, [games, darts, *[piece([['veg_pot_corn_int_02', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9) for _ in range(2)], piece([[P + 'wall_board_cork_01a', 1.0, 0.02, 0.3, 180]], 2.0, 0.1, 2.4),
                        piece([[P + 'bench_pew_01a', 1.05, 0.4, 0, 180], [P + 'wall_board_bulletin_01a', 1.05, 0.02, 1.7, 180]], 2.1, 0.85, 2.3), piece([[P + 'bench_pew_01a', 1.05, 0.4, 0, 180]], 2.1, 0.85, 1.2)], rng)


BOARDS, CLUTTER = (0.13, 0.63, 1.11, 1.6, 2.09), [M + 'garage_clutter_%02da' % n for n in range(1, 26) if n != 10]


def garage_shelf(rng, ceiling):
    """A steel shelf full of parts, tins and rags: the game has the things for each board as one, two metres long."""
    boards = [z for z in BOARDS if z + 0.62 < ceiling]
    return piece([[M + 'garage_shelf_01a', 1.03, 0.43, 0, 180], *[[model, 1.03, 0.43, z, rng.choice((90, 270))] for model, z in zip(rng.sample(CLUTTER, len(boards)), boards)]], 2.06, 0.86, 2.12)


def oil_on_floor(home, room):
    """The stains that a garage of the game has on its floor. They are made to lie 1.65 under where they are put."""
    model, wide, deep = 'int_grg_11_floor_concrete_decals', 5.3, 7.5
    for turn, (a, b) in ((0, (wide, deep)), (90, (deep, wide))):
        if room.wide > a and room.deep > b:
            home.put(model, (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2, 1.665, turn)
            return


LIFT_DECK = 1.58                                         # metres that its tracks are over the floor


def bodyshop(shops, home, spaces, rng, ceiling):
    """Where dents are taken out and cars are painted: one up between the posts of the lift, one with its engine on the hoist, tyres, tools, paint."""
    hall = spaces['shop']
    shops.lights(hall, 'tube')
    oil_on_floor(home, hall.room)
    from .trades import lanes                            # which has this module among its own
    lanes(hall)
    # A car up on the lift, with what is being done under and beside it: never a lift with nothing on it. The one with two posts is higher than most halls, and a car
    # between its arms hangs on nothing as far as settle can see: that took it away, and left an empty lift.
    lift = [[M + 'car_lift_alignment_01a', 0, 0, 0, 0], [P + 'wreck_muscle_vamos_01a', 0.1, 0.02, LIFT_DECK, 90], [P + 'oil_drain_tank_01a', 0.35, 0.0, 0, 20], [P + 'worklight_01b', 1.6, 1.75, 0, 200],
            [P + 'car_creeper_01a', -1.2, 1.75, 0, 80], [P + 'tool_impactbox_01a', -0.2, 1.8, 0, 100], [M + 'decal_waterpuddle_01a', 0.2, 0.2, 0.006, 30], [M + 'decal_grunge_01b', 0, -0.4, 0.004, 0]]
    def across(things):
        return [[m, -y, x, z, t + 90] for m, x, y, z, t in things]
    # In the middle, so that the walls stay free for what is needed at it.
    if ceiling > LIFT_DECK + 1.2 and not free_middle(hall, across(lift), 3.6, 6.5, (0.5, 0.42)):
        free_middle(hall, lift, 6.5, 3.6, (0.42, 0.5))
    bench = piece([[P + 'workbench_metal_01a', 0.95, 0.42, 0, 180], [P + 'workbench_metal_01a', 2.75, 0.42, 0, 180], [P + 'cs_tool_wall_01a', 2.0, 0.04, 1.75, 180], [P + 'tool_bench_vice_01a', 0.3, 0.45, 0.9, 180],
                   [P + 'clutter_workshop_03b', 1.2, 0.2, 0.9, 180], [P + 'clutter_workshop_06b', 2.7, 0.4, 0.9, 180], [P + 'auto_oil_greasenation_01a', 3.4, 0.35, 0.9, 180]], 4.2, 0.85, 2.55)
    trolleys = piece([[P + 'tool_trolley_stickered_01a', 0.75, 0.05, 0, 180], [P + 'tool_trolley_01a', 2.15, 0.05, 0, 180], [M + 'licenceplates_wall_01a', 1.45, 0.02, 1.75, 180]], 2.9, 0.55, 2.4)
    tyres = piece([[P + 'shelf_tyres_01a', 1.3, 0.45, 0, 180]], 2.6, 0.95, 2.75) if ceiling > 2.74 else piece([[P + 'shelf_tyres_02a', 0.95, 0.12, 0, 180]], 1.9, 0.95, 2.1)
    paint = piece([[P + 'display_car_parts_01b', 1.0, 0.02, 1.5, 180], *[[M + 'car_paint_sample_%s_01a' % kind, 2.2 + 0.24 * k, 0.02, 1.9, 180] for k, kind in enumerate(('glossy', 'matte', 'metallic', 'pearlescent'))],
                   [P + 'barrel_metal_01a', 0.4, 0.4, 0, 0], [P + 'barrel_metal_01a', 1.05, 0.38, 0, 40], [P + 'clutter_paint_01a', 2.5, 0.45, 0, 90]], 3.3, 0.85, 2.2)
    rest = [piece([[P + 'tyre_changer_01a', 0.95, 0.85, 0, 180]], 1.4, 1.5, 2.2) if ceiling < 2.9 else piece([[P + 'tyre_changer_01a', 0.95, 0.85, 0, 180]], 1.4, 1.5, 2.9), piece([[P + 'compressor_01a', 0.95, 0.36, 0, 180]], 1.85, 0.7, 1.3),
            piece([[P + 'tyre_new_01b', 0.45, 0.45, 0, 0], [P + 'tyre_new_01c', 1.35, 0.45, 0, 0]], 1.8, 0.9, 2.2), piece([[P + 'welder_trolley_01a', 0.55, 0.32, 0, 180], [P + 'tank_welder_oxy_01a', 1.5, 0.35, 0, 180]], 1.95, 0.7, 1.4),
            piece([[P + 'wheel_balancer_01a', 0.72, 0.55, 0, 180]], 1.45, 1.1, 1.2), piece([[P + 'tool_drawer_01c', 1.1, 0.46, 0, 180]], 2.2, 0.9, 1.6),
            piece([[P + 'scrap_car_door_01a', 0.7, 0.2, 0, 180], [P + 'scrap_car_door_01b', 2.0, 0.22, 0, 176], [M + 'banner_souv_racing_01a', 1.35, 0.04, 2.3, 180]], 2.7, 0.5, 2.35), piece([[M + '2d_calendar_vehicle_01a', 0.3, 0.02, 1.9, 180]], 0.6, 0.1, 2.0)]
    if ceiling < 2.9:                                    # it is as high as the room
        rest = rest[1:]
    oil = piece([[P + 'oil_drain_tank_01a', 0.35, 0.4, 0, 190], [P + 'barrel_metal_01a', 1.0, 0.4, 0, 70], [P + 'barrel_oildrum_rack_01a', 2.1, 0.5, 0, 180], [P + 'jerrycan_01a', 1.42, 0.3, 0, 25], [M + 'wall_signs_auto_of_02a', 0.75, 0.02, 1.8, 180]], 2.9, 1.0, 2.3)
    scrap = piece([[P + 'scrap_car_bumper_01a', 1.05, 0.55, 0, 86], [M + 'poster_garage_04a', 0.6, 0.02, 1.7, 180], [M + 'poster_garage_02a', 1.4, 0.02, 1.7, 180]], 2.1, 1.1, 2.2)
    signs = [piece([[M + 'poster_garage_0%s' % one, 0.45, 0.02, 1.7, 180 + rng.uniform(-2, 2)]], 0.9, 0.1, 2.2) for one in ('5a', '1a', '3a')]
    shelves = [garage_shelf(rng, ceiling) for _ in range(max(2, int(hall.room.area / 32)))]
    missing = along(shops, hall, [bench, tyres, trolleys, shelves[0], paint, oil, *shelves[1:], *rest, scrap, *signs], rng)
    # What is being worked on in the room that is left: a bonnet that is sprayed, an engine on the hoist, and a second car where the hall is large.
    spray = [[P + 'tool_sawhorse_01a', -0.5, 0, 0, 90], [P + 'tool_sawhorse_01a', 0.5, 0, 0, 90], [P + 'scrap_car_bonnet_01c', 0, 0, 0.86, 90], [P + 'garage_spraygun_01a', 0.25, 0.1, 0.94, 40], [P + 'paint_tin_01a', 0.95, 0.5, 0, 0],
             [P + 'worklight_01b', -0.95, 0.65, 0, 150], [P + 'compressor_03a', 0.95, -0.45, 0, 200], [M + 'decal_grunge_01c', 0, 0, 0.004, 90]]
    engine = [[P + 'engine_hoist_02a', 0, 0.1, 0, 0], [P + 'scrap_car_engine_v8_01a', 0, 0.95, 0, 90], [P + 'toolbox_01a', 0.75, 0.6, 0, 30], [P + 'tool_trolley_01a', -0.75, -0.75, 0, 80], [M + 'decal_waterpuddle_01a', 0.1, 0.8, 0.006, 70]]
    body = [[P + 'wreck_sedan_emperor_01a', 0, 0, 0.05, 0], [M + 'decal_grunge_01b', 0, -1.6, 0.004, 0]]
    hall.room.area > 85 and (free_middle(hall, body, 2.3, 5.6, (0.85, 0.5)) or free_middle(hall, across(body), 5.6, 2.3, (0.5, 0.85)))
    for things, wide, deep, near in ((spray, 2.3, 1.7, (0.2, 0.9)), (engine, 1.9, 2.4, (0.85, 0.1))):
        free_middle(hall, things, wide, deep, near) or free_middle(hall, across(things), deep, wide, near)
    if bench in missing or not any('car_lift' in item['model'] for item in home.items):
        hall.lacks['a lift and a bench'] = 40


def laid(rng, seats=4):
    """A table of dark wood with chairs, laid for a meal of fish."""
    table = [[P + 'table_dining_10a', 0, 0, 0, 0], [P + 'light_glass_candle_lantern_01a', 0.0, 0.0, 0.752, 0], [rng.choice((P + 'bottle_sauce_01a', P + 'menu_table_08a')), 0.16, 0.05, 0.752, 20]]
    for k in range(seats):
        turn = 90 * k if seats == 4 else 180 * k
        a = math.radians(turn)
        def at(x, y):
            return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        table.append([P + 'chair_wood_12a', *at(rng.uniform(-0.05, 0.05), 0.72), 0, turn + rng.uniform(-9, 9)])
        if rng.random() < 0.7:
            table += [[P + rng.choice(('plate_food_l_01a', 'plate_food_l_02a', 'plate_food_01a', 'plate_food_empty_01a')), *at(0, 0.27), 0.752, turn], [P + 'cutlery_fork_fish_01a', *at(0.17, 0.27), 0.752, turn],
                      [P + 'cutlery_knife_fish_01a', *at(-0.17, 0.27), 0.752, turn], [P + 'glass_wine_01a', *at(-0.24, 0.12), 0.752, 0]]
    if rng.random() < 0.5:
        table.append([P + rng.choice(('wine_chateau_bottle_01a_open', 'wine_costadel_bottle_01a_open')), -0.1, 0.09, 0.752, 0])
    return table


def seafood(shops, home, spaces, rng, ceiling):
    """The catch of the day: fish and life belts on the walls, a long bar, tables with a candle, and somebody at the door who shows you one."""
    hall = spaces['shop']
    shops.lights(hall, 'bowl')
    outer = next((d for d in hall.room.doors if getattr(d, 'outer', False)), hall.room.doors[0])
    door = plans.spot(hall.room, outer.side, outer.middle)
    if not shops.counter(hall, [(home.main, shops.bar(rng, units, ceiling)) for units in (4, 5, 6) if units * 1.2 < 0.62 * max(hall.room.wide, hall.room.deep)], rng, home.main, ceiling):
        hall.lacks['bar'] = 25
    welcome = piece([[P + 'menu_stand_bluelobster_01a', 0.4, 0.3, 0, 180], [P + 'lectern_01a', 1.35, 1.0, 0, 180], [P + 'sign_neon_fish_01a', 0.95, 0.02, 1.95, 180]], 1.9, 1.3, 2.2)
    traps = piece([[P + 'lobstertrap_01a', 0.45, 0.36, 0, 0], [P + 'lobstertrap_01a', 1.28, 0.38, 0, 4], [P + 'lobstertrap_01a', 0.86, 0.36, 0.435, -5], [P + 'barrel_wood_01a', 2.1, 0.4, 0, 0], [P + 'orn_fish_02a', 2.1, 0.4, 0.905, 170],
                   [P + 'life_ring_01a', 1.0, 0.08, 1.75, 180]], 2.55, 0.8, 2.2)
    along(shops, hall, [welcome], rng, door=door)
    along(shops, hall, [traps], rng)
    # Booths along the walls, each under another fish.
    fish = [[P + 'trophy_fish_02a', 0.17], [P + 'trophy_fish_07a', 0.02], [P + 'trophy_fish_08a', 0.02], [P + 'shark_jaw_01a', 0.02], [P + 'lifering_02a', 0.02], [P + 'trophy_fish_09a', 0.08], [M + 'art_anchor_01a', 0.02], [P + 'lifering_03a', 0.02],
            [P + 'trophy_fish_05a', 0.02], [P + 'trophy_fish_04a', 0.02], [P + 'trophy_fish_03a', 0.02]]
    rng.shuffle(fish)
    booths = []
    for k, one in enumerate(shops.booths(rng, 11, 'mint_ffl_tables_04b')):
        model, off = fish[k]
        things = [thing for thing in one.parts[0][2] if 'poster' not in thing[0]]
        booths.append(blocks.Piece([(0.0, one.wide, things + [[model, 1.08, off, 2.05 if 'lifering' in model else 1.75, *quarter(180)]])], one.deep, 2.2, 'made'))
    along(shops, hall, booths[:max(3, int(hall.room.area / 24))], rng)
    walls = [piece([[P + 'buoy_decoration_06a', 0.3, 0.02, 2.1, 180], [P + 'oar_01a', 0.75, 0.05, 1.5, 180], [P + 'buoy_decoration_06a', 1.2, 0.02, 2.1, 180]], 1.5, 0.3, 2.2), piece([[M + 'art_anchor_01a', 0.75, 0.02, 1.6, 180]], 1.5, 0.1, 2.2)]
    along(shops, hall, walls, rng)
    count = 0
    for gx, gy in sorted(((x, y) for x in (0.15, 0.32, 0.5, 0.68, 0.85) for y in (0.15, 0.32, 0.5, 0.68, 0.85)), key=lambda p: rng.random()):
        if count < hall.room.area / 13 and free_middle(hall, laid(rng, rng.choice((2, 4, 4))), 2.5, 2.5, (gx, gy)):
            count += 1
    if count < 4:
        hall.lacks['tables'] = 20


def supermarket(shops, home, spaces, rng, ceiling):
    """A small supermarket: carts at the door, fruit and vegetables on stalls, bread, a wall of open fridges, and aisles of shelves."""
    hall = spaces['shop']
    shops.lights(hall, 'tube')
    if not shops.counter(hall, [(shop.name, one) for shop, room in home.sale for one in room.counters], rng, home.main, ceiling):
        hall.lacks['counter'] = 25
    kinds = rng.sample(('watermelon', 'banana', 'avacado', 'pepper', 'potato'), 4)
    stalls = [[P + 'produce_stall_l_%s_01a' % kind, x, y, 0, 180 if y > 0 else 0] for kind, (x, y) in zip(kinds, ((-0.65, -0.75), (0.65, -0.75), (-0.65, 0.75), (0.65, 0.75)))]
    stalls += [[P + 'pallet_fruit_box_01a', 2.15, 0.7, 0, 90], [P + 'produce_box_m_%s_pile_01a' % rng.choice(('apple', 'orange')), 1.75, -0.95, 0, 0], [P + 'produce_box_m_pineapple_pile_01a', 2.35, -0.95, 0, 0]]
    if not (free_middle(hall, stalls, 5.4, 3.0, (0.3, 0.35)) or free_middle(hall, [[m, -y, x, z, t + 90] for m, x, y, z, t in stalls], 3.0, 5.4, (0.3, 0.35)) or free_middle(hall, stalls[:4], 2.7, 3.0)):
        hall.lacks['fruit'] = 15
    outer = next((d for d in hall.room.doors if getattr(d, 'outer', False)), hall.room.doors[0])
    carts = piece([[P + 'cart_shopping_01a', 0.4, 0.15 + 0.27 * k, 0, 180] for k in range(6)] + [[P + 'shopping_basket_01c', 1.05, 0.25, 0, 180], [P + 'shopping_basket_01d', 1.05, 0.65, 0, 180]], 1.35, 2.65, 1.1)
    tills = piece([[P + 'self_service_till_01a', 0.5, 0.04, 0, 180], [P + 'self_service_till_01a', 1.85, 0.04, 0, 180]], 2.6, 0.85, 1.5)
    along(shops, hall, [carts, tills], rng, door=plans.spot(hall.room, outer.side, outer.middle))
    cold = [piece([[P + 'chiller_retail_05a', 1.01 + 2.02 * k, 0.03, 0, 180] for k in range(count)], 2.02 * count + 0.02, 0.8, 2.3) for count in (4, 2)]
    if cold[0] in along(shops, hall, cold[:1], rng):
        along(shops, hall, cold[1:], rng)
    bread = piece([[M + 'counter_deli_08a', 1.29, 0.02, 0, 180], [P + 'bread_shelf_01a', 1.29, 0.12, 0.905, 180], [M + 'menu_bakery_02a', 1.29, 0.04, 2.15, 180], [P + 'bread_rack_01a', 2.95, 0.5, 0, 0]], 3.25, 0.98, 2.7)
    along(shops, hall, [bread], rng)
    shelves = shops.only([(shop.name, one) for shop, room in home.sale for one in room.walls], {'never': shops.PRIVY}, 0)
    shops.fill_walls(hall, shelves, rng, home.main, ceiling, 1.0, len(home.items) + 330)
    shops.fill_middle(hall, [(shop.name, one) for shop, room in home.sale for one in room.islands], rng, home.main, ceiling, len(home.items) + 520)


SMALL = (('prop_am_medical_gauze_box_01a', 0.16), ('prop_am_medical_ralladol_box_01a', 0.13), ('prop_am_medical_mollis_box_01a', 0.13), ('prop_am_gloves_latex_01a', 0.2))
LARGE = (('prop_am_box_cardboard_medical_04a', 0.47), ('prop_am_gloves_latex_01b', 0.21), ('prop_am_box_cardboard_medical_02a', 0.48), ('prop_am_gloves_latex_01a', 0.21))


def supplies(start, end, deep, levels, kinds, rng):
    """What stands on the shelves of a cabinet: at every height some rows of one thing, with gaps."""
    out = []
    for level in levels:
        x = start + 0.12 * rng.random()
        while x < end - 0.2:
            model, wide = rng.choice(kinds)
            for _ in range(rng.randrange(1, 4 if wide > 0.3 else 6)):
                if x + wide > end:
                    break
                out.append([model, x + wide / 2, deep, level, 180])
                x += wide
            x += 0.05 + 0.25 * rng.random()
    return out


def free_middle(space, things, wide, deep, near=(0.5, 0.5), stand=0.0):
    """Puts things in the middle of a room, or near another part of it, as near to that as nothing is in their way. Whether there was room.
    stand: this much floor stays free on one of its long sides, for who works at it, and can be reached."""
    room, spots = space.room, []
    for i in range(41):
        for k in range(41):
            x, y = room.x0 + room.wide * i / 40, room.y0 + room.deep * k / 40
            rect = (x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2)
            if rect[0] < room.x0 + 0.05 or rect[1] > room.x1 - 0.05 or rect[2] < room.y0 + 0.05 or rect[3] > room.y1 - 0.05 or any(homes.meets(rect, other) for other in (*space.taken, *space.clear)):
                continue
            off = math.hypot(x - room.x0 - near[0] * room.wide, y - room.y0 - near[1] * room.deep)
            spots.append((off, x, y, rect))
    spots.sort()
    def beside(rect):
        a, b, c, d = rect
        long = [(a - stand, a, c, d), (b, b + stand, c, d)] if deep > wide else [(a, b, c - stand, c), (a, b, d, d + stand)]
        return [one for one in long if room.x0 <= one[0] and one[1] <= room.x1 and room.y0 <= one[2] and one[3] <= room.y1 and not any(homes.meets(one, other) for other in space.taken)]
    best = place = None
    for off, x, y, rect in spots[::max(1, len(spots) // 60)]:
        place = next((one for one in beside(rect) if kitchens.leaves_a_way(space, [rect], [one])), None) if stand else None
        if place if stand else kitchens.leaves_a_way(space, [rect], []):
            best = off, x, y
            break
    if best and place:
        space.goals.append(place)
        space.clear.append(place)
    if best:
        middle(space, things, wide, deep, best[1:])
    return bool(best)


# Rooms that no other shop has, as plans.KINDS and plans.LINKS.
ROOMS = {'yoga': plans.Kind(0.50, 30, 4.4, 2.2, 0, False), 'treat': plans.Kind(0.10, 11, 3.1, 1.7), 'treat2': plans.Kind(0.10, 11, 3.1, 1.7), 'surgery': plans.Kind(0.15, 18, 4.0, 1.6)}
LINKS = {('shop', 'hall'): 0, ('hall', 'treat'): 0, ('hall', 'treat2'): 0, ('hall', 'surgery'): 0, ('hall', 'office'): 0, ('shop', 'treat'): 0.8, ('shop', 'treat2'): 0.8, ('shop', 'surgery'): 9, ('shop', 'yoga'): 0, ('yoga', 'bath'): 0, ('yoga', 'store'): 0.5}
plans.KINDS.update(ROOMS)
plans.LINKS.update(LINKS)
plans.BACK_DOOR['yoga'] = 0
# rooms: those of its plan. lamp: how the shop is lit, None when it has its own. papers, floors: of the rooms that only this one has.
KINDS = {
    'psychic': {'name': 'fortune teller', 'from': ('clt',), 'floors': ('cherry',), 'paints': (33,), 'back': ('cnv',), 'made': psychic, 'lamp': None, 'rooms': ('shop', 'yoga', 'store', 'bath'),
                'papers': {'yoga': 28}, 'more_floors': {'yoga': 'wood'}},
    'seafood': {'name': 'fish restaurant', 'from': ('ffd', 'del'), 'floors': ('walnut',), 'paints': (22,), 'back': ('ffd', 'del'), 'made': seafood, 'lamp': None, 'kitchen': True, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'supermarket': {'name': 'supermarket', 'from': ('grc', 'cnv'), 'floors': ('tiles',), 'paints': (14,), 'back': ('cnv', 'gas'), 'made': supermarket, 'lamp': None, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'bodyshop': {'name': 'body shop', 'from': ('off',), 'floors': ('concrete',), 'paints': (1,), 'back': ('gas', 'cnv'), 'made': bodyshop, 'lamp': None, 'rooms': ('shop', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'community': {'name': 'community centre', 'from': ('off',), 'floors': ('wood',), 'paints': (43,), 'back': ('cnv', 'off'), 'made': community, 'lamp': None, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'renu': {'name': 'cosmetic clinic', 'from': ('hsp',), 'floors': ('tiles',), 'paints': (0,), 'back': ('hsp', 'cnv'), 'made': renu, 'lamp': None, 'rooms': ('shop', 'hall', 'treat', 'treat2', 'surgery', 'office', 'bath'),
             'papers': {'hall': 0, 'treat': 36, 'treat2': 25, 'surgery': 1}, 'more_floors': {'hall': 'tiles', 'treat': 'ceramic', 'treat2': 'ceramic', 'surgery': 'tiles'}},
}
