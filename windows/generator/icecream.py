"""Where one gets ice cream: freezers with pots in the front row with the till beside them, shakes and slush behind that under the menu, bright booths,
small tables, and a room for children's parties (areas.py)."""
from . import plans
from .corner import outer
from .special import M, P, along, free_middle, piece
from .trades import built, lanes, seats

TOP, FRONT = 0.965, 2.05                                 # of a freezer; metres from the wall to the middle of the row that customers stand before
POTS = [P + 'icecream_pot_cherrypopper_01b', P + 'icecream_pot_cherrypopper_02a', P + 'icecream_cup_02a', P + 'drink_milkshake_cy_01a', P + 'drink_milkshake_mb_01a', P + 'icecream_cup_01b']
TREATS = [P + 'icecream_cup_01b', P + 'drink_milkshake_cy_01a', P + 'icecream_cup_02b', P + 'cup_slush_01a', P + 'drink_milkshake_mb_01a']


def bar(rng):
    """The counter and the wall behind it, as things in a piece."""
    things = [[P + 'freezer_unit_02a', 0.55 + 0.94 * k, FRONT, 0, 180] for k in range(3)] + [[M + 'counter_deli_06a', 3.55, FRONT + 0.3 - 0.61, 0, 180]]
    # The freezers slope and are of glass on top: nothing stands on them. What was ordered waits on the counter behind.
    things += [[rng.choice(TREATS), x, 0.3 + rng.uniform(-0.06, 0.06), 0.905, rng.uniform(0, 360)] for x in (1.62, 2.3, 2.68)]
    things += [[P + 'till_01a', 3.3, FRONT - 0.3, 0.905, 0], [P + 'icecream_stand_01a', 3.85, FRONT + 0.08, 0.905, 180], [P + 'tips_jar_01a', 3.62, FRONT + 0.12, 0.905, 0]]
    things += [[P + 'drink_dispenser_slushsquatch_01a', 0.42, 0.04, 0, 180], [P + 'drink_dispenser_bigchug_01a', 1.14, 0.04, 0, 180], [M + 'counter_deli_06a', 2.15, 0.04, 0, 180], [M + 'counter_deli_06a', 3.35, 0.04, 0, 180],
               [M + 'waffle_maker_01a', 1.95, 0.32, 0.905, 180], [P + 'cup_paper_stack_01a', 2.5, 0.3, 0.905, 0], [P + 'drinks_dispenser_01a', 3.0, 0.06, 0.905, 180], [P + 'drinks_dispenser_03a', 3.55, 0.35, 0.905, 180],
               [M + 'menu_wall_kitsch_01a', 2.75, 0.03, 1.98, 180]]
    return things


def treats(rng):
    def on():
        return [[rng.choice(TREATS), 0.08, 0.26, 0.752, rng.uniform(0, 360)]] if rng.random() < 0.7 else []
    return on


def parlour(shops, home, spaces, rng, ceiling):
    hall = spaces['shop']
    lanes(hall)
    built(shops, home, hall, rng, ceiling, bar(rng), 4.3, 2.45, 2.78)
    room, door = hall.room, outer(hall.room)
    near = plans.spot(room, door.side, door.middle)
    along(shops, hall, [piece([[P + 'menu_stand_lazysundae_01a', 0.42, 0.3, 0, 180]], 0.84, 0.6, 1.3)], rng, door=near)
    along(shops, hall, shops.booths(rng, max(3, int(room.area / 15)), 'mint_ffl_tables_04b'), rng)
    count, want = 0, room.area / 13
    for place in sorted(((x, y) for x in (0.15, 0.4, 0.65, 0.88) for y in (0.15, 0.4, 0.65, 0.88)), key=lambda _: rng.random()):
        if count < want and free_middle(hall, seats(rng, P + 'table_dining_06a', P + 'chair_metal_08a', rng.choice((2, 4)), 0.72, treats(rng)), 2.4, 2.4, place):
            count += 1
    shops.lights(hall, 'bowl')


KINDS = {'icecream': {'name': 'ice cream parlour', 'from': ('ffd', 'del'), 'floors': ('diamond', 'tiles'), 'paints': (39, 25, 28), 'back': ('ffd', 'del'), 'made': parlour, 'lamp': None, 'kitchen': True}}
