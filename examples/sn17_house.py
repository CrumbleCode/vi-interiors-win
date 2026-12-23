"""The rooms and furniture of interiors/sn17_house.json: the house of somebody who fishes and plays the guitar.

usage, from the repo's folder: python3 -m examples.sn17_house
"""
from rooms import Rooms

NORTH, EAST, SOUTH, WEST = 180, 90, 0, 270               # which way a model's front is turned
LEFT, RIGHT, BOTTOM, TOP, CEILING = -8.55, 2.72, -5.61, 2.67, 2.7
SPINE, BATH = -1.6, 0.0                                  # y of the wall between north and south rooms; of the bathroom's south wall
LIVING, DEN, KITCHEN = -2.4, -4.9, -3.2                  # x of the living room's, the den's and the kitchen's inner wall
HALF_WALL = 0.106
LINTEL_TOP = 2.45                                        # above the old door frame, or the door jams in its top

house = Rooms('sn17_house')
house.interior.update(name='Suburb house', author='PhialsBasement',
                      description='A small house: living room, kitchen, bedroom, bathroom, and a den for fishing gear and guitars.')
house.interior['doorways'][0]['high'][2] = house.place(0, 0, LINTEL_TOP)[2]
house.paper('living', LIVING, RIGHT, SPINE, TOP)
house.paper('kitchen', KITCHEN, RIGHT, BOTTOM, SPINE)
house.paper('bedroom', LEFT, KITCHEN, BOTTOM, SPINE)
house.paper('plain', LEFT, DEN, SPINE, TOP)
house.paper('hall', DEN, LIVING, SPINE, BATH)
house.paper('tiles', DEN, LIVING, BATH, TOP)
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING)
house.wall('x', LEFT, RIGHT, SPINE, doors=[-4.1, -0.9])
house.wall('y', SPINE + HALF_WALL, TOP, LIVING, doors=[-0.8])
house.wall('y', SPINE + HALF_WALL, TOP, DEN, doors=[-0.8])
house.wall('x', DEN + HALF_WALL, LIVING - HALF_WALL, BATH, doors=[-3.5])
house.wall('y', BOTTOM, SPINE - HALF_WALL, KITCHEN)
house.floor('wood', LIVING, RIGHT, SPINE, TOP)
house.floor('carpet', LEFT, DEN, SPINE, TOP)
house.floor('tiles', DEN, LIVING, SPINE, BATH)       # carpet has a notch, which would show in this and the bedroom's doorway
house.floor('wood', LEFT, KITCHEN, BOTTOM, SPINE)
house.floor('tiles', DEN, LIVING, BATH, TOP)
house.floor('tiles', KITCHEN, RIGHT, BOTTOM, SPINE)
for x, y in ((-0.9, 0.6), (1.4, 0.6), (-1.6, -3.7), (1.2, -3.7), (-3.6, -0.8), (-3.6, 1.4), (-6.8, 0.6), (-7.0, -3.7), (-4.6, -3.7)):
    house.light(x, y)

# living room, behind the front door
house.against('east', RIGHT, 0.8, 'prop_am_sofa_02a_3s')
house.put('mint_rug_11a', 0.7, 0.7, 0.02, facing=EAST)
house.put('prop_am_table_coffee_01a', 1.0, 0.8, facing=WEST)
house.against('west', LIVING + HALF_WALL, 1.0, 'prop_am_tv_stand_01a')
house.against('west', LIVING + HALF_WALL, 1.0, 'prop_am_tv_06a', z=0.8)
house.against('south', SPINE + HALF_WALL, 1.0, 'prop_am_chair_rocking_01a')
house.against('south', SPINE + HALF_WALL, 2.1, 'prop_am_shelf_book_res_01a')
house.against('south', SPINE + HALF_WALL, 1.5, 'prop_am_trophy_fish_07a', z=1.8)
house.put('prop_am_guitar_stand_01a', -1.9, 2.2, facing=EAST)
# kitchen
house.against('south', BOTTOM, -1.5, 'mint_kitchen_01a')
house.against('west', KITCHEN + HALF_WALL, -4.1, 'prop_am_fridge_04a')
house.against('west', KITCHEN + HALF_WALL, -3.2, 'prop_am_washing_machine_01a')
house.put('prop_am_table_dining_01b', 1.0, -3.4)
house.put('prop_am_chair_wood_07a', 1.0, -4.35, facing=NORTH)
house.put('prop_am_chair_wood_07a', 1.0, -2.45, facing=SOUTH)
house.put('prop_am_chair_wood_07a', 0.05, -3.4, facing=EAST)
house.against('east', RIGHT, -4.9, 'prop_am_shelf_metal_12b')
house.against('north', SPINE - HALF_WALL, 0.9, 'mint_2d_calendar_scenic_03a', z=1.9)
# bedroom
house.against('north', SPINE - HALF_WALL, -6.9, 'prop_am_bed_queen_04a')
house.against('north', SPINE - HALF_WALL, -8.1, 'prop_am_table_side_15a')
house.against('north', SPINE - HALF_WALL, -5.7, 'prop_am_table_side_15a')
house.put('prop_am_light_table_urn_07a', -8.1, SPINE - HALF_WALL - 0.3, 0.6)
house.against('east', KITCHEN - HALF_WALL, -4.4, 'prop_am_wardrobe_01a')
house.against('south', BOTTOM, -5.2, 'prop_am_drawers_unit_01a')
house.against('west', LEFT, -3.1, 'mint_wall_leonida_bird_painting_01c', z=1.4)
# bathroom
house.against('north', TOP, -3.6, 'mint_bath_01b')
house.against('east', LIVING - HALF_WALL, 1.0, 'mint_toilet_01c')
house.against('west', DEN + HALF_WALL, 1.0, 'mint_sink_unit_01a')
house.against('west', DEN + HALF_WALL, 1.0, 'mint_am_mirror_wall_03a', z=1.3)
# den
house.against('north', TOP, -7.0, 'prop_am_desk_wood_01a')
house.put('prop_am_chair_wood_07a', -7.0, 1.55, facing=NORTH)
house.put('prop_am_fishing_tacklebox_01a', -6.5, 2.25, 0.75)
house.against('south', SPINE + HALF_WALL, -6.7, 'prop_am_sofa_01a_2s')
house.against('south', SPINE + HALF_WALL, -6.7, 'prop_am_trophy_fish_08a', z=1.8)
house.against('west', LEFT, 0.2, 'prop_am_shelf_metal_12b')
house.against('east', DEN - HALF_WALL, 1.9, 'prop_am_guitar_amp_01a')
house.put('prop_am_guitar_stand_01a', -5.4, 1.0, facing=WEST)
house.against('south', SPINE + HALF_WALL, -8.07, 'prop_am_coolbox_01a')
house.save()
