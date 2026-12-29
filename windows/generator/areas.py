"""What stands in the parts of a business besides its hall and store (zones.py): the corner with sofas, the games, the long tables, the kitchen, the bench where
things are mended, the way to the toilets. Each has its own light, so that one sees from the hall that it is another place.

    areas.furnish(shops, home, spaces, style, rng, ceiling)      does those that are there, and gives their names
"""
import re

from . import blocks, furnish as homes, plans
from .special import M, P, along, free_middle, middle, piece

POOL = [[P + 'pool_table_01a', 0, 0, 0, 0], [P + 'pool_chalk_01a', 0.68, 0.95, 0.80, 20]]          # as it is made its long way is y
HANGS = {'games': P + 'light_pendant_barn_01b', 'nook': P + 'light_pendant_drum_01a', 'party': P + 'light_pendant_bowl_01a'}


def lamps(space, model, apart):
    """Lamps that hang under the ceiling with their own height, as far apart as asked."""
    home, room = space.home, space.room
    top = home.box_of(model)[1][2]
    across, along_ = max(1, round(room.wide / apart)), max(1, round(room.deep / apart))
    for i in range(across):
        for k in range(along_):
            home.put(model, room.x0 + room.wide * (i + 0.5) / across, room.y0 + room.deep * (k + 0.5) / along_, home.ceiling - top - 0.005, 0)


CUE = 0.95                                               # metres round a pool table for who plays; the way to a door can go through that


def rect_of(x, y, wide, deep, more=0.0):
    return x - wide / 2 - more, x + wide / 2 + more, y - deep / 2 - more, y + deep / 2 + more


def pool(space, things, wide, deep):
    """A pool table as near to the middle as leaves room for a cue all round, with its own lamp over it. Whether there is room."""
    room, best = space.room, None
    for i in range(31):
        for k in range(31):
            x, y = room.x0 + room.wide * i / 30, room.y0 + room.deep * k / 30
            rect, around = rect_of(x, y, wide, deep), rect_of(x, y, wide, deep, CUE)
            if around[0] < room.x0 or around[1] > room.x1 or around[2] < room.y0 or around[3] > room.y1:
                continue
            if any(homes.meets(around, other) for other in space.taken) or any(homes.meets(rect, other) for other in space.clear):
                continue
            off = abs(i - 15) + abs(k - 15)
            if best is None or off < best[0]:
                best = off, x, y, around
    if best is None:
        return False
    _, x, y, _ = best
    middle(space, things, wide, deep, (x, y))
    space.taken[-1] = rect_of(x, y, wide, deep)          # one walks round it
    space.clear.append(rect_of(x, y, wide, deep, 0.6))
    lamp = P + 'light_pendant_pooltable_02a'
    low, high = space.home.box_of(lamp)
    hangs = space.home.ceiling - high[2] - 0.005
    if hangs + low[2] > 1.45:                            # else one hits it with the head
        space.home.put(lamp, x, y, hangs, 0 if wide > deep else 90)
    return True


def games(shops, space, kind, rng):
    room = space.room
    lamps(space, HANGS['games'], 2.3)
    drink, played = kind == 'bar', False
    if drink and min(room.wide, room.deep) >= 3.6:       # a cue needs room to be drawn back
        flat = room.wide >= room.deep
        table = POOL if not flat else [[m, -y, x, z, turn + 90] for m, x, y, z, turn in POOL]
        played = pool(space, table, *((2.95, 1.65) if flat else (1.65, 2.95)))
    machines = ['arcade_game_hunting_01a'] if drink else ['arcade_game_04a', 'arcade_game_hunting_01a', 'arcade_game_04a']       # the others have a note 'Out of order'
    back = [space.home.box_of(P + model)[1][1] for model in machines]                  # they do not all have it at 0
    row = piece([[P + model, 0.42 + 0.82 * k, 0.05 + max(0.0, back[k]), 0, 180] for k, model in enumerate(machines)], 0.05 + 0.82 * len(machines), 1.4 if not drink else 1.1, 1.9)
    music = piece([[P + 'jukebox_01a', 0.5, 0.42, 0, 180]], 1.0, 1.0, 1.7)
    darts = piece([[P + 'dartboard_01a', 0.6, 0.02, 1.73, 180]], 1.2, 0.3, 2.0)
    if not drink and room.area > 19:                     # and something to play together in the middle
        flat = room.wide >= room.deep
        pool(space, POOL if not flat else [[m, -y, x, z, turn + 90] for m, x, y, z, turn in POOL], *((2.95, 1.65) if flat else (1.65, 2.95)))
    along(shops, space, [row, music] + [darts] * drink, rng, high=2.1)
    if not drink:
        extra = piece([[P + 'arcade_game_hunting_01a', 0.5, 0.05 + max(0.0, space.home.box_of(P + 'arcade_game_hunting_01a')[1][1]), 0, 180]], 1.0, 1.2, 1.9)
        along(shops, space, [extra], rng, high=2.1)
        from . import trades
        trades.decorate(space, rng, trades.PICTURES['pizza'])
    if drink:
        smokes = piece([[P + 'vending_cigarettes_01a', 0.3, 0.05, 0, 180]], 0.6, 0.6, 1.65)
        stand = lambda: piece([[P + 'table_16a', 0.95, 0.62, 0, rng.uniform(-20, 20)], [P + 'chair_stool_16a', 0.24, 0.55, 0, 90 + rng.uniform(-15, 15)], [P + 'chair_stool_16a', 1.66, 0.6, 0, 270 + rng.uniform(-15, 15)],
                               [P + rng.choice(('beer_patriot_bottle_01a_open', 'beer_logger_can_01a_open')), 0.8, 0.5, 1.052, 0], [P + 'ashtray_01a', 1.05, 0.7, 1.052, 40]], 1.9, 1.15, 1.2)
        along(shops, space, [smokes] + [stand() for _ in range(1 if played else 1 + (room.area > 14))], rng, high=1.7)
        for sign in rng.sample(('sign_neon_pool_01a', 'sign_neon_logger_01a', 'sign_neon_barracho_02a', 'sign_neon_patriotbeer_01a'), 2):
            space.bare_wall([P + sign], 1.75, least=1.2)


def nook(shops, space, kind, rng):
    lamps(space, HANGS['nook'], 3.4)
    for k in range(1 + (space.room.area > 17)):
        along(shops, space, [piece([[P + 'sofa_24a_2s', 1.1, 0.10, 0, 180], [P + 'table_coffee_12a', 1.1, 1.62, 0, 0], [P + 'sofa_20a_1s', 2.75, 1.4, 0, 95]], 3.3, 2.1, 1.0)], rng)
    along(shops, space, [piece([[P + 'light_floor_lamp_01a', 0.3, 0.35, 0, 0]], 0.6, 0.6, 1.7), piece([[P + 'shelf_book_01a', 0.55, 0.04, 0, 180]], 1.1, 0.5, 1.2)], rng)


def party(shops, space, kind, rng):
    lamps(space, HANGS['party'], 3.0)
    long = [[P + 'table_dining_08a', 0, 0, 0, 0]] + [[P + 'chair_wood_09b', x, y, 0, turn + rng.uniform(-9, 9)] for x in (-1.0, 0, 1.0) for y, turn in ((0.78, 0), (-0.78, 180))]
    turned = [[m, -y, x, z, turn + 90] for m, x, y, z, turn in long]
    for near in ((0.3, 0.3), (0.7, 0.7), (0.5, 0.5)):
        free_middle(space, long, 3.4, 2.6, near) or free_middle(space, turned, 2.6, 3.4, near)
    pictures(space, rng, 'pizza')


def bench(shops, space, kind, rng):
    shops.lights(space, 'tube')
    along(shops, space, [piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'tool_pegboard_01a', 0.95, 0.03, 1.55, 180], [P + 'tool_bench_vice_01a', 0.4, 0.45, 0.9, 180]], 1.9, 0.95, 2.3),
                         piece([[M + 'bike_parts_shelf_01b', 0.52, 0.3, 0, 180]], 1.05, 0.6, 2.1)], rng)
    if space.room.area > 14:                             # a real one, and not a hall with one bench
        machines = piece([[P + 'tool_drillpress_01a', 0.4, 0.45, 0, 180], [P + 'tool_drawer_01a', 1.35, 0.42, 0, 180]], 2.0, 0.95, 1.9)
        air = piece([[P + 'compressor_01a', 0.95, 0.36, 0, 180]], 1.85, 0.75, 1.35)
        stock = piece([[P + 'shelf_storage_01a', 0.75, 0.36, 0, 180], [P + 'box_cardboard_05a', 1.85, 0.4, 0, 8], [P + 'jerrycan_01a', 2.4, 0.3, 0, 30]], 2.7, 0.8, 2.3)
        lockers = piece([[M + 'locker_01a', 0.95, 0.03, 0, 180]], 1.9, 0.6, 2.0)
        second = piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'tool_bench_grinder_01a', 0.35, 0.42, 0.9, 180], [P + 'toolbox_02a', 1.35, 0.45, 0.9, 170], [P + 'tool_pegboard_01a', 0.95, 0.03, 1.55, 180]], 1.9, 0.95, 2.3)
        parts = piece([[M + 'bike_parts_shelf_01a', 1.0, 0.42, 0, 180]], 2.0, 0.8, 2.35)
        along(shops, space, [second, machines, stock, air, parts, lockers][:2 + int(space.room.area / 8)], rng)
        for model, height in ((M + 'poster_map_02a', 1.6), (P + 'clock_wall_01a', 2.0)):
            try:
                space.bare_wall([model], height, least=1.2)
            except (KeyError, ValueError):               # of a game without it
                pass
    free_middle(space, [[P + 'tool_trolley_01a', 0, 0, 0, 180]], 0.9, 0.8, (0.8, 0.2))
    if space.room.area > 22:
        free_middle(space, [[P + 'table_metal_01a', 0, 0.38, 0, 0], [P + 'tool_drill_01a', 0.2, 0.1, 0.861, 40], [P + 'toolbox_02a', -0.45, 0.05, 0.861, 12]], 1.6, 1.0, (0.5, 0.6))


STANDS = re.compile(r'shelf_(metal|plastic|com|storage|book)|storage_shelf|rack_')
HANGS_THERE = re.compile(r'shelf_wall|bracket|poster|sign_|calendar|clock|hook|pegboard|notice|light|pipe|_fan_|extinguisher|whiteboard|sink|dispenser|picture|door|coldstorage|clothes|vacuum|ladder|cooler|desk')
LONG, LOW = (1.7, 4.2), 1.2                              # metres of a row; and how high it is at least
TOP = 1.7                                                # what stands on it higher than that would touch the ceiling


def pile(model, x0, x1, y0, y1, high):
    """Boxes as the game piles them, from the box round the model."""
    return blocks.Piece([(0.0, x1 - x0, [[P + model, -x0, -y0, 0, 0, 0, 0, 1]])], y1 - y0, high, 'made')


PILES = [pile('box_cardboard_pile_04a', -0.62, 0.66, -0.47, 0.48, 1.66), pile('box_cardboard_pile_02a', -0.73, 0.73, -0.35, 0.34, 0.87), pile('box_cardboard_pile_01a', -0.41, 0.38, -0.53, 0.47, 1.09),
         pile('box_cardboard_bighouse_stack_02a', -0.67, 0.67, -0.56, 0.54, 1.05)]                          # for a store room that has no space for racks


def back_to_back(options, rng, count):
    """Rows for the middle of a store room: two filled racks of the game's own, that stood against a wall, with their backs together. options: [(shop, piece)]."""
    runs, seen = [], set()
    for source, piece in options:
        for wide, left, first, last, _ in piece.runs:
            things = piece.things(first, last)
            if not LONG[0] <= wide <= LONG[1] or piece.deep > 0.85 or piece.high < LOW or any(HANGS_THERE.search(t[0]) for t in things) or sum(bool(STANDS.search(t[0])) for t in things) < 1:
                continue
            key = tuple(sorted(t[0] for t in things))
            if key not in seen and len(things) > 4:
                seen.add(key)
                runs.append((wide, piece, [[m, x - left, y, z, *q] for m, x, y, z, *q in things if z < TOP]))
    out = []
    runs.sort(key=lambda one: -one[0])
    while len(runs) > 1 and len(out) < count:
        wide, one, front = runs.pop(rng.randrange(min(4, len(runs))))
        other = min(runs, key=lambda run: abs(run[0] - wide))
        runs.remove(other)
        long_, depth = max(wide, other[0]), other[1].deep
        things = [[m, x, y + depth + 0.02, z, *q] for m, x, y, z, *q in front]                      # this one looks to the far side
        things += [[m, other[0] - x, depth - y, z, *(round(v, 6) for v in blocks.times((0, 0, 1, 0), q))] for m, x, y, z, *q in other[2]]
        out.append(blocks.Piece([(0.0, long_, things)], one.deep + depth + 0.02, min(max(one.high, other[1].high), 2.25), 'made'))
    return out


def racks(shops, space, options, rng, ceiling):
    """Fills the middle of a store room with rows of racks, with room to walk between. Gives how many."""
    rows = back_to_back(options, rng, 12)
    most = len(space.home.items) + int(5 * space.room.area)
    placed = shops.fill_middle(space, [('made', one) for one in rows], rng, 'made', ceiling, most) if min(space.room.wide, space.room.deep) > 4 else 0
    return placed or shops.fill_middle(space, [('made', one) for one in rng.sample(PILES, min(len(PILES), max(1, int(space.room.area / 9))))], rng, 'made', ceiling, most, 0.85)


def made_ready(space):
    """The tables in the middle of a kitchen."""
    # A steel table in the middle where the food is made ready, two in a large kitchen; the walls leave room for it.
    ready = [[M + 'kitchen_table_01a', 0, 0, 0, 0], [P + 'chopping_board_01a', -0.35, 0.05, 0.905, 8], [P + 'knife_block_01a', -0.65, 0.12, 0.905, 200], [P + 'food_tray_prep_01a', 0.18, 0, 0.905, 86], [P + 'plate_stack_01a', 0.6, 0.05, 0.905, 0]]
    tables = [near for near in (((0.3, 0.5), (0.7, 0.5)) if space.room.wide > space.room.deep else ((0.5, 0.3), (0.5, 0.7)))][:1 + (space.room.area > 24)]
    if min(space.room.wide, space.room.deep) > 3.1:
        flat = space.room.wide > space.room.deep
        for near in tables:
            things = [[m, -y, x, z, turn + 90] for m, x, y, z, turn in ready] if not flat else ready
            free_middle(space, things, *((1.95, 0.9) if flat else (0.9, 1.95)), near)


def cook(shops, space, kind, rng, style, ceiling):
    shops.lights(space, 'panel')
    home = space.home
    real = [(s.name, w) for s, r in shops.rooms_for(style['lists'], ('ffd', 'del'), lambda role: not shops.TOILET.search(role)) for w in r.walls]
    real = shops.only(real, {'goods': shops.KITCHENWARE, 'never': shops.WASHROOM}, 0.15)
    made_ready(space)
    shops.fill_walls(space, real, rng, '', ceiling, 1.05, len(home.items) + 90)


MEDICAL_SHELF, MEDICAL_BOARDS = M + 'shelf_medical_02a', (0.38, 0.67, 0.96, 1.25, 1.54, 1.83)
MEDICAL_BOXES = ('01a', '02a', '04a', '05a', '06a')


def medical_shelf(rng, full=0.7):
    """An open cabinet with boxes of what a clinic uses."""
    things = [[MEDICAL_SHELF, 1.05, 0.02, 0, 180]]
    for board in MEDICAL_BOARDS[:-1]:
        for k in range(4):
            if rng.random() < full:
                model = P + 'gloves_latex_01c' if rng.random() < 0.12 else P + 'box_cardboard_medical_' + rng.choice(MEDICAL_BOXES)
                things.append([model, round(0.3 + 0.5 * k + rng.uniform(-0.03, 0.03), 3), 0.23, board, 180 + rng.uniform(-6, 6)])
    return piece(things, 2.1, 0.5, 2.15)


def medical_store(shops, space, rng):
    """What a clinic keeps: cabinets full of boxes, carts, a stretcher."""
    deep = min(space.room.wide, space.room.deep)
    cart = piece([[P + 'cart_medical_03a', 0.5, 0.35, 0, 180], [P + 'defibrillator_02a', 1.3, 0.05, 0, 180]], 1.65, 0.72, 1.05)
    stretcher = piece([[P + 'gurney_01a', 1.05, 0.4, 0, 90], [M + '2d_poster_health_02a', 1.05, 0.02, 1.6, 180]], 2.1, 0.8, 1.9)
    crutches = piece([[P + 'wheelchair_folded_01a', 0.3, 0.1, 0, 0], [P + 'crutch_01a', 0.75, 0.08, 0, 176], [P + 'crutch_01a', 1.0, 0.08, 0, 184]], 1.2, 1.2, 1.3)
    boxes = piece([[P + 'box_cardboard_medical_04a', 0.3, 0.25, 0, 184], [P + 'box_cardboard_medical_02a', 0.28, 0.25, 0.25, 176], [P + 'box_cardboard_medical_05a', 0.75, 0.3, 0, 8], [P + 'bin_medical_01a', 1.25, 0.3, 0, 0]], 1.55, 0.6, 0.6)
    some = [medical_shelf(rng, 0.85), medical_shelf(rng, 0.7), cart, medical_shelf(rng, 0.8), *([stretcher] if deep > 2.1 else []), boxes, *([crutches] if deep > 2.4 else []), medical_shelf(rng, 0.6)]
    along(shops, space, some, rng)


def health(rng, count=3):
    """Posters in a row over a small table with leaflets."""
    wide = 0.52 * count + 0.2
    return piece([[M + '2d_poster_health_01' + one, 0.36 + 0.52 * k, 0.02, 1.6, 180] for k, one in enumerate('abc'[:count])], wide, 0.12, 2.0)


def exam(shops, space, kind, rng, second=False):
    """Where somebody is looked over: a table to lie on, a sink, a cabinet, and a chair for who came along."""
    shops.lights(space, 'panel')
    across = space.room.wide > space.room.deep
    table = [P + ('table_massage_01a' if kind == 'vet' else 'bed_medical_01b'), 0, 0, 0, 0]
    around = [table, [P + 'cart_medical_02a', -0.92, 0.85, 0, 90], [P + 'surgical_tray_01a', -0.92, 0.85, 1.035, 90]]
    turned = lambda things, turn: [[m, -y, x, z, t + 90] for m, x, y, z, t in things] if turn else things
    (x0, y0, _), (x1, y1, _) = space.home.box_of(table[0])
    wide, long = x1 - x0 + 0.1, y1 - y0 + 0.1
    if not free_middle(space, turned(around, across), 2.4, 2.4, stand=0.62) and not any(free_middle(space, turned([table], turn), *((long, wide) if turn else (wide, long)), stand=0.62) for turn in (across, not across)):
        space.lacks['table to be looked over on'] = 12
    poster = [M + '2d_calendar_animal_0%da' % (4 if second else 1), 0.4, 0.02, 1.6, 180] if kind == 'vet' else [M + 'wall_poster_medical_01' + ('b' if second else 'a'), 0.4, 0.02, 1.65, 180]
    along(shops, space, [piece([[M + 'sink_unit_medical_01a', 1.14, 0.02, 0, 180]], 1.7, 0.7, 2.25), piece([[M + 'storage_medical_01a', 0.57, 0.3, 0, 180]], 1.15, 0.6, 2.1),
                         piece([[P + 'chair_waiting_01a', 0.4, 0.45, 0, 180], poster], 0.8, 0.8, 2.0), piece([[P + 'bin_medical_01a', 0.3, 0.3, 0, 0]], 0.6, 0.6, 0.6),
                         medical_shelf(rng, 0.6), piece([[P + 'com_station_firstaid_01a', 0.3, 0.02, 1.2, 180], [P + 'cart_medical_03a', 0.95, 0.35, 0, 180]], 1.45, 0.72, 1.85), health(rng, 3), health(rng, 2)], rng)


def kennel(shops, space, kind, rng):
    """Animals that stay the night: cages in a row, two high, their food and a sink."""
    shops.lights(space, 'tube')
    row = lambda n: piece([[P + 'cage_pet_01a', 0.35 + 0.62 * k, 0.4, 0.42 * high, 180] for k in range(n) for high in range(3)], 0.1 + 0.62 * n, 0.8, 1.35)
    large = piece([[P + 'cage_animal_l_02a', 0.75, 0.55, 0, 90], [P + 'bed_animal_m_01a', 2.0, 0.5, 0, 0], [P + 'dog_bowl_01a', 1.75, 1.0, 0, 0]], 2.5, 1.15, 1.0)
    food = piece([[P + 'animal_feedbag_01a', 0.25, 0.25, 0, 0], [P + 'animal_feedbag_01a', 0.62, 0.27, 0, 15], [P + 'littertray_pet_01a', 1.15, 0.3, 0, 0]], 1.5, 0.6, 0.5)
    along(shops, space, [large, row(4), row(3), piece([[M + 'sink_unit_medical_01a', 1.14, 0.02, 0, 180]], 1.7, 0.7, 2.25), food, medical_shelf(rng, 0.5), row(4), row(3), health(rng, 2), row(2)], rng)


def desks(shops, space, kind, rng, style, most):
    """Real desks of the game's offices, along the walls and in what is left of the middle, and cabinets."""
    shops.lights(space, 'panel')
    real = rng.sample(blocks.desks(style['lists']), 16)
    along(shops, space, [shops.desk(real.pop(), rng, 0.4, 0) for _ in range(max(2, int(space.room.area / 9)))], rng)       # their backs to the wall
    shops.fill_middle(space, [('made', shops.desk(one, rng, visitors=0)) for one in real], rng, 'made', space.home.ceiling, len(space.home.items) + most)
    cabinet = piece([[P + 'cabinet_filing_01a', 0.3, 0.03, 0, 180], [P + 'cabinet_filing_03b', 0.85, 0.03, 0, 180]], 1.15, 0.7, 1.5)
    along(shops, space, [cabinet, piece([['veg_pot_snakeplant_int_01', 0.35, 0.35, 0, 0]], 0.7, 0.7, 1.9)], rng)


def meeting(shops, space, kind, rng):
    shops.lights(space, 'panel')
    long = [[P + 'table_dining_08a', 0, 0, 0, 0]] + [[P + 'chair_office_01a', x, y, 0, turn + rng.uniform(-20, 20)] for x in (-1.0, 0, 1.0) for y, turn in ((0.95, 0), (-0.95, 180))]
    long += [[P + 'cup_coffee_01a', 0.5, 0.2, 0.752, 40], [P + 'clutter_paper_01a', -0.6, -0.1, 0.752, 12]]
    turned = [[m, -y, x, z, turn + 90] for m, x, y, z, turn in long]
    free_middle(space, long, 3.4, 2.9) or free_middle(space, turned, 2.9, 3.4)
    along(shops, space, [piece([[P + 'whiteboard_01a', 1.05, 0.02, 0, 180]], 2.1, 0.2, 2.2), piece([['veg_pot_snakeplant_int_01', 0.35, 0.35, 0, 0]], 0.7, 0.7, 1.9)], rng)


def pictures(space, rng, of='office'):
    from . import trades
    trades.decorate(space, rng, trades.PICTURES[of], 2.6)


ON_THE_WAY = [M + 'picture_frame_18a', M + 'painting_low_02b', M + 'wall_art_m_01a', M + 'wall_art_m_01v', M + '2d_poster_scenic_02a']


def passage(space, kind, rng):
    """Pictures in a long hall, by turns on one side and on the other, away from its doors."""
    room = space.room
    long = max(room.wide, room.deep)
    if long < 3:
        return
    sides, pictures = (('south', 'north') if room.wide > room.deep else ('west', 'east')), rng.sample(ON_THE_WAY, len(ON_THE_WAY))
    for number in range(min(len(pictures), int(long / 2.2))):
        side = sides[number % 2]
        for middle in sorted((room.along(side)[0] + 0.5 + 0.1 * k for k in range(int((long - 1) / 0.1))), key=lambda at: abs(at - room.along(side)[0] - long * (number + 0.5) / int(long / 2.2))):
            if space.hang((pictures[number],), side, middle, 1.6):
                break


def furnish(shops, home, spaces, style, rng, ceiling):
    kind, done = style['shop'], []
    for name, space in spaces.items():
        if name in ('games', 'nook', 'party', 'bench'):
            globals()[name](shops, space, kind, rng)
        elif name in ('exam', 'exam2'):
            exam(shops, space, kind, rng, name == 'exam2')
        elif name == 'store' and kind == 'clinic':
            medical_store(shops, space, rng)
        elif name in ('kennel', 'meeting'):
            globals()[name](shops, space, kind, rng)
            if name == 'meeting':
                pictures(space, rng)
        elif name in ('desks', 'desks2'):
            desks(shops, space, kind, rng, style, int(5 * space.room.area))
            pictures(space, rng)
        elif name.startswith('annex'):
            from . import outdoors
            outdoors.window(shops, space, kind, rng, style)
        elif name == 'cook':
            cook(shops, space, kind, rng, style, ceiling)
        elif name == 'hall':
            shops.lights(space, 'spot')
            passage(space, kind, rng)
        elif name in ('gents', 'ladies'):
            space.lights()
            homes.bathing(space, style, tub=False)
        else:
            continue
        done.append(name)
    return done


def doors_of_toilets(home, plan):
    """A sign over the door of a toilet for guests. Gives how many hang."""
    count = 0
    for name in ('gents', 'ladies'):
        room = plan.rooms.get(name)
        for door in room.doors if room else ():
            x, y = plans.spot(room, door.side, door.middle)
            out = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0)}[door.side]
            turn = {'north': 180, 'south': 0, 'east': 90, 'west': 270}[door.side]
            out = [(plans.THICK + 0.01) * v for v in out]
            home.put(M + 'sign_toilet_02a', x + out[0], y + out[1], 2.2, turn)
            count += 1
    return count
