"""The farm house near the airport, of a couple with a baby: with the building's windows, which upstream's has not.

usage, from the repo's folder: python -m windows.homes.farmhouse
"""
from windows.homes.home import EAST, HALF_WALL, NORTH, RUG, SOUTH, WEST, Home
from windows.generator import reveals  # noqa: E402, after home, which says where things are

WINDOWS = [                                              # as survey_building.py finds them in the building's model
    {'room': 0, 'side': 'north', 'low': [-2918.0202, -1719.7673, 3.7324], 'high': [-2916.1443, -1719.7673, 4.9902], 'window': True},
    {'room': 0, 'side': 'north', 'low': [-2914.0577, -1719.7676, 3.7378], 'high': [-2912.1818, -1719.7676, 4.9951], 'window': True},
    {'room': 0, 'side': 'north', 'low': [-2909.9889, -1719.7645, 4.1216], 'high': [-2909.2625, -1719.7645, 4.7226], 'window': True},
    {'room': 0, 'side': 'south', 'low': [-2916.9913, -1727.424, 3.6553], 'high': [-2915.1153, -1727.424, 4.9233], 'window': True},
    {'room': 0, 'side': 'south', 'low': [-2910.7669, -1727.4251, 3.6777], 'high': [-2908.8839, -1727.4251, 4.9248], 'window': True},
]
LEFT, RIGHT, BOTTOM, TOP, CEILING = -7.45, 3.7, -3.65, 3.55, 2.66
MIDDLE, BACK, CLOSET = -2.5, 0.55, -5.8                  # x of the living room's wall; y of the bedroom's; x of the wall between closet and bathroom

house = Home('farmhouse')
house.candidates += WINDOWS
house.interior.update(description='The house of a couple with a baby: living room with kitchen, bedroom with a closet, and bathroom.')
house.paper('living', MIDDLE, RIGHT, BOTTOM, TOP)
house.paper('bedroom', LEFT, MIDDLE, BOTTOM, BACK)
house.paper('tiles', CLOSET, MIDDLE, BACK, TOP)
house.paper('hall', LEFT, CLOSET, BACK, TOP)
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING)
reveals.close(house)
house.wall('y', BOTTOM, TOP, MIDDLE, doors=[-1.2, 2.1])
house.wall('x', LEFT, MIDDLE - HALF_WALL, BACK, doors=[-6.65])
house.wall('y', BACK + HALF_WALL, TOP, CLOSET)
house.floor('wood', MIDDLE, RIGHT, BOTTOM, TOP)
house.floor('carpet', LEFT, MIDDLE, BOTTOM, BACK)
house.patch('carpet', -3.8, -2.8, -2.6, -1.5)
house.patch('carpet', -3.9, -2.8, -0.8, BACK)
house.floor('tiles', CLOSET, MIDDLE, BACK, TOP)
house.floor('carpet', LEFT, CLOSET, BACK, TOP)
for x, y in ((0.6, -1.8), (0.6, 1.9), (2.6, 1.9), (-5.0, -1.6), (-4.1, 2.0), (-6.65, 2.0)):
    house.light(x, y)

# living room
house.set('mint_rug_14b', 1.7, -1.9, RUG)
sofa = house.stand('east', RIGHT, -1.9, 'prop_am_sofa_11a_3s')
sofa.on('prop_am_cushion_05a', -0.8, 0.05, z=0.55)
sofa.on('prop_am_cushion_02b', 0.75, 0.08, z=0.55)
house.hang('east', RIGHT, -1.9, 'mint_painting_low_02a', 1.75)
table = house.set('prop_am_table_coffee_19a', 1.75, -1.9, facing=WEST)
table.on('prop_am_magazine_gossip_01a', -0.3, 0, 30)
table.on('prop_am_bowl_nuts_01a', 0.1, 0.1)
table.on('prop_am_tv_remote_01a', 0.35, -0.1, 70)
stand = house.stand('west', MIDDLE + HALF_WALL, -2.85, 'prop_am_tv_stand_01a')
stand.on('prop_am_tv_04a', 0, -0.05)
house.set('prop_am_light_floor_torchiere_02a', 3.35, -3.3)
house.set('mint_mat_door_res_01a', -0.05, BOTTOM + 0.4, RUG, NORTH)
house.stand('south', BOTTOM, 1.05, 'prop_am_table_side_small_11a').on('prop_am_orn_bowl_safehouse_01a')
house.hang('south', BOTTOM, 1.05, 'mint_coathooks_01a', 1.7)
house.set('prop_am_toy_teddy_01a', 1.0, -0.75, RUG, 200)
house.set('veg_pot_birdofparadise_sml_01', 3.3, -0.1)
# kitchen, along the north wall: the sink under the window
house.stand('north', TOP, -1.93, 'prop_am_fridge_01b')
house.stand('north', TOP, -0.66, 'mint_sink_unit_07a')
house.stand('north', TOP, 0.52, 'prop_am_cooker_01b').on('prop_am_pot_01a', 0.12, 0.05, z=0.92)
house.stand('north', TOP, 1.66, 'mint_kitchen_units_01a', backwards=True)
for x, thing, turn in ((1.15, 'prop_am_toaster_01a', 0), (1.6, 'prop_am_breadbin_01a', 0), (2.1, 'prop_am_microwave_04a', 0)):
    house.set(thing, x, TOP - 0.35, 0.9, turn)
house.stand('north', TOP, 3.0, 'prop_am_drawers_unit_01e').on('prop_am_bowl_fruit_02a')
table = house.dining(1.2, 0.75, 'prop_am_table_dining_02b', 'prop_am_chair_wood_07a', ends=(-1, 1), sides=(0,), plates=None)
table.on('prop_am_vase_08a')
table.on('prop_am_cup_mug_01a', 0.35, 0.2)
table.on('prop_am_plate_02a', 0.05, 0.42)
shelf = house.stand('west', MIDDLE + HALF_WALL, 0.5, 'prop_am_shelf_book_res_01a')
house.books(shelf, (0.42, 0.72))
shelf.on('mint_frame_photo_04h', 0.1, 0, 10)
house.hang('east', RIGHT, 1.0, 'prop_am_clock_wall_01b', 1.9)
house.hang('north', TOP, 1.45, 'mint_2d_calendar_animal_02a', 1.6)
# bedroom
bed = house.bed('west', LEFT, -1.75, 'prop_am_bed_queen_02a', 'prop_am_drawers_unit_01h', 'prop_am_light_table_club_shade_04a')
bed.tables[0].on('prop_am_radio_alarm_01a', 0.18, 0.12)
house.set('mint_rug_12a', -5.6, -1.75, RUG, EAST)
house.hang('west', LEFT, -1.75, 'mint_painting_low_02g', 1.7)
house.stand('east', MIDDLE - HALF_WALL, -2.9, 'prop_am_bed_crib_01a')
house.set('mint_toy_teddy_large_01b', -4.5, -3.2, facing=NORTH)
house.stand('north', BACK - HALF_WALL, -3.6, 'prop_am_drawers_unit_01f').on('prop_am_basket_wicker_01b', -0.2)
house.hang('north', BACK - HALF_WALL, -3.6, 'mint_mirror_wall_m_06a', 1.75)
house.stand('north', BACK - HALF_WALL, -5.1, 'prop_am_drawers_unit_02a').on('mint_frame_photo_04g', 0.2, 0, 10)
house.hang('north', BACK - HALF_WALL, -5.1, 'mint_frame_photo_02c', 1.6)
# closet
house.stand('north', TOP, -6.65, 'prop_am_wardrobe_01a')
house.set('prop_am_laundrybasket_03a', -6.2, 1.0, 0.02)
house.set('prop_am_shoe_box_01a', -7.15, 2.3, 0.02, 15)
house.set('prop_am_shoe_box_01b', -7.15, 2.3, 0.15, 5)
house.set('prop_am_tool_vacuum_01a', -7.05, 1.3, 0.02, EAST)
# bathroom
house.stand('north', TOP, -4.6, 'mint_bath_01b')
house.set('mint_mat_bathroom_small_01a', -4.6, 2.3, RUG)
house.stand('west', CLOSET + HALF_WALL, 1.4, 'prop_am_washing_machine_01a').on('prop_am_box_cleaner_mystaspot_01a', 0, -0.1)
house.stand('south', BACK + HALF_WALL, -4.4, 'mint_sink_unit_04a')
house.hang('south', BACK + HALF_WALL, -4.4, 'mint_am_mirror_wall_06a', 1.65)
house.stand('south', BACK + HALF_WALL, -3.4, 'mint_toilet_01c')
house.set('prop_am_toilet_brush_01a', -3.0, 0.85, 0.02)
house.hang('east', MIDDLE - HALF_WALL, 3.1, 'mint_towel_ring_01a', 1.3)
house.save()
