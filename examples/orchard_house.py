"""The rooms and furniture of interiors/orchard_house.json: an example of rooms.py.

usage, from the repo's folder: python3 -m examples.orchard_house
"""
from rooms import Rooms

NORTH, EAST, SOUTH = 180, 90, 0                          # which way a model's front is turned
LEFT, RIGHT, BOTTOM, TOP, CEILING = -2.68, 5.16, -6.85, 6.85, 2.7
BEDS, BATH = -2.4, 1.6                                   # y of the wall to the bedroom, x of the one to the bathroom
HALF_WALL = 0.106

house = Rooms('orchard_house')
house.interior.update(name='Orchard house', author='PhialsBasement',
                      description='A farm house among the orchards: one big living room with a kitchen, a bedroom and a bathroom.')
house.shell(LEFT, RIGHT, BOTTOM, TOP, CEILING)
house.wall('x', LEFT, RIGHT, BEDS, doors=[-0.4, 3.6])
house.wall('y', BOTTOM, BEDS - 0.106, BATH)
house.floor('wood', LEFT, RIGHT, BEDS, TOP)
house.floor('carpet', LEFT, BATH, BOTTOM, BEDS)
house.floor('tiles', BATH, RIGHT, BOTTOM, BEDS)
for x, y in ((0, 0), (3, 0), (0, 4.5), (3, 4.5), (-0.6, -4.6), (3.4, -4.6)):
    house.light(x, y)

# living room
house.put('mint_rug_02a', 2.9, 0.4, 0.02)
house.against('east', RIGHT, 0.4, 'prop_am_sofa_02a_3s')
house.put('prop_am_table_coffee_01a', 3.2, 0.4, facing=EAST)
house.put('prop_am_light_floor_lamp_01a', 4.8, 2.1)
house.against('south', BEDS + HALF_WALL, 1.6, 'prop_am_tv_stand_01a')
# kitchen and dining
house.against('north', TOP, 0.2, 'mint_kitchen_units_01a', backwards=True)
house.against('north', TOP, 1.35, 'prop_am_cooker_01a')
house.against('north', TOP, 2.2, 'prop_am_fridge_01a')
house.put('prop_am_table_dining_10b', -0.9, 3.9)
for x in (-1.25, -0.55):
    house.put('prop_am_chair_wood_01a', x, 3.2, facing=NORTH)
    house.put('prop_am_chair_wood_01a', x, 4.6, facing=SOUTH)
# bedroom
house.against('south', BOTTOM, -1.4, 'prop_am_bed_double_05a')
house.against('south', BOTTOM, -0.1, 'prop_am_drawers_unit_01a')
house.against('east', BATH - HALF_WALL, -5.2, 'prop_am_wardrobe_01a')
# bathroom
house.against('east', RIGHT, -5.6, 'mint_bath_01a')
house.against('south', BOTTOM, 2.7, 'mint_toilet_01a')
house.against('west', BATH + HALF_WALL, -4.4, 'mint_sink_unit_01a')
house.save()
