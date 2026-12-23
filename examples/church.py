"""The rooms and furniture of interiors/church.json: a large church, with an entrance hall under the steeple and a high nave behind it.

usage, from the repo's folder: python3 -m examples.church
"""
import math

from rooms import WALL_THICK, Rooms

NORTH, EAST, SOUTH, WEST = 180, 90, 0, 270               # which way a model's front is turned
DOOR_WALL, HALL_END, HALL_HALF, HALL_CEILING = 2.68, -7.42, 6.0, 3.2      # the porch has a roof that reaches this far in, above
NICHE = 2.5                                              # metres: the front windows are this far out of the hall's wall
NAVE_HALF, NAVE_LONG, EAVES, RIDGE = 3.7, 26.1, 6.0, 7.8
NAVE_START = HALL_END - 2 * WALL_THICK
ALTAR_WALL = NAVE_START - NAVE_LONG
FIRST_PEW, PEW_ROWS, PEW_APART, PEW_MIDDLE = NAVE_START - 3.2, 14, 1.2, 1.95
ALTAR = ALTAR_WALL + 2.6
OLD_DOOR_LOW, OLD_DOOR_HIGH = -0.1, 2.7                                 # one solid block is as high as the glass over the old doors
COLUMN_HIGH = 2.8                                        # as it is made
LYING_ACROSS = [-math.sqrt(0.5), 0, 0, math.sqrt(0.5)]   # what stands up as made lies along y

house = Rooms('church')
house.candidates = [opening for opening in house.candidates if opening['side'] == 'east']      # not the small one behind the altar
house.interior['doorways'][0]['high'][2] = house.place(0, 0, OLD_DOOR_HIGH)[2]
house.interior['doorways'][0]['low'][2] = house.place(0, 0, OLD_DOOR_LOW)[2]
house.paper('plain', HALL_END, DOOR_WALL, -HALL_HALF, HALL_HALF)
house.paper('living', ALTAR_WALL, NAVE_START, -NAVE_HALF, NAVE_HALF)
house.way('west', middle=0, width=3.4, high=2.9)
house.shell(HALL_END, DOOR_WALL, -HALL_HALF, HALL_HALF, HALL_CEILING, deepest=NICHE)
house.floor('tiles', HALL_END, DOOR_WALL, -HALL_HALF, HALL_HALF)
for x in (-0.2, -4.0):
    for y in (-3.6, 0, 3.6):
        house.put('prop_am_light_chandelier_semiflush_06a', x, y, HALL_CEILING - 0.01)
for x in (-1.2, -4.4):
    for y in (-2.2, 2.2):
        house.put('mint_pillar_airport_01', x, y)        # goes on a little above the ceiling

# entrance hall
for side, wall in (('north', HALL_HALF), ('south', -HALL_HALF)):
    house.against(side, wall, -1.0, 'prop_am_bench_pew_01a')
    house.against(side, wall, -3.6, 'prop_am_table_console_louisxv_01a')
    house.against(side, wall, -3.6, 'mint_wall_art_m_01b', z=1.35)
house.put('prop_am_candles_01a', -3.6, HALL_HALF - 0.45, 0.95)
house.put('prop_am_ped_basket_flowers_01a', -3.6, -HALL_HALF + 0.45, 0.95)
house.against('west', HALL_END, 4.0, 'mint_sideboard_wood_01a')
house.against('west', HALL_END, -4.0, 'mint_sideboard_wood_01a')

# nave
house.hall('west', -NAVE_HALF, NAVE_HALF, NAVE_LONG, EAVES, RIDGE)
house.floor('wood', ALTAR_WALL, HALL_END, -NAVE_HALF, NAVE_HALF)      # on through the wall, for the way in it
for row in range(PEW_ROWS):
    for y in (-PEW_MIDDLE, PEW_MIDDLE):
        house.put('prop_am_bench_pew_01a', FIRST_PEW - row * PEW_APART, y, facing=WEST)
for number in range(7):
    house.put('mint_rug_runner_01a', NAVE_START - 2.0 - 3.5 * number, 0, 0.03 + 0.002 * (number % 2))
for x in (-12.0, -18.5, -25.0, -31.0):
    house.put('prop_am_light_chandelier_semiflush_07a', x, 0, RIDGE - 0.05)
for number in range(6):
    for side, wall in (('north', NAVE_HALF), ('south', -NAVE_HALF)):
        house.against(side, wall, NAVE_START - 2.5 - 4.4 * number, 'prop_am_light_sconce_shield_08a', z=2.4)

# altar
house.put('prop_am_table_console_louisxv_01a', ALTAR, 0, facing=EAST)
house.put('prop_am_candles_01a', ALTAR, -0.75, 0.95)
house.put('prop_am_candles_01a', ALTAR, 0.75, 0.95)
house.put('prop_am_lectern_01a', ALTAR + 1.4, 2.2, facing=EAST)
house.against('south', -NAVE_HALF, ALTAR + 0.2, 'prop_am_piano_01a')
house.add('prop_am_wood_plank_01b', ALTAR_WALL + 0.06, 0, 2.2, [0, 0, 0, 1])
house.add('prop_am_wood_plank_01a', ALTAR_WALL + 0.09, -1.22, 4.55, LYING_ACROSS)
for y in (-2.9, 2.9):
    house.put('mint_column_plaster_01a', ALTAR_WALL + 0.6, y)
    house.put('prop_am_ped_basket_flowers_01a', ALTAR_WALL + 0.6, y, COLUMN_HIGH)
house.save()
