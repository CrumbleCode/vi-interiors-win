"""The five that have an office side by side on Key Lento, by the boards over their doors: air conditioning, a lawyer, somebody who builds decks, one who cleans
with high pressure, and a therapist. Each has a front of its own; behind it is what they need, and for the largest a toilet. See row.py."""
from . import blocks, plans
from .row import UNITS, desks, piece, plan, shelf
from .special import M, P, along, free_middle

UNITS.update({'aircon': ('aircon', 'parts', None), 'lawyer': ('lawyer', 'files', None), 'decks': ('shop', 'store', 'bath'), 'pressure': ('pressure', 'pumps', None), 'therapist': ('therapist', 'quiet', None)})
plans.KINDS.update({name: plans.Kind(0.15, 12, 2.8, 3.2, 0, False) for name in ('aircon', 'parts', 'lawyer', 'files', 'pressure', 'pumps', 'therapist', 'quiet')})
BOOKS = (('books_04a', 0.42), ('books_05a', 0.42), ('book_old_row_01a', 0.44), ('books_02a', 0.36), ('books_03a', 0.39))
CASE = M + 'shelf_wood_03a', (0.07, 0.34, 0.84, 1.33)    # a high bookcase, and the heights of its boards


def bookcases(rng, count, books=BOOKS, full=0.95):
    """High bookcases side by side, with a row of books on nearly every board."""
    things = []
    for k in range(count):
        middle = 0.4 + 0.76 * k
        things.append([CASE[0], middle, 0.24, 0, 90])
        for z in CASE[1]:
            if rng.random() < full:
                model, wide = rng.choice(books)
                things.append([P + model, middle + rng.uniform(-1, 1) * max(0, 0.32 - wide / 2), 0.24, z, 180])
    return piece(things, 0.76 * count + 0.06, 0.5, 2.0)


def waiting(count, *over, plant=None):
    """Chairs side by side with something over them."""
    things = [[P + 'chair_waiting_01a', 0.35 + 0.66 * k, 0.4, 0, 180] for k in range(count)] + [[M + model, x, 0.03, z, 180] for model, x, z in over]
    return piece(things + ([[plant, 0.66 * count + 0.45, 0.42, 0, 0]] if plant else []), 0.66 * count + (0.85 if plant else 0.1), 0.82, 2.2)


def aircon(shops, home, front, back, rng, ceiling):
    """Units to choose from on the wall and on the floor, filters, and a bench with tools."""
    desks(shops, home, front, rng, ceiling, 1)
    wall = piece([[P + 'aircon_int_02a', 0.65 + 1.3 * k, 0.02, z, 180] for k in range(2) for z in (1.35, 1.9)] + [[P + 'table_console_05a', 1.3, 0.35, 0, 180], [M + 'thermostat_01a', 1.3, 0.01, 1.62, 180],
                  [P + 'aircon_int_01a', 0.85, 0.3, 1.06, 170], *[[M + 'hvac_nozzle_diffuser_0%d' % (k + 1), 1.4 + 0.3 * k, 0.3, 0.95, 180] for k in range(2)]], 2.6, 0.75, 2.2)
    floor = piece([[P + 'aircon_m_01d', 0.45, 0.46, 0, 180], [P + 'aircon_m_13b', 1.55, 0.6, 0, 180]], 2.25, 1.2, 1.7)
    boxes = piece([[P + 'box_cardboard_13a', 0.35, 0.35, 0, 0], [P + 'box_cardboard_13b', 0.35, 0.35, 0.45, 20], [P + 'box_cardboard_01a', 1.0, 0.35, 0, 8]], 1.4, 0.75, 1.2)
    along(shops, front, [wall, floor, waiting(2, ('poster_office_01a', 0.4, 1.7), ('poster_office_01b', 0.9, 1.7), plant='veg_pot_bamboo_int_02')], rng)
    bench = piece([[P + 'workbench_metal_01a', 0.9, 0.42, 0, 180], [P + 'tool_pegboard_01a', 0.9, 0.02, 1.7, 180], [P + 'tool_drill_01a', 0.5, 0.4, 0.9, 200], [P + 'toolbox_02a', 1.2, 0.35, 0.9, 180], [P + 'compressor_03a', 2.15, 0.35, 0, 180]], 2.5, 0.9, 2.55)
    along(shops, back, [bench, floor, boxes], rng)


def lawyer(shops, home, front, back, rng, ceiling):
    """A desk before a wall of books, certificates, two good chairs to wait in, and files behind."""
    desks(shops, home, front, rng, ceiling)
    papers = piece([[P + 'cabinet_office_03a', 0.8, 0.03, 0, 180], [P + 'light_table_task_01a', 0.35, 0.24, 0.84, 180], [P + 'books_05a', 1.1, 0.24, 0.84, 180],
                    *[[M + 'frame_certificate_01a', x, 0.03, z, 180] for x, z in ((0.45, 1.75), (1.15, 1.75), (0.8, 2.15))]], 1.6, 0.5, 2.4)
    chairs = piece([[P + 'chair_arm_18a', 0.45, 0.42, 0, 180], [M + 'table_side_marble_01b', 1.08, 0.35, 0, 0], [P + 'chair_arm_18a', 1.7, 0.42, 0, 180], [M + 'canvas_artisan_01a', 1.08, 0.03, 1.7, 180]], 2.15, 0.85, 2.3)
    along(shops, front, [bookcases(rng, 3), papers, chairs, piece([['veg_pot_corn_int_02', 0.4, 0.42, 0, 0]], 0.8, 0.8, 2.2)], rng)
    files = piece([[P + 'cabinet_filing_04a', 0.28 + 0.52 * k, 0.04, 0, 180] for k in range(4)] + [[P + 'box_filing_01a', x, 0.35, 1.32, 180 + 6 * k] for k, x in enumerate((0.3, 0.95, 1.7))], 2.15, 0.75, 1.9)
    along(shops, back, [files, bookcases(rng, 2), files], rng)


def decks(shops, home, front, back, rng, ceiling):
    """Kinds of wood to choose from, a piece of railing, and a table with plans."""
    desks(shops, home, front, rng, ceiling)
    wood = piece([[P + 'wood_planks_01a', 0.42, 0.05, 0, 180], [P + 'wood_planks_02a', 1.1, 0.05, 0, 180], [M + 'decor_pallet_wall_01d', 1.95, 0.03, 1.55, 180]], 2.4, 0.95, 2.4)
    rail = piece([[P + 'cover_railing_planks_01b', 1.0, 0.12, 0.64, 180], [P + 'chair_waiting_02a', 0.5, 0.46, 0, 176], [P + 'chair_waiting_02a', 1.5, 0.48, 0, 185]], 2.0, 1.0, 1.4)
    tins = shelf((('paint_tin_01a', 0.3), ('paint_tin_01b', 0.3), ('paint_tin_02a', 0.2), ('book_architecture_stack_01a', 0.3), ('book_architecture_01a', 0.27)), rng)
    along(shops, front, [wood, tins, rail, piece([[P + 'whiteboard_01a', 1.05, 0.03, 0.1, 180]], 2.1, 0.3, 2.4), piece([['veg_pot_corn_int_02', 0.4, 0.42, 0, 0]], 0.8, 0.8, 2.2)], rng)
    free_middle(front, [[P + 'table_dining_10a', 0, 0, 0, 0], [P + 'book_architecture_01a', -0.2, 0.12, 0.752, 12], [P + 'book_architecture_stack_01a', 0.24, 0.2, 0.752, -20], [P + 'paint_tin_02a', 0.22, -0.22, 0.752, 30]], 1.9, 1.9, (0.55, 0.6))
    bench = piece([[P + 'workbench_wood_02a', 0.9, 0.42, 0, 180], [P + 'tool_pegboard_01a', 0.9, 0.02, 1.7, 180], [P + 'tool_drill_01a', 0.5, 0.4, 0.9, 200], [P + 'toolbox_02a', 1.2, 0.35, 0.9, 180]], 1.85, 0.85, 2.55)
    along(shops, back, [bench, wood], rng)


def pressure(shops, home, front, back, rng, ceiling):
    """A desk, what they clean with on shelves, and the pumps behind."""
    desks(shops, home, front, rng, ceiling, 1)
    bottles = piece([[P + 'shelf_book_01a', 0.55, 0.02, 0, 180], [P + 'shelf_book_01a', 1.6, 0.02, 0, 180], [P + 'cleaner_row_02b', 0.6, 0.2, 0.92, 180], [P + 'cleaner_row_01b', 1.62, 0.2, 0.92, 180]], 2.15, 0.5, 1.6)
    buckets = piece([[P + 'bucket_04a', 0.25, 0.3, 0, 0], [P + 'bucket_04b', 0.68, 0.3, 0, 30], [P + 'bucket_youtool_01a', 1.1, 0.28, 0, 90], [P + 'bucket_cleaningsup_01a', 1.5, 0.28, 0, 10]], 1.75, 0.6, 0.8)
    along(shops, front, [bottles, waiting(2, ('poster_office_01c', 0.4, 1.7), ('poster_office_01a', 0.9, 1.7)), buckets, piece([['veg_pot_bamboo_int_02', 0.4, 0.42, 0, 0]], 0.8, 0.8, 2.2)], rng)
    pumps = piece([[P + 'compressor_01a', 0.95, 0.35, 0, 180], [P + 'compressor_03a', 2.2, 0.35, 0, 180], [P + 'compressor_03a', 2.85, 0.35, 0, 180]], 3.2, 0.75, 1.4)
    along(shops, back, [pumps, piece([[P + 'cleaning_trolley_01a', 0.85, 0.45, 0, 90]], 1.7, 0.9, 1.8), buckets, bottles], rng)


def therapist(shops, home, front, back, rng, ceiling):
    """A sofa and an armchair on a rug, books, plants and soft light: no desk between the two who talk."""
    talk = [[M + 'rug_11a', 0, 0, 0.004, 0], [P + 'chair_arm_04b', 0, 0.95, 0, 0], [P + 'chair_arm_06a', 0, -0.75, 0, 180], [M + 'table_side_marble_01b', 0.85, -0.55, 0, 0], [P + 'book_selfcare_stack_01a', 0.85, -0.55, 0.45, 20], [M + 'table_side_02a', 0, 0.02, 0, 0]]
    if not free_middle(front, talk, 2.9, 3.0, (0.5, 0.55)) and not free_middle(front, [[m, -y, x, z, t + 90] for m, x, y, z, t in talk], 3.0, 2.9, (0.5, 0.55)):
        front.lacks['a place to talk'] = 25
    calm = (('book_selfcare_stack_01a', 0.26), ('books_02a', 0.36), ('orn_spiritual_01a', 0.26), ('lamp_salt_01a', 0.2), ('candle_dandee_01a', 0.14))
    side = piece([[P + 'table_console_05a', 0.85, 0.35, 0, 180], [P + 'lamp_salt_01a', 0.3, 0.35, 0.8, 0], [P + 'book_selfcare_01b', 0.85, 0.33, 0.8, 195], [P + 'vase_04a', 1.4, 0.35, 0.8, 0], [M + 'canvas_artisan_01b', 0.85, 0.03, 1.7, 180]], 1.75, 0.6, 2.2)
    along(shops, front, [side, bookcases(rng, 1, calm), waiting(2, ('frame_certificate_01b', 0.4, 1.7), ('frame_certificate_01b', 0.9, 1.7)), piece([['veg_pot_corn_int_02', 0.4, 0.42, 0, 0]], 0.8, 0.8, 2.2), piece([['veg_pot_bamboo_int_02', 0.4, 0.42, 0, 0]], 0.8, 0.8, 2.2)], rng)
    desk = piece([[P + 'desk_office_02b', 1.0, 0.42, 0, 180], [P + 'chair_office_01a', 1.0, 0.92, 0, 0], [P + 'light_table_task_01a', 0.3, 0.35, 0.75, 200], [P + 'laptop_01a', 1.0, 0.45, 0.75, 180], [P + 'book_selfcare_stack_01a', 1.6, 0.35, 0.75, 170]], 2.0, 1.25, 1.4)
    along(shops, back, [desk, bookcases(rng, 2), piece([[P + 'cabinet_filing_04b', 0.3, 0.04, 0, 180], [P + 'coffee_machine_02a', 0.3, 0.33, 1.02, 180]], 0.6, 0.75, 1.7)], rng)


MAKE = {'aircon': aircon, 'lawyer': lawyer, 'decks': decks, 'pressure': pressure, 'therapist': therapist}


def furnish(shops, home, spaces, rng, ceiling):
    from . import furnish as homes
    for unit, make in MAKE.items():
        front, behind, toilet = UNITS[unit]
        if front not in spaces:
            continue
        shops.lights(spaces[front], 'panel')
        shops.lights(spaces[behind], 'tube' if unit in ('aircon', 'decks', 'pressure') else 'panel')
        make(shops, home, spaces[front], spaces[behind], rng, ceiling)
        if toilet in spaces:
            spaces[toilet].lights()
            homes.bathing(spaces[toilet], home.look, tub=False)
        for name in (front, behind):
            if not spaces[name].taken:
                spaces[name].lacks['furniture'] = 30


KINDS = {
    'strip': {'name': 'row of small offices', 'glass': True, 'from': ('off', 'clt'), 'floors': ('wood',), 'paints': (14,), 'back': ('cnv', 'gas'), 'made': furnish, 'lamp': None, 'rooms': (), 'plan': plan(('aircon', 'lawyer', 'decks', 'pressure', 'therapist')),
              'papers': {'aircon': 1, 'parts': 0, 'lawyer': 34, 'files': 6, 'pressure': 36, 'pumps': 0, 'therapist': 43, 'quiet': 25},
              'more_floors': {'aircon': 'tiles', 'parts': 'garage', 'lawyer': 'walnut', 'files': 'grey', 'pressure': 'tiles', 'pumps': 'garage', 'therapist': 'wood', 'quiet': 'wood'}},
}
