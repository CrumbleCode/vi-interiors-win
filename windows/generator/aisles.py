"""The middle of a shop as shops have it: straight rows of racks with aisles between them that one can walk through, instead of things here and there.

A unit is (things, wide, deep), things as [model, x, y, z, turn] round its middle, or with the rest of a quaternion for what comes from a shop of the game. rows() lays
units end to end in rows along the hall or across it, whichever holds the most."""
import itertools
import math
import re

from . import blocks, furnish as homes
from .special import P

AISLE, LONGEST = 1.15, 4.6                               # metres between rows, and of a row before one can cross to the next aisle
RACK, BOARDS, WIDE, DEEP = P + 'shelf_com_03b', (0.15, 0.60, 1.05), 2.02, 0.84      # the rack of the game's supermarkets: open to both sides, boards measured from what stands on them
HALF, IN, ROOM = 0.93, 0.225, 0.40                       # half of a board, how far from the middle its things are, metres between boards
GAP = 0.03
NEVER = r'rug_|mat_|chair|stool|desk|bin_int|bin_paper|bin_\d|filing|pc_|monitor|toilet|erotic|pinup|armour|ammo|gun|rifle|sign_sale|wood_plr|plant|veg_|lingerie'

CAMP = ['camping_stove_01a', 'lantern_01a', 'light_lantern_01b', 'flask_milk_01a', 'coolbox_03a', 'toolbox_02b', 'camping_packed_tent_01a', 'light_oil_lamp_01a', 'cs_gamingbackpack_01a']
DIVE = ['mask_diving_01a', 'clutter_diving_05a', 'book_diving_row_01a', 'clutter_diving_02a', 'wetsuit_fin_01a', 'towel_pile_3h_01c', 'bag_beach_02a', 'suncream_stock_01a', 'summer_hat_01a']
BEACH = ['bag_beach_02a', 'towel_pile_3h_01a', 'towel_pile_3h_01c', 'towel_pile_4h_01a', 'suncream_stock_01a', 'summer_hat_01a', 'beach_bucket_02a', 'coolbox_03a', 'beach_bucket_stack_01a', 'suncream_eclipse_01a', 'suncream_pharaoh_01a']
TACKLE = ['fishing_tacklebox_01a', 'fishing_box_tackle_01a', 'coolbox_03a', 'fishing_bucket_01a', 'toolbox_02b', 'summer_hat_01a', 'flask_milk_01a', 'light_lantern_01b', 'suncream_stock_01a', 'con_bag_player_fish_cooler_01a', 'toolbox_03a']
MARINE = ['auto_oil_oilio_01a', 'auto_oil_greasenation_01a', 'auto_oil_kinetline_01a', 'oil_container_03a', 'jerrycan_01a', 'toolbox_03a', 'toolbox_02b', 'light_lantern_01b', 'fishing_tacklebox_01a', 'coolbox_03a', 'oil_container_01a']
PET = ['petfood_furries_02a', 'petfood_furries_03a', 'petfood_furries_01b', 'littertray_pet_01a', 'dog_bowl_01a', 'dog_bowl_02a', 'dog_toy_01a', 'dog_toy_03a', 'cage_pet_01a', 'cat_toy_01a', 'dog_foodtray_01a']
HIGH = {'jerrycan_01a', 'beach_bucket_stack_01a', 'light_oil_lamp_01a', 'cs_gamingbackpack_01a', 'coolbox_03a', 'fishing_bucket_01a'}      # for the top or the lowest board only where they fit


def rack(home, rng, goods):
    """A rack with one kind of thing on each board, the same kinds never on two boards of one side."""
    things = [[RACK, 0, 0, 0, 0]]
    for side in (1, -1):
        left = rng.sample(goods, len(goods))
        for number, z in enumerate(BOARDS):
            most = ROOM if number + 1 < len(BOARDS) else 0.5
            for name in left:
                low, high = home.box_of(P + name)
                long = high[0] - low[0] < high[1] - low[1] - 0.12           # goes in with its narrow end to the front
                wide, deep = (high[1] - low[1], high[0] - low[0]) if long else (high[0] - low[0], high[1] - low[1])
                if high[2] - low[2] <= most and deep <= 0.4:
                    break
            else:
                continue
            left.remove(name)
            count = max(1, min(7, int(2 * HALF / (wide + GAP))))
            step = min(2 * HALF / count, wide + 0.16)
            for k in range(count):
                if rng.random() < 0.09 and count > 2:    # sold
                    continue
                turn = (180 if side > 0 else 0) + (90 if long else 0) + rng.uniform(-4, 4)
                a = math.radians(turn)
                cx, cy = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
                x, y = step * (k - (count - 1) / 2), IN * side
                things.append([P + name, x - cx * math.cos(a) + cy * math.sin(a), y - cx * math.sin(a) - cy * math.cos(a), z - low[2], turn])
    return things, WIDE, DEEP


ON_WALLS = re.compile(r'trophy_|shark_jaw|_wall_0')        # in its own shop there was a wall behind it


def real(shops, home, goods, never='', wide=(0.8, 3.3), deep=(0.35, 1.45), high=2.0, least=4, kinds=None):
    """What stands free in shops of the game and has things like these on it, the fullest first."""
    goods, never = re.compile(goods), re.compile(NEVER + ('|' + never if never else ''))
    out = []
    for shop, room in shops.rooms_for(home.lists, kinds, shops.is_sale) if kinds else home.sale:
        for one in room.islands:
            things = one.parts[0][2]
            names = [thing[0] for thing in things]
            if wide[0] <= one.wide <= wide[1] and deep[0] <= one.deep <= deep[1] and one.high <= high and len(names) >= least and not any(never.search(name) for name in names) \
                    and sum(bool(goods.search(name)) for name in names) >= 0.4 * len(names):
                out.append(([[model, x - one.wide / 2, y - one.deep / 2, z, q] for model, x, y, z, *q in things if not ON_WALLS.search(model)], one.wide, one.deep))
    return sorted(out, key=lambda one: -len(one[0]))


def put(space, unit, x, y, across):
    """Puts a unit with its middle here; across: with its length along y."""
    home, (things, wide, deep) = space.home, unit
    half = [0.0, 0.0, math.sin(math.pi / 4), math.cos(math.pi / 4)] if across else [0.0, 0.0, 0.0, 1.0]
    for model, a, b, z, turn in things:
        a, b = (-b, a) if across else (a, b)
        quaternion = turn if isinstance(turn, (list, tuple)) else [0.0, 0.0, math.sin(math.radians(turn) / 2), math.cos(math.radians(turn) / 2)]
        home.add(model, x + a, y + b, z, [round(v, 6) for v in blocks.times(half, quaternion)])
    if across:
        wide, deep = deep, wide
    space.taken.append((x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2))


def plan(space, units, across, first, aisle):
    """[(unit, x, y)] of rows that begin so far into the hall."""
    room = space.room
    (a0, a1), (b0, b1) = ((room.y0, room.y1), (room.x0, room.x1)) if across else ((room.x0, room.x1), (room.y0, room.y1))
    out, b, number = [], b0 + first, 0
    while True:
        thick = units[number % len(units)][2]
        if b + thick > b1 - 0.5:
            return out
        a, start, here = a0 + 0.55, None, []
        while True:                                      # those of a row are about as deep as its first
            unit = next(units[k % len(units)] for k in range(number, number + len(units) + 1) if units[k % len(units)][2] <= thick + 0.05)
            if a + unit[1] > a1 - 0.5:
                break
            if start is not None and a + unit[1] - start > LONGEST:                  # and across to the next aisle
                a, start = a + aisle, None
                continue
            rect = (a, a + unit[1], b + thick / 2 - unit[2] / 2, b + thick / 2 + unit[2] / 2)
            rect = (*rect[2:], *rect[:2]) if across else rect
            if any(homes.meets(homes.shrunk(rect, -aisle), other) for other in space.taken) or any(homes.meets(rect, other) for other in space.clear):
                a, start = a + 0.1, None
                continue
            start = a if start is None else start
            here.append((unit, (rect[0] + rect[1]) / 2, (rect[2] + rect[3]) / 2))
            number, a = number + 1, a + unit[1] + 0.02
        out += here
        b += thick + aisle if here else 0.1


def rows(space, units, most, aisle=AISLE):
    """Fills the middle with rows. Gives how many units."""
    best = []
    if not units:
        return 0
    for across in (False, True):
        for step in range(16):
            found = plan(space, units, across, 0.5 + 0.1 * step, aisle)[:most]
            area = sum(unit[1] * unit[2] for unit, _, _ in found)
            if not best or area > best[0] + 0.3:
                best = [area, across, found]
    for unit, x, y in best[2] if best else ():
        put(space, unit, x, y, best[1])
    return len(best[2]) if best else 0


def mixed(*kinds):
    """Units of a few kinds by turns: [(units, how many of them in a row)]."""
    out, kinds = [], [(itertools.cycle(units), count) for units, count in kinds if units and count]
    while kinds and len(out) < 40:
        for units, count in kinds:                       # the same rack again only after all others
            out += itertools.islice(units, count)
    return out


BEACHWEAR = dict(goods='swim|bag_beach|souv|towel|sweatshirt|tshirt|basetop', never='leather|dn15b|_bskt|masks|int_clt_[56]|high_01b_coated|dining|pallet', kinds=('clt',))
OUTDOOR = dict(goods='gmt_(tshirt|pants_cargo|shorts_cargo|shorts_chino|jacket|tank|shirt|hoodie)', never='leather|_bskt|jersey|teams|sports|dress|crop_f|jeans_f|swim|int_clt_[56]|pallet', kinds=('gun', 'clt'))
# What the racks of a shop hold, what of the game's own shops stands between them, and how many of each by turns.
STOCK = {'vet': (PET, 1, None, 0), 'trails': (CAMP, 2, OUTDOOR, 2), 'outdoor': (CAMP, 2, OUTDOOR, 2), 'diver': (DIVE, 2, BEACHWEAR, 2), 'paddler': (BEACH, 2, BEACHWEAR, 2), 'tackle': (TACKLE, 2, OUTDOOR, 1), 'hook': (TACKLE, 2, OUTDOOR, 1),
         'baitmart': (TACKLE, 2, None, 0), 'chandler': (MARINE, 2, None, 0), 'nautical': (BEACH, 0, BEACHWEAR, 2)}


def stock(shops, home, hall, rng, kind, each=6.5):
    """The rows of a shop of this kind: a unit to so many square metres of its floor at most. Gives how many."""
    goods, racks, clothes, rails = STOCK[kind]
    count = max(2, int(hall.room.area / each))
    stands = real(shops, home, **clothes) if clothes else []
    stands = [one for one in stands if one[1] > 0.85]
    rng.shuffle(stands)
    made = rows(hall, mixed(*(((stands, rails), ([rack(home, rng, goods) for _ in range(6)], racks)) if racks else ((stands, rails),))), count)
    return made + between(hall, [one for one in stands if one[1] <= 1.5 and one[2] <= 1.5] or stands, max(1, int(hall.room.area / 40)))


def between(space, units, most, aisle=1.1):
    """One by one what still fits where the floor is emptiest, with an aisle round it."""
    room, count = space.room, 0
    for things, wide, deep in units * (most if units else 0):
        spots = []
        for across in (False, True):
            a, b = (deep, wide) if across else (wide, deep)
            for i in range(int((room.wide - a - 1) / 0.2) + 1):
                for k in range(int((room.deep - b - 1) / 0.2) + 1):
                    x, y = room.x0 + 0.5 + a / 2 + 0.2 * i, room.y0 + 0.5 + b / 2 + 0.2 * k
                    rect = (x - a / 2, x + a / 2, y - b / 2, y + b / 2)
                    if any(homes.meets(rect, other) for other in space.clear):
                        continue
                    free = min((max(other[0] - rect[1], rect[0] - other[1], other[2] - rect[3], rect[2] - other[3]) for other in space.taken), default=9)
                    if free >= aisle:
                        spots.append((free, x, y, across))
        if spots and count < most:
            _, x, y, across = max(spots)
            put(space, (things, wide, deep), x, y, across)
            count += 1
    return count
