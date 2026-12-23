"""The rooms and furniture of interiors/hotel.json: the lobby of Redwood Suites, twelve floors of guest rooms, a lift and fire stairs.

usage, from the repo's folder: python3 -m examples.hotel
"""
from lifts import Lift
from rooms import WALL_THICK, Rooms
from stairwell import Stairwell

SOUTH, WEST, NORTH, EAST = 0, 270, 180, 90               # which way a model's front is turned
HALF = WALL_THICK / 2

# The lobby, behind the glass of the ground floor, and the lift in its back wall.
LOBBY = -11.2, 7.1, -2.68, 5.4
LOBBY_CEILING = 3.4
LIFT_WALL = LOBBY[3]

# The floors of guest rooms, one at every balcony of the building.
FIRST_FLOOR, FLOOR_APART, FLOORS, CEILING = 6.05, 2.6, 12, 2.35
HEIGHTS = [round(FIRST_FLOOR + FLOOR_APART * number, 2) for number in range(FLOORS)]

# A floor: a corridor from west to east, rooms on both sides. All are faces of walls, x or y.
WEST_END, EAST_END, CORRIDOR = -15.37, 18.7, (3.2, 5.4)
NORTH_WALL, NORTH_START = 17.668, CORRIDOR[1] + WALL_THICK
SHAFT_WEST, SHAFT_EAST, SHAFT_BACK = -2.2, 2.66, 9.15
NORTH_ROOMS = (-15.37, -11.23), (-11.02, -6.84), (-6.63, SHAFT_WEST), (7.21, 11.25)        # one behind every balcony
SUITE_LIVING, SUITE_BEDROOM = (SHAFT_EAST, 7.0), (-1.984, 2.45)                             # the bedroom is behind the lift
SOUTH_END = CORRIDOR[0] - WALL_THICK
SOUTH_WALL, SOUTH_MIDDLE_WALL = -7.718, -5.318             # the middle of that side stands back
TOP_INSET, TOP_CORNER_EAST = 0.25, 19.1                  # metres the walls of the top floor stand back; where its corner room ends
BEHIND_BALCONY = 1.7                                     # metres to its glass on every other floor
WEST_SUITE, EAST_SUITE, BETWEEN_SUITES = (-11.5, -6.55), (2.45, 7.45), -2.094
CORNER = 11.75, 22.35, -3.688, SOUTH_END
BATH_WIDE, BATH_WALL = 2.5, 9.0                          # of the northern rooms
STAIRS, STAIR_DOOR, SERVICE_DOOR = (19.124, 22.35, 3.2, 9.7), 4.3, (4.82, 22.72)
STAIR_LEVELS = [0.41, 3.23, *HEIGHTS]                    # the service door is higher up than the lobby
PICTURES = 'mint_painting_low_02a', 'mint_painting_low_02b', 'mint_painting_low_02c'
PAPERS = 'bedroom', 'living', 'hall'                     # of a floor, in turn


def bathroom(house, west, east, south, north):
    """What every bathroom starts with: its floor and light."""
    house.fit('tiles', west, east, south, north)
    house.light((west + east) / 2, (south + north) / 2)


def sink(house, side, wall, along):
    house.against(side, wall, along, 'mint_sink_unit_01a')
    house.against(side, wall, along, 'mint_am_mirror_wall_03a', z=1.5)


def bed(house, side, wall, along, picture):
    """A king bed with its head at a wall, between two nightstands."""
    house.against(side, wall, along, 'prop_am_bed_king_02a')
    house.against(side, wall, along, picture, z=1.65)
    for beside in (along - 1.62, along + 1.62):
        house.against(side, wall, beside, 'prop_am_table_side_15a')
        house.against(side, wall, beside, 'prop_am_light_table_urn_07a', z=0.6)


def television(house, side, wall, along):
    house.against(side, wall, along, 'prop_am_desk_wood_01a')
    house.against(side, wall, along, 'prop_am_tv_06a', z=0.75)


def bath_and_entry(house, west, east):
    """The south end of a northern room: its bathroom, beside the way in."""
    wall = west + BATH_WIDE
    house.wall('y', NORTH_START, BATH_WALL - HALF, wall, doors=[7.0], leaves=True)
    house.wall('x', west, wall + HALF, BATH_WALL)
    north = BATH_WALL - HALF
    bathroom(house, west, wall - HALF, NORTH_START, north)
    house.against('north', north, west + 0.95, 'mint_bath_01b')
    house.against('west', west, 6.1, 'mint_toilet_01c')
    sink(house, 'west', west, 7.2)


def standard_room(house, west, east, picture):
    bath_and_entry(house, west, east)
    bed(house, 'west', west, 11.4, picture)
    television(house, 'east', east, 11.4)
    house.against('east', east, 14.0, 'prop_am_desk_wood_01a')
    house.put('prop_am_chair_office_02a', east - 1.15, 14.0, facing=EAST)
    house.against('west', west, 15.9, 'prop_am_sofa_35a_2s')
    house.put('prop_am_table_coffee_02a', west + 1.85, 15.9, facing=90)
    house.light((west + east) / 2, 12.6)


def lift_suite(house, picture):
    """A living room beside the lift, a bedroom behind it."""
    west, east = SUITE_LIVING
    bath_and_entry(house, west, east)
    house.against('west', west, 10.4, 'prop_am_sofa_35a_2s')
    house.put('prop_am_table_coffee_02a', west + 1.75, 10.4, facing=90)
    television(house, 'east', east, 10.4)
    house.against('west', west, 15.6, 'prop_am_desk_wood_01a')
    house.put('prop_am_chair_office_02a', west + 1.15, 15.6, facing=WEST)
    house.against('east', east, 14.6, 'prop_am_sofa_35a_2s')
    house.light((west + east) / 2, 12.4)
    west, east = SUITE_BEDROOM
    bed(house, 'west', west, 12.4, picture)
    house.against('south', SHAFT_BACK, 1.2, 'mint_sideboard_wood_01a')
    house.light((west + east) / 2, 13.4)


def southern_suite(house, bedroom, living, picture):
    """bedroom and living: the x of their walls. The bedroom is at the outer end, with the bathroom between it and the corridor."""
    outer, inner = ('west', 'east') if bedroom[0] < living[0] else ('east', 'west')
    wall_of = {'west': 0, 'east': 1}
    bath_wall = 0.5
    towards = bedroom[wall_of[inner]]
    house.wall('x', *bedroom, bath_wall, doors=[towards + (-1.0 if inner == 'east' else 1.0)], leaves=True)
    bathroom(house, *bedroom, bath_wall + HALF, SOUTH_END)
    house.against('north', SOUTH_END, bedroom[0] + 1.1, 'mint_bath_01b')
    house.against(outer, bedroom[wall_of[outer]], bath_wall + 0.7, 'mint_toilet_01c')
    sink(house, 'north', SOUTH_END, bedroom[0] + 2.7)
    bed(house, outer, bedroom[wall_of[outer]], -3.4, picture)
    television(house, inner, towards, -3.6)
    house.light(sum(bedroom) / 2, -3.4)
    far = living[wall_of[inner]]
    house.against(inner, far, -1.9, 'prop_am_sofa_35a_2s')
    house.put('prop_am_table_coffee_02a', far + (-1.75 if inner == 'east' else 1.75), -1.9, facing=90)
    house.light(sum(living) / 2, -0.8)


def corner_room(house, corner, picture):
    west, east, south, north = corner
    bath_wall, bath_east = 0.4, 14.4
    house.wall('x', west, bath_east + HALF, bath_wall)
    house.wall('y', bath_wall + HALF, north, bath_east, doors=[1.7], leaves=True)
    bathroom(house, west, bath_east - HALF, bath_wall + HALF, north)
    house.against('west', west, (bath_wall + HALF + north) / 2, 'mint_bath_01b')
    house.against('south', bath_wall + HALF, west + 1.25, 'mint_toilet_01c')
    sink(house, 'north', north, west + 1.45)
    bed(house, 'east', east, -0.6, picture)
    television(house, 'west', west, -1.7)
    if east > TOP_CORNER_EAST:
        house.against('north', north, 18.4, 'prop_am_sofa_35a_2s')
        house.put('prop_am_table_coffee_02a', 18.4, north - 1.85)
    for x in (14.4, east - 2.7):
        house.light(x, -1.4)


def corridor(house, picture):
    middle = sum(CORRIDOR) / 2
    for x in (-12.6, -6.3, 0.0, 6.2, 12.0, 17.2):
        house.light(x, middle)
    house.against('south', CORRIDOR[0], -1.0, picture, z=1.6)
    house.against('west', WEST_END, middle, picture, z=1.6)
    house.against('north', CORRIDOR[1], 13.0, picture, z=1.6)
    house.against('north', CORRIDOR[1], 1.9, 'prop_am_table_side_15a')
    house.put('prop_am_ped_basket_flowers_01a', 1.9, CORRIDOR[1] - 0.32, 0.605)
    house.against('north', CORRIDOR[1], 17.4, 'mint_sign_fireexit_03a', z=1.9)
    house.against('north', CORRIDOR[1], 16.6, 'prop_am_extinguisher_wall_01a')


def guest_floor(house, height, paper, picture, inset):
    """Gives the number of the floor's room. inset: how much further in the outer walls towards the balconies are."""
    north_wall = NORTH_WALL - inset
    corner = CORNER[0], TOP_CORNER_EAST if inset else CORNER[1], CORNER[2] + inset, CORNER[3]
    north_east = NORTH_ROOMS[-1][1]
    house.floor_at(height, [
        (WEST_END, SHAFT_WEST, CORRIDOR[0], north_wall), (SHAFT_WEST, SHAFT_EAST, *CORRIDOR), (SUITE_BEDROOM[0], SHAFT_EAST, SHAFT_BACK, north_wall),
        (SHAFT_EAST, north_east, CORRIDOR[0], north_wall), (north_east, EAST_END, SOUTH_END, CORRIDOR[1]), (*WEST_SUITE, SOUTH_WALL, CORRIDOR[0]),
        (WEST_SUITE[1], EAST_SUITE[0], SOUTH_MIDDLE_WALL, CORRIDOR[0]), (*EAST_SUITE, SOUTH_WALL, CORRIDOR[0]), corner],
        CEILING, paper_shift=height - FIRST_FLOOR)
    house.paper(paper, *house.space)

    # what is round it
    house.outer_wall('north', WEST_END, NORTH_ROOMS[-1][1], north_wall)
    house.outer_wall('west', SOUTH_END, north_wall, WEST_END, corners=False)
    house.outer_wall('east', NORTH_START, north_wall, NORTH_ROOMS[-1][1], corners=False)
    house.outer_wall('west', SOUTH_WALL, SOUTH_END, WEST_SUITE[0], corners=False)
    house.outer_wall('south', *WEST_SUITE, SOUTH_WALL, balcony=not inset)
    house.outer_wall('south', WEST_SUITE[1], EAST_SUITE[0], SOUTH_MIDDLE_WALL, deepest=BEHIND_BALCONY, corners=False)
    house.outer_wall('south', *EAST_SUITE, SOUTH_WALL, balcony=not inset)
    house.outer_wall('east', SOUTH_WALL, SOUTH_MIDDLE_WALL - WALL_THICK, WEST_SUITE[1], corners=False)
    house.outer_wall('west', SOUTH_WALL, SOUTH_MIDDLE_WALL - WALL_THICK, EAST_SUITE[0], corners=False)
    house.outer_wall('east', SOUTH_WALL, SOUTH_END, EAST_SUITE[1], corners=False)
    house.outer_wall('west', *corner[2:], corner[0], corners=False)
    house.outer_wall('south', *corner[:2], corner[2])
    house.outer_wall('east', *corner[2:], corner[1], corners=False)

    # between the rooms and the corridor, and between the rooms
    house.wall('x', WEST_END - WALL_THICK, corner[1] + WALL_THICK, CORRIDOR[0] - HALF, doors=[-3.2, 1.1, 15.6], leaves=True)
    house.wall('x', WEST_END, EAST_END + WALL_THICK, CORRIDOR[1] + HALF, doors=[east - 0.8 for _, east in (*NORTH_ROOMS, SUITE_LIVING)], leaves=True)
    house.wall('y', *CORRIDOR, EAST_END + HALF, doors=[STAIR_DOOR], frames=False)
    for x in (-11.125, -6.735, 7.105):
        house.wall('y', NORTH_START, north_wall, x)
    house.wall('y', NORTH_START, north_wall, SHAFT_WEST + 0.108)
    house.wall('y', NORTH_START, north_wall, SHAFT_EAST - 0.105, doors=[13.0], leaves=True)
    house.wall('x', SHAFT_WEST + 0.214, SHAFT_EAST - 0.211, SHAFT_BACK - HALF)
    house.wall('y', SOUTH_MIDDLE_WALL, SOUTH_END, BETWEEN_SUITES)
    house.wall('y', SOUTH_MIDDLE_WALL - WALL_THICK, SOUTH_END, WEST_SUITE[1] + HALF, doors=[-1.2], leaves=True)
    house.wall('y', SOUTH_MIDDLE_WALL - WALL_THICK, SOUTH_END, EAST_SUITE[0] - HALF, doors=[-1.2], leaves=True)

    corridor(house, picture)
    for number, (west, east) in enumerate(NORTH_ROOMS):
        standard_room(house, west, east, PICTURES[number % len(PICTURES)])
    lift_suite(house, picture)
    southern_suite(house, WEST_SUITE, (WEST_SUITE[1] + WALL_THICK, BETWEEN_SUITES - HALF), picture)
    southern_suite(house, EAST_SUITE, (BETWEEN_SUITES + HALF, EAST_SUITE[0] - WALL_THICK), picture)
    corner_room(house, corner, picture)
    return house.room_number


def lobby(house):
    west, east, south, north = LOBBY
    house.paper('living', *LOBBY)
    house.shell(*LOBBY, LOBBY_CEILING)
    house.floor('tiles', *LOBBY)
    for x in (-9.0, -5.0, 0, 4.4):
        house.light(x, 1.6)
    for x in (-7.6, -4.45):
        house.put('mint_reception_desk_03a', x, 2.9, facing=SOUTH)
        house.put('prop_am_chair_office_02a', x, 4.0, facing=SOUTH)
        house.against('north', north, x, PICTURES[int(x) % len(PICTURES)], z=1.7)
    house.put('mint_rug_08a', 3.65, 1.75, 0.03)
    house.put('prop_am_sofa_35a_2s', 4.0, 3.5, facing=SOUTH)
    house.put('prop_am_sofa_35a_2s', 4.0, 0.0, facing=NORTH)
    house.put('prop_am_table_coffee_02a', 4.0, 1.75)
    house.put('prop_am_sofa_35a_2s', 6.1, 1.75, facing=WEST)
    for y in (0.2, 3.4):
        house.against('east', east, y, 'prop_am_table_side_15a')
        house.put('prop_am_light_table_urn_07a', east - 0.31, y, 0.6)
    house.against('east', east, 1.75, PICTURES[1], z=1.7)


house = Rooms('hotel')
Lift(house, 'north', LIFT_WALL, middle=0, floors=(0, *HEIGHTS))
lobby(house)
floors = {height: guest_floor(house, height, PAPERS[number % len(PAPERS)], PICTURES[number % len(PICTURES)], TOP_INSET if height == HEIGHTS[-1] else 0)
          for number, height in enumerate(HEIGHTS)}
Stairwell(house, *STAIRS, STAIR_LEVELS, CEILING).build(floors, EAST_END, STAIR_DOOR, SERVICE_DOOR)
house.save()
