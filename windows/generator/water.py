"""Places for who goes out on the water: a tackle shop with live bait that takes people out to fish, and a chandler with all that a boat needs."""
import math
import re

from . import aisles, plans
from .special import M, P, along, free_middle, piece

plans.KINDS['repair'] = plans.Kind(0.28, 40, 5.0, 2.4, 0, False)
plans.LINKS.update({('shop', 'repair'): 0, ('repair', 'store'): 0.3, ('repair', 'bath'): 0.4})
plans.BACK_DOOR['repair'] = 0


def goods(shops, home, hall, rng, ceiling, walls, floor):
    """The shelves and racks of the game's own shops for this, along what is left of the walls and in the middle."""
    look = shops.KINDS['tackle']
    look = {**look, 'never': re.compile(look['never'].pattern + '|guitar|tv_|hair|chair_metal|notebook|rod_display')}
    shops.fill_walls(hall, shops.only([(shop.name, one) for shop, room in home.sale for one in room.walls], look), rng, home.main, ceiling, 1.0, len(home.items) + walls)
    if floor:
        shops.fill_middle(hall, shops.only([(shop.name, one) for shop, room in home.sale for one in room.islands], look), rng, home.main, ceiling, len(home.items) + floor)


def turned(things):
    return [[m, -y, x, z, t + 90] for m, x, y, z, t in things]


def islands(hall, rng, sets, most):
    """Things that stand in the middle of a hall, [(what, wide, deep)], spread over it."""
    places = [(a, b) for a in (0.2, 0.5, 0.8) for b in (0.2, 0.5, 0.8)]
    rng.shuffle(places)
    done = 0
    for k, near in enumerate(places):
        if done == most:
            break
        things, wide, deep = sets[done % len(sets)]
        done += bool(free_middle(hall, things, wide, deep, near) or free_middle(hall, turned(things), deep, wide, near))


def shelf(rng, models, over=()):
    """Two low shelves against a wall with so many of these on top, and something over them."""
    tops = [[P + rng.choice(models), 0.28 + 0.4 * k, 0.24, 0.92, 180 + rng.uniform(-8, 8)] for k in range(5)]
    return piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], *tops, *over], 2.15, 0.5, 2.3)


PADDLES = [[P + 'kayak_paddle_01a', 1.2, 0.05, 1.35 + 0.24 * k, 180] for k in range(4)]
KAYAK = [[P + 'boat_covered_kayak_01b', 0, 0, 0.02, 0]], 1.2, 4.0
COOLERS = [[P + 'coolbox_01a', -0.46, -0.25, 0, 180], [P + 'coolbox_01b', 0.46, -0.25, 0, 180], [P + 'coolbox_01b', -0.46, 0.25, 0, 0], [P + 'coolbox_01a', 0.46, 0.25, 0, 0], [P + 'coolbox_01a', 0, 0, 0.505, 90]], 1.9, 1.0
CATCH = [[P + 'fishingnet_crate_02a', -0.62, 0, 0, 0], [P + 'lobster_boxes_02b', 0.95, 0, 0, 0]], 3.2, 2.0
TRAPS = [[P + 'lobstertrap_01a', -0.42, 0, 0, 0], [P + 'lobstertrap_01a', 0.42, 0, 0, 0], [P + 'lobstertrap_01a', 0, 0, 0.435, 8], [P + 'buoy_dock_02a', 1.15, 0, 0, 0]], 2.4, 0.8
# The game has no rods to put in its racks, and an empty rack is no shop: floats on the wall, and what one takes along under them.
RODS = piece([[P + 'fishing_buoys_02b', 1.2, 0.25, 2.2, 90], [P + 'coolbox_01b', 0.45, 0.32, 0, 174], [P + 'fishing_tacklebox_01a', 0.45, 0.3, 0.505, 186], [P + 'fishing_bucket_01a', 1.05, 0.28, 0, 25],
              [P + 'fishing_bucket_01a', 1.42, 0.3, 0, 140], [P + 'coolbox_01a', 2.0, 0.32, 0, 185], [P + 'fishing_tacklebox_01a', 1.98, 0.3, 0.505, 172]], 2.45, 0.7, 2.3)


def outer_door(room):
    door = next((d for d in room.doors if getattr(d, 'outer', False)), room.doors[0])
    return plans.spot(room, door.side, door.middle)


def till(shops, home, hall, rng, ceiling):
    """The shops that sell tackle in the game have no counter that stands by itself, so one is made: sea charts on the wall behind it, and on it what one forgot to bring."""
    out = []

    def put(model, x, y, z=0.0, turn=0):
        out.append([model, round(x, 3), round(y, 3), round(z, 3), 0, 0, round(math.sin(math.radians(turn) / 2), 5), round(math.cos(math.radians(turn) / 2), 5)])
    middle, top = 1.6, 0.905
    put(M + 'counter_surf_01a', 1.3, middle, 0.0, 180)
    put(P + 'till_01a', 0.95, middle - 0.12, top)
    put(P + 'tips_jar_01a', 0.55, middle + 0.05, top)
    put(P + 'sunscreen_row_1m_a', 1.75, middle + 0.12, top, 180)
    put(P + 'books_nautical_01a', 2.3, middle, top, 160)
    put(M + 'nautical_map_01a', 0.75, 0.02, 1.7, 180)
    put(M + rng.choice(('nautical_map_02a', 'chart_diving_01a')), 1.95, 0.02, 1.7, 180)
    for k, model in enumerate(rng.sample((P + 'coolbox_01a', P + 'coolbox_01b', P + 'coolbox_06a'), 2)):
        put(model, 0.65 + 1.25 * k, 0.32, 0, 180)
    put(P + 'fishing_tacklebox_01a', 0.65, 0.3, 0.57, 175)
    counter = shops.blocks.Piece([(0.0, 2.6, out)], 1.98, 2.2, 'made')
    if not shops.counter(hall, [(home.main, counter)], rng, home.main, ceiling):
        hall.lacks['counter'] = 25


def hook(shops, home, spaces, rng, ceiling):
    """Tackle, live bait, charters and repairs: a wall of trophies, bait in tubs and fridges, a desk to book a boat at, and outboards on the stand."""
    hall = spaces['shop']
    shops.lights(hall, 'tube')
    till(shops, home, hall, rng, ceiling)
    bait = piece([[P + 'baits_01a', 0.5, 0.0, 0, 180], [P + 'baits_01a', 1.45, 0.0, 0, 180], [P + 'coolbox_06a', 2.6, 0.32, 0, 180], [P + 'coolbox_01a', 2.45, 0.32, 0.565, 184], [P + 'baits_02a', 2.6, 0.02, 1.65, 180], [P + 'fishing_bucket_01a', 3.45, 0.3, 0, 0],
                  [P + 'fishing_bucket_01a', 3.45, 0.68, 0, 60]], 3.75, 0.9, 2.25)
    charter = piece([[P + 'table_console_05a', 0.9, 0.35, 0, 180], [P + 'laptop_01a', 0.65, 0.35, 0.8, 180], [P + 'phone_desk_02a', 1.15, 0.35, 0.8, 180], [P + 'hotel_leaflets_01a', 1.45, 0.3, 0.8, 180], [P + 'leaflets_tourism_01b', 2.25, 0.28, 0, 180],
                     [P + 'trophy_fish_02a', 0.95, 0.17, 1.75, 180], [P + 'lifering_02a', 2.25, 0.02, 1.75, 180]], 2.75, 0.7, 2.25)
    wall = piece([[P + 'trophy_fish_07a', 0.85, 0.02, 1.95, 180], [P + 'trophy_fish_08a', 0.75, 0.02, 1.4, 180], [P + 'shark_jaw_01a', 2.1, 0.02, 1.6, 180], [P + 'trophy_fish_09a', 2.1, 0.08, 2.05, 180], [P + 'coolbox_01b', 0.6, 0.3, 0, 180],
                  [P + 'coolbox_01a', 1.55, 0.3, 0, 178], [P + 'fishing_tacklebox_01a', 0.6, 0.3, 0.505, 185], [P + 'fishing_tacklebox_01a', 1.55, 0.28, 0.505, 172], [P + 'coolbox_06a', 2.6, 0.32, 0, 180]], 3.3, 0.65, 2.3)
    motors = piece([[P + 'outboard_rack_04a', 1.25, 0.45, 0, 180]], 2.5, 1.2, 2.0)
    along(shops, hall, [charter], rng, door=outer_door(hall.room))
    along(shops, hall, [bait, wall, motors], rng)
    tackle = shelf(rng, ('fishing_tacklebox_01a', 'fishing_box_tackle_01a', 'coolbox_03a'), [[P + 'baits_02a', 1.07, 0.02, 1.65, 180]])
    along(shops, hall, [RODS, tackle, piece(PADDLES + [[P + 'coolbox_01b', 0.6, 0.3, 0, 180], [P + 'lobstertrap_01a', 1.75, 0.35, 0, 180]], 2.4, 0.65, 2.2)], rng)
    aisles.stock(shops, home, hall, rng, 'hook')
    islands(hall, rng, [COOLERS, TRAPS], 2)
    goods(shops, home, hall, rng, ceiling, 330, 0)
    # Where motors are taken apart, and fish is cut.
    if 'repair' not in spaces:
        return
    shed = spaces['repair']
    shops.lights(shed, 'tube')
    free_middle(shed, [[P + 'outboard_rack_04a', 0, 0.15, 0, 0], [P + 'oil_drain_tank_01a', 1.6, 0.2, 0, 90]], 3.7, 1.5, (0.5, 0.5))
    if shed.room.area > 55:                              # a boat that is being mended
        boat = [[P + 'boat_row_03a', 0, 0, 0.62, 0], *[[P + 'pallet_01a', 0, y, 0.15 * k, 90 * (k % 2)] for y in (-0.85, 0.85) for k in range(4)]]
        ends = ((0.15, 0.5), (0.85, 0.5)) if shed.room.wide > shed.room.deep else ((0.5, 0.15), (0.5, 0.85))
        any(free_middle(shed, turned(boat) if turn else boat, *((3.4, 1.8) if turn else (1.8, 3.4)), end) for end in rng.sample(ends, 2) for turn in (False, True))
    bench = piece([[P + 'workbench_wood_02a', 0.95, 0.42, 0, 180], [P + 'workbench_wood_02a', 2.75, 0.42, 0, 180], [P + 'cs_tool_wall_01a', 2.2, 0.04, 1.75, 180], [P + 'propeller_01a', 0.5, 0.35, 1.13, 180], [P + 'tool_bench_vice_01a', 1.5, 0.45, 0.9, 180],
                   [P + 'clutter_workshop_03b', 2.6, 0.2, 0.9, 180]], 4.4, 0.85, 2.55)
    cut = piece([[P + 'fishing_table_gutting_02a', 0.8, 0.52, 0, 180], [P + 'fishing_bucket_01a', 1.8, 0.3, 0, 0], [P + 'coolbox_04a', 2.25, 0.4, 0, 0]], 2.6, 1.05, 1.7)
    motors = piece([[P + 'outboard_motor_01a', 0.4, 0.4, 0, 180], [P + 'outboard_motor_01a', 1.05, 0.4, 0, 170], [P + 'anchor_02a', 1.75, 0.2, 0, 180]], 2.1, 0.95, 1.1)
    nets = piece([[P + 'fishingnet_crate_02a', 0.6, 0.8, 0, 0], [P + 'lobstertrap_01a', 1.65, 0.36, 0, 0], [P + 'lobstertrap_01a', 1.65, 0.36, 0.435, 6], [P + 'lifering_03a', 1.65, 0.02, 1.7, 180]], 2.1, 1.55, 2.1)
    if bench in along(shops, shed, [bench, cut, motors, nets], rng):
        shed.lacks['a bench'] = 15


def chandler(shops, home, spaces, rng, ceiling):
    """All that a boat needs: rope on drums, fenders, buoys, anchors, life vests, paint, and motors on their racks."""
    hall = spaces['shop']
    shops.lights(hall, 'tube')
    till(shops, home, hall, rng, ceiling)
    rope = piece([[P + 'rope_drums_01a', 0.35, 0.34, 0, 0], [P + 'rope_drums_01b', 1.0, 0.34, 0, 30], [P + 'rope_drums_01a', 1.65, 0.34, 0, 70], [P + 'oar_01a', 0.35, 0.04, 1.75, 180], [P + 'oar_01a', 0.6, 0.04, 1.75, 180], [P + 'lifering_02a', 1.35, 0.02, 1.75, 180]], 2.0, 0.7, 2.65)
    vests = piece([*[[P + 'lifevest_01a', 0.3 + 0.48 * k, 0.03, z, 180] for k in range(5) for z in (1.35, 1.95)], [P + 'coolbox_06a', 0.65, 0.32, 0, 180], [P + 'anchor_02a', 1.65, 0.2, 0, 180], [P + 'anchor_02a', 2.2, 0.2, 0, 176]], 2.55, 0.65, 2.3)
    fenders = piece([[P + 'buoy_dock_02a', 0.32, 0.32, 0, 0], [P + 'buoy_dock_02a', 0.9, 0.32, 0, 40], [P + 'buoy_navigation_01b', 1.35, 0.22, 0.78, 0], [P + 'buoy_navigation_01b', 1.72, 0.22, 0.78, 0], [P + 'buoy_decoration_06a', 0.4, 0.02, 2.3, 180],
                     [P + 'buoy_decoration_06a', 0.95, 0.02, 2.3, 180]], 2.0, 0.65, 2.4)
    motors = piece([[P + 'outboard_rack_04a', 1.25, 0.45, 0, 180]], 2.5, 1.2, 2.0)
    paint = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], *[[P + rng.choice(('paint_tin_01a', 'paint_tin_01b', 'paint_tin_02a')), 0.25 + 0.33 * k, 0.22, 0.92, 180] for k in range(6)], [M + 'art_anchor_01a', 1.07, 0.02, 1.8, 180]], 2.15, 0.5, 2.3)
    oil = shelf(rng, ('oil_container_01a', 'oil_container_03a', 'oil_container_07a', 'oil_can_01a'), [[P + 'propeller_01a', 0.5, 0.02, 1.6, 180], [P + 'propeller_01a', 1.15, 0.02, 1.6, 180], [P + 'propeller_01a', 1.8, 0.02, 1.6, 180]])
    paddles = piece(PADDLES + [[P + 'fender_dock_03a', 0.4, 0.62, 0.19, 0], [P + 'fender_dock_03a', 0.8, 0.62, 0.19, 0], [P + 'fender_dock_03a', 0.6, 0.62, 0.52, 0], [P + 'lobstertrap_01a', 1.75, 0.35, 0, 180]], 2.4, 1.25, 2.2)
    along(shops, hall, [motors, rope, vests, fenders, paint, oil, paddles], rng)
    islands(hall, rng, [([[P + 'rope_spool_01a', 0, 0, 0.02, 0]], 1.5, 1.5), ([[P + 'outboard_rack_04a', 0, 0.15, 0, 0]], 2.5, 1.4), CATCH], 2)
    aisles.stock(shops, home, hall, rng, 'chandler')
    goods(shops, home, hall, rng, ceiling, 160, 0)


KINDS = {
    'hook': {'name': 'tackle and charters', 'from': ('gun',), 'floors': ('wood',), 'paints': (25,), 'back': ('gas', 'cnv'), 'made': hook, 'lamp': None, 'rooms': ('shop', 'repair', 'store', 'office', 'bath'), 'papers': {'repair': 1}, 'more_floors': {'repair': 'garage'}},
    'hatch': {'name': 'tackle shop', 'from': ('gun',), 'floors': ('wood',), 'paints': (25,), 'back': ('gas', 'cnv'), 'made': hook, 'lamp': None, 'rooms': ('shop', 'store', 'office', 'bath')},
    'chandler': {'name': 'boat supplies', 'from': ('gun',), 'floors': ('ceramic',), 'paints': (14,), 'back': ('gas', 'cnv'), 'made': chandler, 'lamp': None, 'rooms': ('shop', 'store', 'office', 'bath'), 'papers': {}, 'more_floors': {}},
}
