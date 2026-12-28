"""Shops for who goes out: one that hires out bicycles, tents and boats, as Wild Paths Rentals, and one for divers, as Out of Depth. And what a shop shows in the space
behind its windows, when its door lies further back than its glass."""
from . import decor, plans
from .special import M, P, along, piece
from .trades import ROOMS, SHED, bicycles, built, from_real, lanes
from .water import islands, outer_door

decor.ACROSS.add('camping_packed_tent_01a')
decor.LIFT.update({'backpack_01a': 0.23, 'backpack_01b': 0.23})
CAMP = [(['camping_stove_01a'], 0.16, 0.15), (['lantern_01a'], 0.15, 0.2), (['light_lantern_01b'], 0.19, 0.29), (['camping_packed_tent_01a'], 0.72, 0.28), (['flask_milk_01a'], 0.24, 0.33), (['coolbox_03a'], 0.6, 0.43)]
PACKS = [(['backpack_01a', 'backpack_01b'], 0.36, 0.445)]
DIVE = [(['mask_diving_01a'], 0.24, 0.12), (['clutter_diving_05a'], 0.24, 0.28), (['book_diving_row_01a', 'book_diving_row_01b'], 0.42, 0.24), (['mask_diving_01a'], 0.24, 0.12), (['orn_shell_02a'], 0.15, 0.09)]
TANKS = [(['coolbox_03a'], 0.6, 0.43)]


def desk(more):
    """A counter with a till, 2.7 metres wide, with this against the wall behind it."""
    top, front = 0.905, 1.6
    return [[M + 'counter_surf_01a', 1.35, front, 0, 0], [P + 'till_01a', 1.0, front - 0.1, top, 0], [P + 'tips_jar_01a', 0.55, front, top, 0], [P + 'sunscreen_row_1m_a', 1.85, front + 0.1, top, 0], *more]


def shelves(rng, count, small, tall):
    return [decor.shelf(rng, decor.DARK, tall, small) for _ in range(count)]


def racks_of_boats(count):
    return [piece([[M + 'kayak_wall_01a', 1.47, 0.02, 0.42, 180], [M + 'kayak_wall_01a', 1.47, 0.02, 1.62, 180]], 2.95, 0.98, 2.45) for _ in range(count)]


def paddles():
    return piece([[P + 'kayak_paddle_01a', 1.2, 0.05, 1.15 + 0.22 * k, 180] for k in range(6)] + [[P + 'coolbox_01b', 0.6, 0.3, 0, 180], [P + 'coolbox_01a', 1.7, 0.3, 0, 176]], 2.4, 0.62, 2.35)


def vests(rng):
    return piece([[P + 'lifevest_01a', 0.3 + 0.48 * k, 0.03, z, 180] for k in range(5) for z in (1.3, 1.92)] + [[P + 'coolbox_05a', 0.4 + 0.62 * k, 0.26, 0, 180 + rng.uniform(-5, 5)] for k in range(4)], 2.5, 0.55, 2.3)


def trails(shops, home, spaces, rng, ceiling):
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    built(shops, home, hall, rng, ceiling, desk([[M + 'poster_map_01a', 0.5, 0.02, 1.65, 180], [M + '2d_poster_scenic_02a', 1.35, 0.02, 1.65, 180], [M + 'poster_map_02a', 2.2, 0.02, 1.65, 180], [P + 'coolbox_04a', 0.4, 0.4, 0, 90],
                                                 [P + 'backpack_01a', 1.2, 0.24, 0.23, 180], [P + 'backpack_01b', 1.7, 0.24, 0.23, 176]]), 2.7, 2.0, 2.3)
    bikes = [piece(bicycles(rng, count), 0.66 * count + 0.24, 2.0, 1.2) for count in (5, 4, 3)]
    tyres = [piece([[M + 'bike_offroad_tire_rack_01a', 0.99, 0.37, 0, 180]], 2.0, 0.75, 2.66), piece([[M + 'bike_parts_shelf_01a', 1.0, 0.4, 0, 180]], 2.0, 0.8, 2.3)]
    around, room = shelves(rng, max(3, int(hall.room.area / 11)), CAMP, PACKS), hall.room
    along(shops, hall, [one for one in (bikes[0], *tyres) if one.high < ceiling - 0.05], rng, door=outer_door(room))
    along(shops, hall, [racks_of_boats(1)[0], *around[:4], paddles(), vests(rng), bikes[1], *racks_of_boats(1), *around[4:]], rng)
    camp = [[P + 'chair_camping_01a', -0.75, 0.35, 0, 150], [P + 'chair_camping_01a', 0.75, 0.35, 0, 210], [P + 'coolbox_01a', 0, 0.75, 0, 180], [P + 'lantern_01a', 0.1, 0.75, 0.51, 0], [P + 'camping_packed_tent_01a', -0.3, -0.75, 0, 80],
            [P + 'camping_packed_tent_01a', 0.55, -0.7, 0, 100], [P + 'camping_stove_01a', 0.05, 0.0, 0, 0], [P + 'backpack_01b', 1.25, -0.35, 0.23, 200]]
    kayak = [[P + 'boat_covered_kayak_01b', x, 0, 0.02, 0] for x in (-0.62, 0.62)]
    islands(hall, rng, [(camp, 2.9, 2.4), (kayak, 2.5, 4.0), (camp, 2.9, 2.4), (kayak[:1], 1.2, 4.0)], 2 + int(room.area / 60))
    from_real(shops, home, hall, rng, ceiling, 150, 120, 'guitar|tv_|hair|chair_metal|notebook|rod_display|gun|ammo|rifle|deer|target|bow|flower|jewel')


def diver(shops, home, spaces, rng, ceiling):
    hall = spaces['shop']
    lanes(hall)
    shops.lights(hall, 'tube')
    built(shops, home, hall, rng, ceiling, desk([[M + 'poster_diving_01a', 0.55, 0.02, 1.65, 180], [M + 'nautical_map_02a', 1.6, 0.02, 1.7, 180], [P + 'leaflet_diving_01a', 2.45, 1.7, 0.905, 0], [P + 'tank_scuba_01a', 0.35, 0.2, 0, 0],
                                                 [P + 'tank_scuba_01a', 0.6, 0.2, 0, 50], [P + 'equipment_diving_01a', 1.4, 0.4, 0, 180], [P + 'equipment_diving_02a', 2.1, 0.32, 0, 180]]), 2.7, 2.0, 2.3)
    suits = [piece([[P + 'wetsuit_rack_01a', 0.75, 0.03, 1.35, 180], [P + 'wetsuit_rack_01a', 2.3, 0.03, 1.35, 180]], 3.1, 0.7, 2.25), piece([[P + 'wetsuit_rack_01a', 0.75, 0.03, 1.35, 180]], 1.55, 0.7, 2.25)]
    tanks = piece([[P + 'tank_scuba_01a', 0.15 + 0.24 * k, 0.16 + 0.25 * row, 0, rng.uniform(0, 360)] for k in range(8) for row in range(2)] + [[M + 'poster_diving_01a', 0.95, 0.02, 1.6, 180]], 2.0, 0.55, 2.2)
    fill = piece([[P + 'compressor_01a', 0.95, 0.4, 0, 180], [P + 'tank_scuba_01b', 2.05, 0.3, 0, 0], [P + 'tank_diving_old_02a', 2.4, 0.2, 0, 0]], 2.6, 0.75, 1.4)
    fins = piece([[P + 'mask_diving_02a', 0.25 + 0.3 * k, 0.03, z, 180] for k in range(6) for z in (1.45, 1.85)]
                 + [[P + 'fin_diving_01a', 0.3 + 0.32 * k, 0.33, 0, 180 + rng.uniform(-6, 6)] for k in range(3)] + [[P + 'fin_diving_03a', 1.25 + 0.3 * k, 0.4, 0, 180 + rng.uniform(-6, 6)] for k in range(2)], 2.0, 0.8, 2.0)
    around = shelves(rng, max(3, int(hall.room.area / 11)), DIVE, TANKS)
    along(shops, hall, [suits[0]], rng, door=outer_door(hall.room))
    along(shops, hall, [tanks, *around[:3], fins, suits[1], fill, vests(rng), *around[3:]], rng)
    wet = [[P + 'wetsuit_fin_01b', -0.55, 0.2, 0, 10], [P + 'equipment_diving_02a', 0.35, 0.35, 0, 200], [P + 'equipment_diving_01a', 0.6, -0.4, 0, 170], [P + 'coolbox_01a', -0.4, -0.5, 0, 0], [P + 'tank_scuba_01b', 0.95, 0.1, 0, 60]]
    islands(hall, rng, [(wet, 2.4, 1.8)], 1 + int(hall.room.area / 45))
    from_real(shops, home, hall, rng, ceiling, 150, 120, 'guitar|tv_|hair|chair_metal|notebook|gun|ammo|rifle|deer|hunt|target|bow|flower|jewel')
    if 'bench' in spaces:
        along(shops, spaces['bench'], [fill, tanks], rng)


# --- behind the glass ---------------------------------------------------------------------------------------------------
# What stands there, by the kind of shop, [model, how high its zero is, turn from facing the street]; a shop without its own has seats there, or plants.
BEACH = [('surfboard_01a', 0, 0), ('coolbox_01a', 0, 8), ('surfboard_03a', 0, 0), ('boogie_board_stack_01a', 0, 0), ('surfboard_01a', 0, 0), ('coolbox_05a', 0, -8)]
IN_WINDOW = {
    'paddler': BEACH, 'outdoor': BEACH, 'tackle': BEACH,
    'trails': [('sign_aframe_wildpaths_01a', 0, 0), ('mint_pawn_bike_01a', 0, 90), ('chair_camping_01a', 0, 10), ('camping_packed_tent_01a', 0, 70), ('backpack_01a', 0.23, 0), ('coolbox_01a', 0, 0), ('chair_camping_01a', 0, -12), ('surfboard_03a', 0, 0)],
    'diver': [('equipment_diving_02a', 0, 0), ('tank_scuba_01b', 0, 0), ('surfboard_03a', 0, 0), ('wetsuit_fin_01b', 0, 0), ('equipment_diving_01a', 0, 0), ('tank_scuba_01b', 0, 40)],
    'nautical': [('buoy_dock_02a', 0, 0), ('anchor_02a', 0, 0), ('barrel_wood_01a', 0, 0), ('buoy_dock_01a_norope', 0, 0)],
    'decor': [('vase_06a', 0, 0), ('vase_bamboo_01a', 0, 0), ('art_vase_01a', 0, 0), ('basket_wicker_02a', 0, 0), ('lamp_candle_01a', 0, 0)],
}
plans.SIDE_ROOM['shop'] = 0                             # the spaces behind the glass belong to where one buys
FACING = {'south': 0, 'east': 90, 'north': 180, 'west': 270}
APART = 0.45                                             # metres


def window(shops, space, kind, rng, style):
    """A row of things that who goes by sees, behind the glass."""
    room, home = space.room, space.home
    side = room.windows[0].side if room.windows else next((plans.OPPOSITE[door.side] for door in room.doors), 'south')
    along_, across = room.along(side), {'south': (room.y0, 1), 'north': (room.y1, -1), 'west': (room.x0, 1), 'east': (room.x1, -1)}[side]
    deep = min(room.wide, room.deep) if side in ('north', 'south') and room.deep < room.wide or side in ('west', 'east') and room.wide < room.deep else 1.0
    shops.lights(space, 'spot')
    things = IN_WINDOW.get(kind) or [(one[len(P):] if one.startswith(P) else one, 0, 0) for one in (style.get('plant') or [])[:3]]
    at, k, first = along_[0] + 0.25, 0, 0 if not room.name[5:] else 4 * int(room.name[5:])                    # another row in the next window
    while things and k < 40:
        model, z, more = things[(k + first) % len(things)]
        model = model if model.startswith('mint_') else P + model
        (x0, y0, _), (x1, y1, high) = home.box_of(model)
        wide, thick = (x1 - x0, y1 - y0) if abs(more) < 45 else (y1 - y0, x1 - x0)
        if at + wide > along_[1] - 0.2:
            break
        k += 1
        if thick > deep - 0.1 or z + high > home.ceiling - 0.1:
            continue
        middle, off = at + wide / 2, across[0] + across[1] * min(deep / 2, 0.12 + thick / 2 + 0.2)
        x, y = (middle, off) if side in ('north', 'south') else (off, middle)
        home.put(model, x, y, z, FACING[side] + more)
        space.taken.append((x - 0.3, x + 0.3, y - 0.3, y + 0.3))
        at += wide + APART + rng.uniform(0, 0.25)
    return k


BOTH = {'from': ('gun',), 'floors': ('wood',), 'back': ('gas', 'cnv'), 'lamp': None, 'rooms': ROOMS, **SHED}
KINDS = {'trails': {**BOTH, 'name': 'bicycles, tents and boats', 'paints': (48,), 'made': trails},
         'diver': {**BOTH, 'name': 'dive shop', 'paints': (37,), 'made': diver}}
