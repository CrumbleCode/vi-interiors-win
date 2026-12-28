"""Small shops side by side in one building, each with a street door of its own: a builder, a dry cleaner, an insurance agent and a locksmith.

They are one interior, with whole walls between them: nobody walks from one to another inside.
"""
import re

from . import areas, blocks, furnish as homes, plans
from .special import M, P, along, free_middle, piece

FRONT = 0.6                                              # of the depth is where the customers come
WASHROOM = 1.7                                           # metres across
# For each unit: its front, what is behind that, and its toilet if it is wide enough for one.
UNITS = {'builder': ('shop', 'store', 'bath'), 'cleaner': ('cleaners', 'pressing', None), 'insurance': ('insurance', 'archive', None), 'locksmith': ('locksmith', 'workshop', 'bath2')}
plans.KINDS.update({name: plans.Kind(0.15, 12, 2.8, 3.2, 0, False) for name in ('cleaners', 'insurance', 'locksmith', 'pressing', 'archive', 'workshop')})


def plan(units):
    """What makes the plan of a row, in place of plans.best_plan. units: the names in UNITS, from the low end of the wall with the doors to the high end."""
    def made(box, rng):
        side = max(plans.OPPOSITE, key=lambda s: sum(d.side == s for d in box.doors))
        doors = sorted((d for d in box.doors if d.side == side), key=lambda d: d.middle)
        if len(doors) != len(units) or len(doors) != len(box.doors):
            return None
        across = 'y' if side in ('south', 'north') else 'x'                 # the way the walls between the units go
        low, high, near, far = (box.x0, box.x1, box.y0, box.y1) if across == 'y' else (box.y0, box.y1, box.x0, box.x1)
        whole, half = (box.x0, box.x1, box.y0, box.y1), plans.THICK / 2
        party = [plans.clear_of_openings(box, across, (a.end + b.start) / 2, whole) for a, b in zip(doors, doors[1:])]
        if None in party:
            return None
        walls, rooms, links = [(across, near, far, at, []) for at in party], {}, []
        ends = [low, *(v for at in party for v in (at - half, at + half)), high]
        turned = side in ('north', 'east')               # the street is at the high end of the depth
        back = far - FRONT * (far - near) if turned else near + FRONT * (far - near)
        other = 'x' if across == 'y' else 'y'

        def room(name, a, b, c, d):
            rooms[name] = plans.Room(name, a, b, c, d) if across == 'y' else plans.Room(name, c, d, a, b)
        for unit, start, end in zip(units, ends[::2], ends[1::2]):
            front, behind, toilet = UNITS[unit]
            deep, rear = ((back + half, far), (near, back - half)) if turned else ((near, back - half), (back + half, far))
            room(front, start, end, *deep)
            split = end
            if toilet and end - start > 5:               # in the corner by the outside wall, not by the neighbours
                first = start == low
                at = start + WASHROOM + half if first else end - WASHROOM - half
                room(toilet, *((start, at - half) if first else (at + half, end)), *rear)
                room(behind, *((at + half, end) if first else (start, at - half)), *rear)
                walls.append((across, *rear, at, [rear[1] - 1.0 if turned else rear[0] + 1.0]))
                links.append((behind, toilet))
                split = (at + end) / 2 if first else (start + at) / 2
                middle = max(min(split, end - 0.8), start + 0.8)
            else:
                room(behind, start, end, *rear)
                middle = end - 0.8 if rng.random() < 0.5 else start + 0.8
            walls.append((other, start, end, back, [middle]))
            links.append((front, behind))
        for name, one in rooms.items():
            one.doors, one.windows = plans.openings_in(one, box.doors, box), plans.openings_in(one, box.windows, box)
        for name, inner in links:
            at_side, start, end = plans.shared(rooms[name], rooms[inner])
            middle = next(m for way, a, b, at, middles in walls for m in middles if start < m < end and way == ('y' if at_side in ('east', 'west') else 'x')
                          and abs(at - rooms[name].wall(at_side)) < 0.2)
            rooms[name].doors.append(plans.Opening(at_side, middle - plans.DOOR / 2, middle + plans.DOOR / 2))
            rooms[inner].doors.append(plans.Opening(plans.OPPOSITE[at_side], middle - plans.DOOR / 2, middle + plans.DOOR / 2))
        return plans.Plan(rooms, walls, 0, links)
    return made


# What a shop with food keeps in its store room, and these do not.
FOOD = re.compile(r'fridge|chiller|freezer|coldstorage|water_raine|soda|beer|liquor|wine_|lavazas|patriot|pisswasser|milk|dairy|grocery|food|citrus|fruit|snack|crisps|cereal|ecola|sprunk|bread|egg_|juice')


def shelf(goods, rng, wide=2.15, tops=(0.92,)):
    """Two low bookcases with something on top."""
    x, things = 0.2, [[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180]]
    while x < wide - 0.2:
        model, size = rng.choice(goods)
        things.append([P + model, x + size / 2, 0.22, tops[0], 180 + rng.uniform(-15, 15)])
        x += size + rng.uniform(0.04, 0.2)
    return piece(things, wide, 0.5, 1.6)


def desks(shops, home, space, rng, ceiling, visitors=2):
    """One to sit at with customers, as those of the game's own offices are."""
    real = blocks.desks(home.lists)
    for away, chairs in (0.55, visitors), (0.35, visitors), (0.0, 1), (0.0, 0):               # a narrow shop has room for one chair, or for none
        if shops.counter(space, [(home.main, shops.desk(one, rng, away, chairs)) for one in rng.sample(real, min(24, len(real)))], rng, home.main, ceiling, 0.6):
            return
    space.lacks['a desk'] = 25


def builder(shops, home, front, back, rng, ceiling):
    """Plans, hard hats, wood and paint to choose from."""
    desks(shops, home, front, rng, ceiling)
    choose = shelf((('paint_tin_01a', 0.3), ('paint_tin_01b', 0.3), ('paint_tin_02a', 0.2), ('hardhat_01a', 0.22), ('book_architecture_stack_01a', 0.3), ('book_architecture_01a', 0.27)), rng)
    wood = piece([[P + 'wood_planks_01a', 0.42, 0.05, 0, 180], [P + 'wood_planks_02a', 1.1, 0.05, 0, 180], [P + 'toolbox_05a', 2.1, 0.48, 0, 180], [M + 'calendar_construction_01c', 2.1, 0.02, 1.95, 180]], 2.85, 0.95, 2.9)
    hats = piece([[P + 'table_console_05a', 0.85, 0.35, 0, 180], [P + 'hardhat_01a', 0.3, 0.35, 0.8, 170], [P + 'hardhat_01a', 0.62, 0.33, 0.8, 200], [P + 'toolbox_01a', 1.15, 0.33, 0.8, 180], [P + 'book_architecture_01a', 1.5, 0.32, 0.8, 195],
                  [M + 'poster_office_01a', 0.85, 0.03, 1.7, 180]], 1.75, 0.6, 2.2)
    wait = piece([[P + 'chair_waiting_01a', 0.35 + 0.66 * k, 0.4, 0, 180] for k in range(3)] + [[M + 'frame_certificate_01b', 0.7, 0.02, 1.7, 180], [M + 'frame_certificate_01b', 1.25, 0.02, 1.7, 180]], 2.05, 0.8, 1.9)
    board = piece([[P + 'whiteboard_01a', 1.05, 0.03, 0.1, 180], ['veg_pot_corn_int_02', 2.5, 0.45, 0, 0]], 2.95, 0.9, 2.4)
    rolls = piece([[P + 'insulation_roll_01a', 0.35, 0.36, 0, 0], [P + 'insulation_roll_01a', 1.0, 0.36, 0, 40], [P + 'insulation_roll_01a', 1.65, 0.36, 0, 80]], 2.0, 0.72, 1.3)
    along(shops, front, [choose, wood, board, hats, wait, shelf((('paint_tin_02a', 0.2), ('paint_tin_03a', 0.17), ('paint_tin_03b', 0.17), ('paint_tin_02b', 0.2), ('book_architecture_01a', 0.27)), rng), rolls], rng)
    # What is to be built, on a table to stand round.
    plans_on = [[P + 'table_dining_10a', 0, 0, 0, 0], [P + 'book_architecture_01a', -0.2, 0.12, 0.752, 12], [P + 'book_architecture_stack_01a', 0.24, 0.2, 0.752, -20], [P + 'hardhat_01a', 0.22, -0.22, 0.752, 30], [P + 'clutter_desk_06a', -0.12, -0.2, 0.752, 5]]
    free_middle(front, plans_on, 1.9, 1.9, (0.55, 0.6))
    if front.room.area > 45:                             # samples: wood on a pallet, rolls and tins
        from . import water
        tins = [[P + 'pallet_01a', 0, 0, 0, 0], *[[P + rng.choice(('paint_tin_01a', 'paint_tin_01b')), x, y, 0.15 + 0.32 * k, rng.uniform(0, 360)] for x in (-0.35, 0, 0.35) for y in (-0.45, -0.1, 0.25) for k in range(rng.randrange(1, 3))]]
        rolls_on = [[P + 'pallet_01a', 0, 0, 0, 0], *[[P + 'insulation_roll_01a', 0, y, 0.15, rng.uniform(0, 360)] for y in (-0.34, 0.34)]]
        water.islands(front, rng, [(tins, 1.3, 1.5), (rolls_on, 1.3, 1.5)], 3)
    bench = piece([[P + 'workbench_wood_02a', 0.9, 0.42, 0, 180], [P + 'tool_pegboard_01a', 0.9, 0.02, 1.7, 180], [P + 'tool_drill_01a', 0.5, 0.4, 0.9, 200], [P + 'toolbox_02a', 1.2, 0.35, 0.9, 180]], 2.8, 0.85, 2.55)
    cones = piece([[P + 'roadcone_01a', 0.25, 0.3, 0, 0], [P + 'roadcone_01b', 0.7, 0.32, 0, 20], [P + 'paint_tin_01a', 1.15, 0.25, 0, 0], [P + 'paint_tin_01b', 1.48, 0.27, 0, 40], [P + 'paint_tin_01a', 1.3, 0.25, 0.32, 80]], 1.75, 0.6, 1.2)
    along(shops, back, [bench, cones, wood], rng)


PRESSED = ('jacket_blazer_m_hang_01a', 'jacket_blazer_m_hang_01b', 'jacket_blazer_f_hang_01a', 'shirt_office_m_hang_01a', 'shirt_office_m_hang_01b', 'shirt_office_f_hang_01a', 'shirt_blouse_f_hang_01a', 'dress_cocktail_f_hang_01a', 'dress_cocktail_f_hang_01b',
           'dress_mini_f_hang_01a', 'skirt_maxi_f_hang_01a')


def rail(rng):
    """A rail full of what is ready: jackets, shirts and dresses, side by side on their hangers."""
    things, x = [[P + 'rack_clothes_01a', 0.8, 0.42, 0, 180]], 0.2
    while x < 1.42:
        model = rng.choice(PRESSED)
        for _ in range(rng.randrange(1, 4)):
            if x < 1.42:
                things.append(['gmt_' + model, round(x, 3), 0.42, 1.385, 90 + rng.uniform(-5, 5)])
                x += rng.uniform(0.085, 0.13)
    return things


def cleaner(shops, home, front, back, rng, ceiling):
    """A counter to hand it over at, rails with what is ready, and behind that the machines."""
    till = piece([[M + 'countertop_laundry_01a', 0.95, 0.04, 0, 180], [P + 'till_01b', 0.75, 0.3, 1.13, 180], [M + 'wall_signs_laundry_01a', 1.0, 0.02, 2.0, 180]], 1.8, 0.65, 2.4)
    rails = [piece([*rail(rng), [M + 'wall_signs_laundry_02a', 0.8, 0.02, 1.95, 180]], 1.6, 0.85, 2.4), piece(rail(rng), 1.6, 0.85, 1.5), piece(rail(rng), 1.6, 0.85, 1.5)]
    bags = piece([[P + 'laundry_bag_01a', 0.42, 0.32, 0, 180], [P + 'laundrybasket_01a', 1.1, 0.28, 0, 0], [P + 'laundrybasket_02a', 1.62, 0.27, 0, 30]], 1.9, 0.65, 1.1)
    wait = piece([[P + 'chair_waiting_01a', 0.35, 0.4, 0, 180], [P + 'chair_waiting_01a', 1.0, 0.4, 0, 180]], 1.35, 0.8, 1.2)
    if till in along(shops, front, [till, *rails, bags, wait], rng):
        front.lacks['counter'] = 25
    dry = piece([[P + 'dryer_ind_01a', 0.36 + 0.7 * k, 0.05, 0, 180] for k in range(4)] + [[P + 'laundrybasket_03a', 0.5, 0.35, 1.07, 10], [P + 'laundrybasket_03b', 1.9, 0.35, 1.07, 70]], 2.85, 0.8, 1.8)
    wash = piece([[P + 'washing_machine_02a', 0.37 + 0.7 * k, 0.06, 0, 180] for k in range(3)], 2.15, 0.85, 1.2)
    press = piece([[P + 'iron_board_01a', 0.25, 0.08, 0, 180], [P + 'laundry_pole_01a', 1.1, 0.12, 0.09, 180], [P + 'laundry_cart_01a', 2.15, 0.7, 0, 0]], 2.7, 1.4, 2.1)
    along(shops, back, [dry, wash, press, piece(rail(rng), 1.6, 0.85, 1.5)], rng)


def insurance(shops, home, front, back, rng, ceiling):
    """A desk, leaflets, certificates, and behind that the files."""
    desks(shops, home, front, rng, ceiling)
    files = piece([[P + 'cabinet_filing_04a', 0.28 + 0.52 * k, 0.03, 0, 180] for k in range(3)] + [[P + 'globe_01a', 0.55, 0.3, 1.32, 200], [P + 'box_filing_01a', 1.3, 0.3, 1.32, 180]], 1.65, 0.7, 1.9)
    leaflets = piece([[P + 'leaflets_tourism_01b', 0.45, 0.28, 0, 180], ['veg_pot_bamboo_int_02', 1.25, 0.4, 0, 0], [M + 'poster_office_01a', 0.75, 0.03, 1.8, 180]], 1.65, 0.75, 2.3)
    wait = piece([[P + 'chair_waiting_01a', 0.35 + 0.66 * k, 0.4, 0, 180] for k in range(2)] + [[M + 'frame_certificate_01b', x, 0.02, z, 180] for x, z in ((0.3, 1.7), (0.75, 1.7), (1.2, 1.7), (0.52, 2.05), (0.98, 2.05))], 1.45, 0.8, 2.25)
    along(shops, front, [files, leaflets, wait], rng)
    store = [(s.name, w) for s, r in shops.rooms_for(home.lists, ('off', 'cnv', 'gas'), shops.OFFICE.search) for w in r.walls]
    shops.fill_walls(back, shops.only(store, {'never': shops.SOLD}), rng, home.main, ceiling, 0.9, len(home.items) + 60)


def locksmith(shops, home, front, back, rng, ceiling):
    """Keys in rows, safes to buy, and a workshop to cut them."""
    if not shops.counter(front, [(shop.name, one) for shop, room in home.sale for one in room.counters], rng, home.main, ceiling):
        front.lacks['counter'] = 25
    keys = piece([[M + 'key_holder_01a', 0.25 + 0.42 * k, 0.02, z, 180] for k in range(4) for z in (1.35, 1.85)] + [[P + 'table_console_05a', 0.85, 0.35, 0, 180],
                  *[[P + 'padlock_01a', 0.5 + 0.14 * k, 0.4, 0.85, 180] for k in range(6)], [P + 'display_keyring_01a', 2.05, 0.38, 0, 180]], 2.45, 0.72, 2.1)
    safes = piece([[P + 'rob_safe_medium_keypad_01a', 0.3, 0.3, 0, 180], [P + 'rob_safe_medium_keylock_01a', 0.85, 0.3, 0, 180], [P + 'rob_safe_large_keypad_01a', 1.55, 0.4, 0, 180], [P + 'rob_safe_small_keypad_01a', 0.3, 0.08, 0.6, 180],
                   [P + 'rob_safe_small_keylock_01a', 0.85, 0.08, 0.6, 180], [M + 'clutter_keys_01a', 0.55, 0.02, 1.7, 180]], 2.0, 0.85, 2.0)
    boxes = shelf((('rob_lockbox_01a', 0.45), ('rob_lockbox_02a', 0.37), ('rob_lockbox_03a', 0.37), ('rob_lockbox_01b', 0.37)), rng)
    along(shops, front, [keys, safes, boxes], rng)
    more = piece([[M + 'pegboard_01a', 1.02, 0.02, 1.6, 180], *[[P + 'padlock_01a', 0.2 + 0.14 * k, 0.05, z, 180] for k in range(12) for z in (1.35, 1.6, 1.85)], [P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.55, 0.02, 0, 180],
                  *[[P + 'rob_lockbox_0%s' % one, 0.25 + 0.42 * k, 0.22, 0.92, 180] for k, one in enumerate(('2a', '3b', '1b', '3a', '2a'))]], 2.1, 0.5, 2.2)
    rings = piece([[P + 'display_keyring_01a', 0.36, 0.36, 0, 180], [P + 'display_keyring_01a', 1.1, 0.36, 0, 180]], 1.5, 0.7, 1.6)
    wait = piece([[P + 'chair_waiting_01a', 0.35, 0.4, 0, 180], [P + 'chair_waiting_01a', 1.0, 0.4, 0, 180], ['veg_pot_bamboo_int_02', 1.7, 0.4, 0, 0], [M + 'frame_certificate_01b', 0.68, 0.02, 1.7, 180]], 2.05, 0.8, 2.1)
    along(shops, front, [more, rings, wait], rng)
    # The large ones stand back to back, to walk round and look at.
    big = [[P + model, x, y, 0, 180 if y > 0 else 0] for x in (-0.85, 0.0, 0.85) for y, model in ((-0.45, 'rob_safe_large_keypad_01a'), (0.45, 'rob_safe_reinforced_large_01a'))]
    free_middle(front, big, 2.6, 1.9, (0.45, 0.6)) or free_middle(front, [[m, -y, x, z, t + 90] for m, x, y, z, t in big], 1.9, 2.6, (0.45, 0.6))
    if front.room.area > 45:                             # a table with locks and boxes to try, stands with rings, and the middle sizes
        from . import water
        table = [[P + 'table_dining_10a', 0, 0, 0, 0], *[[P + 'rob_lockbox_0%s' % one, x, 0.18, 0.752, 180 + rng.uniform(-8, 8)] for one, x in (('1a', -0.22), ('3a', 0.22))], *[[P + 'padlock_01a', -0.28 + 0.14 * k, -0.2, 0.752, rng.uniform(0, 360)] for k in range(5)]]
        medium = [[P + 'rob_safe_medium_%s_01a' % kind, x, y, 0, 180 if y > 0 else 0] for kind, x in (('keypad', -0.3), ('keylock', 0.3)) for y in (-0.3, 0.3)]
        stands = [[P + 'display_keyring_01a', x, 0, 0, turn] for x, turn in ((-0.45, 90), (0.45, 270))]
        water.islands(front, rng, [(table, 1.7, 1.7), (medium, 1.4, 1.3), (stands, 1.7, 0.8), (medium, 1.4, 1.3)], 4)
    bench = piece([[P + 'workbench_metal_01a', 0.9, 0.42, 0, 180], [P + 'tool_pegboard_01a', 0.9, 0.02, 1.7, 180], [P + 'tool_bench_vice_01a', 0.3, 0.45, 0.9, 180], [P + 'tool_bench_grinder_01a', 0.85, 0.35, 0.9, 180],
                   [M + 'key_holder_01a', 2.5, 0.02, 1.2, 180], [P + 'tool_drillpress_01a', 2.2, 0.45, 0, 180]], 2.8, 0.9, 2.55)
    along(shops, back, [bench, safes], rng)
    store = [(s.name, w) for s, r in shops.rooms_for(home.lists, ('cnv', 'gas'), shops.STOCK.search) for w in r.walls]
    shops.fill_walls(back, shops.only(store, {'never': FOOD}, 0), rng, home.main, ceiling, 0.8, len(home.items) + 40)


def furnish(shops, home, spaces, rng, ceiling):
    for unit, make in (('builder', builder), ('cleaner', cleaner), ('insurance', insurance), ('locksmith', locksmith)):
        front, behind, toilet = UNITS[unit]
        if front not in spaces:
            continue
        shops.lights(spaces[front], 'panel')
        shops.lights(spaces[behind], 'tube' if unit != 'insurance' else 'panel')
        make(shops, home, spaces[front], spaces[behind], rng, ceiling)
        if toilet and toilet != 'bath' and toilet in spaces:
            spaces[toilet].lights()
            homes.bathing(spaces[toilet], home.look, tub=False)
        if unit != 'builder':
            areas.pictures(spaces[front], rng)
        for name in (front, behind):
            if not spaces[name].taken:
                spaces[name].lacks['furniture'] = 30


KINDS = {
    'row': {'name': 'row of small shops', 'from': ('clt', 'har', 'off'), 'floors': ('wood',), 'paints': (6,), 'back': ('cnv', 'gas'), 'made': furnish, 'lamp': None, 'no_stock': FOOD, 'rooms': (), 'plan': plan(('locksmith', 'insurance', 'cleaner', 'builder')),
            'papers': {'cleaners': 25, 'insurance': 7, 'locksmith': 43, 'pressing': 0, 'archive': 1, 'workshop': 14}, 'more_floors': {'cleaners': 'tiles', 'insurance': 'grey', 'locksmith': 'tiles', 'pressing': 'ceramic', 'archive': 'grey', 'workshop': 'ceramic'}},
}
