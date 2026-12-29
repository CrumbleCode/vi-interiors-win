"""Where one waits: the front of a clinic, a vet and an office. A desk with somebody behind it that one sees from the door, rows of chairs along the walls with
what hangs over them, something to read and to drink. The real hospitals of the game are wards, so nothing of their walls belongs here."""
import re

from . import aisles, plans
from .corner import outer
from .special import M, P, along, free_middle, piece

BENCH, LONG_BENCH = (P + 'bench_wait_03a', 2.02), (P + 'bench_wait_03b', 2.68)
OVER = {'clinic': [M + 'wall_poster_medical_01a', M + 'wall_poster_medical_01c', M + 'wall_poster_medical_01b'],
        'vet': [M + '2d_calendar_animal_02a', M + '2d_calendar_animal_06a', M + '2d_calendar_animal_01a'], 'agency': [M + 'wall_art_m_01a', M + 'wall_art_m_01v']}
HANGS_AT = {'clinic': 1.65, 'vet': 2.0, 'agency': 0.8}       # metres: where their own middle is differs
FOOD = [(P + 'petfood_furries_03b', 0.50), (P + 'petfood_furries_03a', 0.50), (P + 'petfood_furries_02a', 0.36)]


def desk(kind):
    """The desk with who works there between it and the wall."""
    if kind == 'vet':
        return piece([[M + 'reception_desk_01a', 1.15, 1.45, 0, 0], [P + 'phone_desk_01a', 1.78, 1.81, 1.05, 356], [P + 'dog_bowl_01a', 0.55, 1.8, 1.05, 0], [P + 'chair_office_03a', 1.1, 0.55, 0, 190]], 2.3, 2.2, 2.0)
    return piece([[M + 'reception_desk_03a', 1.62, 1.35, 0, 0], [P + 'monitor_lcd_01a', 1.15, 1.3, 0.9, 0], [P + 'pc_keyboard_01a', 1.15, 1.02, 0.9, 0], [P + 'phone_desk_01a', 1.9, 1.05, 0.9, 0],
                  [P + ('leaflet_medical_02a' if kind == 'clinic' else 'cup_coffee_01a'), 2.1, 1.68, 1.05, 180], [P + 'chair_office_03a', 1.4, 0.5, 0, 180]], 3.3, 2.05, 2.0)


def seats(kind, bench, number):
    """A bench against the wall and what one looks at while waiting."""
    model, wide = bench
    pictures = OVER[kind]
    return piece([[model, wide / 2 + 0.05, 0.05, 0, 180], [pictures[number % len(pictures)], wide / 2 + 0.05, 0.02, HANGS_AT[kind], 180]], wide + 0.1, 0.8, 2.1)


def pet_food(rng):
    """Bags on the floor in a row, as every vet sells them."""
    things, x = [], 0.05
    for model, wide in FOOD:
        for _ in range(2):
            things += [[model, x + wide / 2, y, 0, 180 + rng.uniform(-6, 6)] for y in (0.16, 0.42)]
            x += wide
    return piece(things, x + 0.05, 0.62, 0.7)


def waiting(shops, home, spaces, rng, ceiling):
    kind, hall = home.look['shop'], spaces['shop']
    room = hall.room
    front = outer(room)
    at_door = plans.spot(room, front.side, front.middle)
    if not shops.counter(hall, [(home.main, desk(kind))], rng, home.main, ceiling):
        hall.lacks['counter'] = 25
    benches = [LONG_BENCH, BENCH, BENCH, LONG_BENCH, BENCH][:max(2, int(room.area / 11))]
    along(shops, hall, [seats(kind, one, n) for n, one in enumerate(benches)], rng, door=at_door)
    small = [piece([[P + 'watercooler_01a', 0.3, 0.02, 0, 180]], 0.6, 0.45, 1.6), piece([[P + 'magazine_rack_02a', 0.4, 0.2, 0, 180]], 0.8, 0.4, 1.05), piece([['veg_pot_snakeplant_int_01', 0.45, 0.45, 0, 0]], 0.9, 0.9, 1.9)]
    own = {'vet': [pet_food(rng), piece([[P + 'wall_board_cork_01a', 0.95, 0.02, 0, 180]], 1.9, 0.1, 2.1)],
           'clinic': [piece([[M + 'shelf_medical_02a', 1.05, 0.02, 0, 180]] + [[P + 'box_cardboard_medical_%s' % one, 0.35 + 0.45 * k, 0.24, 0.67, 180] for k, one in enumerate(('01a', '03a', '04a', '01a'))], 2.1, 0.5, 2.15)],
           'agency': [piece([[P + 'wall_board_cork_01a', 0.95, 0.02, 0, 180]], 1.9, 0.1, 2.1), piece([['veg_pot_anthurium_int_01', 0.48, 0.48, 0, 0]], 0.96, 0.96, 1.4)]}[kind]
    along(shops, hall, own + small, rng)
    if room.area > 38:                                   # a second row in the middle, back to back
        model, wide = BENCH
        rows = [[model, 0, 0.02, 0, 180], [model, 0, -0.02, 0, 0]]
        free_middle(hall, rows, wide + 0.1, 1.5) or free_middle(hall, [[m, -y, x, z, turn + 90] for m, x, y, z, turn in rows], 1.5, wide + 0.1)
    if kind == 'vet':                                    # food and what else an animal needs, where one waits
        aisles.stock(shops, home, hall, rng, kind, 16)
    shops.lights(hall, 'panel')


# What a store of a petrol station holds and these do not.
NOT_OURS = re.compile(r'beer|wine|liquor|vodka|whiske?y|rum_|coctel|snack|grocery|protein|cigar|food|soda|candy|chips|jerky|produce|cereal|truck|tyre|oil_|cage|can_stock')

KINDS = {'clinic': {'name': 'clinic', 'from': ('hsp',), 'floors': ('ceramic', 'tiles'), 'paints': (0, 14, 39), 'back': ('hsp', 'cnv'), 'made': waiting, 'lamp': None, 'no_stock': NOT_OURS},
         'vet': {'name': 'animal clinic', 'from': ('hsp',), 'floors': ('ceramic', 'tiles'), 'paints': (14, 25, 39), 'back': ('cnv',), 'made': waiting, 'lamp': None, 'no_stock': NOT_OURS},
         'agency': {'name': 'office', 'from': ('off',), 'floors': ('wood', 'tiles'), 'paints': (0, 14, 17), 'back': ('off', 'cnv'), 'made': waiting, 'lamp': None, 'no_stock': NOT_OURS}}
