"""The corner shop and the shop of a petrol station, laid out as those of the game are: the till beside the door with the cigarettes behind it, the drinks in a wall of
fridges at the far end, so that one passes everything on the way there, coffee on a side, and between them short rows of shelves."""
import re

from . import blocks, plans
from .special import M, P, along, piece

COOL = re.compile(r'wall_fridge_combo_\d\w$|chiller_(drinks|retail|snacks)|fridge_com')
STORED = re.compile(r'atm_conv|box_cardboard|stock_food|stock_groc|cereal_stack|truck_sack|crate_|sink|mop|broom|bucket|ladder|_door_|toilet|filing|locker|box_paper|vcr|safe|hoodie|gmt_|surf|inflat')
WIDE_COOL = 2.7                                          # metres of wall for each fridge at most


ISLAND = 105                                             # square metres of hall from which on there is room for one with coffee in the middle


def loose(one):
    """A counter as something that stands free: from the corner of its own floor."""
    start, _, things = one.parts[0]
    return blocks.Piece([(0.0, one.wide, [[model, x - start, *rest] for model, x, *rest in things])], one.deep, one.high, one.source)


def outer(room):
    return next((door for door in room.doors if getattr(door, 'outer', False)), room.doors[0])


def fridges(shops, hall, side, ceiling):
    """The longest wall of fridges of the game's own shops that fits along a side. Gives how many metres."""
    done = 0.0
    for start, end in sorted(shops.free_parts(hall, side, 1.0), key=lambda part: part[0] - part[1]):
        best = None
        for shop, one in hall.home.sale:
            for source in one.walls:
                if source.deep > 1.25 or source.high > ceiling - 0.03:
                    continue
                for wide, left, first, last, _ in source.runs:
                    things = source.things(first, last)
                    cold = sum(bool(COOL.search(thing[0])) for thing in things)
                    if cold and 1.5 < wide <= end - start and wide <= WIDE_COOL * cold * (2 if any('combo_04a' in thing[0] or 'combo_03' in thing[0] for thing in things) else 1) \
                            and not any(STORED.search(thing[0]) for thing in things) and (best is None or wide + 0.02 * len(things) > best[0]) \
                            and shops.under_windows(hall, side, start, start + wide, things, source.high):
                        best = wide + 0.02 * len(things), wide, left, things, source.deep
        if best:
            _, wide, left, things, deep = best
            shops.Stand(hall, side, start, start + wide).put(things, left)
            hall.take(hall.strip(side, start, start + wide, deep), hall.strip(side, start, start + wide, 1.15, deep))
            hall.on_wall.append((side, start, start + wide))
            done += wide
    return done


def corner(shops, home, spaces, rng, ceiling):
    hall = spaces['shop']
    room, door = hall.room, outer(hall.room)
    shops.lights(hall, 'panel')
    counters = [(shop.name, one) for shop, own in home.sale for one in own.counters]
    tills = [one for one in counters if any('display_tobacco' in t[0] for t in one[1].parts[0][2]) and any('counter_' in t[0] for t in one[1].parts[0][2]) and one[1].wide < 4.8]
    if not shops.counter(hall, tills, rng, home.main, ceiling):
        hall.lacks['counter'] = 25
    if fridges(shops, hall, plans.OPPOSITE[door.side], ceiling) < 2:             # doors to the store may take that wall
        if sum(fridges(shops, hall, side, ceiling) for side in plans.OPPOSITE if side not in (door.side, plans.OPPOSITE[door.side])) < 2:
            hall.lacks['fridges'] = 12
    x, y = plans.spot(room, door.side, door.middle)
    ice = piece([[P + 'freezer_unit_02a', 0.5, 0.36, 0, 180]], 1.0, 0.75, 1.0)
    cash = piece([[P + 'atm_conv_01a', 0.32, 0.30, 0, 180]], 0.64, 0.6, 1.45)
    along(shops, hall, [cash, ice], rng, door=(x, y))
    coffee = [one for one in counters if any('counter_coffee' in t[0] for t in one[1].parts[0][2])]
    never = {'never': re.compile(shops.PRIVY.pattern + '|' + STORED.pattern)}
    if room.area > ISLAND:
        shops.fill_middle(hall, [(name, loose(one)) for name, one in rng.sample(coffee, len(coffee))[:1]], rng, home.main, ceiling, 9999)
    walls = shops.only([(shop.name, one) for shop, own in home.sale for one in own.walls], never, 0)
    shops.fill_walls(hall, walls, rng, home.main, ceiling, 0.9, len(home.items) + 260, 1)
    rows = shops.only([(shop.name, one) for shop, own in home.sale for one in own.islands], never, 0)
    rows = [one for one in rows if any(re.search('shelf_', t[0]) for t in one[1].parts[0][2]) and one[1].wide > 1.4]
    if not shops.fill_middle(hall, rows, rng, home.main, ceiling, len(home.items) + 280) and room.area > 45:
        hall.lacks['shelves in the middle'] = 15


KINDS = {'corner': {'name': 'corner shop', 'from': ('cnv', 'gas', 'grc'), 'floors': ('ceramic', 'diamond', 'tiles'), 'paints': (14, 0, 37, 48, 24), 'back': ('cnv', 'gas'), 'made': corner, 'lamp': None}}
