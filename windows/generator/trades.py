"""Shops of the main road, each after the sign on its own front: a pawnbroker with gold, ammunition and bicycles, a pizzeria, a coffee house, and one that hires out kayaks."""
import math
import re

from . import aisles, blocks, furnish as homes, plans, styles
from .special import M, P, along, free_middle, piece
from .row import FOOD
from .water import islands, outer_door, turned



def built(shops, home, hall, rng, ceiling, things, wide, deep, high=2.3, less=None):
    """A counter that is made here, with what hangs behind it; where there is no room for it, only so many metres of it."""
    things = [one for one in things if one[3] + home.box_of(one[0])[1][2] < ceiling - 0.09]          # a pizza paddle is as long as a man
    tops = [z + home.box_of(model)[1][2] for model, _, _, z, _ in things]
    high = min(high, max(tops) + 0.03)                   # as high as it really is, for rooms with a low ceiling
    one = [(home.main, blocks.Piece([(0.0, wide, piece(things, wide, deep, high).parts[0][2])], deep, high, 'made'))]
    if shops.counter(hall, one, rng, home.main, ceiling):
        return
    kept, hall.clear = hall.clear, [rect for rect in hall.clear if rect not in getattr(hall, 'lanes', ())]          # one walks round it rather than straight on
    done = shops.counter(hall, one, rng, home.main, ceiling)
    hall.clear = kept + hall.clear[len(hall.clear) - bool(done):] if done and len(hall.clear) > 0 else kept
    if not done and less:
        built(shops, home, hall, rng, ceiling, [one for one in things if one[1] + 0.3 < less], less, deep, high)
    elif not done:
        hall.lacks['counter'] = 25


def lanes(hall, wide=1.1):
    """Keeps the floor free from the door on the street to the doors of the rooms behind, once round one corner."""
    room, before = hall.room, len(hall.clear)
    first = next((d for d in room.doors if getattr(d, 'outer', False)), room.doors[0])
    x, y = plans.spot(room, first.side, first.middle)
    for door in room.doors:
        if door is first:
            continue
        a, b = plans.spot(room, door.side, door.middle)
        turn = (x, b) if first.side in ('north', 'south') else (a, y)
        for (p, q), (r, t) in (((x, y), turn), (turn, (a, b))):
            hall.clear.append((min(p, r) - wide / 2, max(p, r) + wide / 2, min(q, t) - wide / 2, max(q, t) + wide / 2))
    hall.lanes = hall.clear[before:]


def decorate(space, rng, names, apart=1.7, high=1.65):
    """Pictures where a wall is bare from the height of a table up, not too close together."""
    home, room, names = space.home, space.room, [M + name for name in names]
    origin = home.place(0, 0, 0)
    tall = []
    for item in home.items:
        if 'stretch' in item or 'paper' in item:
            continue
        low, top = home.box_of(item['model'])
        x, y, z = (item['position'][k] - origin[k] for k in range(3))
        wide = math.hypot(max(-low[0], top[0]), max(-low[1], top[1])) * 0.8
        if z + top[2] > 1.05 and z + low[2] < 2.2 and room.x0 - 0.3 < x < room.x1 + 0.3 and room.y0 - 0.3 < y < room.y1 + 0.3:
            tall.append((x, y, wide))
    spots = []
    for side in plans.OPPOSITE:
        start, end = room.along(side)
        for k in range(int((end - start - 1.2) / 0.2)):
            middle = start + 0.6 + 0.2 * k
            x, y = plans.spot(room, side, middle)
            if all(math.hypot(x - a, y - b) > wide + 0.45 for a, b, wide in tall):
                spots.append((side, middle))
    rng.shuffle(spots)
    hung, deck = [], []
    for side, middle in spots:
        if all(other != side or abs(middle - at) > apart for other, at in hung):
            deck = deck or rng.sample(names, len(names))
            before = len(space.on_wall)
            space.hang([deck[-1]], side, middle, high, wide=1.7)
            if len(space.on_wall) > before:
                deck.pop()
                hung.append((side, middle))
            else:                                        # another one may fit here
                deck.insert(0, deck.pop())


def from_real(shops, home, hall, rng, ceiling, walls, floor, never, deepest=1.0, of=None):
    """What the game's own shops of this kind, or of another, have: along what is left of the walls and in the middle."""
    sale = shops.rooms_for(home.lists, of, shops.is_sale) if of else home.sale
    look = {'never': re.compile(shops.PRIVY.pattern + '|rt_ent|' + never)}
    shops.fill_walls(hall, shops.only([(shop.name, one) for shop, room in sale for one in room.walls], look, 0), rng, home.main, ceiling, deepest, len(home.items) + walls)
    if floor:
        shops.fill_middle(hall, shops.only([(shop.name, one) for shop, room in sale for one in room.islands], look, 0), rng, home.main, ceiling, len(home.items) + floor)


def seats(rng, table, chair, count, apart, on):
    """A table with chairs round it, and at every chair some of what on(place) gives: [model, x, y, z, turn] seen from that chair."""
    out = [[table, 0, 0, 0, 0]]
    for k in range(count):
        turn = (90 if count == 4 else 180) * k
        a = math.radians(turn)

        def at(x, y):
            return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        out.append([chair, *at(rng.uniform(-0.05, 0.05), apart + rng.uniform(0, 0.08)), 0, turn + rng.uniform(-10, 10)])
        out += [[model, *at(x, y), z, turn + more] for model, x, y, z, more in on()]
    return out


# --- the pawnbroker ---------------------------------------------------------------------------------------------------

def bicycles(rng, count):
    """Bicycles that somebody needed the money for, side by side with their front wheel to the wall."""
    return [[M + 'pawn_bike_01a', 0.45 + 0.66 * k, 1.0 + rng.uniform(-0.04, 0.04), 0, 180 + rng.uniform(-4, 4)] for k in range(count)]


def pawnbroker(shops, home, spaces, rng, ceiling):
    """Gold and ammo, buy, swap and sell, bicycles: what the front says, each in its own corner."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    real = [(shop.name, one) for shop, room in home.sale for one in room.counters]
    if not shops.counter(hall, real, rng, home.main, ceiling):
        hall.lacks['counter'] = 25
    ammo = piece([[M + 'gun_counter_ammo_01a', 4.35, 0.03, 0, 180], [P + 'ammo_row_01a', 0.8, 0.28, 1.0, 180], [P + 'ammo_row_02a', 2.2, 0.28, 1.0, 180], [P + 'ammo_row_01b', 3.6, 0.28, 1.0, 180], [P + 'sign_neon_gun_01a', 2.2, 0.06, 2.0, 180],
                  [M + 'sign_pawn_03a', 0.85, 0.02, 1.85, 180], [M + 'sign_pawn_05a', 3.55, 0.02, 1.85, 180]], 4.4, 0.62, 2.3)
    gold = piece([[P + 'jewel_counter_w_01c', 1.14, 0.4, 0, 180], [P + 'jewel_bust_01a', 0.4, 0.4, 0.905, 180], [P + 'jewel_bust_02b', 0.75, 0.35, 0.905, 170], [P + 'jewel_watch_04b', 1.15, 0.4, 0.905, 180], [P + 'jewel_bust_01c', 1.9, 0.4, 0.905, 185],
                  [P + 'coke_scale_03a', 1.52, 0.38, 0.905, 180], [M + '2d_poster_jewelry_02a', 0.55, 0.02, 1.75, 180], [M + 'sign_jewel_01a', 1.75, 0.02, 1.75, 180]], 2.35, 0.8, 2.35)
    wheels = piece(bicycles(rng, 6) + [[P + 'bikerack_03a', 1.35, 0.22, 0.09, 180], [P + 'bikerack_03a', 3.0, 0.22, 0.09, 180], [M + 'sign_pawn_04a', 1.0, 0.02, 1.8, 180]], 4.2, 2.1, 2.1)
    music = piece([*[[P + model, 0.35 + 0.62 * k, 0.32, 0, 180] for k, model in enumerate(('guitar_stand_01a', 'guitar_stand_01a', 'guitar_stand_01a'))], [P + 'guitar_amp_01a', 2.25, 0.3, 0, 180], [P + 'guitar_amp_02a', 2.25, 0.3, 0.665, 180],
                   *[[P + model, 0.4 + 0.6 * k, 0.05, 1.85, 180] for k, model in enumerate(('guitar_electric_01a', 'guitar_bass_01a', 'guitar_electric_02a'))], [M + 'clutter_pawn_02a', 2.25, 0.02, 1.85, 180]], 2.75, 0.7, 2.5)
    show = piece([[M + 'display_pawn_01a', 1.98, 0.1, 0, 0]], 3.96, 0.9, 2.3)
    sport = piece([[P + 'golf_bag_01a', 0.3, 0.28, 0, 180], [P + 'golf_bag_01b', 0.82, 0.28, 0, 165], [P + 'golf_bag_01a', 1.35, 0.28, 0, 190], [P + 'surfboard_03a', 1.95, 0.2, 0, 180], [P + 'boogie_board_01a', 2.5, 0.12, 0, 180]], 2.85, 0.6, 1.95)
    cases = piece([[P + 'guncase_01a', 0.8, 0.3, 0, 180], [P + 'guncase_06a', 0.8, 0.3, 0.465, 178], [P + 'hardcase_rifle_01a', 0.8, 0.25, 0.94, 180], [M + 'photo_pawn_01b', 0.8, 0.02, 1.85, 180]], 1.65, 0.62, 2.55)
    if ceiling < 2.75:
        cases, music = (piece(one.parts[0][2] and [[m, x, y, z, 180] for m, x, y, z, *_ in one.parts[0][2] if z < 1.9], one.wide, one.deep, 2.3) for one in (cases, music))
    if wheels in along(shops, hall, [wheels], rng):
        along(shops, hall, [piece(bicycles(rng, 4), 2.9, 2.1, 1.3)], rng)
    along(shops, hall, [ammo, gold, show, music, sport, cases], rng)
    stand = [[M + 'wood_bike_stand_01b', 0, 0, 0, 0]]
    islands(hall, rng, [(stand, 2.7, 1.0), ([[P + 'display_jeweller_01c', 0, 0, 0, 0], [P + 'jewel_bust_02a', 0.1, 0.1, 0.915, 30]], 1.7, 1.7)], 2)
    from_real(shops, home, hall, rng, ceiling, 330, 300, 'hair|toilet')
    decorate(hall, rng, PICTURES['pawn'])
    # The bicycles are put right in the room behind.
    shed = spaces.get('repair')
    if shed and 'bench' not in spaces:
        shops.lights(shed, 'tube')
        bench = piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'workbench_wood_02a', 2.75, 0.42, 0, 180], [P + 'cs_tool_wall_01a', 2.2, 0.04, 1.75, 180], [P + 'tool_bench_vice_01a', 1.5, 0.45, 0.9, 180], [P + 'clutter_workshop_03b', 2.6, 0.2, 0.9, 180]], 4.4, 0.85, 2.55)
        parts = piece([[M + 'bike_parts_shelf_01b', 0.52, 0.3, 0, 180], [M + 'bike_parts_shelf_01c', 1.55, 0.3, 0, 180]], 2.1, 0.6, 2.1)
        if bench in along(shops, shed, [bench, piece(bicycles(rng, 4), 2.9, 2.1, 1.3), parts], rng):
            shed.lacks['a bench'] = 15
        free_middle(shed, [[M + 'pawn_bike_01a', 0, 0, 0, 80], [P + 'tool_trolley_01a', 0.1, -0.85, 0, 180]], 2.1, 2.2)


# --- the pizzeria -----------------------------------------------------------------------------------------------------

def slices(rng):
    """What lies before somebody who eats pizza."""
    def one():
        if rng.random() < 0.25:
            return []
        out = [[P + 'plate_food_empty_01a', 0, 0.23, 0.752, 0], [P + 'glass_tumbler_01a', -0.2, 0.12, 0.752, 0]]
        if rng.random() < 0.8:
            out.append([P + 'food_pizza_slice_01a', 0.0, 0.23, 0.772, rng.uniform(0, 360)])
        return out + ([[P + 'napkin_paper_used_01a', 0.19, 0.25, 0.752, 30]] if rng.random() < 0.4 else [])
    return one


def table_for_two(rng, table, chair, on):
    """A table against a wall with a chair at each side of it, also before a window."""
    a, out = math.radians(90), []
    for model, x, y, z, turn in seats(rng, table, chair, 2, 0.72, on):
        out.append([model, 1.15 + x * math.cos(a) - y * math.sin(a), 0.52 + x * math.sin(a) + y * math.cos(a), z, turn + 90])
    return piece(out, 2.3, 1.0, 0.85)


def pizzeria(shops, home, spaces, rng, ceiling):
    """The best pizza of the Keys: ovens behind the counter, boxes that wait for the car outside, booths, long tables for a family and games for the children."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'bowl')
    top, front = 0.905, 2.45
    boxes = [[P + 'food_box_pizza_01a', 0.75 + rng.uniform(-0.015, 0.015), front, top + 0.052 * k, rng.uniform(-5, 5)] for k in range(7)] + [[P + 'food_box_pizza_01a', 1.25 + rng.uniform(-0.015, 0.015), front, top + 0.052 * k, rng.uniform(-5, 5)] for k in range(4)]
    kitchen = [[M + 'oven_com_01a', 0.5, 0.04, 0, 180], [M + 'oven_com_01a', 1.42, 0.04, 0, 180], [M + 'counter_deli_06a', 2.55, 0.04, 0, 180], [M + 'counter_deli_06a', 3.75, 0.04, 0, 180], [P + 'flour_pack_01a', 2.2, 0.3, top, 175], [P + 'flour_pack_01a', 2.6, 0.28, top, 190],
               [P + 'flour_poco_01a', 2.9, 0.3, top, 180], *[[P + 'food_box_pizza_01a', 3.8, 0.33, top + 0.052 * k, 180 + rng.uniform(-4, 4)] for k in range(9)], [P + 'plate_stack_01a', 3.35, 0.3, top, 0], [P + 'pizza_paddle_01a', 2.15, 0.04, 1.75, 180], [P + 'pizza_paddle_01a', 2.7, 0.04, 1.75, 180],
               [M + 'menu_wall_04a', 3.75, 0.02, 1.85, 180], *[[M + 'counter_deli_06a', 0.62 + 1.2 * k, front - 0.33, 0, 180] for k in range(3)], *boxes, [P + 'till_01a', 2.1, front - 0.32, top, 0], [P + 'tips_jar_01a', 2.6, front + 0.1, top, 0], [P + 'menu_table_08a', 2.85, front + 0.1, top, 180]]
    if hall.room.wide < 6.6 or hall.room.deep < 6.6:     # a narrow hall: the ovens and two metres of counter
        kitchen = [one for one in kitchen if one[1] < 2.2 or 'till' in one[0]]
        built(shops, home, hall, rng, ceiling, kitchen, 2.5, 2.8, 2.62)
    else:
        built(shops, home, hall, rng, ceiling, kitchen, 4.4, 2.8, 2.62)
    welcome = piece([[P + 'menu_stand_cousincarlos_01a', 0.35, 0.35, 0, 180]], 0.7, 0.7, 1.3)
    games = piece([[P + 'arcade_game_04a', 0.4, 0.05, 0, 180], [P + 'arcade_game_04a', 1.22, 0.05, 0, 180], [P + 'jukebox_01a', 2.2, 0.42, 0, 180]], 2.75, 1.5, 1.9)
    drinks = piece([[P + 'drink_dispenser_bigchug_01a', 0.4, 0.04, 0, 180], [P + 'drink_dispenser_slushsquatch_01a', 1.12, 0.04, 0, 180]], 1.5, 1.1, 1.9)
    along(shops, hall, [welcome], rng, door=outer_door(hall.room))
    along(shops, hall, [drinks] if 'games' in spaces else [games, drinks], rng)
    along(shops, hall, shops.booths(rng, max(4, int(hall.room.area / 20)), 'mint_ffl_tables_04a'), rng)
    count, want = 0, hall.room.area / 11
    family = [[P + 'table_dining_08a', 0, 0, 0, 0]] + [[P + 'chair_wood_09b', x, y, 0, turn + rng.uniform(-9, 9)] for x in (-1.0, 0, 1.0) for y, turn in ((0.78, 0), (-0.78, 180))]
    family += [[model, x + a, y * (0.25 - 0.12 * bool(a)), 0.752, 0] for x in (-1.0, 0, 1.0) for y in (1, -1) if rng.random() < 0.8 for model, a in ((P + 'plate_food_empty_01a', 0), (P + 'glass_tumbler_01a', 0.2))]
    family += [[P + 'food_box_pizza_01a', -0.5, 0.0, 0.752, 12], [P + 'food_box_pizza_01a', 0.5, 0.02, 0.752, -8], [P + 'caddy_condiment_01a', 0, 0, 0.752, 0]]
    for near in ((0.35, 0.5), (0.7, 0.35)):
        if hall.room.area > 90 and 'party' not in spaces:
            free_middle(hall, family, 3.6, 2.7, near) or free_middle(hall, turned(family), 2.7, 3.6, near)
    for near in sorted(((x, y) for x in (0.15, 0.32, 0.5, 0.68, 0.85) for y in (0.15, 0.32, 0.5, 0.68, 0.85)), key=lambda p: rng.random()):
        set_ = seats(rng, P + 'table_dining_09a', P + 'chair_wood_09b', rng.choice((2, 4, 4)), 0.72, slices(rng)) + [[P + 'caddy_condiment_02a', 0.02, 0, 0.752, 0]]
        if count < want and free_middle(hall, set_, 2.5, 2.5, near):
            count += 1
    if count < want:                                     # what the ways through the middle leave no room for, along the walls and before the windows
        along(shops, hall, [table_for_two(rng, P + 'table_dining_09a', P + 'chair_wood_09b', slices(rng)) for _ in range(min(6, math.ceil(want - count)))], rng)
    if count < 4:
        hall.lacks['tables'] = 20
    decorate(hall, rng, PICTURES['pizza'])


# --- ribs -------------------------------------------------------------------------------------------------------------

def ribs(shops, home, spaces, rng, ceiling):
    """A smokehouse: smokers behind a counter with sauces, booths of dark wood, long tables with a roll of paper on them, barrels, and beer signs."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'bowl')
    top, front = 0.905, 2.6
    sauces = [[P + 'bottle_sauce_01a', 2.75 + 0.1 * k, front + 0.05, top, rng.uniform(0, 360)] for k in range(5)]
    pit = [[P + 'bbq_smoker_01a', 1.0, 0.45, 0, 180], [P + 'firewood_pile_01a', 2.4, 0.55, 0, 90], [P + 'firewood_pile_01a', 2.4, 0.55, 0.16, 84], [M + 'counter_deli_06a', 3.6, 0.04, 0, 180], [P + 'chopping_board_01a', 3.35, 0.32, top, 176],
           [P + 'knife_block_01a', 3.95, 0.25, top, 180], [P + 'plate_stack_01a', 3.7, 0.3, top, 0], [M + 'menu_wall_04a', 3.6, 0.02, 1.85, 180], *[[M + 'counter_deli_06a', 0.62 + 1.2 * k, front - 0.33, 0, 180] for k in range(3)],
           [P + 'till_01a', 2.1, front - 0.32, top, 0], [P + 'tips_jar_01a', 2.5, front + 0.1, top, 0], *sauces, [P + 'kitchen_roll_01a', 0.35, front, top, 0], [P + 'food_tray_prep_01a', 1.0, front - 0.05, top, 4], [P + 'plate_stack_01a', 1.45, front, top, 0]]
    built(shops, home, hall, rng, ceiling, pit, 4.3, 3.0, 2.3, less=2.6)
    welcome = piece([[P + 'menu_stand_yellowjack_01a', 0.4, 0.4, 0, 180], [P + 'barrel_wood_01a', 1.15, 0.4, 0, 0], [P + 'veg_pot_snakeplant_int_01', 1.15, 0.4, 0.9, 0]][:2], 1.6, 0.8, 1.4)
    along(shops, hall, [welcome], rng, door=outer_door(hall.room))
    show = piece([[P + 'sign_thebbqhouse_01a', 0.75, 0.05, 0.75, 180], [P + 'barrel_wood_01a', 0.4, 0.42, 0, 0], [P + 'barrel_wood_01a', 1.15, 0.4, 0, 50]], 1.55, 0.85, 2.5)
    drinks = piece([[P + 'drink_dispenser_bigchug_01a', 0.4, 0.04, 0, 180], [P + 'drink_dispenser_slushsquatch_01a', 1.12, 0.04, 0, 180]], 1.5, 1.1, 1.9)
    along(shops, hall, [show, drinks] + [piece([[P + 'jukebox_01a', 0.5, 0.42, 0, 180]], 1.0, 1.0, 1.7)] * ('games' not in spaces), rng)
    along(shops, hall, shops.booths(rng, max(4, int(hall.room.area / 15)), 'mint_ffl_tables_04b'), rng)
    paper = lambda x: [[P + 'kitchen_roll_01b', x, 0, 0.752, rng.uniform(0, 360)], [P + 'bottle_sauce_01a', x + 0.16, 0.05, 0.752, 0], [P + 'bottle_sauce_01a', x + 0.17, -0.06, 0.752, 40]]
    long = [[P + 'table_dining_08a', 0, 0, 0, 0], *paper(-0.6), *paper(0.6)] + [[P + 'chair_wood_13a', x, y, 0, turn + rng.uniform(-9, 9)] for x in (-1.0, 0, 1.0) for y, turn in ((0.85, 0), (-0.85, 180))]
    long += [[P + 'plate_food_empty_01a', x, y * 0.27, 0.752, 0] for x in (-1.0, 0, 1.0) for y in (1, -1) if rng.random() < 0.7]
    small = seats(rng, P + 'table_dining_10a', P + 'chair_wood_13a', 4, 0.74, lambda: [[P + 'plate_food_empty_01a', 0, 0.28, 0.752, 0]]) + paper(0)
    count, want = 0, hall.room.area / 12
    for number, near in enumerate(sorted(((x, y) for x in (0.15, 0.32, 0.5, 0.68, 0.85) for y in (0.2, 0.5, 0.8)), key=lambda p: rng.random())):
        if count < want and (number % 2 == 0 and (free_middle(hall, long, 3.5, 2.7, near) or free_middle(hall, turned(long), 2.7, 3.5, near)) or free_middle(hall, small, 2.5, 2.5, near)):
            count += 1
    if count < 3:
        hall.lacks['tables'] = 20
    for sign in rng.sample(('sign_neon_patriotbeer_01a', 'sign_neon_logger_01a', 'sign_neon_dreich_01a', 'sign_neon_open_02a'), 2):
        hall.bare_wall([P + sign], 1.8, least=1.4)
    decorate(hall, rng, PICTURES['ribs'])


# --- the coffee house -------------------------------------------------------------------------------------------------

def coffee(rng):
    def one():
        if rng.random() < 0.3:
            return []
        cup = [[P + 'plate_saucer_01a', 0.08, 0.2, 0.752, 0], [P + rng.choice(('cup_coffee_01a', 'cup_coffee_01c')), 0.08, 0.2, 0.762, rng.uniform(0, 360)]]
        return cup + ([[P + 'plate_cake_01a', -0.14, 0.2, 0.752, rng.uniform(0, 360)]] if rng.random() < 0.6 else [])
    return one


def cafe(shops, home, spaces, rng, ceiling):
    """Coffee, cake and somewhere to sit all morning: the machine and the cakes on a long counter, sofas with books, and small tables at the windows."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'bowl')
    top, front = 0.905, 2.02
    bar = [[M + 'counter_deli_06a', 0.62 + 1.2 * k, 0.04, 0, 180] for k in range(4)]
    bar += [[P + 'coffee_machine_01a', 0.75, 0.36, top, 180], [P + 'coffee_grinder_01a', 1.5, 0.33, top, 180], [P + 'coffee_filter_03a', 1.95, 0.33, top, 180], *[[P + 'coffee_beanmachine_pack_01a', 2.35 + 0.15 * k, 0.25, top, 180] for k in range(4)], [P + 'drink_coffee_stack_01a', 3.15, 0.33, top, 0],
            [P + 'plate_stack_01a', 3.6, 0.33, top, 0], [P + 'coffee_filter_01a', 4.15, 0.3, top, 180], [M + 'menu_coff_hipster_01a', 2.45, 0.02, 1.86, 180]]
    bar += [[M + 'counter_coffee_02a', 1.36, front - 0.41, 0, 180], [M + 'counter_deli_06a', 3.32, front - 0.33, 0, 180], [M + 'counter_deli_06a', 4.52, front - 0.33, 0, 180], [P + 'till_01a', 3.1, front - 0.32, top, 0], [P + 'tips_jar_01a', 3.5, front + 0.12, top, 0], [P + 'cake_stand_01a', 4.0, front, top, 0], [P + 'cake_dome_01a', 4.0, front, top + 0.26, 0],
            [P + 'cake_stand_01b', 4.5, front, top, 0], [P + 'cake_dome_01a', 4.5, front, top + 0.23, 0], [P + 'dispenser_straws_01a', 4.9, front, top, 0]]
    built(shops, home, hall, rng, ceiling, bar, 5.15, 2.45, 2.62, 3.95)
    lounge = piece([[P + 'sofa_24a_2s', 1.1, 0.06, 0, 180], [P + 'table_coffee_12a', 1.1, 1.6, 0, 0], [P + 'cup_coffee_01a', 0.95, 1.5, 0.452, 40], [P + 'plate_cake_01a', 1.25, 1.7, 0.452, 0], [P + 'sofa_20a_1s', 2.8, 1.5, 0, 264], [P + 'light_floor_lamp_01a', 2.55, 0.4, 0, 0], [P + 'sign_neon_coffee_01a', 1.1, 0.04, 1.75, 180]], 3.3, 2.2, 2.5)
    books = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], [P + 'books_nautical_01a', 0.5, 0.2, 0.92, 180], [P + 'sack_coffee_01c', 1.65, 0.25, 0.92, 175], [M + 'chalkboard_bar_03a', 1.07, 0.02, 1.75, 180]], 2.15, 0.5, 2.25)
    sacks = piece([[P + 'sack_coffee_01a', 0.38, 0.35, 0, 180], [P + 'sack_coffee_01c', 1.05, 0.35, 0, 170], [P + 'sack_coffee_01d', 1.85, 0.35, 0, 185]], 2.35, 0.65, 0.75)
    if 'nook' not in spaces:
        along(shops, hall, [lounge], rng, door=outer_door(hall.room))
    along(shops, hall, [books, sacks], rng)
    along(shops, hall, shops.booths(rng, max(2, int(hall.room.area / 34)), 'mint_ffl_tables_04b'), rng)
    from_real(shops, home, hall, rng, ceiling, 60, 0, 'neon|crate|broom|mop|bin_|sink|fryer|grill', 0.7)
    count, want = 0, hall.room.area / 9.5
    for near in sorted(((x, y) for x in (0.12, 0.3, 0.5, 0.7, 0.88) for y in (0.15, 0.38, 0.62, 0.85)), key=lambda p: rng.random()):
        set_ = seats(rng, P + 'table_dining_06a', P + 'chair_wood_13a', 2, 0.68, coffee(rng))
        if count < want and (free_middle(hall, set_, 1.3, 2.3, near) if rng.random() < 0.5 else free_middle(hall, turned(set_), 2.3, 1.3, near)):
            count += 1
    if count < 4:
        hall.lacks['tables'] = 20
    decorate(hall, rng, PICTURES['coffee'])


# --- canoes and kayaks ------------------------------------------------------------------------------------------------

def paddler(shops, home, spaces, rng, ceiling):
    """Canoes and kayaks, to hire and to buy: boats on the walls and on the floor, paddles, vests, wetsuits, and what one takes to the beach."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    top, front = 0.905, 1.6
    desk = [[M + 'counter_surf_01a', 1.35, front, 0, 180], [P + 'till_01a', 1.0, front - 0.1, top, 0], [P + 'tips_jar_01a', 0.55, front, top, 0], [P + 'sunscreen_row_1m_a', 1.85, front + 0.1, top, 0], [P + 'leaflet_diving_01a', 2.45, front, top, 176], [M + 'nautical_map_01a', 0.75, 0.02, 1.7, 180], [M + 'chart_diving_01a', 1.95, 0.02, 1.7, 180],
            [P + 'coolbox_01a', 0.65, 0.32, 0, 180], [P + 'mask_diving_01a', 1.7, 0.25, 0, 180], [P + 'fin_diving_02a', 2.2, 0.45, 0, 180]]
    built(shops, home, hall, rng, ceiling, desk, 2.7, 2.0, 2.1)
    boats = [piece([[M + 'kayak_wall_01a', 1.47, 0.02, 0.42, 180], [M + 'kayak_wall_01a', 1.47, 0.02, 1.62, 180]], 2.95, 0.98, 2.45) for _ in range(3)]
    paddles = piece([[P + 'kayak_paddle_01a', 1.2, 0.05, 1.15 + 0.22 * k, 180] for k in range(6)] + [[P + 'coolbox_01b', 0.6, 0.3, 0, 180], [P + 'coolbox_01a', 1.7, 0.3, 0, 176]], 2.4, 0.62, 2.35)
    vests = piece([*[[P + 'lifevest_01a', 0.3 + 0.48 * k, 0.03, z, 180] for k in range(6) for z in (1.3, 1.92)], [P + 'fin_diving_01a', 0.35, 0.32, 0, 180], [P + 'fin_diving_03a', 0.8, 0.4, 0, 180], [P + 'fin_diving_02a', 1.25, 0.45, 0, 180], [P + 'equipment_diving_02a', 2.0, 0.3, 0, 180], [P + 'tank_scuba_01b', 2.6, 0.26, 0, 180]], 3.0, 0.9, 2.3)
    suits = piece([[P + 'wetsuit_rack_01a', 0.75, 0.03, 1.35, 180], [M + 'poster_diving_01a', 1.95, 0.02, 1.6, 180], [P + 'tank_scuba_01a', 1.75, 0.2, 0, 0], [P + 'tank_scuba_01a', 2.0, 0.2, 0, 60], [P + 'tank_scuba_01a', 2.25, 0.2, 0, 10]], 2.5, 0.7, 2.25)
    boards = piece([[P + 'surfboard_01a', 0.4, 0.2, 0, 180], [P + 'surfboard_01a', 1.12, 0.2, 0, 180], [P + 'surfboard_03a', 1.78, 0.2, 0, 180], [P + 'boogie_board_stack_01a', 2.45, 0.45, 0, 180], [P + 'boogie_board_01a', 3.05, 0.1, 0, 180]], 3.4, 0.9, 2.5)
    towels = piece([[M + 'towel_beach_hang_02b', 0.55, 0.05, 2.25, 180], [M + 'towel_beach_hang_02c', 1.62, 0.05, 2.25, 180], [M + 'towel_beach_hang_02d', 2.69, 0.05, 2.25, 180]], 3.25, 0.2, 2.3)
    along(shops, hall, [boards], rng, door=outer_door(hall.room))
    along(shops, hall, [*boats[:2], paddles, vests, suits, towels, boats[2]], rng)
    kayak = [[P + 'boat_covered_kayak_01b', x, 0, 0.02, 0] for x in (-0.62, 0.62)]
    beach = [[P + 'inflatable_flamingo_01a', -1.05, 0, 0, 160], [P + 'inflatable_turtle_01a', 1.05, 0, 0, 200]]
    islands(hall, rng, [(kayak, 2.5, 4.0)], hall.room.area > 110)
    aisles.stock(shops, home, hall, rng, 'paddler', 11.0)
    islands(hall, rng, [(beach, 4.3, 2.2)], 1)
    from_real(shops, home, hall, rng, ceiling, 170, 0, 'guitar|tv_|hair|chair_metal|notebook|rod_display|gun|ammo|rifle|deer|hunt|target|bow')
    # What is hired out, washed and hung to dry.
    shed = spaces.get('repair')
    if shed:
        shops.lights(shed, 'tube')
        along(shops, shed, [piece([[P + 'wetsuit_rack_01a', 0.75, 0.03, 1.35, 180], [P + 'wetsuit_rack_01a', 2.3, 0.03, 1.35, 180]], 3.1, 0.7, 2.25), piece([[M + 'kayak_wall_01a', 1.47, 0.02, 0.42, 180], [M + 'kayak_wall_01a', 1.47, 0.02, 1.62, 180]], 2.95, 0.98, 2.45),
                            piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'propeller_01a', 0.5, 0.35, 1.13, 180], [P + 'paint_tin_01a', 1.4, 0.35, 0.9, 180]], 1.95, 0.85, 1.5),
                            piece([[P + 'kayak_paddle_01a', 1.2, 0.05, 1.15 + 0.22 * k, 180] for k in range(6)], 2.4, 0.2, 2.35)], rng)
        islands(shed, rng, [(kayak, 2.5, 4.0), (kayak[:1], 1.2, 4.0)], 2)


# --- gas in bottles ---------------------------------------------------------------------------------------------------

def plain_counter(shops, home, hall, rng, ceiling, behind):
    """A counter with a till, and against the wall behind it shelves with these things on top: [model, how wide]."""
    from . import counters
    goods = [rng.choice(behind)[0] for _ in range(3)]
    at_wall = [*[[P + 'shelf_book_01a', 0.65 + 1.05 * k, 0.02, 0, 180] for k in range(2)], *[[P + model, 0.45 + 0.62 * k, 0.22, 0.92, 180 + rng.uniform(-8, 8)] for k, model in enumerate(goods)],
               [M + '2d_poster_workplace_01b', 0.6, 0.02, 1.7, 180], [M + 'poster_gas_xero_01b', 1.75, 0.02, 1.75, 180]]
    if counters.stand(shops, hall, rng, ceiling, ('long', 'small'), [[P + 'phone_desk_01a', 0], [P + 'leaflet_generic_01a', 176], [P + 'tips_jar_01a', 0]], at_wall):
        return
    top, front = 0.905, 1.95
    things, x = [[P + 'shelf_book_01a', 0.55 + 1.05 * k, 0.02, 0, 180] for k in range(3)], 0.15
    while x < 2.7:
        model, wide = rng.choice(behind)
        things.append([P + model, x + wide / 2, 0.22, 0.92, 180 + rng.uniform(-6, 6)])
        x += wide + 0.08
    things += [[M + 'counter_deli_06a', 0.75 + 1.2 * k, front - 0.33, 0, 180] for k in range(2)]
    things += [[P + 'till_01a', 0.75, front - 0.32, top, 0], [P + 'phone_desk_01a', 1.25, front - 0.1, top, 0], [P + 'leaflet_generic_01a', 1.75, front + 0.1, top, 180], [M + '2d_poster_workplace_01b', 0.6, 0.02, 1.7, 180], [M + 'poster_gas_xero_01b', 2.1, 0.02, 1.75, 180]]
    built(shops, home, hall, rng, ceiling, things, 3.2, 2.35, 2.4)


def bottles(rng, count, models, apart, deep=0.3):
    return [[P + rng.choice(models), apart * (k + 0.5) + 0.05, deep + rng.uniform(-0.02, 0.02), 0, rng.uniform(0, 360)] for k in range(count)]


GAS = [('tank_gas_03c', 0.3), ('tank_gas_03e', 0.38), ('charcoal_bbq_fireking_01a', 0.46)]
OILS = [('oil_container_01a', 0.25), ('oil_container_03a', 0.25), ('oil_container_07a', 0.25), ('oil_can_01a', 0.2), ('jerrycan_01a', 0.35)]


def propane(shops, home, spaces, rng, ceiling):
    """Propane for a whole island: bottles of every size, cages of them, and what burns it: barbecues and patio heaters in a showroom with a counter."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'panel')
    plain_counter(shops, home, hall, rng, ceiling, GAS)
    grills = [('bbq_02b', 1.7), ('bbq_06a', 1.7), ('bbq_08b', 1.6), ('bbq_07a', 1.55), ('bbq_08a', 1.6), ('bbq_05a', 1.6)]
    rng.shuffle(grills)
    row, at = [], 0.0
    for model, wide in grills[:3]:
        row.append([P + model, at + wide / 2, 0.45, 0, 180])
        at += wide
    show = piece(row + [[P + 'sign_thebbqhouse_01a', at / 2, 0.06, 1.7 if ceiling > 3.4 else 1.2, 180]] * (ceiling > 3.1), at, 0.95, 1.5)
    second = [[P + model, 0.85 + 1.7 * k, 0.45, 0, 180] for k, (model, _) in enumerate(grills[3:5])]
    tall = piece(bottles(rng, 6, ('tank_gas_03a', 'tank_gas_04a', 'tank_gas_04b', 'tank_gas_05a'), 0.44), 2.75, 0.6, 1.6)
    small = piece([*bottles(rng, 5, ('tank_gas_03c', 'tank_gas_03e', 'tank_gas_03d', 'tank_gas_03b'), 0.45), [M + '2d_calendar_vehicle_01a', 1.1, 0.02, 1.75, 180]], 2.35, 0.55, 2.1)
    cage = [piece([[P + 'tank_gas_cage_02a', 0.68, 0.48, 0, 180]], 1.36, 0.95, 2.15) for _ in range(2)]
    shelf = piece([[P + 'shelf_1m_gas_01a', 0.55, 0.03, 0, 180], [P + 'charcoal_bbq_fireking_01a', 1.35, 0.2, 0, 180], [P + 'charcoal_bbq_fireking_01a', 1.85, 0.2, 0, 174], [P + 'charcoal_bbq_fireking_01a', 2.35, 0.2, 0, 186]], 2.65, 0.6, 1.5)
    wait = piece([[P + 'chair_metal_01b', 0.35, 0.4, 0, 180], [P + 'chair_metal_01b', 0.95, 0.4, 0, 180], [P + 'leaflet_generic_01a', 1.5, 0.25, 0.92, 180], [P + 'shelf_book_01a', 1.75, 0.02, 0, 180]], 2.3, 0.75, 1.4)
    along(shops, hall, [wait], rng, door=outer_door(hall.room))
    along(shops, hall, [show, cage[0], tall, shelf, piece(second, 3.4, 0.95, 1.5), small, cage[1]], rng)
    heaters = [[P + 'patio_heater_01a', -0.75, 0, 0, 0], [P + 'patio_heater_02a', 0.05, 0.1, 0, 40], [P + 'patio_heater_03a', 0.8, 0, 0, 180]]
    party = [[P + 'bbq_smoker_01a', 0, 0, 0, 0]]
    # Two rows of barbecues back to back on the floor, and bottles on pallets, as a wholesaler has them.
    pair = [[P + model, x, y, 0, turn] for (model, _), (x, y, turn) in zip(rng.sample(grills, 4), ((-0.85, 0.42, 180), (0.85, 0.42, 180), (-0.85, -0.42, 0), (0.85, -0.42, 0)))]
    pallet = lambda model, apart, count: [[P + 'pallet_01a', 0, 0, 0, 0], *[[P + model, apart * (i - (count - 1) / 2), apart * (k - (count - 1) / 2), 0.15, rng.uniform(0, 360)] for i in range(count) for k in range(count)]]
    bags = [[P + 'pallet_01a', 0, 0, 0, 0], *[[P + 'charcoal_bbq_fireking_01a', x, y, 0.15, rng.uniform(-5, 5)] for x in (-0.27, 0.27) for y in (-0.45, -0.15, 0.15, 0.45)]]
    islands(hall, rng, [(pair, 3.5, 1.7), (pallet('tank_gas_03b', 0.42, 3), 1.4, 1.5), (heaters, 2.4, 0.9), (bags, 1.3, 1.5), (party, 2.0, 1.0), (pallet('tank_gas_03e', 0.42, 3), 1.4, 1.5)], 6)
    decorate(hall, rng, PICTURES['motors'])


# --- motors -----------------------------------------------------------------------------------------------------------

def engines(shops, home, spaces, rng, ceiling):
    """Small motors, sold and mended: outboards, generators, mowers and saws in front, the same taken apart behind."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    plain_counter(shops, home, hall, rng, ceiling, OILS)
    boats = piece([[P + 'outboard_rack_04a', 1.25, 0.45, 0, 180]], 2.5, 1.2, 2.0)
    power = piece([[P + 'tool_generator_01a', 0.55, 0.68, 0, 180], [P + 'tool_generator_02a', 1.55, 0.55, 0, 180], [P + 'tool_generator_01a', 2.55, 0.68, 0, 180], [P + 'jerrycan_01a', 3.25, 0.2, 0, 180], [P + 'jerrycan_01a', 3.25, 0.5, 0, 170]], 3.5, 1.35, 1.2)
    grass = piece([[P + 'lawnmower_01a', 0.35, 1.12, 0, 180], [P + 'lawnmower_03a', 1.0, 0.9, 0, 180], [P + 'lawnmower_04a', 1.7, 0.68, 0, 180], [P + 'lawnmower_01a', 2.4, 1.12, 0, 180]], 2.75, 1.5, 1.2)
    saws = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], [P + 'chainsaw_01a', 0.75, 0.2, 0.92, 180], [P + 'chainsaw_01a', 1.85, 0.2, 0.92, 180], [P + 'propeller_01a', 0.5, 0.02, 1.65, 180], [P + 'propeller_01a', 1.1, 0.02, 1.65, 180], [P + 'propeller_01a', 1.7, 0.02, 1.65, 180]], 2.15, 0.5, 2.1)
    oil = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], *[[P + rng.choice(('oil_container_01a', 'oil_container_03a', 'oil_container_07a', 'oil_can_01a')), 0.25 + 0.33 * k, 0.22, 0.92, 180] for k in range(6)], [M + '2d_calendar_vehicle_01a', 1.07, 0.02, 1.75, 180]], 2.15, 0.5, 2.1)
    along(shops, hall, [boats, power, grass, saws, oil], rng)
    islands(hall, rng, [([[P + 'outboard_rack_04a', 0, 0.15, 0, 0]], 2.5, 1.4), ([[P + 'tool_generator_02a', -0.5, 0, 0, 10], [P + 'tool_generator_01a', 0.6, 0, 0, -8]], 2.3, 1.4), ([[P + 'lawnmower_04a', -0.35, 0, 0, 0], [P + 'lawnmower_01a', 0.35, -0.3, 0, 0]], 1.6, 1.8)], 4)
    from_real(shops, home, hall, rng, ceiling, 170, 90, 'guitar|tv_|jewel|gun|music|speaker|amp_|cloth|luggage|game|dvd|rifle|bike', of=('pwn',))
    decorate(hall, rng, PICTURES['motors'])
    shed = spaces.get('repair')
    if shed:
        shops.lights(shed, 'tube')
        bench = piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'workbench_wood_02a', 2.75, 0.42, 0, 180], [P + 'cs_tool_wall_01a', 2.2, 0.04, 1.75, 180], [P + 'propeller_01a', 0.5, 0.35, 1.13, 180], [P + 'tool_bench_vice_01a', 1.5, 0.45, 0.9, 180], [P + 'clutter_workshop_03b', 2.6, 0.2, 0.9, 180]], 4.4, 0.85, 2.55)
        waiting = piece([[P + 'outboard_motor_01a', 0.4, 0.4, 0, 180], [P + 'outboard_motor_01a', 1.05, 0.4, 0, 170], [P + 'lawnmower_03a', 1.75, 0.9, 0, 176], [P + 'tool_generator_01a', 2.5, 0.68, 0, 180]], 3.05, 1.35, 1.2)
        if bench in along(shops, shed, [bench, waiting, piece([[P + 'tool_trolley_01a', 0.55, 0.09, 0, 172], [P + 'oil_drain_tank_01a', 1.45, 0.4, 0, 180]], 1.95, 0.8, 1.5)], rng):
            short = piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'propeller_01a', 0.5, 0.35, 1.13, 180], [P + 'tool_bench_vice_01a', 1.5, 0.45, 0.9, 180]], 1.95, 0.85, 1.5)
            if short in along(shops, shed, [short], rng):
                shed.lacks['a bench'] = 15
        free_middle(shed, [[P + 'outboard_rack_04a', 0, 0.15, 0, 0]], 2.5, 1.4)


# --- rooms to let ------------------------------------------------------------------------------------------------------

GUESTS = ('guest', 'guest2', 'guest3')
plans.KINDS.update({name: plans.Kind(0.17, 13, 3.3, 1.9, 7) for name in GUESTS})
plans.LINKS.update({('hall', name): 0 for name in GUESTS})


def lodge(shops, home, spaces, rng, ceiling):
    """A few rooms by the water, cheap in the week: a desk with leaflets, a sitting room with sea charts, and rooms with a bed, a chair and a television."""
    front = spaces['shop']
    lanes(front)
    shops.lights(front, 'bowl')
    desk = [[M + 'counter_surf_01a', 1.35, 1.6, 0, 180], [P + 'till_01a', 0.75, 1.5, 0.905, 0], [P + 'hotel_leaflets_01a', 1.5, 1.72, 0.905, 176], [P + 'phone_desk_01a', 1.15, 1.45, 0.905, 0], [P + 'vase_18a', 2.35, 1.6, 0.905, 0],
            [M + 'nautical_map_01a', 0.75, 0.02, 1.7, 180], [P + 'lifering_02a', 1.95, 0.02, 1.7, 180], [M + 'hotel_cabinet_01a', 1.35, 0.38, 0, 180], [P + 'chair_office_03a', 0.95, 0.95, 0, 172]]
    built(shops, home, front, rng, ceiling, desk, 2.7, 2.0, 2.1)
    lounge = piece([[P + 'sofa_24a_2s', 1.1, 0.06, 0, 180], [P + 'table_coffee_12a', 1.1, 1.6, 0, 0], [P + 'books_nautical_01a', 1.0, 1.55, 0.452, 30], [P + 'sofa_20a_1s', 2.8, 1.5, 0, 264], [P + 'light_floor_lamp_01a', 2.55, 0.4, 0, 0], [P + 'trophy_fish_02a', 1.1, 0.17, 1.75, 180]], 3.3, 2.2, 2.3)
    coffee_ = piece([[P + 'table_console_05a', 0.9, 0.35, 0, 180], [P + 'coffee_filter_03a', 0.4, 0.35, 0.8, 180], [P + 'cup_mug_leonida_01a', 0.75, 0.35, 0.8, 30], [P + 'cup_mug_leonida_01a', 0.92, 0.3, 0.8, 100], [P + 'leaflet_diving_01a', 1.35, 0.35, 0.8, 180], [M + 'chart_diving_01a', 0.9, 0.02, 1.65, 180]], 1.8, 0.7, 2.0)
    tourists = piece([[P + 'leaflets_tourism_01b', 0.45, 0.28, 0, 180], [P + 'coolbox_01a', 1.2, 0.3, 0, 180]], 1.6, 0.6, 1.8)
    along(shops, front, [tourists], rng, door=outer_door(front.room))
    if lounge in along(shops, front, [lounge, coffee_], rng):
        front.lacks['somewhere to sit'] = 20
    seen = seats(rng, P + 'table_dining_06a', P + 'chair_wood_13a', 2, 0.68, coffee(rng))
    for near in ((0.3, 0.4), (0.7, 0.6)):
        free_middle(front, seen, 1.3, 2.3, near) or free_middle(front, turned(seen), 2.3, 1.3, near)
    pool = [[P + 'pool_table_01a', 0, 0, 0, 0]]
    if front.room.area > 60:
        free_middle(front, pool, 3.2, 4.4, (0.5, 0.35)) or free_middle(front, turned(pool), 4.4, 3.2, (0.5, 0.35))
    books = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], [P + 'books_nautical_01a', 0.5, 0.2, 0.92, 180], [P + 'orn_fish_02a', 1.6, 0.2, 0.92, 170]], 2.15, 0.5, 1.3)
    games = piece([[P + 'jukebox_01a', 0.5, 0.42, 0, 180]], 1.0, 0.95, 1.7)
    green = [piece([['veg_pot_corn_int_02', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9), piece([['veg_pot_bamboo_int_02', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9)]
    second = piece([[P + 'sofa_25a_2s', 1.1, 0.06, 0, 180], [P + 'table_coffee_12a', 1.1, 1.6, 0, 0], [P + 'magazine_gossip_01a', 1.0, 1.6, 0.452, 20], [P + 'chair_arm_08a', 2.75, 1.45, 0, 262], [P + 'light_floor_lamp_01a', 2.55, 0.4, 0, 0]], 3.3, 2.2, 1.9)
    along(shops, front, [second, books, games, *green], rng)
    decorate(front, rng, PICTURES['lodge'])
    for name, space in spaces.items():
        if name in GUESTS:
            style = styles.look_for('farm', 'lodge ' + name, ('lodge', 'cottage', 'lodge')[GUESTS.index(name)])[1]
            space.lights()
            if not homes.sleeping(space, style, 'bed'):
                space.lacks['a bed'] = 30
            along(shops, space, [piece([[P + 'table_console_05a', 0.9, 0.35, 0, 180], [P + 'tv_02a', 0.9, 0.32, 0.8, 180]], 1.8, 0.7, 1.5), piece([[P + 'chair_arm_08a', 0.5, 0.14, 0, 193]], 1.0, 1.0, 1.1), piece([[P + 'hotel_fridge_01a', 0.42, 0.4, 0, 180]], 0.85, 0.8, 1.0)], rng)
        elif name == 'hall':
            shops.lights(space, 'panel')
            along(shops, space, [piece([[P + 'oar_01a', 0.3, 0.05, 1.5, 180]], 0.6, 0.15, 2.0)], rng)
            decorate(space, rng, PICTURES['lodge'], 2.2)
        elif name == 'bath2':
            space.lights()
            homes.bathing(space, home.look, tub=True)


# --- iron --------------------------------------------------------------------------------------------------------------

def gym(shops, home, spaces, rng, ceiling):
    """Iron in a shed: racks and benches on a concrete floor, bags to hit, a row of machines for the heart, and lockers."""
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    top, front = 0.905, 1.9
    desk = [[M + 'counter_deli_06a', 0.75 + 1.2 * k, front - 0.33, 0, 180] for k in range(2)]
    desk += [[P + 'till_01a', 0.75, front - 0.32, top, 0], [P + 'phone_desk_01a', 1.25, front - 0.1, top, 0], [P + 'trophy_gym_01a', 1.7, front, top, 180], [P + 'leaflet_generic_01a', 2.2, front + 0.1, top, 180], [P + 'shelf_book_01a', 0.6, 0.02, 0, 180], [P + 'shelf_book_01a', 1.65, 0.02, 0, 180], [P + 'trophy_gym_01a', 0.4, 0.22, 0.92, 180],
             [P + 'trophy_gym_01a', 0.8, 0.22, 0.92, 170], [P + 'gloves_boxing_01a', 1.5, 0.05, 1.7, 180], [M + '2d_poster_fitness_01a', 0.65, 0.02, 1.7, 180]]
    built(shops, home, hall, rng, ceiling, desk, 2.7, 2.3, 2.3)
    lockers = piece([[P + 'locker_changing_01' + 'ab'[k % 2], 0.36 + 0.71 * k, 0.03, 0, 180] for k in range(5)], 3.6, 0.6, 2.0)
    heart = piece([[P + 'gym_treadmill_01a', 0.55, 1.15, 0, 180], [P + 'gym_treadmill_01a', 1.65, 1.15, 0, 180], [P + 'exercise_bike_01a', 2.6, 0.75, 0, 180], [P + 'exercise_bike_01a', 3.4, 0.75, 0, 180]], 3.85, 2.3, 1.5)
    weights = piece([[P + 'weight_rack_01a', 0.85, 0.4, 0, 180], [P + 'weight_rack_01a', 2.55, 0.4, 0, 180], [M + 'am_mirror_wall_01b', 0.88, 0.02, 1.75, 180], [M + 'am_mirror_wall_01b', 2.52, 0.02, 1.75, 180]], 3.4, 0.8, 2.4)
    cable = piece([[P + 'gym_cable_machine_01a', 2.3, 0.55, 0, 180]], 4.6, 1.1, 2.45)
    snacks = piece([[P + 'gym_vending_machine_01a', 0.62, 0.5, 0, 180]], 1.25, 1.0, 2.0)
    bags = piece([[P + 'punching_bag_01a', 0.7 + 1.5 * k, 0.03, 0, 0] for k in range(2)] + [[P + 'boxing_speedball_01a', 3.6, 0.02, 1.95, 180]], 4.2, 1.3, 2.35)
    along(shops, hall, [snacks], rng, door=outer_door(hall.room))
    along(shops, hall, [lockers, heart, weights, cable], rng)
    power = [[P + 'gym_rack_power_01a', 0, 0, 0, 0], [P + 'weight_bench_01b', 0, 0, 0, 0], [P + 'barbell_squat_castiron_01a', 0, 0.35, 1.2, 0]]
    press = [[P + 'weight_bench_01a', 0, 0, 0, 0]]
    slope = [[P + 'incline_weight_bench_01a', 0, 0, 0, 0]]
    floor = [[P + 'gym_mat_01a', 0, 0, 0.0, 0], [P + 'barbell_deadlift_castiron_01a', 0, 0.1, 0.05, 0]]
    curls = [[P + 'weight_bench_01b', -0.6, 0, 0, 0], [P + 'weight_bench_01d', 0.6, 0, 0, 0], *[[P + 'dumbbell_01' + c, -0.6 + 0.4 * k, 0.95, 0, 90] for k, c in enumerate('hjln')]]
    in_row = lambda things, apart, count: [[m, x + apart * (k - (count - 1) / 2), y, z, turn] for k in range(count) for m, x, y, z, turn in things]
    if hall.room.area > 110:                             # a hall full of iron is in rows, each of one kind
        runners = in_row([[P + 'gym_treadmill_01a', 0, 0, 0, 0]], 1.2, 5)
        bikes = in_row([[P + 'exercise_bike_01a', 0, 0, 0, 0]], 0.95, 5)
        machines = in_row([[P + 'gym_fly_machine_01a', 0, 0, 0, 0]], 2.1, 3)
        presses = in_row(press, 2.5, 3) + [[P + 'weight_platetree_01a', x, 0.9, 0, 0] for x in (-1.25, 1.25)]
        for one in ((in_row(power, 2.7, 3), 8.6, 3.4), (presses, 8.0, 3.0), (runners, 6.6, 3.0), (bikes, 5.3, 2.2), (machines, 6.7, 2.4), (in_row(slope, 2.6, 2), 5.7, 3.0)):
            islands(hall, rng, [one], 1)                 # what does not fit is left out
    islands(hall, rng, [(power, 2.8, 3.0), (press, 2.7, 2.6), (curls, 2.3, 2.6), (slope, 2.6, 2.6), (floor, 2.9, 1.9)], 8)
    decorate(hall, rng, ['2d_poster_fitness_01b', '2d_poster_fitness_01d', '2d_poster_fitness_02b', '2d_poster_sport_01a', '2d_poster_sport_02a', '2d_poster_sport_04a'], 2.0)
    ring = spaces.get('repair')
    if ring:
        shops.lights(ring, 'tube')
        solo = piece([[P + 'punching_bag_01a', 0.65, 0.03, 0, 0]], 1.3, 1.3, 2.35)
        if bags in along(shops, ring, [bags, solo], rng):
            ring.lacks['bags'] = 20
        along(shops, ring, [piece([[P + 'punching_bag_01a', 0.7, 0.03, 0, 0], [P + 'gloves_boxing_01a', 1.7, 0.05, 1.6, 180]], 2.1, 1.3, 2.35)], rng)
        mats = [[P + 'gym_mat_01a', x, y, 0, 0] for x in (-1.24, 1.24) for y in (-0.63, 0.63)]
        free_middle(ring, mats + [[P + 'gym_tyre_01a', 0, 2.1, 0, 0]], 5.0, 4.6) or free_middle(ring, mats, 5.0, 2.6) or free_middle(ring, mats[:2], 2.6, 2.6)
        decorate(ring, rng, ['2d_poster_sport_03a', '2d_poster_sport_05a', '2d_poster_fitness_01a', '2d_poster_fitness_02b'], 2.4)


# --- live bait --------------------------------------------------------------------------------------------------------

def baitmart(shops, home, spaces, rng, ceiling):
    """Where one stops on the way to the boat: live bait and tackle on one side, cold drinks and something to eat on the other."""
    from .water import COOLERS, RODS, TRAPS, shelf, till
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    till(shops, home, hall, rng, ceiling)
    bait = piece([[P + 'baits_01a', 0.5, 0.0, 0, 180], [P + 'baits_01a', 1.45, 0.0, 0, 180], [P + 'coolbox_06a', 2.6, 0.32, 0, 180], [P + 'coolbox_01a', 2.45, 0.32, 0.565, 184], [P + 'baits_02a', 2.6, 0.02, 1.65, 180], [P + 'fishing_bucket_01a', 3.45, 0.3, 0, 0], [P + 'fishing_bucket_01a', 3.45, 0.68, 0, 60]], 3.75, 0.9, 2.25)
    cold = piece([[P + 'chiller_retail_05a', 1.01 + 2.02 * k, 0.03, 0, 180] for k in range(3)], 6.08, 0.8, 2.3)
    ice = piece([[P + 'ice_dispenser_01a', 0.45, 0.5, 0, 180]], 0.95, 1.0, 1.85)
    along(shops, hall, [ice], rng, door=outer_door(hall.room))
    along(shops, hall, [cold, bait, RODS, shelf(rng, ('fishing_tacklebox_01a', 'fishing_box_tackle_01a', 'coolbox_03a'), [[P + 'baits_02a', 1.07, 0.02, 1.65, 180]])], rng)
    islands(hall, rng, [COOLERS, TRAPS], 1)
    aisles.stock(shops, home, hall, rng, 'baitmart', 22.0)
    from_real(shops, home, hall, rng, ceiling, 300, 420, 'hair|jewel|tv_|guitar|gun|ammo|rifle|cloth|gmt_|liquor|spirit|wine', of=('cnv', 'gas'))
    decorate(hall, rng, ['2d_poster_bait_01a', 'nautical_map_01a', 'nautical_map_02a', 'poster_coastguard_01c', 'poster_marine_02b', '2d_poster_softdrink_03a', '2d_poster_softdrink_06a'])


# --- who builds the houses here ----------------------------------------------------------------------------------------

def contractor(shops, home, spaces, rng, ceiling):
    """In front one talks over the plans and chooses doors and paint; behind that is the store with cement, blocks and plasterboard."""
    from . import row
    hall, yard = spaces['shop'], spaces.get('repair')
    lanes(hall)
    shops.lights(hall, 'tube')
    row.builder(shops, home, hall, yard or hall, rng, ceiling)
    doors = piece([[M + 'door_stack_01a', 0.62, 0.02, 0, 0], [M + 'poster_construction_01a', 1.75, 0.02, 1.7, 180], [P + 'paint_tin_01a', 1.5, 0.25, 0, 0], [P + 'paint_tin_01b', 1.85, 0.27, 0, 30], [P + 'paint_tin_01a', 1.66, 0.25, 0.0, 0]][:4], 2.2, 0.6, 2.25)
    jokes = piece([[P + 'cutout_male_jackhammer_01a', 0.45, 0.02, 0, 0]], 0.95, 0.5, 1.9)
    # Kitchens and bathrooms to choose from.
    wet = [piece([[M + 'mat_bathroom_large_01a', 1.0, 0.5, 0.01, 180], [M + bath, 1.0, 0.03, 0, 180], [M + sink, 2.5, 0.03, 0, 180], ['mint_am_mirror_wall_06a', 2.5, 0.02, 1.6, 180], [M + toilet, 3.4, 0.03, 0, 180]], 3.8, 1.2, 2.2)
           for bath, sink, toilet in (('bath_01a', 'sink_unit_01a', 'toilet_01a'), ('bath_01b', 'sink_unit_04a', 'toilet_01c'))]
    kitchens = [piece([[M + unit, 1.05, 0.03, 0, 180], [P + cooker, 2.5, 0.03, 0, 180], [P + fridge, 3.4, 0.03, 0, 180]], 3.95, 1.0, 2.25) for unit, cooker, fridge in (('office_kitchen_02a', 'cooker_01a', 'fridge_01b'), ('office_kitchen_05a', 'cooker_01b', 'fridge_01d'))]
    along(shops, hall, [kitchens[0], wet[0], kitchens[1], wet[1], jokes, doors], rng)
    blocks_, cement = [[P + 'cement_blocks_02a', 0, 0, 0, 0]], [[P + 'cement_bags_01b', 0, 0, 0, 0]]
    paint = [[P + 'shelf_book_01a', 0, 0.02 * (1 - 2 * k), 0, 180 * (1 - k)] for k in range(2)] + [[P + 'paint_tin_0' + rng.choice(('1a', '1b', '2a', '3a')), -0.36 + 0.24 * k, y, 0.92, 40 * k] for k in range(4) for y in (-0.22, 0.22)]
    table = [[P + 'table_dining_10a', 0, 0, 0, 0], [P + 'book_architecture_01a', -0.15, 0.1, 0.752, 20], [P + 'book_architecture_stack_01a', 0.24, -0.15, 0.752, 70], [P + 'chair_waiting_01a', -0.95, 0, 0, 90], [P + 'chair_waiting_01a', 0.95, 0, 0, 270]]
    islands(hall, rng, [(paint, 1.3, 1.0), (cement, 1.4, 1.5), (table, 2.6, 1.3), ([[P + 'cement_blocks_03a', 0, 0, 0, 0]], 1.5, 1.5), ([[P + 'drywall_stack_01a', 0, 0, 0, 0]], 1.6, 3.5)], 7)
    from_real(shops, home, hall, rng, ceiling, 160, 60, 'guitar|tv_|jewel|gun|music|speaker|amp_|cloth|luggage|game|dvd|rifle|bike|gmt_|fish', of=('pwn',))
    decorate(hall, rng, ['poster_construction_01a', 'poster_construction_02a', '2d_poster_workplace_01a', '2d_poster_workplace_01d', 'nautical_map_02a'], 2.4)
    if yard:
        shops.lights(yard, 'tube')
        lumber = piece([[P + 'lumber_storage_01a', 1.55, 0.05, 0, 180]], 3.1, 0.8, 2.95) if ceiling > 3 else piece([[P + 'wood_planks_01a', 0.42, 0.05, 0, 180], [P + 'wood_planks_02a', 1.1, 0.05, 0, 180], [P + 'wood_planks_01a', 1.8, 0.05, 0, 180]], 2.3, 0.6, 2.4)
        tools = piece([[P + 'compressor_01a', 0.85, 0.35, 0, 0], [P + 'cement_mixer_01a', 2.3, 0.95, 0, 0], [P + 'compressor_03a', 3.05, 0.3, 0, 0]], 3.4, 1.3, 1.5)
        along(shops, yard, [lumber, tools, doors], rng)
        islands(yard, rng, [([[P + 'drywall_stack_01a', 0, 0, 0, 0]], 1.5, 3.4), (cement, 1.4, 1.5), (blocks_, 1.4, 1.5), ([[P + 'cement_bags_01a', 0, 0, 0, 0]], 1.4, 1.5), ([[P + 'scaffold_wood_a_01a', 0, 0, 0, 0]], 1.5, 1.5)], 6)
        decorate(yard, rng, ['poster_construction_01a', 'poster_construction_02a', '2d_poster_workplace_01a', '2d_poster_workplace_01c'], 3.0)


ROOMS = ('shop', 'repair', 'store', 'office', 'bath')
SHED = {'papers': {'repair': 1}, 'more_floors': {'repair': 'garage'}}
PICTURES = {
    'ribs': ['2d_poster_scenic_01a', '2d_poster_scenic_05a', '2d_poster_sport_01a', '2d_poster_sport_05a', '2d_calendar_vehicle_01a', 'painting_low_02b', '2d_poster_movie_retro_03a'],
    'office': ['wall_art_m_01a', 'wall_art_m_01v', 'art_canvas_02a', 'art_canvas_04a', 'art_canvas_05b', 'painting_low_06a'],
    'pizza': ['2d_poster_movie_retro_01a', '2d_poster_movie_retro_02a', '2d_poster_movie_retro_03a', '2d_poster_scenic_01a', '2d_poster_scenic_03a', '2d_poster_scenic_05a', '2d_poster_sport_01a', '2d_poster_sport_03a', 'painting_low_02b', 'painting_low_03c', '2d_poster_softdrink_02a', '2d_poster_softdrink_05a'],
    'pawn': ['2d_poster_game_retro_01a', '2d_poster_game_retro_02b', '2d_poster_game_retro_04a', '2d_poster_jewelry_03a', '2d_poster_jewelry_04b', '2d_poster_movie_retro_02a', '2d_poster_sport_02a', '2d_poster_military_01a', 'sign_pawn_10a', 'sign_pawn_05a'],
    'coffee': ['art_canvas_02a', 'art_canvas_02c', 'art_canvas_03b', 'art_canvas_04a', 'art_canvas_04c', 'art_canvas_05b', 'art_canvas_05c', 'painting_low_06a', 'painting_low_06d'],
    'motors': ['poster_gas_xero_01a', 'poster_gas_xero_01b', 'poster_gas_xero_01c', '2d_poster_workplace_01a', '2d_poster_workplace_01c', '2d_calendar_vehicle_01a', 'poster_construction_01a', '2d_poster_sport_04a', '2d_poster_sport_05a', 'nautical_map_01a', 'poster_coastguard_01c'],
    'lodge': ['nautical_map_01a', 'nautical_map_02a', 'chart_diving_01a', 'poster_diving_01a', '2d_poster_scenic_01a', '2d_poster_scenic_02a', '2d_poster_scenic_04a', 'art_canvas_03a', 'art_canvas_05a', 'painting_low_01a', 'painting_low_02d'],
}
KINDS = {
    'pawnbroker': {'name': 'pawn shop', 'from': ('pwn',), 'floors': ('tiles',), 'paints': (18,), 'back': ('pwn', 'cnv'), 'made': pawnbroker, 'lamp': None, 'rooms': ROOMS, **SHED},
    'ribs': {'name': 'smokehouse', 'from': ('ffd', 'del'), 'floors': ('walnut',), 'paints': (22,), 'back': ('ffd', 'del'), 'made': ribs, 'lamp': None, 'kitchen': True, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'pizzeria': {'name': 'pizzeria', 'from': ('ffd', 'del'), 'floors': ('ceramic',), 'paints': (22,), 'back': ('ffd', 'del'), 'made': pizzeria, 'lamp': None, 'kitchen': True, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'coffee': {'name': 'coffee house', 'from': ('del',), 'floors': ('wood',), 'paints': (39,), 'back': ('del', 'cnv'), 'made': cafe, 'lamp': None, 'kitchen': True, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'paddler': {'name': 'canoes and kayaks', 'from': ('gun',), 'floors': ('wood',), 'paints': (25,), 'back': ('gas', 'cnv'), 'made': paddler, 'lamp': None, 'rooms': ROOMS, **SHED},
    'propane': {'name': 'propane', 'from': ('elc',), 'floors': ('concrete',), 'paints': (6,), 'back': ('gas', 'cnv'), 'made': propane, 'lamp': None, 'no_stock': FOOD, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'engines': {'name': 'motors', 'from': ('elc',), 'floors': ('concrete',), 'paints': (14,), 'back': ('gas', 'cnv'), 'made': engines, 'lamp': None, 'no_stock': FOOD, 'rooms': ('shop', 'repair', 'office', 'bath'), **SHED},
    'lodge': {'name': 'guest house', 'from': ('clt',), 'floors': ('cherry',), 'paints': ('panels',), 'back': ('cnv',), 'made': lodge, 'lamp': None, 'rooms': ('shop', 'hall', *GUESTS, 'bath', 'bath2'),
              'papers': {'hall': 'panels', 'guest': 'boards', 'guest2': 'panels', 'guest3': 'boards'}, 'more_floors': {'hall': 'cherry', 'guest': 'cherry', 'guest2': 'cherry', 'guest3': 'cherry'}},
    'gym': {'name': 'gym', 'from': ('elc',), 'floors': ('garage',), 'paints': (1,), 'back': ('off', 'cnv'), 'made': gym, 'lamp': None, 'no_stock': FOOD, 'rooms': ('shop', 'repair', 'office', 'bath'), **SHED},
    'baitmart': {'name': 'bait and groceries', 'from': ('gun',), 'floors': ('ceramic',), 'paints': (14,), 'back': ('gas', 'cnv'), 'made': baitmart, 'lamp': None, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
    'contractor': {'name': "builder's yard", 'from': ('off',), 'floors': ('ceramic',), 'paints': (1,), 'back': ('off', 'cnv'), 'made': contractor, 'lamp': None, 'no_stock': FOOD, 'rooms': ('shop', 'repair', 'office', 'bath'), **SHED},
}
