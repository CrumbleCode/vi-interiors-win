"""The rooms and furniture of interiors/motel.json: a motel round a courtyard, with a reception and thirteen guest rooms.

usage, from the repo's folder: python3 -m examples.motel
"""
from rooms import WALL_THICK, Rooms

CEILING, BATH_DEEP, HALF_WALL = 2.6, 2.3, WALL_THICK / 2
BATH_DOOR = 1.0                                          # metres from the wall by the outer door to the middle of the bathroom's
BESIDE = {'north': ('west', 'east'), 'south': ('west', 'east'), 'east': ('south', 'north'), 'west': ('south', 'north')}
BACK = {'north': 'south', 'south': 'north', 'east': 'west', 'west': 'east'}
CORNER_DOOR, ITS_ASIDE = 9, 1.6                          # by a corner of the building: what is left of the old door goes away from it
BOARDED_UP = 0.82                                        # windows wider than this are, in this building
DEEP_ENOUGH_FOR_TWO = 5.0                                # metres of a bedroom for two beds side by side
DOOR_SILL = 0.005                                        # the lowest of the old doorways is 2.21 metres high

# The faces of the wings' long walls, and the middles of the walls between the rooms.
WEST_WING, WEST_WALLS = (-35.5, -27.41), (-31.46, -24.77, -19.43, -14.21, -8.71)
SOUTH_WING, SOUTH_WALLS = (-42.95, -34.86), (-26.5, -20.73, -15.63, -10.53, -4.75)
EAST_WING, EAST_WALLS = (-2.67, 5.43), (-38.36, -31.91, -25.41, -18.21, -11.21, -4.61, 1.75)
SOUTH_DOOR_ROOM = 0                                      # of the east wing: entered from the end of the building
KING_ASIDE = 1.6                                         # metres from the middle of a king bed to that of a nightstand
PAPERS = ('bedroom', 'living', 'plain', 'hall')
PICTURES = ('mint_painting_low_02a', 'mint_wall_leonida_bird_painting_01c', 'mint_painting_low_02c')


class GuestRoom:
    """A room seen from its front: s metres from the wall that is nearer to its door, v metres in from the front wall."""

    def __init__(self, house, front, box, door):
        """front: the side its outer door is on; box: x0, x1, y0, y1; door: the coordinate of its middle along that side."""
        self.house, self.front, self.box = house, front, box
        x0, x1, y0, y1 = box
        self.across, self.deep = ((x0, x1), (y0, y1)) if front in ('north', 'south') else ((y0, y1), (x0, x1))
        low_first = door - self.across[0] < self.across[1] - door
        near, far = BESIDE[front] if low_first else BESIDE[front][::-1]
        self.walls = {'near': near, 'far': far, 'front': front, 'back': BACK[front]}
        self.origin, self.way = (self.across[0], 1) if low_first else (self.across[1], -1)
        self.wide, self.long = self.across[1] - self.across[0], self.deep[1] - self.deep[0]
        self.bath = self.long - BATH_DEEP                # v of the middle of the bathroom's wall

    def s(self, metres):
        return self.origin + self.way * metres

    def v(self, metres):
        return self.deep[1] - metres if self.front in ('north', 'east') else self.deep[0] + metres

    def spot(self, s, v):
        return (self.s(s), self.v(v)) if self.front in ('north', 'south') else (self.v(v), self.s(s))

    def against(self, wall, along, model, z=0):
        face = {'near': self.s(0), 'far': self.s(self.wide), 'front': self.v(0), 'back': self.v(self.long),
                'bath': self.v(self.bath - HALF_WALL)}[wall]
        side = self.walls['back' if wall == 'bath' else wall]
        self.house.against(side, face, self.v(along) if wall in ('near', 'far') else self.s(along), model, z)

    def area(self, v0, v1):
        """x0, x1, y0, y1 of the room between two depths."""
        (a, c), (b, d) = self.spot(0, v0), self.spot(self.wide, v1)
        return min(a, b), max(a, b), min(c, d), max(c, d)

    def furnish(self, number):
        house, wall_along = self.house, 'x' if self.front in ('north', 'south') else 'y'
        house.wall(wall_along, *sorted(self.across), self.v(self.bath), doors=[self.s(BATH_DOOR)])
        house.floor('carpet', *self.area(0, self.bath))
        house.floor('tiles', *self.area(self.bath, self.long))
        for s, v in ((self.wide * 0.4, 1.6), (self.wide * 0.4, self.bath - 1.5), (self.wide / 2, self.bath + 1.2)):
            house.light(*self.spot(s, v))

        # bathroom
        middle = self.bath + 1.2
        self.against('far', middle, 'mint_bath_01b')
        self.against('back', 0.7, 'mint_sink_unit_01a')
        self.against('back', 0.7, 'mint_am_mirror_wall_03a', z=1.5)
        self.against('back', 1.7, 'mint_toilet_01c')

        # bedroom: beds with their heads at the far wall, the television opposite
        middle, picture = self.bath / 2, PICTURES[number % len(PICTURES)]
        self.against('near', max(middle, 2.4), 'prop_am_tv_stand_01a')
        self.against('near', max(middle, 2.4), 'prop_am_tv_06a', z=0.8)
        if number % 3 == 1 or self.bath < DEEP_ENOUGH_FOR_TWO:
            self.against('far', middle, 'prop_am_bed_king_02a')
            self.against('far', middle, picture, z=1.75)
            nightstands = middle - KING_ASIDE, middle + KING_ASIDE
            if self.bath > DEEP_ENOUGH_FOR_TWO:
                self.against('front', self.wide - 0.7, 'prop_am_chair_arm_06a')
        else:
            for v in (1.75, 4.45):
                self.against('far', v, 'prop_am_bed_queen_04a')
                self.against('far', v, picture, z=1.75)
            nightstands = 3.1,
        for v in nightstands:
            self.against('far', v, 'prop_am_table_side_15a')
            self.against('far', v, 'prop_am_light_table_urn_07a', z=0.6)
        if number % 4 == 2:
            self.against('near', 4.75, 'prop_am_luggage_01a')


def middle_faces(walls, first, last):
    """Where rooms beside each other start and end: the outermost walls are given by their faces, the rest by what is between them."""
    for a, b in zip(walls, walls[1:]):
        yield (a if a == first else a + WALL_THICK), (b if b == last else b - WALL_THICK)


house = Rooms('motel')
house.interior.update(name='Motel', author='PhialsBasement',
                      description='A motel round a courtyard: a reception and thirteen guest rooms, each with its own front door and a bathroom.')
house.interior['doorways'][CORNER_DOOR]['aside'] = [ITS_ASIDE, 0.0, 0.0]
house.hang_doors(DOOR_SILL)
house.candidates = [o for o in house.candidates if not o.get('window') or max(o['high'][0] - o['low'][0], o['high'][1] - o['low'][1]) < BOARDED_UP]
origin = house.interior['origin']
doors = [(o['side'], *((a + b) / 2 - c for a, b, c in zip(o['low'], o['high'], origin[:2])))
         for o in house.candidates if not o.get('window')]

rooms = [('east', (*WEST_WING, *ends)) for ends in middle_faces(WEST_WALLS, WEST_WALLS[0], WEST_WALLS[-1])]
rooms += [('north', (*ends, *SOUTH_WING)) for ends in middle_faces(SOUTH_WALLS, SOUTH_WALLS[0], SOUTH_WALLS[-1])]
rooms += [('south' if i == SOUTH_DOOR_ROOM else 'west', (*EAST_WING, *ends))
          for i, ends in enumerate(middle_faces(EAST_WALLS, EAST_WALLS[0], EAST_WALLS[-1]))]
RECEPTION = 4                                            # the first of the south wing, with the only one that is no guest room


def door_of(front, box):
    """The middle of a room's outer door along its front."""
    x0, x1, y0, y1 = box
    at = {'north': y1, 'south': y0, 'east': x1, 'west': x0}[front]
    if front in ('north', 'south'):
        return next(x for side, x, y in doors if side == front and x0 < x < x1 and abs(y - at) < 0.5)
    return next(y for side, x, y in doors if side == front and y0 < y < y1 and abs(x - at) < 0.5)


guest_rooms = {number: GuestRoom(house, front, box, door_of(front, box)) for number, (front, box) in enumerate(rooms) if number != RECEPTION}
for number, guest_room in guest_rooms.items():
    house.paper(PAPERS[number % len(PAPERS)], *guest_room.area(0, guest_room.bath))
    house.paper('tiles', *guest_room.area(guest_room.bath, guest_room.long))
house.paper('plain', *rooms[RECEPTION][1])

house.shell(*rooms[RECEPTION][1], CEILING)
x0, x1, y0, y1 = rooms[RECEPTION][1]
house.floor('tiles', x0, x1, y0, y1)
for x, y in ((x0 + 1.6, y1 - 1.5), (x1 - 1.6, y1 - 1.5), (x0 + 1.6, y0 + 2.0), (x1 - 1.6, y0 + 2.0)):
    house.light(x, y)
DESK_X, DESK_Y = x1 - 2.6, y1 - 4.6
house.put('mint_reception_desk_03a', DESK_X, DESK_Y, facing=180)
house.put('prop_am_chair_office_02a', DESK_X, DESK_Y - 1.1, facing=180)
house.put('prop_am_phone_desk_01a', DESK_X - 0.9, DESK_Y - 0.1, 1.05, facing=0)
house.put('prop_am_hotel_leaflets_01a', DESK_X + 0.9, DESK_Y + 0.2, 1.05, facing=180)
house.against('east', x1, y1 - 1.2, 'prop_am_vending_soda_01a')
house.against('east', x1, y1 - 2.4, 'prop_am_vending_snacks_01a')
house.against('west', x0, y1 - 2.6, 'prop_am_chair_arm_06a')
house.against('west', x0, y1 - 3.5, 'prop_am_chair_arm_06a')
house.against('east', x1, y1 - 3.6, 'prop_am_leaflets_tourism_01b')
house.against('south', y0, DESK_X, 'mint_sideboard_wood_01a')
house.against('south', y0, DESK_X, 'mint_painting_low_02a', z=1.7)
house.against('east', x1, y0 + 1.6, 'prop_am_desk_wood_01a')
house.put('prop_am_trolley_luggage_01a', x0 + 1.1, y0 + 0.65, facing=90)

for number, guest_room in guest_rooms.items():
    house.room(*guest_room.box, CEILING)
    guest_room.furnish(number)
house.save()
