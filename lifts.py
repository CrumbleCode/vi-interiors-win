"""A lift for Rooms (rooms.py): the game's own, with its cab, doors and buttons.

    lift = Lift(house, 'north', face=5.4, middle=0, floors=(0, 8.65, 19.05))      # in the wall whose face is at y 5.4, round x 0
    house.shell(...)                                     # a room on the ground with that wall: it has the lift's door
    house.room_at(8.65, -6, 6, 3.2, 5.4, ceiling=2.4)    # the same on the next floor; what is made from here on goes into it

floors: metres above the interior's floor, from the lowest up, 2 to 13 of them. Make the lift before the shell. Every room made after the lift with its floor at one of
them and its wall at the face gets a door; each floor needs one. Behind the wall the shaft takes DEEP metres, and SHAFT_HALF to each side.
"""
from lift_file import LEAST_STOPS, MOST_STOPS

DOOR = 'mint_elevator_door_modern_02a'                   # fits the cab of the lift that lift_file.py copies
DOOR_HALF, DOOR_HIGH = 0.885, 2.26                       # metres of the hole that it fills
BEHIND_FACE = 0.04                                       # its origin, so that its button is before the wall and its frame level with it
OPENING_AT, SHAFT_AT, DEEP = 0.12, 0.215, 3.5            # behind the face too: the opening, and where the shaft starts and ends
SHAFT_HALF = 1.75
UNDER, OVER = 0.2, 2.55                                  # metres of shaft for the cab, from the lowest floor down and from the last one up
NEXT_FLOOR = 2.6                                         # metres between two floors at the least: the door is that high
OUTWARDS = {'north': (0, 1), 'south': (0, -1), 'east': (1, 0), 'west': (-1, 0)}
SAME_PLACE = 1e-6


class Lift:
    def __init__(self, house, side, face, middle, floors):
        if not LEAST_STOPS <= len(floors) <= MOST_STOPS or any(b - a < NEXT_FLOOR - SAME_PLACE for a, b in zip(floors, floors[1:])):
            raise ValueError('a lift needs %d to %d floors, each %.1f metres or more above the last' % (LEAST_STOPS, MOST_STOPS, NEXT_FLOOR))
        self.side, self.face, self.middle, self.floors = side, face, middle, floors
        self.number, self.shaft = len(house.lifts), None
        house.lifts.append(self)

    def dig(self, house):
        """The shaft, a room of its own."""
        self.shaft, floors = len(house.interior['rooms']), self.floors
        corners = self.spot(-SHAFT_HALF, SHAFT_AT), self.spot(SHAFT_HALF, DEEP)
        (x0, x1), (y0, y1) = (sorted(ends) for ends in zip(*corners))
        house.interior['rooms'].append({'low': house.place(x0, y0, floors[0] - UNDER), 'high': house.place(x1, y1, floors[-1] + OVER)})

    def spot(self, along, behind):
        """The x and y of a place so far along the wall from the middle, and behind its face."""
        across = self.face + behind * sum(OUTWARDS[self.side])
        return (self.middle + along, across) if self.side in ('north', 'south') else (across, self.middle + along)

    def stops_at(self, side, face, height):
        """Whether a room with this wall, and its floor so high, has a door of the lift."""
        return side == self.side and abs(face - self.face) < SAME_PLACE and any(abs(height - floor) < SAME_PLACE for floor in self.floors)

    def ends(self):
        """Where its door's hole starts and ends along the wall, and how high it is."""
        return self.middle - DOOR_HALF, self.middle + DOOR_HALF, DOOR_HIGH

    def hang_door(self, house, facing):
        """Its door in the room that is being made."""
        ends = self.spot(-DOOR_HALF, OPENING_AT), self.spot(DOOR_HALF, OPENING_AT)
        low, high = (house.place(*map(pick, *ends), house.base + up) for pick, up in ((min, 0), (max, DOOR_HIGH)))
        house.interior['openings'].append({'room': house.room_number, 'to': self.shaft, 'side': self.side, 'low': low, 'high': high})
        house.put(DOOR, *self.spot(0, BEHIND_FACE), facing=facing)
        house.items[-1]['lift'] = self.number
