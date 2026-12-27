"""What is in a house that nobody looks after: a squat (state 3), and the mess of those who live in an untidy one (state 1 and 2)."""
import math
import random

P, R = 'prop_am_', 'prefab_am_rubbish_'
BEDS = [P + 'homeless_bed_01a', P + 'homeless_bed_02a', P + 'homeless_bed_03a', P + 'rub_mattress_01a', R + 'mattress_single_01', R + 'mattress_b_single_01', R + 'mattress_queen_01']
SOFAS = [P + 'rub_sofa_01a', P + 'rub_sofa_02a', P + 'rub_sofa_03a']
CHAIRS = [P + 'rub_chair_arm_01a', P + 'chair_camping_01a', P + 'rub_chair_plastic_01a']
CRATES = [P + 'crate_plastic_06a', P + 'crate_plastic_01a']
LARGE = {'living': ['rub_cardboard_02a', 'cart_shopping_01a', 'rub_shelves_01a', 'binbag_01a'], 'kitchen': ['binbag_01a', 'binbag_02a', 'rub_cardboard_01a'], 'bed': ['backpack_01a', 'binbag_07a', 'rub_cardboard_01a'],
         'bath': ['bucket_02a', 'binbag_06a'], 'hall': ['binbag_06a']}
# Flat things: one steps over them.
LITTER = [P + 'rub_litter_' + n for n in ('01a', '02b', '04a', '04b', '05a', '14a', '19a', '19b', '36b', '37b')] + [P + 'clothpile_02a', P + 'clothpile_02b', R + 'scrappile_d_03', R + 'scrappile_e_03']
TIDIER = [P + 'rub_litter_' + n for n in ('05a', '14a', '19a')] + [P + 'clothpile_02a', P + 'clothpile_02b']
BY_BED = [P + 'candles_05a', P + 'candle_04a', P + 'lantern_01a', P + 'candles_03a']
CANS = [P + 'beer_patriot_can_01a_open', P + 'beer_logger_can_01a_open', P + 'beer_piswasser_can_02a_open', P + 'beer_steamboat_can_01a_open', P + 'camping_stove_01a']
GRAFFITI = ['mint_decal_graffiti_03a', 'mint_decal_graffiti_01a', 'mint_decal_graffiti_02a']
MOST_LITTER = {1: 1, 2: 3, 3: 6}
HEAPS = [P + 'rub_cardboard_02a', P + 'rub_cardboard_01a', P + 'binbag_01a', P + 'binbag_02a', P + 'binbag_06a', P + 'binbag_07a', P + 'cart_shopping_01a', P + 'crate_plastic_01a', P + 'bucket_02a']


def amount(home):
    """How much lies about in this squat: some are almost bare, some are full. The same in all its rooms."""
    return random.Random('rubbish %s' % list(home.interior['origin'])).choice((0.5, 1.0, 1.0, 1.8, 2.6))


def heaps(space, much):
    """More of what is large, for a floor that is empty: along the walls, so that one can walk."""
    rng, models = space.rng, list(HEAPS)
    rng.shuffle(models)
    for model in models[:round(max(0, much - 0.7) * space.room.area / 7)]:
        space.add([model], 0.3, lambda side, middle, wide: rng.random())


def meets(a, b):
    return a[0] < b[1] and a[1] > b[0] and a[2] < b[3] and a[3] > b[2]


def low_of(space, model):
    return -space.home.box_of(model)[0][2]


def furnish(space, style, name):
    """All of a room of a squat. A kitchen or a bathroom keeps what the house had, and gets its rubbish after that: False."""
    kind = {'great': 'living', 'bed2': 'bed', 'bed3': 'bed', 'studio': 'bed', 'bath2': 'bath'}.get(name, name)
    if kind == 'bed':
        for _ in range(2 if space.room.area > 9 else 1):
            asleep(space)
        space.lacks.update({} if any(item['model'] in BEDS for item in space.home.items) else {'bed': 25})
    if kind == 'living':
        together(space, style)
        if space.room.area > 16:
            asleep(space)
    if kind in ('kitchen', 'bath'):
        return False
    rubbish(space, kind)
    if kind in ('living', 'bed', 'hall'):
        models = list(GRAFFITI)
        space.rng.shuffle(models)
        space.bare_wall(models, 1.45, count=1, least=2.4)
    return True


def rubbish(space, name):
    for model in LARGE.get(name.rstrip('2'), ()):
        if space.rng.random() < 0.75 * min(1.3, amount(space.home) + 0.2):
            space.add([P + model], 0.0)
    if name.rstrip('23') in ('living', 'bed'):
        heaps(space, amount(space.home))
    mess(space, 3)


def asleep(space):
    """A place to sleep on the floor, with a light and what was drunk beside it."""
    rng, models = space.rng, list(BEDS)
    rng.shuffle(models)
    there = [item['model'] for item in space.home.items]
    models.sort(key=there.count)
    made = space.add(models, 0.5)
    if not made:
        return False
    spot, side, middle = made
    wide, deep, _ = space.size(spot_model := space.home.items[-1]['model'])
    for n, things in enumerate((BY_BED, CANS)):
        model = rng.choice(things)
        way = 1 if n else -1
        put(space, model, *spot.at(way * (wide / 2 + 0.14) * (0.8 if wide > deep else 1), (deep / 2 + 0.15) if wide > deep else rng.uniform(-0.7, 0.2)), rng.uniform(0, 360))
    return True


def together(space, style):
    """An old sofa before a crate with candles on it, and a chair that was found on the street."""
    rng = space.rng
    sofas, chairs = list(SOFAS), list(CHAIRS)
    rng.shuffle(sofas), rng.shuffle(chairs)
    made = space.add(sofas, 1.4)
    if made:
        spot, side, middle = made
        deep = space.size(space.home.items[-1]['model'])[1]
        x, y = spot.at(0.1, deep / 2 + 0.55)
        crate = put(space, rng.choice(CRATES), x, y, spot.facing + 90, solid=True)
        if crate:
            crate.on(rng.choice([P + 'candles_01a', P + 'candles_03a', P + 'candles_05a']), 0.02, 0.05)
            crate.on(rng.choice(CANS), 0.08, -0.17)
    for model in chairs[:2]:
        space.add([model], 0.5)


def put(space, model, x, y, turn, solid=False):
    """On the floor, when it is free there."""
    low, high = space.home.box_of(model)
    a = math.radians(turn)
    half = [(abs(math.cos(a)) * (high[0] - low[0]) + abs(math.sin(a)) * (high[1] - low[1])) / 2, (abs(math.sin(a)) * (high[0] - low[0]) + abs(math.cos(a)) * (high[1] - low[1])) / 2]
    rect = x - half[0], x + half[0], y - half[1], y + half[1]
    if not space.inside(rect) or any(meets(rect, other) for other in space.taken):
        return None
    middle = [(low[n] + high[n]) / 2 for n in (0, 1)]
    if solid:
        space.taken.append(rect)
    return space.home.set(model, x - middle[0] * math.cos(a) + middle[1] * math.sin(a), y - middle[0] * math.sin(a) - middle[1] * math.cos(a), low_of(space, model), turn)


def mess(space, state):
    """What lies about, where nothing stands and not where a door turns."""
    room, rng, lain = space.room, space.rng, []
    much = amount(space.home) if state == 3 else 1.0
    for _ in range(min(round(MOST_LITTER.get(state, 0) * much), round(room.area / 3 * max(1.0, much)))):
        model = rng.choice(LITTER if state == 3 else TIDIER)
        low, high = space.home.box_of(model)
        reach = max(high[0] - low[0], high[1] - low[1]) / 2 + 0.03
        for _ in range(25):
            if room.wide < 2 * reach or room.deep < 2 * reach:
                break
            x, y = rng.uniform(room.x0 + reach, room.x1 - reach), rng.uniform(room.y0 + reach, room.y1 - reach)
            rect = x - reach, x + reach, y - reach, y + reach
            doors = [space.strip(d.side, d.start, d.end, 1.0) for d in room.doors]
            if any(meets(rect, other) for other in (*space.taken, *lain, *doors)):
                continue
            put(space, model, x, y, rng.uniform(0, 360))
            lain.append(rect)
            break
