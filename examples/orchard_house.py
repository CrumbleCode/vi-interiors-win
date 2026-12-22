"""The rooms and furniture of interiors/orchard_house.json: an example of rooms.py with two storeys.

usage, from the repo's folder: python3 -m examples.orchard_house
"""
from rooms import Rooms

NORTH, EAST, SOUTH, WEST = 180, 90, 0, 270               # which way a model's front is turned
LEFT, RIGHT, BOTTOM, TOP, CEILING = -2.68, 5.16, -6.71, 6.71, 2.7
KITCHEN, BEDS, HALF_WAY = -1.7, 1.6, 1.3                 # y of the wall to the south rooms, of that to the north ones; x between two rooms
HALF_WALL = 0.106

house = Rooms('orchard_house')
house.interior.update(name='Orchard house', author='PhialsBasement',
                      description='A farm house of two storeys among the orchards: living room and kitchen, and upstairs three bedrooms and a bathroom.')
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING, storeys=2)
house.stairs(3.6, KITCHEN + HALF_WALL + 0.65, 'east')

# Ground: living room to the north, kitchen to the south.
house.wall('x', LEFT, RIGHT, KITCHEN, doors=[-1.4])
house.floor('wood', LEFT, RIGHT, KITCHEN, TOP)
house.floor('tiles', LEFT, RIGHT, BOTTOM, KITCHEN)
for x, y in ((-0.5, 1.2), (3, 1.2), (-0.5, 4.8), (3, 4.8), (-0.5, -4.2), (3, -4.2)):
    house.light(x, y)
house.against('north', TOP, 1.2, 'prop_am_sofa_02a_3s')
house.put('mint_rug_02a', 1.2, 4.6, 0.02)
house.put('prop_am_table_coffee_01a', 1.2, 4.9)
house.put('prop_am_chair_arm_01a', 3.4, 4.7, facing=WEST)
house.put('prop_am_light_floor_lamp_01a', 4.7, 6.3)
house.put('prop_am_tv_stand_01a', 1.2, 2.6, facing=NORTH)
house.against('west', LEFT, 4.0, 'prop_am_shelf_book_res_01a')
house.against('south', BOTTOM, 0.2, 'mint_kitchen_units_01a', backwards=True)
house.against('south', BOTTOM, 1.35, 'prop_am_cooker_01a')
house.against('south', BOTTOM, 2.2, 'prop_am_fridge_01a')
house.put('prop_am_table_dining_10b', 1.4, -4.0)
for x in (1.05, 1.75):
    house.put('prop_am_chair_wood_01a', x, -4.7, facing=NORTH)
    house.put('prop_am_chair_wood_01a', x, -3.3, facing=SOUTH)

house.storey(1)
house.wall('x', LEFT, RIGHT, KITCHEN, doors=[-1.4, 4.45])
house.wall('x', LEFT, RIGHT, BEDS, doors=[-0.6, 3.2])
house.wall('y', BOTTOM, KITCHEN - HALF_WALL, HALF_WAY)
house.wall('y', BEDS + HALF_WALL, TOP, HALF_WAY)
house.floor('carpet', LEFT, RIGHT, KITCHEN, BEDS)
house.floor('carpet', LEFT, HALF_WAY, BEDS, TOP)
house.floor('carpet', HALF_WAY, RIGHT, BEDS, TOP)
house.floor('carpet', LEFT, HALF_WAY, BOTTOM, KITCHEN)
house.floor('tiles', HALF_WAY, RIGHT, BOTTOM, KITCHEN)
for x, y in ((-1, 0.6), (3, 0.6), (-0.7, 4.2), (3.2, 4.2), (-0.7, -4.2), (3.2, -4.2)):
    house.light(x, y)
# bedroom north-west
house.against('north', TOP, -0.8, 'prop_am_bed_double_05a')
house.against('east', HALF_WAY - HALF_WALL, 3.0, 'prop_am_wardrobe_01a')
# bedroom north-east
house.against('north', TOP, 3.6, 'prop_am_bed_double_05a')
house.against('west', HALF_WAY + HALF_WALL, 3.6, 'prop_am_drawers_unit_01a')
# bedroom south-west
house.against('south', BOTTOM, -1.5, 'prop_am_bed_double_05a')
house.against('east', HALF_WAY - HALF_WALL, -3.4, 'prop_am_wardrobe_01a')
# bathroom
house.against('west', HALF_WAY + HALF_WALL, -5.2, 'mint_bath_01a')
house.against('east', RIGHT, -4.2, 'mint_toilet_01a')
house.against('west', HALF_WAY + HALF_WALL, -3.2, 'mint_sink_unit_01a')
house.save()
