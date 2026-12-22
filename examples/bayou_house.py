"""The rooms and furniture of interiors/bayou_house.json: an example with two outer doors and windows, in a turned building.

usage, from the repo's folder: python3 -m examples.bayou_house
"""
from rooms import Rooms

NORTH, EAST, SOUTH = 180, 90, 0                          # which way a model's front is turned
LEFT, RIGHT, BOTTOM, TOP, CEILING = -10.25, 2.76, -5.47, 2.33, 2.7
MIDDLE, HALL, BATH = -3.3, -1.9, 0.95                    # x of the wall between the halves; y of the hall's; x of the bathroom's
HALF_WALL = 0.106

house = Rooms('bayou_house')
house.interior.update(name='Bayou house', author='PhialsBasement',
                      description='A farm house in the marshes with a front and a back door: living room with kitchen, hall, bedroom and bathroom.')
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING)
house.wall('y', BOTTOM, TOP, MIDDLE, doors=[-1.0])
house.wall('x', MIDDLE + HALF_WALL, RIGHT, HALL, doors=[-2.3, 1.85])
house.wall('y', BOTTOM, HALL - HALF_WALL, BATH)
house.floor('wood', LEFT, MIDDLE, BOTTOM, TOP)
house.floor('carpet', MIDDLE, RIGHT, HALL, TOP)
house.floor('carpet', MIDDLE, BATH, BOTTOM, HALL)
house.floor('tiles', BATH, RIGHT, BOTTOM, HALL)
for x, y in ((-8.5, 0.6), (-5, 0.6), (-8.5, -3.6), (-5, -3.6), (-1.6, 0.3), (1.4, 0.3), (-1.2, -3.7), (1.9, -3.7)):
    house.light(x, y)

# living room
house.against('west', LEFT, 1.0, 'prop_am_sofa_02a_3s')
house.put('mint_rug_02a', -7.8, 0.9, 0.03)
house.put('prop_am_table_coffee_01a', -8.4, 0.9, facing=EAST)
house.against('east', MIDDLE - HALF_WALL, 1.2, 'prop_am_tv_stand_01a')
house.against('north', TOP, -6.8, 'prop_am_shelf_book_res_01a')
house.put('prop_am_light_floor_lamp_01a', -4.4, 1.9)
# kitchen, under the window
house.against('south', BOTTOM, -8.8, 'mint_kitchen_units_01a', backwards=True)
house.against('south', BOTTOM, -7.4, 'prop_am_cooker_01a')
house.against('south', BOTTOM, -6.4, 'prop_am_fridge_01a')
house.put('prop_am_table_dining_10b', -5.2, -3.3, facing=EAST)
for y in (-3.65, -2.95):
    house.put('prop_am_chair_wood_01a', -5.9, y, facing=EAST)
    house.put('prop_am_chair_wood_01a', -4.5, y, facing=270)
# hall
house.against('south', HALL + HALF_WALL, -0.2, 'prop_am_drawers_unit_01a')
house.against('east', RIGHT, 0.6, 'prop_am_desk_metal_01a')
house.put('prop_am_chair_office_01a', 1.7, 0.6, facing=EAST)
house.against('west', MIDDLE + HALF_WALL, 1.2, 'prop_am_chair_arm_01a')
# bedroom
house.against('west', MIDDLE + HALF_WALL, -4.2, 'prop_am_bed_double_05a')
house.against('east', BATH - HALF_WALL, -3.2, 'prop_am_wardrobe_01a')
# bathroom
house.against('south', BOTTOM, 1.9, 'mint_bath_01a')
house.against('east', RIGHT, -3.9, 'mint_toilet_01a')
house.against('west', BATH + HALF_WALL, -3.6, 'mint_sink_unit_01a')
house.save()
