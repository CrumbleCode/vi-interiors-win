"""Fire stairs for Rooms (rooms.py): a stairwell of its own, with a flight from each floor to the next.

    floors = {6.05: 3, 8.65: 4}                          # height: number of the room there, as house.room_number is after floor_at
    Stairwell(house, 19.12, 22.35, 3.2, 9.7, levels=(0.41, 3.23, 6.05, 8.65), top=2.35).build(      # x0, x1, y0, y1
        floors, floor_wall=18.7, door=4.3, way_out=(4.82, 22.72))

The flights go north along the west wall and back south along the east one, by turns, with a way between them. One over the other all in
one place, the next would be too near the head of whoever goes down: the game throws one out sideways. The floors are 2.6 to 2.85 metres
apart: the flights are all the game's own, FLIGHT_HIGH high, and what is too much of one goes into the floor.
"""
from rooms import DOOR_WIDE, FRAME, LEAF, LEAF_HINGE, SHEET_LIFT, THIN, UNDER_UPPER_FLOOR, WALL_THICK, WALL_TURN, around, doorway

FLIGHT, FLIGHT_HIGH, FLIGHT_LONG, FLIGHT_WIDE = 'prefab_am_int_stairs_01', 2.819, 2.9, 1.2     # its origin: the middle of the top step's far edge
LEAST_APART = 2.55
LANDING = 1.1                                            # metres at the north end, where one turns round
RAIL_HIGH, RAIL_THICK = 1.0, 0.08
NORTHWARDS = 90
GROUND_THICK, GROUND_STEPS, UNDER_STEPS = 0.08, 12, 0.12         # of the ground under what one sees; metres it is under the steps
THINNER = 0.025                                          # share of a wall that each storey's is thinner than the one below: it hides its bare end
PAPER, LIGHT = 'plain', 'prop_am_light_flush_bowl_02a'


class Stairwell:
    def __init__(self, house, x0, x1, y0, y1, levels, top):
        """levels: how high each floor is above the interior's, from the lowest up; top: the ceiling over the last."""
        if any(not LEAST_APART <= b - a <= FLIGHT_HIGH + SHEET_LIFT for a, b in zip(levels, levels[1:])):
            raise ValueError('the floors of a stairwell are %.2f to %.2f metres apart' % (LEAST_APART, FLIGHT_HIGH))
        self.house, self.box, self.levels, self.top = house, (x0, x1, y0, y1), levels, top
        self.run = y1 - LANDING - FLIGHT_LONG, y1 - LANDING      # where every flight starts and ends, y
        house.base, house.over_another = levels[0], True
        self.number = len(house.interior['rooms'])
        house.interior['rooms'].append({'low': house.place(x0, y0, levels[0]), 'high': house.place(x1, y1, levels[-1] + top)})

    def build(self, floors, floor_wall, door, way_out):
        """floors: {level: number of the room there}; floor_wall: the face of those rooms' wall towards the stairs, x; door: the middle
        of the doors in it, y; way_out: (y of its middle, x of the building's old door), an outer door of the house on the lowest level."""
        house, (x0, x1, y0, y1) = self.house, self.box
        house.room_number, house.space, house.paper_shift = self.number, self.box, 0
        ceilings = [b - a for a, b in zip(self.levels, self.levels[1:])] + [self.top]
        for storey, (level, high) in enumerate(zip(self.levels, ceilings)):
            house.base, house.ceiling, house.floors = level, high, 0
            house.paper(PAPER, x0, x1, y0, y1)
            ways = {'west': [doorway(door)] if level in floors else [], 'east': [doorway(way_out[0])] if not storey else []}
            self.walls(ways, high, 1 - THINNER * storey)
            self.landing(storey)
            if level in floors:
                self.join(floors[level], floor_wall, door)
            house.put(LIGHT, (x0 + x1) / 2, y0 + 0.6, high - THIN - 0.02 if storey < len(self.levels) - 1 else high)
            house.put(LIGHT, x1 - 0.8, y1 - 0.6, high - THIN - 0.02 if storey < len(self.levels) - 1 else high)
        house.sheets(x0, x1, y0, y1, self.top + THIN / 2, THIN / WALL_THICK)
        house.base = self.levels[0]
        start, end = way_out[0] - DOOR_WIDE / 2, way_out[0] + DOOR_WIDE / 2
        house.sheets(x1, way_out[1], start, end, -THIN / 2 - UNDER_UPPER_FLOOR - SHEET_LIFT, THIN / WALL_THICK)      # through the wall
        house.interior['openings'] += [{**o, 'room': self.number} for o in house.candidates
                                       if o['side'] == 'east' and not o.get('window') and abs(o['low'][0] - house.place(way_out[1], 0, 0)[0]) < 0.1]
        house.put(FRAME, way_out[1], way_out[0], 0, WALL_TURN['east'])

    def walls(self, ways, high, thin):
        """The four walls of a storey. Their bare ends go down, into those below, which are a little thicker."""
        house, (x0, x1, y0, y1), half = self.house, self.box, WALL_THICK / 2
        for side, along, start, end, at in (('north', 'x', x0 - WALL_THICK, x1 + WALL_THICK, y1 + half), ('south', 'x', x0 - WALL_THICK, x1 + WALL_THICK, y0 - half),
                                            ('west', 'y', y0, y1, x0 - half), ('east', 'y', y0, y1, x1 + half)):
            for hole in ways.get(side, ()):
                house.panel(along, start, hole.start, at, 0, high, hanging=True, thin=thin)
                house.panel(along, hole.start, hole.end, at, hole.high, high, hanging=True, thin=thin)
                start = hole.end
            house.panel(along, start, end, at, 0, high, hanging=True, thin=thin)

    def lane(self, storey):
        """x0, x1, y0, y1 of the flight from a storey up: by turns along the west wall, northwards, and back along the east one."""
        x0, x1 = self.box[:2]
        return (x0, x0 + FLIGHT_WIDE, *self.run) if storey % 2 == 0 else (x1 - FLIGHT_WIDE, x1, *self.run)

    def landing(self, storey):
        """The floor of a storey, round the flight that comes up, and the next flight."""
        house, (x0, x1, y0, y1) = self.house, self.box
        hole = self.lane(storey - 1) if storey else None
        for part in around(x0, x1, y0, y1, hole) if hole else [(x0, x1, y0, y1)]:
            house.sheets(*part, -THIN / 2 - UNDER_UPPER_FLOOR - SHEET_LIFT, THIN / WALL_THICK)
            if storey:
                self.ground(*part, 0)
        if hole:
            rail = hole[1] + RAIL_THICK / 2 if hole[0] == x0 else hole[0] - RAIL_THICK / 2
            house.panel('y', *self.run, rail, 0, RAIL_HIGH, hanging=True, thin=RAIL_THICK / WALL_THICK)
        if storey < len(self.levels) - 1:
            rise, (west, east, south, north) = self.levels[storey + 1] - self.levels[storey], self.lane(storey)
            is_northwards = storey % 2 == 0
            house.put(FLIGHT, (west + east) / 2, north if is_northwards else south, rise, NORTHWARDS if is_northwards else -NORTHWARDS)
            self.ground_of_flight(rise, self.lane(storey), is_northwards)

    def ground(self, x0, x1, y0, y1, top):
        """Solid ground that is marked as this room's, with its top so high above the storey's floor."""
        house = self.house
        house.interior['rooms'][self.number].setdefault('floors', []).append(
            {'low': house.place(x0, y0, house.base + top - GROUND_THICK), 'high': house.place(x1, y1, house.base + top)})

    def ground_of_flight(self, rise, lane, is_northwards):
        """The same under the steps, in steps of its own."""
        x0, x1, south, north = lane
        for step in range(GROUND_STEPS):
            low, high = (south + (north - south) * (step + end) / GROUND_STEPS for end in (0, 1))
            climbed = step if is_northwards else GROUND_STEPS - 1 - step
            self.ground(x0, x1, low, high, rise - FLIGHT_HIGH * (1 - climbed / GROUND_STEPS) - UNDER_STEPS)

    def join(self, room, floor_wall, door):
        """The opening from a floor to the stairs, with its door: both are in the middle between the two walls."""
        house, middle = self.house, (floor_wall + self.box[0]) / 2
        hole = doorway(door)
        house.interior['openings'].append({'room': room, 'to': self.number, 'side': 'east', 'low': house.place(middle, hole.start, house.base),
                                           'high': house.place(middle, hole.end, house.base + hole.high)})
        house.lining('y', hole, floor_wall, self.box[0] + 0.03, sill=False)
        house.put(FRAME, floor_wall + WALL_THICK / 2, door, facing=90)
        house.put(LEAF, floor_wall + WALL_THICK / 2, door - LEAF_HINGE, facing=90)
