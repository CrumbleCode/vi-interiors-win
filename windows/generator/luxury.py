"""What only a villa has: a kitchen island with stools, a grand piano, a bar with a wine rack, art, and a chandelier in the hall that goes up to the roof.

Large things that stand free on the floor. They go into a room before the ordinary furniture does, and only where one can still walk round them.
"""
import math
import re

from . import kitchens

P, M = 'prop_am_', 'mint_'
ROUND = 0.95                                             # metres of floor that stay free round what stands in the middle
GRID = 13
ART = [P + 'art_sculpture_01' + letter for letter in 'abcd']
UNIT, UNIT_DEEP, UNIT_HIGH = M + 'kitchen_units_01a', 0.82, 0.90
STOOLS = [P + 'chair_stool_' + number for number in ('06a', '13a', '40a')]


def free_place(space, wide, deep, near=None, clear=ROUND, beside=None):
    """(x, y) of the middle of a free place of that size with floor round it, the best by `near`(x, y), or None."""
    room, found = space.room, []
    if room.wide < wide + 2 * clear or room.deep < deep + 2 * clear:
        return None
    for i in range(GRID):
        for k in range(GRID):
            x = room.x0 + clear + wide / 2 + (room.wide - wide - 2 * clear) * i / (GRID - 1)
            y = room.y0 + clear + deep / 2 + (room.deep - deep - 2 * clear) * k / (GRID - 1)
            rect = (x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2)
            around = (rect[0] - clear, rect[1] + clear, rect[2] - clear, rect[3] + clear)
            if any(over(around, other) for other in space.taken) or any(over(rect, other) for other in space.clear):
                continue
            found.append(((near(x, y) if near else math.hypot(x - (room.x0 + room.x1) / 2, y - (room.y0 + room.y1) / 2)), i, k, x, y, rect))
    return next(((x, y, rect) for _, _, _, x, y, rect in sorted(found)[:40] if kitchens.leaves_a_way(space, [rect])), None)


def over(rect, other):
    return rect[0] < other[1] - 1e-6 and rect[1] > other[0] + 1e-6 and rect[2] < other[3] - 1e-6 and rect[3] > other[2] + 1e-6


def turned(x, y, angle, dx, dy):
    a = math.radians(angle)
    return x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a)


def island(space):
    """Units back to back with stools on the side away from the cooker. After the kitchen itself, which it stands before."""
    room, rng = space.room, space.rng
    cooks = space.taken[:]                               # what the kitchen took: the island is parallel to the longest of it
    if not cooks:
        return False
    longest = max(cooks, key=lambda r: max(r[1] - r[0], r[3] - r[2]))
    flat = longest[1] - longest[0] >= longest[3] - longest[2]           # along x
    cx, cy = (longest[0] + longest[1]) / 2, (longest[2] + longest[3]) / 2
    for count in (2, 1):
        long, deep = 1.5 * count, 2 * UNIT_DEEP + 0.45                   # with the stools
        size = (long, deep) if flat else (deep, long)
        place = free_place(space, *size, near=lambda x, y: abs((y - cy) if flat else (x - cx)) + 0.7 * abs((x - cx) if flat else (y - cy)), clear=0.9)
        if not place:
            continue
        x, y, rect = place
        towards = (y < cy) if flat else (x > cx)                         # the cook's side, seen from the island: the local +y
        angle = (0 if towards else 180) if flat else (-90 if x < cx else 90)
        put(space, x, y, angle, count)
        space.take(rect)
        space.clear.append((rect[0] - 0.8, rect[1] + 0.8, rect[2] - 0.8, rect[3] + 0.8))         # one gets off the stools, and cooks
        return True
    return False


def put(space, x, y, angle, count):
    """The island round the middle of its place; its local +y is the side of the cook, the stools are at -y."""
    home, rng, middle = space.home, space.rng, 0.45 / 2
    for number in range(count):
        dx = (number - (count - 1) / 2) * 1.5
        for back in (0, 180):                            # the model's front is its +y, its back is at 0
            a, b = turned(x, y, angle, dx, middle)
            home.put(UNIT, a, b, 0, angle + back)
    stool = rng.choice(STOOLS)
    seats = 2 * count
    for number in range(seats):
        dx = (number + 0.5) / seats * 1.5 * count - 0.75 * count
        a, b = turned(x, y, angle, dx, middle - UNIT_DEEP - 0.30)
        home.put(stool, a, b, 0, angle + 180 + rng.uniform(-9, 9))
    things = [P + 'bowl_fruit_02a', P + 'vase_08a', P + 'chopping_board_01a']
    for model, dx in zip(things, (0.0, 0.52 * count, -0.5 * count)):
        if home.box_of(model) is not None:
            a, b = turned(x, y, angle, dx, middle + rng.uniform(-0.1, 0.25))
            home.put(model, a, b, UNIT_HIGH, rng.uniform(0, 360))


def piano(space):
    """A grand piano with its bench, near a window, with the player's face to the room."""
    windows = [((v.middle, space.room.wall(v.side)) if v.side in ('north', 'south') else (space.room.wall(v.side), v.middle)) for v in space.room.windows]
    near = (lambda x, y: min(math.hypot(x - a, y - b) for a, b in windows)) if windows else None
    room, rng = space.room, space.rng
    place = free_place(space, 2.7, 2.7, near=near, clear=0.6)
    if not place:
        return False
    x, y, rect = place
    # the player looks to the middle of the room, some way off the square
    middle = math.degrees(math.atan2((room.y0 + room.y1) / 2 - y, (room.x0 + room.x1) / 2 - x)) - 90
    angle = 90 * round(middle / 90) + rng.choice((-1, 1)) * rng.uniform(12, 24)
    px, py = turned(x, y, angle, 0, 0.35)
    space.home.put(P + 'piano_01a', px, py, 0, angle)
    bx, by = turned(px, py, angle, 0, -1.42)
    space.home.put(P + 'piano_bench_01a', bx, by, 0, angle + rng.uniform(-6, 6))
    space.take(rect)
    return True


def bar(space):
    """A bar of the owner's own: a counter with stools, and behind it bottles, glasses and a rack with wine."""
    rng, home = space.rng, space.home
    for count in (2, 1):
        long, deep = 1.2 * count, 2.75                   # the wall with bottles, somebody behind it, the counter and the stools
        places = list(space.places(long + 0.3, deep, 1.9, 0.5))
        if not places:
            continue
        side, middle = min(places, key=lambda at: space.corner(*at, long + 0.3) + rng.random() * 0.05)
        out = {'south': 0, 'west': -90, 'north': 180, 'east': 90}[side]                       # local +y goes into the room
        wall = space.room.wall(side)
        x, y = (middle, wall) if side in ('north', 'south') else (wall, middle)
        model = M + rng.choice(('bar_01a', 'bar_01b', 'bar_01c'))
        for number in range(count):
            dx = (number - (count - 1) / 2) * 1.2
            a, b = turned(x, y, out, dx, 1.75)
            home.put(model, a, b, 0, out)                # its top reaches over the guests' knees at +y, the sinks are at the other side
            for part in (-0.3, 0.3):
                a, b = turned(x, y, out, dx + part, 2.52)
                home.put(rng.choice(STOOLS[:1]), a, b, 0, out + rng.uniform(-8, 8))
            a, b = turned(x, y, out, dx, 0.02)
            home.put(P + ('bar_fridge_01a' if number % 2 == 0 else 'winerack_01a'), a, b, 0 if number % 2 == 0 else 1.55, out + 180)
        for dx, thing in ((-0.35, 'ice_cooler_01a'), (0.25, 'glass_stack_01a')):
            a, b = turned(x, y, out, dx, 1.95)
            home.put(P + thing, a, b, 1.05, rng.uniform(0, 360))
        space.take(space.strip(side, middle - long / 2 - 0.15, middle + long / 2 + 0.15, deep, 0.0))
        return True
    return False


def entrance(space):
    """In the middle of the hall that one comes into a table with a tall vase and a bowl of fruit. No mirror: the large ones of the game are black here."""
    rng, home = space.rng, space.home
    place = free_place(space, 1.3, 1.3, clear=1.0)
    if place:
        x, y, rect = place
        angle = rng.uniform(0, 90)
        home.put(P + 'table_ornate_01a', x, y, 0, angle)
        home.put(P + rng.choice(('vase_02a', 'vase_17a', 'art_vase_01a')), x, y, home.box_of(P + 'table_ornate_01a')[1][2], rng.uniform(0, 360))
        a, b = turned(x, y, angle, 0.38, 0.12)
        home.put(P + 'bowl_fruit_02a', a, b, home.box_of(P + 'table_ornate_01a')[1][2], rng.uniform(0, 360))
        space.take(rect)
    return bool(place)


def art(space, count=1):
    """Sculptures with their back to a wall."""
    done = 0
    for model in space.rng.sample(ART, len(ART)):
        if done < count and space.add([model], 0.3):
            done += 1
    return done


TUB, TUB_SIDE = P + 'bathtub_nm16_apt1b_01a', 2.03


def whirlpool(space, skip=0):
    """A large bath in a corner of the room, tiled against both walls. skip: how many good corners to leave out, when the rest did not fit with it there."""
    room = space.room
    if min(room.wide, room.deep) < TUB_SIDE + 0.75 or room.area < 9.5:
        return False
    for turn, (x, y, sides) in ((0, (room.x1, room.y1, ('north', 'east'))), (90, (room.x0, room.y1, ('north', 'west'))), (180, (room.x0, room.y0, ('south', 'west'))), (270, (room.x1, room.y0, ('south', 'east')))):
        x0, y0 = (x if x == room.x0 else x - TUB_SIDE), (y if y == room.y0 else y - TUB_SIDE)
        rect = (x0, x0 + TUB_SIDE, y0, y0 + TUB_SIDE)
        low = [one for one in room.windows if one.side in sides and one.low < 0.95 and (one.start < rect[1] and one.end > rect[0] if one.side in ('north', 'south') else one.start < rect[3] and one.end > rect[2])]
        if low or any(over(rect, other) for other in (*space.taken, *space.clear)) or not kitchens.leaves_a_way(space, [rect]):
            continue
        if skip:
            skip -= 1
            continue
        space.home.put(TUB, x0 + TUB_SIDE / 2, y0 + TUB_SIDE / 2, 0, turn)
        space.take(rect)
        return True
    return False


OVER_STAIRS, ASIDE = 2.15, 0.25                          # metres of air over a tread; steps that a chandelier goes out of the middle of the hall to have that


def free_of_stairs(x, y, bottom, half, room, treads):
    """The place nearest to x, y in a hall where a chandelier hangs over nobody's head: treads: [(x0, x1, y0, y1, how high it is)]. None if there is none."""
    reach = half + 0.7
    spots = [(x + a * ASIDE, y + b * ASIDE) for a in range(-14, 15) for b in range(-14, 15)]
    spots = [one for one in spots if one == (x, y) or room.x0 + reach < one[0] < room.x1 - reach and room.y0 + reach < one[1] < room.y1 - reach]
    for px, py in sorted(spots, key=lambda one: math.dist(one, (x, y))):
        if all(bottom - high > OVER_STAIRS or px + half < a or px - half > b or py + half < c or py - half > d for a, b, c, d, high in treads):
            return px, py
    return None


def chandelier(home, x, y, ceiling, room, below=0.0, treads=()):
    """The largest that fits: 2.4 m of air under it, 0.9 m to the walls. below: how much lower the floor under it is than that of this storey;
    treads: those of the stairs in the hall, over the floor below."""
    for model in ('light_chandelier_02a', 'light_chandelier_03a', 'light_chandelier_04a', 'light_chandelier_01a'):
        low, high = home.box_of(P + model)
        if ceiling + below + low[2] > 2.4 and min(room.wide, room.deep) > high[0] - low[0] + 1.8:
            spot = free_of_stairs(x, y, ceiling + below + low[2], high[0], room, treads)
            if spot:
                home.put(P + model, *spot, ceiling, 0)
                return True
    return False


def high_lamps(home, room, ceiling):
    """Against the ceiling of a hall of two storeys that no chandelier fits in."""
    long, count = max(room.wide, room.deep), 2 if room.area > 9 else 1
    for number in range(count):
        on = (number + 0.5) / count * long
        x, y = (room.x0 + on, (room.y0 + room.y1) / 2) if room.wide >= room.deep else ((room.x0 + room.x1) / 2, room.y0 + on)
        home.put(P + 'light_flush_circle_01a', x, y, ceiling, 0)


RACK, HANGERS = P + 'rack_clothes_01a', 1.38             # and how high its rail is
G = 'gmt_'
HERS = [G + one for one in ('dress_cocktail_f_hang_01a', 'dress_cocktail_f_hang_01b', 'dress_mini_f_hang_01a', 'dress_mini_f_hang_02a', 'skirt_maxi_f_hang_01a', 'shirt_blouse_f_hang_01a',
                            'shirt_blouse_f_hang_02a', 'jacket_blazer_f_hang_01a', 'shirt_office_f_hang_01a')]
HIS = [G + one for one in ('shirt_office_m_hang_01a', 'shirt_office_m_hang_01b', 'jacket_blazer_m_hang_01a', 'jacket_shacket_m_hang_01a', 'shirt_casual_u_hang_01a', 'pants_chino_u_hang_01a')]
SHOES = [P + 'shoe_box_1_2m_01a', P + 'shoe_box_1m_02a', P + 'shoe_box_1m_01c']


def dressing(space, wardrobes, drawers):
    """A walk-in closet: a rack of hers and one of his, sorted by kind as people do, shoes, and in a large one a stool in the middle to put them on. How many racks."""
    rng, racks = space.rng, 0
    for _ in range(2 if space.room.area > 11 else 1):
        space.add(wardrobes, 0.7)
    for clothes in (HERS, HIS, HERS, HIS)[:4 if space.room.area > 14 else 2]:
        found = space.add([RACK], 0.6)
        if not found:
            break
        racks += 1
        kinds, count = rng.sample(clothes, 4), rng.randint(9, 12)
        for number in range(count):                      # some hang close, and one here and there a little turned
            found[0].on(kinds[number * len(kinds) // count], -0.62 + 1.24 * number / (count - 1) + rng.uniform(-0.02, 0.02), 0, 90 + rng.gauss(0, 4), HANGERS)
    chest = space.add(drawers, 0.55)
    if chest:
        chest[0].on(rng.choice([P + 'summer_hat_01a', P + 'com_handbag_carry_01a']), rng.uniform(-0.15, 0.15), 0, rng.uniform(-20, 20))
    for _ in range(2 if space.room.area > 9 else 1):
        space.add(rng.sample(SHOES, len(SHOES)), 0.4)
    space.add(wardrobes, 0.55)
    place = free_place(space, 0.45, 0.8, clear=0.6)
    if place:
        x, y, rect = place
        space.home.put(P + 'stool_shoe_01a', x, y, 0, rng.choice((0, 90)) + rng.uniform(-8, 8))
        space.take(rect)
    return racks


# What a rich household does not leave about: rubbish goes, and in the place of a beer stands a glass of wine, or nothing.
RUBBISH = re.compile(r'rub_litter|polystyrene|cigarette_|cigarettes_|oil_container|auto_oil|oil_can|toolbox|jerrycan|spraypaint|bucket_clean')
BEER = re.compile(r'_beer_\w*(bottle|can)_')
GLASSES = 'prop_am_glass_wine_01a', 'prop_am_glass_champagne_01a', 'prop_am_glass_tumbler_01a', None, None


def refined(layout, garages):
    """Takes out of the things of a villa what is cheap, other than in its garage. garages: [(low, high)] in the layout's coordinates. How many went or were changed."""
    kept, count = [], 0
    for item in layout.get('items', ()):
        place = item['position']
        if any(all(low[k] - 0.2 < place[k] < high[k] + 0.2 for k in range(3)) for low, high in garages):
            kept.append(item)
        elif RUBBISH.search(item['model']):
            count += 1
        elif BEER.search(item['model']):
            count += 1
            glass = GLASSES[int(abs(place[0]) * 100 + abs(place[1]) * 100) % len(GLASSES)]
            if glass:
                kept.append({**item, 'model': glass})
        else:
            kept.append(item)
    layout['items'] = kept
    return count


SEAT = re.compile(r'_chair_|_sofa_\w*_1s|_stool_|_ottoman')
STEP_IN, TOO_DEEP = 0.95, 0.35                           # metres behind an outer door that are walked on; how far a seat may come into them


def seats_off_the_doors(layout, ways, box_of):
    """Takes away the seats that stand where somebody comes in: a sitting group is put by its table, and its last chair can come before a door of the garden.
    ways: [(across, inward, wall, first, last, level)] of the outer doors. Gives how many."""
    kept, count = [], 0
    for item in layout.get('items', ()):
        blocks = False
        if SEAT.search(item['model']):
            low, high = box_of(item['model'])
            x, y, z, w = item.get('rotation') or (0, 0, 0, 1)
            turn, at = 2 * math.atan2(z, w), item['position']
            corners = [(at[0] + a * math.cos(turn) - b * math.sin(turn), at[1] + a * math.sin(turn) + b * math.cos(turn)) for a in (low[0], high[0]) for b in (low[1], high[1])]
            for across, inward, wall, first, last, level in ways:
                deep = sorted((wall, wall + inward * STEP_IN))
                into = min(deep[1], max(c[across] for c in corners)) - max(deep[0], min(c[across] for c in corners))
                beside = min(last, max(c[1 - across] for c in corners)) - max(first, min(c[1 - across] for c in corners))
                blocks |= abs(at[2] - level) < 0.5 and into > TOO_DEEP and beside > 0.25
        if blocks:
            count += 1
        else:
            kept.append(item)
    layout['items'] = kept
    return count


HANGS = re.compile(r'_wall_art_|_painting|_poster|_clock_|_mirror_|_shelf_|rollerblind')


def off_the_doorways(layout, box_of, soffits=()):
    """Takes down what hangs in an outer doorway: a room in two parts can have its garden door in the other one, and one saw the back of a painting in it. The same for what would hang in a soffit."""
    kept, count = [], 0
    ways = [([v + o for v, o in zip((x0, y0, low), layout['origin'])], [v + o for v, o in zip((x1, y1, high), layout['origin'])]) for x0, x1, y0, y1, low, high in soffits]
    for doorway in (one for one in layout['doorways'] if 'aside' in one):
        low, high = [float(v) for v in doorway['low']], [float(v) for v in doorway['high']]
        along = 0 if high[0] - low[0] > high[1] - low[1] else 1
        ways.append(([low[k] + (0.4 if k == along else -0.1 if k < 2 else 0.4) for k in range(3)], [high[k] - (0.4 if k == along else -0.1 if k < 2 else 0.6) for k in range(3)]))
    for item in layout.get('items', ()):
        if HANGS.search(item['model']) and ways:
            low, high = box_of(item['model'])
            x, y, z, w = item.get('rotation') or (0, 0, 0, 1)
            corners = []
            for a in (low[0], high[0]):
                for b in (low[1], high[1]):
                    for c in (low[2], high[2]):
                        u, v, t = 2 * (y * c - z * b), 2 * (z * a - x * c), 2 * (x * b - y * a)
                        corners.append((a + w * u + y * t - z * v, b + w * v + z * u - x * t, c + w * t + x * v - y * u))
            least, most = ([end(corner[k] for corner in corners) + item['position'][k] for k in range(3)] for end in (min, max))
            if any(all(least[k] < far[k] and most[k] > near[k] for k in range(3)) for near, far in ways):
                count += 1
                continue
        kept.append(item)
    layout['items'] = kept
    return count
