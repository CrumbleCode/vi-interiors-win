"""The farm house in the orchards, lived in by a family: upstream's rooms, papered and furnished.

usage, from the repo's folder: python -m windows.homes.orchard_house
"""
from windows.homes.home import EAST, HALF_WALL, NORTH, RUG, SOUTH, WEST, Home
from windows.generator import reveals  # noqa: E402, after home, which says where things are

LEFT, RIGHT, BOTTOM, TOP, CEILING = -2.68, 5.16, -6.71, 6.71, 2.7
KITCHEN, BEDS, HALF_WAY = -1.7, 1.6, 1.3                 # y of the wall to the south rooms, of that to the north ones; x between two rooms

house = Home('orchard_house')
house.interior.update(description='A farm house of two storeys among the orchards, and the family in it: a living room, a large kitchen, and upstairs '
                                  'the parents\' bedroom, that of the children, a guest room and a bathroom.')
house.paper_of(0, 'living', LEFT, RIGHT, KITCHEN, TOP)
house.paper_of(0, 'kitchen', LEFT, RIGHT, BOTTOM, KITCHEN)
house.paper_of(1, 'hall', LEFT, RIGHT, KITCHEN, BEDS)
house.paper_of(1, 'bedroom', LEFT, HALF_WAY, BEDS, TOP)
house.paper_of(1, 'plain', HALF_WAY, RIGHT, BEDS, TOP)
house.paper_of(1, 'living', LEFT, HALF_WAY, BOTTOM, KITCHEN)
house.paper_of(1, 'tiles', HALF_WAY, RIGHT, BOTTOM, KITCHEN)
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING, storeys=2)
reveals.close(house)
house.stairs(3.6, KITCHEN + HALF_WALL + 0.65, 'east')

# Ground floor: the living room to the north, the kitchen to the south.
house.wall('x', LEFT, RIGHT, KITCHEN, doors=[-1.4])
house.floor('wood', LEFT, RIGHT, KITCHEN, TOP)
house.floor('tiles', LEFT, RIGHT, BOTTOM, KITCHEN)
for x, y in ((-0.5, 1.0), (3, 1.0), (-0.6, 4.6), (3, 4.6), (-0.9, -4.3), (3.6, -4.3)):
    house.light(x, y)
# by the front door
house.set('mint_mat_door_res_01a', LEFT + 0.4, 0, RUG, EAST)
house.set('prop_am_coatrack_02a', LEFT + 0.4, 1.0)
entry = house.stand('west', LEFT, -1.15, 'prop_am_table_side_small_16a')
entry.on('prop_am_orn_bowl_safehouse_01a')
house.hang('west', LEFT, -1.15, 'mint_key_holder_01a', 1.5)
# round the television
house.set('mint_rug_17a', -0.2, 4.0, RUG)
stand = house.stand('west', LEFT, 4.0, 'prop_am_tv_stand_01a')
stand.on('prop_am_tv_03a', 0, -0.05)
sofa = house.set('prop_am_sofa_03a_3s', 2.0, 4.0, facing=WEST)
sofa.on('prop_am_cushion_02a', -0.8, 0.05, z=0.6)
table = house.set('prop_am_table_coffee_04a', 0.35, 4.0, facing=WEST)
table.on('prop_am_magazine_property_01a', -0.35, 0.05, 20)
table.on('prop_am_cup_mug_leonida_01a', 0.2, 0.15)
table.on('prop_am_tv_remote_01a', 0.42, -0.1, 60)
house.set('prop_am_chair_arm_14a', 0.2, 2.2, facing=NORTH)
house.set('prop_am_chair_rocking_01a', 0.1, 5.85, facing=SOUTH)
back = house.set('prop_am_table_console_08a', 2.85, 4.0, facing=EAST)
back.on('prop_am_light_table_urn_08a', -0.35)
back.on('mint_frame_photo_04a', 0.1, 0, -15)
back.on('mint_frame_photo_04g', 0.38, 0, 10)
# along the north wall
house.stand('north', TOP, 4.5, 'prop_am_clock_grandfather_01a')
for along, books in ((2.6, ('prop_am_books_01a', 'prop_am_vase_08a')), (3.5, ('prop_am_books_03a', 'prop_am_orn_horse_01b'))):
    shelf = house.stand('north', TOP, along, 'prop_am_shelf_book_res_01a')
    house.books(shelf, (0.42, 0.72))
    shelf.on(books[0] if along == 3.5 else books[1], -0.2)
    shelf.on(books[1] if along == 3.5 else 'mint_frame_photo_04h', 0.2)
house.hang('north', TOP, 3.05, 'mint_painting_low_02a', 1.75)
house.hang('north', TOP, 0.1, 'mint_painting_low_02d', 1.7)
house.set('prop_am_light_floor_lamp_01a', -2.2, 6.2)
house.set('veg_pot_birdofparadise_sml_01', 1.4, 6.2)
# a corner to read, by the east windows
house.set('prop_am_chair_arm_05a', 4.5, 1.6, facing=WEST)
side = house.set('prop_am_table_side_small_04a', 4.6, 2.7)
side.on('prop_am_book_fiction_01a', 0.1, 0.05, 25)
side.on('prop_am_cup_mug_01a', -0.15, -0.1)
house.stand('east', RIGHT, 4.0, 'mint_sideboard_wood_01a').on('prop_am_radio_01a', -0.4)
house.hang('east', RIGHT, 4.0, 'mint_wall_leonida_bird_painting_01c', 1.6)
house.hang('south', KITCHEN + HALF_WALL, 0.05, 'mint_frame_photo_02a', 1.55)
# kitchen: work along the south wall, the table in the middle
house.stand('south', BOTTOM, 0.7, 'mint_kitchen_01a')
for right, thing in ((-1.1, 'prop_am_knife_block_01a'), (-0.75, 'prop_am_utensils_holder_01a'), (-0.35, 'prop_am_kettle_01a'), (1.25, 'prop_am_dishrack_01a')):
    house.set(thing, 0.7 + right, BOTTOM + 0.3, 0.9, NORTH)
house.stand('south', BOTTOM, 2.57, 'prop_am_cooker_01a').on('prop_am_pot_02c', -0.12, 0.05, z=0.92)
house.stand('south', BOTTOM, 3.4, 'prop_am_fridge_01c')
house.stand('south', BOTTOM, 4.35, 'prop_am_drawers_unit_02b')
house.stand('west', LEFT, -4.0, 'prop_am_washing_machine_01a').on('prop_am_box_cleaner_mystaspot_01a', 0, -0.1)
house.set('prop_am_washing_basket_01a', LEFT + 0.45, -4.8, 0.02, EAST)
table = house.dining(1.6, -3.75, 'prop_am_table_dining_26a', 'prop_am_chair_wood_04a', ends=(-1, 1), sides=(-0.5, 0.5), plates='prop_am_plate_01a')
table.on('prop_am_bowl_fruit_02a', 0, 0)
table.on('prop_am_cup_mug_02a', -0.3, 0.12)
table.on('prop_am_cup_mug_01b', 0.35, -0.12)
board = house.stand('east', RIGHT, -4.0, 'mint_sideboard_01a')
board.on('prop_am_microwave_01a', -0.65)
board.on('prop_am_bread_basket_01a', 0.1)
board.on('prop_am_cup_mug_stack_01a', 0.7)
house.hang('east', RIGHT, -4.0, 'mint_painting_low_03b', 1.65)
house.hang('north', KITCHEN - HALF_WALL, 1.6, 'prop_am_clock_wall_01a', 1.9)
house.hang('north', KITCHEN - HALF_WALL, 0.2, 'mint_2d_calendar_scenic_02a', 1.5)
house.set('prop_am_tool_broom_02a', RIGHT - 0.25, -2.0, 0.02)

# Upstairs.
house.storey(1)
house.wall('x', LEFT, RIGHT, KITCHEN, doors=[-1.4, 4.45])
house.wall('x', LEFT, RIGHT, BEDS, doors=[-0.6, 3.2])
house.wall('y', BOTTOM, KITCHEN - HALF_WALL, HALF_WAY)
house.wall('y', BEDS + HALF_WALL, TOP, HALF_WAY)
house.landing('carpet', LEFT, RIGHT, KITCHEN, BEDS)
for part in ((-0.9, 0.1, -0.4, 1.5), (2.6, 3.5, 0.5, 1.5), (4.4, RIGHT + 0.1, -0.4, 1.5), (3.9, 4.9, 5.4, 6.8), (3.2, 4.4, -1.1, -0.2)):
    house.patch('carpet', *part)
house.floor('carpet', LEFT, HALF_WAY, BEDS, TOP)
house.floor('carpet', HALF_WAY, RIGHT, BEDS, TOP)
house.floor('carpet', LEFT, HALF_WAY, BOTTOM, KITCHEN)
house.floor('tiles', HALF_WAY, RIGHT, BOTTOM, KITCHEN)
for x, y in ((-1, 0.4), (3, 0.6), (-0.7, 4.2), (3.2, 4.2), (-0.7, -4.2), (3.2, -4.2)):
    house.light(x, y)
# landing
desk = house.stand('north', BEDS - HALF_WALL, 1.3, 'prop_am_table_console_08a')
desk.on('prop_am_light_table_urn_07a', -0.35)
desk.on('mint_frame_photo_04b', 0.15, 0, -10)
house.hang('north', BEDS - HALF_WALL, 1.3, 'mint_painting_low_04a', 1.75)
house.set('prop_am_chair_arm_10a', LEFT + 0.6, 0.9, facing=EAST)
house.hang('south', KITCHEN + HALF_WALL, -0.4, 'mint_frame_photo_02b', 1.6)
# the parents' bedroom, north-west
bed = house.bed('west', LEFT, 4.0, 'prop_am_bed_queen_02a', 'prop_am_drawers_unit_01a', 'prop_am_light_table_urn_07a')
bed.tables[0].on('prop_am_radio_alarm_01a', 0.1, 0.12)
bed.tables[1].on('prop_am_book_fiction_01a', -0.1, 0.14, 15)
house.set('mint_rug_14a', -0.4, 4.0, RUG, EAST)
house.stand('east', HALF_WAY - HALF_WALL, 5.6, 'prop_am_wardrobe_01a')
chest = house.stand('east', HALF_WAY - HALF_WALL, 4.0, 'prop_am_drawers_unit_01e')
chest.on('mint_mirror_vanity_01a', 0, -0.1)
chest.on('prop_am_vase_10a', 0.4)
house.stand('east', HALF_WAY - HALF_WALL, 2.6, 'prop_am_laundrybasket_01a')
house.hang('west', LEFT, 4.0, 'mint_painting_low_02b', 1.8)
# the children's bedroom, north-east
for x, bear in ((2.05, 'prop_am_toy_teddy_01a'), (4.5, None)):
    bunk = house.stand('north', TOP, x, 'prop_am_bed_twin_03a')
    if bear:
        bunk.on(bear, 0.2, 0.3, z=0.55)
night = house.stand('north', TOP, 3.35, 'prop_am_drawers_unit_01a')
night.on('prop_am_light_table_cube_01a', 0.1)
night.on('prop_am_children_book_01a', -0.15, 0.1, 20)
house.set('mint_rug_18a', 3.3, 3.9, RUG)
house.set('prop_am_toy_helicopter_01a', 3.0, 3.7, RUG + 0.02, 40)
house.set('prop_am_basketball_01a', 4.8, 3.6, 0.13)
house.set('mint_toy_teddy_large_01a', 1.9, 3.4, facing=EAST)
study = house.stand('west', HALF_WAY + HALF_WALL, 2.45, 'prop_am_desk_cheap_01a')
study.on('prop_am_light_table_task_02a', -0.4)
study.on('prop_am_notebook_03a', 0.05, 0.05)
house.stand('east', RIGHT, 4.0, 'prop_am_shelf_book_02a').on('prop_am_toy_figurine_01a')
house.hang('west', HALF_WAY + HALF_WALL, 4.2, 'mint_poster_aviation_01a', 1.6)
# the guest room, south-west
bed = house.bed('west', LEFT, -4.0, 'prop_am_bed_double_02a', 'prop_am_table_side_15a', 'prop_am_light_table_club_shade_02a')
house.set('mint_rug_10a', -0.3, -4.0, RUG)
house.stand('east', HALF_WAY - HALF_WALL, -5.7, 'prop_am_wardrobe_01a')
work = house.stand('east', HALF_WAY - HALF_WALL, -3.9, 'prop_am_desk_wood_01a')
work.on('prop_am_laptop_01a', 0, 0)
work.on('prop_am_light_table_task_banker_01a', -0.6)
work.on('prop_am_cup_mug_usflag_01a', 0.45)
house.set('prop_am_chair_office_01a', 0.1, -3.9, facing=EAST)
house.hang('west', LEFT, -4.0, 'mint_painting_low_02f', 1.8)
# bathroom
house.stand('west', HALF_WAY + HALF_WALL, -5.3, 'mint_bath_01a')
house.set('mint_mat_bathroom_small_01a', 2.7, -5.3, RUG, EAST)
house.stand('west', HALF_WAY + HALF_WALL, -2.9, 'mint_sink_unit_01a')
house.hang('west', HALF_WAY + HALF_WALL, -2.9, 'mint_am_mirror_wall_06a', 1.6)
house.stand('east', RIGHT, -4.0, 'mint_toilet_01a')
house.set('prop_am_toilet_brush_01a', RIGHT - 0.2, -4.4, 0.02)
house.set('prop_am_laundrybasket_02a', RIGHT - 0.35, BOTTOM + 0.35, 0.02)
house.stand('west', HALF_WAY + HALF_WALL, -3.9, 'prop_am_drawers_unit_01i').on('prop_am_towel_pile_3h_01a')
house.save()
