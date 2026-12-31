"""What homes are furnished with, by who lives there. Models of the game's own, by name; the order does not matter unless said."""
import random
import re

P, M = 'prop_am_', 'mint_'


def named(prefix, names):
    return [prefix + name for name in names.split()]


# What any home has.
USUAL = {
    'backwards': {M + 'kitchen_units_01a'},              # made with the front to the north
    'counter': [M + 'kitchen_units_01a'],
    'sink': [M + 'sink_unit_07a'],
    'cooker': named(P, 'cooker_01a cooker_01b'),
    'fridge': named(P, 'fridge_01a fridge_01b fridge_01c'),
    'pan': named(P, 'pan_01a pot_01a pot_02c'),
    'counter_thing': named(P, 'microwave_01b microwave_04a kettle_01a toaster_01a breadbin_01a knife_block_01a utensils_holder_01a dishrack_01a bread_basket_01a'),
    'calendar': named(M, 'wall_calendar_03a 2d_calendar_animal_02a calendar_hunting_01a'),
    'plate': named(P, 'plate_01a plate_02a'),
    'centrepiece': named(P, 'bowl_fruit_01a bowl_fruit_02a vase_08a'),
    'mug': named(P, 'cup_mug_01a cup_mug_02a cup_mug_leonida_01a cup_mug_usflag_01a cup_mug_sugarfish_01a'),
    'magazine': named(P, 'magazine_gossip_01a read_magazine_fishing_01a magazine_auto_01a magazine_fashion_01a magazine_hunting_01a magazine_sport_01a'),
    'table_thing': named(P, 'bowl_nuts_01a orn_bowl_safehouse_01a tv_remote_01a'),
    'table_lamp': named(P, 'light_table_urn_08a light_table_urn_09a light_table_urn_07a light_table_club_shade_04a'),
    'bedside_lamp': named(P, 'light_table_urn_08a light_table_club_shade_04a light_table_urn_07a'),
    'bedside': named(P, 'drawers_unit_01a drawers_unit_01h'),
    'bedside_thing': [P + 'radio_alarm_01a', M + 'frame_photo_04h', P + 'books_nautical_01a'],
    'chest_thing': [M + 'frame_photo_04g', M + 'frame_photo_04h', P + 'radio_01a', P + 'orn_skull_01a', P + 'vase_08a', P + 'orn_bowl_safehouse_01a', P + 'basket_wicker_01b'],
    'floor_lamp': named(P, 'light_floor_lamp_01a light_floor_torchiere_02a'),
    'plant': ['veg_pot_birdofparadise_sml_01'],
    'bookcase': [P + 'shelf_book_res_01a'],
    'desk_lamp': named(P, 'light_table_task_01a light_table_task_banker_01a light_table_task_swing_01a'),
    'desk_thing': named(P, 'laptop_01a laptop_01b'),
    'desk_chair': named(P, 'chair_office_01a'),
    'bed_child': named(P, 'bed_twin_03a'),
    'toy': [P + 'toy_teddy_01a'],
    'toy_large': [M + 'toy_teddy_large_01b'],
    'bath': named(M, 'bath_01a bath_01b'),
    'shower': [M + 'bath_01a'],
    'toilet': named(M, 'toilet_01a toilet_01b toilet_01c'),
    'basin': named(M, 'sink_unit_01a sink_unit_04a'),
    'bath_mirror': named(M, 'mirror_wall_s_02a am_mirror_wall_06a'),
    'bath_mat': [M + 'mat_bathroom_small_01a'],
    'toilet_brush': named(P, 'toilet_brush_01a toilet_brush_02a'),
    'laundry_basket': named(P, 'laundrybasket_03a laundrybasket_01a'),
    'washer': [P + 'washing_machine_01a'],
    'dryer': [P + 'dryer_01a'],
    'mirror': named(M, 'mirror_wall_m_06a mirror_wall_s_02a'),
    'door_mat': named(M, 'mat_door_res_01a mat_entrance_06a'),
    'coat_hooks': [M + 'coathooks_01a'],
    'wardrobe': [P + 'wardrobe_01a'],
    'floors': {'great': 'wood', 'living': 'wood', 'studio': 'wood', 'kitchen': 'tiles', 'bed': 'carpet', 'bed2': 'carpet', 'bed3': 'carpet', 'bath': 'tiles', 'bath2': 'tiles',
               'laundry': 'tiles', 'study': 'wood', 'hall': 'carpet'},
}

# People who have lived there for long, away from the city.
FARM = {**USUAL,
    'sofa': named(P, 'sofa_02a_2s sofa_11a_3s sofa_02a_3s'), 'sofa_small': [P + 'sofa_02a_2s'],
    'armchair': named(P, 'chair_rocking_01a chair_arm_14a chair_arm_08a'), 'cushion': named(P, 'cushion_04a cushion_05a cushion_02b'),
    'tv_stand': [P + 'tv_stand_01a'], 'tv': named(P, 'tv_06a tv_03a'),
    'coffee_table': named(P, 'table_coffee_01a table_coffee_19a'), 'side_table': named(P, 'table_side_small_11a table_side_small_19a'),
    'rug': named(M, 'rug_14b rug_12a rug_11a rug_hide_01b rug_14a'), 'console': named(P, 'table_console_06a table_console_08a'),
    'dining_table': named(P, 'table_dining_02b table_dining_10b'), 'dining_chair': named(P, 'chair_wood_07a chair_wood_01a'),
    'bed': named(P, 'bed_queen_04a bed_double_02a bed_queen_02a'), 'drawers': named(P, 'drawers_unit_01c drawers_unit_01f drawers_unit_01e drawers_unit_02a'),
    'desk': [P + 'desk_wood_01a'],
    'painting': named(M, 'painting_low_02a painting_low_02c painting_low_02e painting_low_02h painting_low_02d'),
    'painting_small': [M + 'painting_low_01a', M + 'painting_low_03a', M + 'painting_low_03c', M + 'frame_photo_02c', M + 'painting_low_06a', P + 'clock_wall_01a'],
    'papers': {'great': 'plain', 'living': 'living', 'studio': 'plain', 'kitchen': 'kitchen', 'bed': 'bedroom', 'bed2': 'hall', 'bed3': 'living', 'bath': 'tiles', 'bath2': 'tiles',
               'laundry': 'plain', 'study': 'living', 'hall': 'hall'},
}
# Little money: old things, and not many.
POOR = {**FARM,
    'sofa': named(P, 'sofa_02a_2s sofa_01a_2s'), 'armchair': named(P, 'chair_arm_08a chair_arm_14a_worn chair_arm_05a'), 'tv': [P + 'tv_06a'],
    'bed': named(P, 'bed_queen_04a bed_double_02a'), 'rug': named(M, 'rug_11a rug_14a rug_18a'), 'desk': [P + 'desk_cheap_02b'],
    'dining_table': [P + 'table_dining_10b'], 'dining_chair': [P + 'chair_wood_01a'],
    'papers': {**FARM['papers'], 'great': 'hall', 'bed': 'plain', 'bed2': 'living'},
    'floors': {**USUAL['floors'], 'great': 'carpet', 'living': 'carpet'},
}
# A house in a street of them, of a family.
SUBURB = {**USUAL,
    'sofa': named(P, 'sofa_11a_3s sofa_34a_3s sofa_33a_3s sofa_01a_3s'), 'sofa_small': named(P, 'sofa_34a_2s sofa_02a_2s'),
    'armchair': named(P, 'chair_arm_05a chair_arm_14a chair_arm_10a'), 'cushion': named(P, 'cushion_05a cushion_02b cushion_02a cushion_01a'),
    'tv_stand': [P + 'tv_stand_01a'], 'tv': [P + 'tv_04a'],
    'coffee_table': named(P, 'table_coffee_19a table_coffee_01a table_coffee_02a'), 'side_table': named(P, 'table_side_small_11a table_side_small_19a'),
    'rug': named(M, 'rug_14b rug_12a rug_11a rug_07a rug_14a rug_17a'), 'console': named(P, 'table_console_08a table_console_06a'),
    'dining_table': named(P, 'table_dining_02b table_dining_10b'), 'dining_chair': named(P, 'chair_wood_07a chair_wood_04a'),
    'bed': named(P, 'bed_queen_02a bed_double_02a bed_queen_04a'), 'drawers': named(P, 'drawers_unit_01f drawers_unit_01e drawers_unit_02a drawers_unit_01c'),
    'desk': [P + 'desk_wood_01a'],
    'painting': named(M, 'painting_low_02a painting_low_02b painting_low_02c painting_low_02f painting_low_02g painting_low_02h'),
    'painting_small': [*named(M, 'painting_low_01a painting_low_03a painting_low_03b painting_low_03d painting_low_06a frame_photo_02c frame_photo_01a'), P + 'clock_wall_01b'],
    'papers': {'great': 'living', 'living': 'living', 'studio': 'living', 'kitchen': 'plain', 'bed': 'bedroom', 'bed2': 'hall', 'bed3': 'bedroom', 'bath': 'tiles', 'bath2': 'tiles',
               'laundry': 'plain', 'study': 'living', 'hall': 'living'},
}
# A villa: what stands in the mansion of the game itself. Large pieces, few of them, and art.
VILLA = {**SUBURB,
    'sofa': named(P, 'sofa_38e sofa_13a_2s sofa_38d sofa_33a_3s'), 'sofa_small': named(P, 'sofa_38d sofa_40a_2s'),
    'armchair': named(P, 'chair_modern_38a chair_modern_40a chair_arm_19a sofa_33a_1s'), 'cushion': named(P, 'cushion_04a cushion_02b'),
    'tv_stand': named(M, 'sideboard_01a sideboard_wood_03a'), 'tv': named(P, 'tv_05a tv_11a'),
    'coffee_table': named(P, 'table_coffee_10a table_coffee_34a'), 'side_table': named(P, 'table_side_14a table_side_15a table_side_small_08a table_side_small_16a'),
    'table_lamp': named(P, 'light_table_box_01a light_table_02a light_table_01a'), 'bedside_lamp': named(P, 'light_table_box_01a light_table_01a'),
    'floor_lamp': named(P, 'light_floor_lamp_07a light_floor_lamp_05a light_floor_lamp_04a'),
    'console': named(M, 'sideboard_01a sideboard_02a sideboard_wood_03a') + [P + 'table_console_01a', P + 'table_console_05a'],
    'dining_table': named(P, 'table_dining_08a table_dining_26a'), 'dining_chair': named(P, 'chair_modern_12a chair_modern_26a'),
    'bed': named(P, 'bed_king_02a bed_double_ornate_01c'), 'drawers': named(P, 'drawers_unit_01f drawers_unit_01g'),
    'desk': [M + 'dn10_desk_ornate_01a'], 'desk_chair': named(P, 'chair_office_11a chair_office_06a chair_office_10a'),
    'basin': [M + 'sink_unit_03a'], 'basin_small': [M + 'sink_unit_05a'], 'toilet': [M + 'toilet_01b'],
    'cooker': [P + 'cooker_02a'], 'fridge': [P + 'fridge_05a'],
    'coat_hooks': [], 'wardrobe': [P + 'furnset02_wardrobe_01b', M + 'wardrobe_wooden_01a'],
    'plant': ['veg_pot_birdofparadise_sml_01', P + 'vase_06a', P + 'art_sculpture_01a', P + 'art_sculpture_01c', P + 'art_sculpture_01d', P + 'art_vase_01a', P + 'vase_bamboo_01a'],
    'chest_thing': named(P, 'orn_modern_01a vase_18a orn_elephant_01a orn_figure_01a book_art_stack_01a vase_02b'),
    'bedside_thing': named(P, 'radio_alarm_01a book_yacht_01a candlestick_01a'),
    'centrepiece': named(P, 'bowl_fruit_01a vase_02b vase_18a'),
    'magazine': named(P, 'magazine_fashion_01a book_art_stack_01a book_travel_01a'), 'table_thing': named(P, 'orn_bowl_gems_01a bowl_olives_01a tv_remote_01a'),
    'painting': named(M, 'wall_art_m_01b wall_art_m_01l wall_art_m_01n wall_art_m_01q wall_art_m_02a wall_art_m_02j wall_art_m_02l wall_art_m_02o wall_art_m_02p wall_art_m_03a wall_art_m_03d'),
    'painting_small': named(M, 'wall_art_m_02d wall_art_m_02e wall_art_m_02g wall_art_m_01d wall_art_10a wall_art_01a'),
    'papers': {**SUBURB['papers'], 'kitchen': 'plain', 'bed2': 'bedroom'},
}
STYLES = {'farm': FARM, 'poor': POOR, 'suburb': SUBURB, 'villa': VILLA}

# Looks of walls and floors besides those that rooms.py knows: names of models, and for floors also the middle of the piece from its origin and its size.
TRAILER = 'int_trl_3_gfa_'
MORE_PAPERS = {
    'flowers': TRAILER + 'trailer_bed_wall', 'leaves': TRAILER + 'trailer_bed_wall_3', 'stripes': TRAILER + 'trailer_wall_2', 'boards': TRAILER + 'bath_walls_3',
    'panels': TRAILER + 'bed_wall_3', 'terracotta': TRAILER + 'bath_walltiles', 'white_tiles': 'int_hse_4_gfa_bth_1_wall_tile',
    'mint_tiles': 'int_hse_7_gfa_bth_2_tiles', 'cream_tiles': 'int_hse_7_gfa_bth_1_tiles', 'large_tiles': 'int_hse_2_gfa_bathroomtiles', 'rose_tiles': 'int_hse_6_gfa_bth_1_tiles',
    'small_tiles': 'int_hse_5_gfa_bth_1_tiles_1',
}
# The part of each that has no notch, as measured: they were made for one room, with its doorways.
WHOLE = {
    'wood': [('int_man_7_roomtv_floor_wood_01', (-0.065, 0.062), (8.151, 3.83)), ('int_brm_3_ba_floor_wood', (0.04, 0), (5.094, 4.2))],
    'tiles': [('int_hse_2_gfa_bathroom_floor', (0.337, -0.035), (3.075, 2.18)), ('int_con_1_gfa_bathroom_floor_1', (0.107, 0), (1.737, 2.474))],
}
MORE_FLOORS = {
    # Without the one from the motel, int_pot1b_floor_carpet: a piece of tiled floor is part of that model.
    'carpet': [('int_con_1_gfa_bed_floor_carpet', (-0.475, 0.04), (3.1, 2.47))],
    'walnut': [('int_man_7_roomtv_floor_wood_02', (-0.065, 0.062), (8.151, 3.83))],
    'cherry': [(TRAILER + 'bed_floor_2', (-0.024, 0), (3.565, 5.97))],
    'clay': [('int_brm_2_floor_tile', (0.004, -0.012), (5.1, 4.18))],
    'cuban': [('int_con_1_gfa_bathroom_floor_6', (0.107, 0), (1.737, 2.474))],
    'diamond': [('int_con_3b_bathroom_floor_3', (0.035, -0.107), (2.18, 1.737))],
    'grey': [('int_con_3b_bed1_floor_3', (0, -0.047), (3.675, 2.906))],
    'ceramic': [('int_con_3b_bed1_floor_2', (0, -0.047), (3.675, 2.906))],
    'beige': [(TRAILER + 'bed_floor_3', (-0.024, 0), (3.565, 5.97))],
    # of bathrooms and kitchens
    'circles': [('int_con_1_gfa_bathroom_floor_2', (0.107, 0), (1.737, 2.474))],
    'pebbles': [('int_con_1_gfa_bathroom_floor_5', (0.107, 0), (1.737, 2.474))],
    'zigzag': [('int_con_2_gfa_bathroom_floor', (0.107, 0), (1.737, 2.474))],
    'cream': [('int_con_2_gfa_bathroom_floor_a', (0.107, 0), (1.737, 2.474))],
    'squares': [('int_con_3b_bathroom_floor_2', (0.035, -0.107), (2.18, 1.737))],
    'stars': [('int_con_3b_kitchen_floor_3', (0.456, 0.035), (2.162, 2.93))],
    'terrazzo': [('int_hse_2_gfa_kitchen_floor_cuba', (-0.619, 0.029), (3.713, 3.691))],
    'sand': [('int_hse_5_gfa_bth_1_floor_1', (-0.062, 0.037), (2.361, 3.475))],
    'stone': [('int_hse_7_gfa_bth_1_floor', (-0.006, 0.037), (3.181, 2.475))],
    'old_tiles': [('int_hse_kitchen_floor_pattern_01', (-0.458, -0.903), (2.534, 3.062))],
    'red': [('int_trl_2_gfa_bath_floor_02', (0, -0.108), (2.375, 1.754))],
    'dark': [(TRAILER + 'trailer_bath_floor_3', (0, -0.108), (2.375, 1.754))],
    'marble': [('int_grg_6_marble_floor', (0, 0), (13.6, 8.1))],
    'concrete': [('int_brm_3_ba_floor_concrete', (0, 0), (5.174, 4.2))],
    'garage': [('int_hse_5_gfa_grg_1_floor_1', (0, 0), (5.34, 8.2)), ('int_brm_3_ba_floor_concrete', (0, 0), (5.174, 4.2))],
}
SHEETS = {'marble': 'walnut'}                           # floors that are one sheet under all rooms that have it, not cut into tiles; and what is upstairs in their place
# Kitchens in one piece, with their sink and what hangs over it.
KITCHENS = {'long': [M + 'kitchen_01a'], 'white': [M + 'office_kitchen_02a', M + 'office_kitchen_05a'], 'shelves': [M + 'office_kitchen_04a'], 'small': [M + 'office_kitchen_03a']}


def look(living, beds, kitchen, bath, floors, block):
    """What goes together in one home. floors: of the living rooms, the bedrooms, the kitchen and the bathroom."""
    first, second = beds
    ground, soft, hard, wet = floors
    return {
        'papers': {'great': living, 'living': living, 'studio': living, 'study': living, 'hall': living, 'kitchen': kitchen, 'laundry': kitchen, 'bed': first, 'bed2': second, 'bed3': first,
                   'bath': bath, 'bath2': bath},
        'floors': {'great': ground, 'living': ground, 'studio': ground, 'study': ground, 'hall': ground, 'kitchen': hard, 'laundry': hard, 'bed': soft, 'bed2': soft, 'bed3': soft,
                   'bath': wet, 'bath2': wet},
        'kitchen': [model for kind in block.split() for model in KITCHENS[kind]],
    }


LOOKS = {
    'suburb': {
        'havana': look('living', ('leaves', 'plain'), 'living', 'white_tiles', ('cuban', 'ceramic', 'cuban', 'diamond'), 'white small'),
        'modern': look('bedroom', ('bedroom', 'stripes'), 'bedroom', 'white_tiles', ('wood', 'grey', 'diamond', 'diamond'), 'long white small'),
        'patio': look('living', ('stripes', 'leaves'), 'living', 'terracotta', ('clay', 'beige', 'clay', 'ceramic'), 'white shelves small'),
        'family': look('stripes', ('plain', 'leaves'), 'living', 'tiles', ('cherry', 'grey', 'ceramic', 'tiles'), 'white small'),
    },
    'farm': {
        'lodge': look('panels', ('flowers', 'plain'), 'boards', 'boards', ('cherry', 'cherry', 'ceramic', 'ceramic'), 'shelves small'),
        'cottage': look('boards', ('flowers', 'stripes'), 'boards', 'white_tiles', ('walnut', 'carpet', 'diamond', 'diamond'), 'white shelves small'),
        'grandma': look('flowers', ('leaves', 'kitchen'), 'stripes', 'tiles', ('wood', 'beige', 'clay', 'tiles'), 'shelves small'),
    },
    'poor': {
        'panelled': look('panels', ('flowers', 'panels'), 'plain', 'boards', ('beige', 'carpet', 'ceramic', 'ceramic'), 'small'),
        'faded': look('leaves', ('stripes', 'flowers'), 'leaves', 'boards', ('carpet', 'beige', 'tiles', 'tiles'), 'small'),
        'worn': look('flowers', ('leaves', 'plain'), 'boards', 'terracotta', ('ceramic', 'carpet', 'ceramic', 'ceramic'), 'small shelves'),
    },
    'villa': {
        'riviera': look('living', ('bedroom', 'plain'), 'plain', 'white_tiles', ('marble', 'wood', 'marble', 'ceramic'), 'long white'),
        'gallery': look('living', ('plain', 'bedroom'), 'plain', 'white_tiles', ('walnut', 'walnut', 'marble', 'diamond'), 'long white'),
    },
}


# The tiles of a bathroom, wall and floor, and the floor of a kitchen: a home has one of those that go with its look, and a second bathroom another.
BATHS = {
    'havana': 'white_tiles/circles cream_tiles/old_tiles small_tiles/zigzag rose_tiles/squares cream_tiles/terrazzo',
    'modern': 'white_tiles/diamond small_tiles/sand tiles/dark large_tiles/stone',
    'patio': 'terracotta/ceramic cream_tiles/terrazzo white_tiles/old_tiles large_tiles/clay',
    'family': 'tiles/tiles small_tiles/squares cream_tiles/cream white_tiles/pebbles large_tiles/zigzag',
    'lodge': 'boards/ceramic boards/dark white_tiles/stone cream_tiles/clay',
    'cottage': 'white_tiles/diamond small_tiles/squares boards/pebbles cream_tiles/zigzag',
    'grandma': 'rose_tiles/cream tiles/squares cream_tiles/pebbles rose_tiles/pebbles cream_tiles/old_tiles',
    'panelled': 'boards/ceramic boards/red small_tiles/dark cream_tiles/red',
    'faded': 'boards/tiles tiles/squares cream_tiles/dark rose_tiles/tiles',
    'worn': 'terracotta/ceramic boards/dark small_tiles/red terracotta/clay',
    'riviera': 'white_tiles/ceramic large_tiles/sand small_tiles/stone white_tiles/circles',
    'gallery': 'white_tiles/diamond large_tiles/dark small_tiles/marble tiles/marble',
}
KITCHEN_FLOORS = {
    'havana': 'cuban old_tiles circles zigzag terrazzo', 'modern': 'diamond sand stone', 'patio': 'clay terrazzo old_tiles', 'family': 'ceramic tiles zigzag cream',
    'lodge': 'ceramic clay stone', 'cottage': 'diamond zigzag ceramic', 'grandma': 'clay cream old_tiles', 'panelled': 'ceramic red', 'faded': 'tiles dark ceramic', 'worn': 'ceramic red clay',
}


# Kitchens of the game's own homes (kitchens.py) that go with a look; when none of them fits, any other that is as good.
OWN_KITCHENS = {'havana': 'pink green white_small', 'modern': 'white bar white_small', 'patio': 'lilac green white', 'family': 'oak white bar',
                'lodge': 'oak oak_row cabin_row', 'cottage': 'green lilac white_small', 'grandma': 'pink oak lilac',
                'panelled': 'wood cabin_row trailer motel_row', 'faded': 'motel_green trailer grey', 'worn': 'grey trailer wood',
                'riviera': 'beach_house', 'gallery': 'beach_house'}      # those of the mansion are two rows across from each other, and fit no room but their own
OTHERS = {'suburb': 'white_small oak bar lilac trailer oak_row', 'farm': 'oak oak_row white_small wood cabin_row', 'poor': 'trailer wood oak_row motel_row grey cabin_row', 'villa': ''}


# What stands in a home with that look: named without the prefix; the rest is as the style has it.
FURNITURE = {
    'havana': {'sofa': 'sofa_20a_3s sofa_40a_2s sofa_34a_3s', 'sofa_small': 'sofa_40a_2s', 'armchair': 'sofa_20a_1s chair_arm_05a', 'bed': 'bed_queen_03a bed_double_ornate_01c bed_queen_02a'},
    'modern': {'sofa': 'sofa_33a_3s sofa_11a_3s sofa_10a_2s', 'sofa_small': 'sofa_18a_2s sofa_10a_2s', 'armchair': 'sofa_33a_1s sofa_10a_1s sofa_11a_1s', 'bed': 'bed_double_nb15b_hotel_01a bed_queen_02a'},
    'patio': {'sofa': 'sofa_bamboo_01a_3s sofa_34a_3s sofa_11a_3s', 'sofa_small': 'sofa_36a_2s', 'armchair': 'sofa_36a_1s sofa_34a_1s', 'bed': 'bed_queen_03a furnset02_bed_queen_01a bed_queen_02a'},
    'family': {'sofa': 'sofa_01a_3s sofa_11a_3s sofa_23b_2s', 'sofa_small': 'sofa_24a_2s sofa_23b_2s', 'armchair': 'sofa_01a_1s chair_arm_14a', 'bed': 'bed_queen_02a bed_double_02a bed_double_05a'},
    'lodge': {'sofa': 'sofa_28a_3s sofa_37a_3s sofa_02a_3s', 'sofa_small': 'sofa_35a_2s sofa_02a_2s', 'armchair': 'sofa_35a_1s chair_arm_14a chair_rocking_01a', 'bed': 'bed_queen_02a bed_double_ornate_01b'},
    'cottage': {'sofa': 'sofa_03a_3s sofa_22a_2s sofa_02a_3s', 'sofa_small': 'sofa_03a_2s sofa_22a_2s', 'armchair': 'sofa_03a_1s chair_rocking_01a', 'bed': 'furnset02_bed_queen_01a bed_double_ornate_01c'},
    'grandma': {'sofa': 'sofa_03a_3s sofa_08a_3s', 'sofa_small': 'sofa_03a_2s sofa_08a_2s', 'armchair': 'sofa_03a_1s chair_rocking_01a', 'bed': 'bed_double_ornate_01b furnset02_bed_queen_01a'},
    'panelled': {'sofa': 'sofa_37a_3s sofa_28a_3s sofa_02a_2s', 'bed': 'bed_queen_04a bed_double_02b'},
    'faded': {'sofa': 'sofa_08a_3s sofa_31a_2s sofa_02a_2s', 'sofa_small': 'sofa_08a_2s', 'bed': 'bed_double_int101_mot1_01a bed_queen_04a'},
    'worn': {'sofa': 'sofa_28a_3s sofa_31a_2s sofa_01a_2s', 'bed': 'bed_queen_04a bed_double_int101_mot1_01c'},
    'riviera': {'dining_table': 'table_dining_08a table_dining_26a', 'dining_chair': 'chair_modern_12a', 'bed': 'bed_king_02a bed_queen_03a bed_queen_02a'},
    'gallery': {'sofa': 'sofa_38e sofa_38d sofa_33a_3s', 'dining_chair': 'chair_modern_26a', 'bed': 'bed_king_02a bed_queen_03a bed_queen_02a'},
}


def own_kitchens(style, chosen, name):
    """The names of kitchens for a home, best first: not the same one in every home with this look."""
    own, others = OWN_KITCHENS[chosen].split(), OTHERS[style].split()
    random.Random('kitchen ' + name).shuffle(own)
    return list(dict.fromkeys(own + others))


def extend(rooms):
    """Makes the looks above known to the builder of rooms."""
    rooms.WALLPAPERS.update(MORE_PAPERS)
    rooms.FLOORS.update({**WHOLE, **MORE_FLOORS})
    rooms.MADE_TO_SIZE.update({kind: (MORE_FLOORS[kind][0][0], MORE_FLOORS[kind][0][2]) for kind in SHEETS})


def look_for(style, name, wanted=None):
    """(name of the look, everything of the style with that look) for a home: always the same for the same home."""
    looks = LOOKS[style]
    chosen = wanted or random.Random('look ' + name).choice(sorted(looks))
    look = {**STYLES[style], **looks[chosen]}
    look = {**look, 'papers': dict(look['papers']), 'floors': dict(look['floors'])}
    for room, tiles in zip(('bath', 'bath2'), random.Random('tiles ' + name).sample(BATHS[chosen].split(), 2)):
        look['papers'][room], look['floors'][room] = tiles.split('/')
    if chosen in KITCHEN_FLOORS:
        look['floors']['kitchen'] = look['floors']['laundry'] = random.Random('kitchen floor ' + name).choice(KITCHEN_FLOORS[chosen].split())
    for part in ('papers', 'floors'):                    # rooms that not every home has are as those beside them
        look[part] = {'dining': look[part]['living'], 'den': look[part]['study'], 'closet': look[part]['bed'], 'garage': 'garage' if part == 'floors' else 'plain', **look[part]}
    furniture = {kind: named(P, models) for kind, models in FURNITURE[chosen].items()}
    look['bath_mirror'] = [*look['bath_mirror'], M + 'bath_cabinet_02a']
    return chosen, {**look, **furniture, 'kitchens': own_kitchens(style, chosen, name)}


def with_looks(style, wanted, rng):
    """(style, look) of one of these looks: one of the style of the house itself, if there is."""
    own = [look for look in wanted if look in LOOKS[style]]
    look = rng.choice(own or list(wanted))
    return next(other for other in (style, *LOOKS) if look in LOOKS[other]), look


def style_for(model):
    """The style that goes with a building, by its name."""
    if re.search('lrghouse|villa|mansion', model):
        return 'villa'
    if any(word in model for word in ('trailer', 'shack', 'slum', 'cabin')):
        return 'poor'
    if any(word in model for word in ('frm', 'farm', 'rural', 'orc', 'ranch', 'cottage')):
        return 'farm'
    return 'suburb'
