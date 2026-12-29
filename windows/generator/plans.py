"""Floor plans for a building's empty box: which rooms a home of that size has, where they are, and the doors between them.

    plan = best_plan(Box(-6, 5, -4, 4, doors, windows), rng)
    plan.rooms       {name: Room}: its walls' inner faces, its doors and its windows
    plan.walls       [(along, start, end, at, [middles of doorways])], as rooms.py's wall wants them

The figures are of American homes:
  shares of the floor by kind of room: NAHB, Spaces in New Homes (2019), small homes;
  least sizes: International Residential Code R304 (7 feet across, 70 square feet; kitchens and bathrooms may be smaller), R311.6 (halls, 3 feet);
  which rooms have a door to which: Mirahmadi and Shami, A Novel Algorithm for Real-time Procedural Generation of Building Floor Plans (2012):
  bedrooms not to each other nor to the kitchen, one bathroom to what all share; the costs of a plan are in the spirit of Merrell, Schkufza and
  Koltun, Computer-Generated Residential Building Layouts (2010): sizes, shapes, windows, and how one gets to a room.
"""
import copy
import math
from dataclasses import dataclass, field

THICK = 0.12                                             # of an inner wall: home.INNER_WALL
DOOR, BESIDE_DOOR = 1.22, 0.14                           # a doorway with its frame, and the least wall beside it
OFF_WINDOW = 0.18                                        # metres an inner wall ends beside a window
HALL_WIDTH = 1.05, 1.4
LONG_HALL = 5.5                                          # metres; a longer one costs
TRIES = 40000
ROUGH = 12                                               # what a plan that was found by chance may cost before it is worked on
WORK = 3, 4000                                           # how often that is begun anew, and how many changes are tried each time
WARM, COLD = 9.0, 0.25                                   # how much worse a change may make it, at first and in the end


@dataclass
class Kind:
    share: float                                         # of the floor
    least: float                                         # square metres
    across: float                                        # metres, the shorter side
    longest: float                                       # the longer side at most so many times the shorter
    window: float = 0                                    # what it costs to have none
    ends: bool = True                                    # no way through it to other rooms
    most: float = 1e9                                    # square metres: nobody builds one that is larger, but a larger other room


KINDS = {
    'great': Kind(0.45, 17, 3.2, 2.3, 9, False, 75),         # living room and kitchen in one
    'studio': Kind(0.80, 14, 2.6, 3.2, 9, False),
    'living': Kind(0.27, 13, 3.1, 2.0, 9, False, 48),
    'kitchen': Kind(0.18, 8, 2.3, 2.2, 3, False, 26),        # with a table to eat at
    'bed': Kind(0.17, 9, 2.7, 1.8, 9, False, 28),            # a way through it only to its own bathroom
    'bed2': Kind(0.13, 7.5, 2.5, 1.9, 7, True, 19),
    'bed3': Kind(0.11, 7, 2.4, 1.9, 6, True, 17),
    'bath': Kind(0.07, 4.0, 1.7, 2.2, 0.3, True, 7.5),
    'bath2': Kind(0.05, 3.2, 1.6, 2.2, 0.2, True, 6),
    'laundry': Kind(0.04, 2.6, 1.5, 2.4, 0, True, 6.5),
    'study': Kind(0.09, 6.5, 2.3, 2.0, 3, True, 17),
    'dining': Kind(0.11, 8.5, 2.7, 1.8, 4, False, 24),
    'den': Kind(0.14, 10, 2.9, 1.9, 3, True, 32),        # to sit, play or drink in: what it is for goes with who lives there
    'closet': Kind(0.03, 2.2, 1.35, 2.2, 0, True, 6),    # to walk into, from the large bedroom
    'garage': Kind(0.24, 15, 3.0, 2.8, 0, False, 48),
    'hall': Kind(0.05, 1.6, 1.05, 9, 0, False),
    'annex': Kind(0.0, 3, 1.5, 9, 0, False),             # what sticks out of a house (annex.py); no plan is searched with it
    'annex1': Kind(0.0, 3, 1.5, 9, 0, False),
    'annex2': Kind(0.0, 3, 1.5, 9, 0, False),
    # Of a shop: where its customers come, and what is behind it.
    'shop': Kind(0.70, 24, 4.0, 2.6, 3, False),
    'store': Kind(0.17, 5, 1.9, 2.8, 0, False),
    'office': Kind(0.09, 5.5, 2.1, 2.0, 0),
}
# Square metres from which a home has these rooms: one of these sets, so that not all homes of a size are alike.
PROGRAMS = [
    (0, ('studio',)),
    (20, ('studio', 'bath')),
    (38, ('great', 'bed', 'bath')),
    (58, ('great', 'bed', 'bed2', 'bath', 'hall'), ('great', 'bed', 'study', 'bath', 'hall'), ('living', 'kitchen', 'bed', 'bath', 'hall'), ('great', 'bed', 'bath', 'laundry', 'closet')),
    (84, ('living', 'kitchen', 'bed', 'bed2', 'bath', 'hall'), ('great', 'bed', 'bed2', 'bath', 'bath2', 'laundry', 'hall'), ('great', 'bed', 'study', 'bath', 'laundry', 'hall'),
     ('living', 'kitchen', 'dining', 'bed', 'bath', 'hall')),
    (112, ('living', 'kitchen', 'bed', 'bed2', 'bed3', 'bath', 'laundry', 'hall'), ('great', 'bed', 'bed2', 'den', 'bath', 'bath2', 'laundry', 'hall'),
     ('living', 'kitchen', 'dining', 'bed', 'bed2', 'bath', 'bath2', 'hall'), ('great', 'bed', 'bed2', 'study', 'bath', 'bath2', 'closet', 'hall')),
    (145, ('living', 'kitchen', 'bed', 'bed2', 'bed3', 'bath', 'bath2', 'laundry', 'study', 'hall'), ('living', 'kitchen', 'dining', 'den', 'bed', 'bed2', 'bath', 'bath2', 'laundry', 'hall'),
     ('great', 'dining', 'den', 'bed', 'bed2', 'bath', 'bath2', 'closet', 'laundry', 'hall')),
    (185, ('living', 'kitchen', 'dining', 'den', 'bed', 'bed2', 'bed3', 'bath', 'bath2', 'laundry', 'hall'), ('great', 'dining', 'den', 'study', 'bed', 'bed2', 'bath', 'bath2', 'closet', 'laundry', 'hall')),
]
CHOOSER = []
GARAGE = 20                                              # square metres that are not for living, where there is one
NEVER = 1000
KEEP = 'keep'                                            # for best_plan: give the rooms before they have doors
# What a door from a room to one further in costs.
LINKS = {
    ('great', 'hall'): 0, ('great', 'bed'): 1, ('great', 'bed2'): 1.2, ('great', 'bath'): 1.5, ('great', 'laundry'): 1, ('great', 'study'): 0.5,
    ('living', 'hall'): 0, ('living', 'kitchen'): 0, ('living', 'bed'): 2, ('living', 'bed2'): 2, ('living', 'bed3'): 2, ('living', 'bath'): 3,
    ('living', 'study'): 0, ('living', 'laundry'): 3,
    ('kitchen', 'laundry'): 0, ('kitchen', 'living'): 0, ('kitchen', 'hall'): 0.7, ('kitchen', 'bath'): 4, ('kitchen', 'study'): 2,
    ('hall', 'bed'): 0, ('hall', 'bed2'): 0, ('hall', 'bed3'): 0, ('hall', 'bath'): 0, ('hall', 'bath2'): 1.5, ('hall', 'laundry'): 0.3, ('hall', 'study'): 0,
    ('hall', 'kitchen'): 0.8, ('hall', 'living'): 0, ('hall', 'great'): 0,
    ('bed', 'bath2'): 0, ('studio', 'bath'): 0, ('bed', 'closet'): 0, ('hall', 'closet'): 3,
    ('living', 'dining'): 0, ('kitchen', 'dining'): 0, ('great', 'dining'): 0.2, ('hall', 'dining'): 0.6, ('dining', 'kitchen'): 0, ('dining', 'living'): 0, ('dining', 'hall'): 0.8,
    ('dining', 'laundry'): 3, ('dining', 'den'): 0.5, ('living', 'den'): 0.2, ('great', 'den'): 0.2, ('hall', 'den'): 0,
    ('hall', 'garage'): 0, ('kitchen', 'garage'): 0, ('laundry', 'garage'): 0, ('living', 'garage'): 1, ('great', 'garage'): 0.3, ('den', 'garage'): 1, ('garage', 'laundry'): 0,
    ('studio', 'garage'): 0.5, ('garage', 'studio'): 0.5, ('garage', 'hall'): 0, ('garage', 'kitchen'): 0.5, ('garage', 'great'): 1, ('garage', 'living'): 2, ('garage', 'den'): 1, ('garage', 'bath'): 3,
    ('shop', 'store'): 0, ('store', 'bath'): 0, ('store', 'office'): 0, ('shop', 'bath'): 1.5, ('shop', 'office'): 1, ('store', 'shop'): 0,
}
ENTRY = {'shop': 0, 'living': 0, 'great': 0, 'studio': 0, 'hall': 0.5, 'kitchen': 3, 'garage': 8}         # what an outer door costs in a room; else BAD_ENTRY
GRAND = {'kitchen': 2, 'laundry': 25, 'great': 0, 'bed': 0}         # as ENTRY, but with doors of two leaves
BACK_DOOR = {'garage': 0, 'dining': 0, 'den': 1, 'bed': 2, 'bed2': 2, 'bed3': 3, 'study': 1, 'shop': 0, 'store': 0, 'kitchen': 0, 'laundry': 0, 'great': 0, 'living': 1, 'hall': 0, 'studio': 0}
SIDE_ROOM = {'great': 0, 'living': 0, 'studio': 0, 'dining': 1, 'den': 1, 'study': 1, 'hall': 4, 'kitchen': 3, 'bed': 12, 'bed2': 14, 'bed3': 14}      # of a part of the house that is open to it over its whole width
BAD_ENTRY = 60


@dataclass
class Opening:
    """A door or a window in the box: on which side, from where to where along it, and for a window from which height."""
    side: str
    start: float
    end: float
    low: float = 0
    high: float = 2.1

    @property
    def middle(self):
        return (self.start + self.end) / 2


@dataclass
class Box:
    x0: float
    x1: float
    y0: float
    y1: float
    doors: list
    windows: list
    hall_width: tuple = HALL_WIDTH
    gates: list = field(default_factory=list)            # garage doors, that stay shut: behind them is the garage
    lines: list = field(default_factory=list)            # [(along, at)]: where a wall would be welcome, as beside stairs

    @property
    def area(self):
        return (self.x1 - self.x0) * (self.y1 - self.y0)


@dataclass
class Room:
    name: str
    x0: float
    x1: float
    y0: float
    y1: float
    doors: list = field(default_factory=list)            # Openings in its own walls, the outer doors too
    windows: list = field(default_factory=list)
    gates: list = field(default_factory=list)
    shut: list = field(default_factory=list)             # doors of the building that stay shut (shut_doors.py)

    @property
    def wide(self):
        return self.x1 - self.x0

    @property
    def deep(self):
        return self.y1 - self.y0

    @property
    def area(self):
        return self.wide * self.deep

    def wall(self, side):
        return {'west': self.x0, 'east': self.x1, 'south': self.y0, 'north': self.y1}[side]

    def along(self, side):
        return (self.y0, self.y1) if side in ('west', 'east') else (self.x0, self.x1)


@dataclass
class Plan:
    rooms: dict
    walls: list
    cost: float
    links: list                                          # (room, the one further in)
    passages: list = field(default_factory=list)         # (the way of the wall, its face, from, to) at both ends of the way to the part that sticks out
    open: list = field(default_factory=list)             # (which way, where, from, to) of what is gone of the walls between rooms that are one to a guest


def program(area, rng, programs=None):
    """The rooms of a home of so many square metres. CHOOSER, when it is set, gives the set that fits who lives there."""
    sets = next(sets for least, *sets in reversed(programs or PROGRAMS) if area >= least)
    return CHOOSER[0](sets, rng) if CHOOSER else rng.choice(sets)


def cut_apart(box, names, rect, rng, walls, out):
    """Divides a rectangle over rooms, by one wall right through it, and so on. Gives whether it could."""
    x0, x1, y0, y1 = rect
    if len(names) == 1:
        out[names[0]] = Room(names[0], x0, x1, y0, y1)
        return True
    names = list(names)
    rng.shuffle(names)
    count = rng.randint(1, len(names) - 1) if len(names) > 2 else 1
    groups = names[:count], names[count:]
    wide, deep = x1 - x0, y1 - y0
    along = 'y' if rng.random() < wide ** 2 / (wide ** 2 + deep ** 2) else 'x'          # the way the wall goes: mostly across the longer side
    low, high = (x0, x1) if along == 'y' else (y0, y1)
    shares = [sum(KINDS[name].share for name in group) for group in groups]
    if groups[0] == ['hall'] or groups[1] == ['hall']:
        width = rng.uniform(*box.hall_width)
        at = low + width + THICK / 2 if groups[0] == ['hall'] else high - width - THICK / 2
    else:
        at = low + (high - low) * shares[0] / sum(shares) * rng.uniform(0.8, 1.25)
    if box.lines and (wanted := [line for way, line in box.lines if way == along and low + 1.2 < line < high - 1.2]) and rng.random() < 0.4:
        at = rng.choice(wanted)
    at = clear_of_openings(box, along, at, rect)
    if at is None or not low + 1.2 < at < high - 1.2:
        return False
    walls.append((along, *((y0, y1) if along == 'y' else (x0, x1)), at))
    first = (x0, at - THICK / 2, y0, y1) if along == 'y' else (x0, x1, y0, at - THICK / 2)
    second = (at + THICK / 2, x1, y0, y1) if along == 'y' else (x0, x1, at + THICK / 2, y1)
    return cut_apart(box, groups[0], first, rng, walls, out) and cut_apart(box, groups[1], second, rng, walls, out)


def clear_of_openings(box, along, at, rect):
    """The nearest place for a wall where it does not end in a window or an outer door."""
    x0, x1, y0, y1 = rect
    ends = [side for side, reaches in ((('south', y0 == box.y0), ('north', y1 == box.y1)) if along == 'y' else (('west', x0 == box.x0), ('east', x1 == box.x1)))
            if reaches]
    taken = [(o.start - OFF_WINDOW - THICK / 2, o.end + OFF_WINDOW + THICK / 2) for o in (*box.windows, *box.doors, *box.gates) if o.side in ends]
    for _ in range(4):
        hit = next((t for t in taken if t[0] < at < t[1]), None)
        if hit is None:
            return at
        at = hit[0] - 1e-3 if at - hit[0] < hit[1] - at else hit[1] + 1e-3
    return None


def shared(a, b):
    """(side of a that b is on, start, end) of the wall between two rooms, or None."""
    for side, apart, low, high in (('east', b.x0 - a.x1, max(a.y0, b.y0), min(a.y1, b.y1)), ('west', a.x0 - b.x1, max(a.y0, b.y0), min(a.y1, b.y1)),
                                   ('north', b.y0 - a.y1, max(a.x0, b.x0), min(a.x1, b.x1)), ('south', a.y0 - b.y1, max(a.x0, b.x0), min(a.x1, b.x1))):
        if abs(apart - THICK) < 0.01 and high - low >= DOOR + 2 * BESIDE_DOOR:
            return side, low, high
    return None


OPPOSITE = {'west': 'east', 'east': 'west', 'north': 'south', 'south': 'north'}


def link(rooms, entry):
    """([(room, the one further in)], cost): how one gets everywhere, the cheapest way first."""
    reached, links, cost = [entry], [], 0
    while len(reached) < len(rooms):
        best = None
        for name in reached:
            if KINDS[name].ends:
                continue
            for other in rooms:
                price = LINKS.get((name, other), NEVER) if other not in reached else NEVER
                if price < NEVER and (best is None or price < best[0]) and shared(rooms[name], rooms[other]):
                    best = price, name, other
        if best is None:
            return links, cost + NEVER * (len(rooms) - len(reached))
        cost += best[0]
        links.append(best[1:])
        reached.append(best[2])
    return links, cost


def evaluate(box, rooms, entry=None):
    """(cost, links) of rooms where they are. entry: the room that one comes in, for a storey without outer doors."""
    total, cost = box.area, 0
    share = sum(KINDS[name].share for name in rooms)
    for name, room in rooms.items():
        kind, short, long = KINDS[name], min(room.wide, room.deep), max(room.wide, room.deep)
        if name == 'hall':
            cost += 40 * max(0, kind.across - short) + 5 * room.area / total + 2 * max(0, short - box.hall_width[1]) + 9 * max(0, short - box.hall_width[1] - 0.5) + 1.5 * max(0, long - LONG_HALL)
            continue
        cost += 25 * max(0, kind.across - short) + 6 * max(0, 1 - room.area / kind.least) + 5 * max(0, long / short - kind.longest)
        cost += 3 * math.log(room.area / (kind.share / share * total)) ** 2 + 14 * max(0, room.area / kind.most - 1)
        cost += 0 if room.windows else kind.window
    names = list(rooms)
    entries = []
    for number, door in enumerate(box.doors):
        name = next((n for n in names if door in rooms[n].doors), None)
        if name is None:
            return NEVER * 9, []
        entries.append(name)
        if getattr(door, 'side_room', False):
            cost += SIDE_ROOM.get(name, BAD_ENTRY)
            continue
        cost += (ENTRY if number == 0 and entry is None else BACK_DOOR).get(name, BAD_ENTRY)
        cost += GRAND.get(name, 0) if door.end - door.start > 1.5 else 0
    if box.gates:
        cost += 40 * sum(not any(gate in room.gates for name, room in rooms.items() if name == 'garage') for gate in box.gates)
    links, price = link(rooms, entry or entries[0])
    return cost + price, links


def openings_in(room, openings, box):
    return [o for o in openings if abs(room.wall(o.side) - getattr(box, {'west': 'x0', 'east': 'x1', 'south': 'y0', 'north': 'y1'}[o.side])) < 1e-6
            and room.along(o.side)[0] - 0.01 <= o.start and o.end <= room.along(o.side)[1] + 0.01]


def tree_of(names, rng):
    """How a floor is divided, at random: a name, or [the way of the wall, where in its range it is, one side, the other side]."""
    if len(names) == 1:
        return names[0]
    names = list(names)
    rng.shuffle(names)
    count = rng.randint(1, len(names) - 1)
    return [rng.choice('xy'), rng.random(), tree_of(names[:count], rng), tree_of(names[count:], rng)]


def names_in(tree):
    return [tree] if isinstance(tree, str) else names_in(tree[2]) + names_in(tree[3])


def cut_as(box, tree, rect, walls, out):
    """As cut_apart, but the way a tree says."""
    x0, x1, y0, y1 = rect
    if isinstance(tree, str):
        out[tree] = Room(tree, x0, x1, y0, y1)
        return True
    along, where, *sides = tree
    low, high = (x0, x1) if along == 'y' else (y0, y1)
    if 'hall' in sides:
        width = box.hall_width[0] + where * (box.hall_width[1] - box.hall_width[0])
        at = low + width + THICK / 2 if sides[0] == 'hall' else high - width - THICK / 2
    else:
        shares = [sum(KINDS[name].share for name in names_in(side)) for side in sides]
        at = low + (high - low) * shares[0] / sum(shares) * (0.7 + 0.7 * where)
    at = clear_of_openings(box, along, at, rect)
    if at is None or not low + 1.2 < at < high - 1.2:
        return False
    walls.append((along, *((y0, y1) if along == 'y' else (x0, x1)), at))
    first = (x0, at - THICK / 2, y0, y1) if along == 'y' else (x0, x1, y0, at - THICK / 2)
    second = (at + THICK / 2, x1, y0, y1) if along == 'y' else (x0, x1, at + THICK / 2, y1)
    return cut_as(box, sides[0], first, walls, out) and cut_as(box, sides[1], second, walls, out)


def changed(tree, rng):
    """The tree with one thing about it different: a wall moved or turned, two rooms or two sides in each other's place, or a room put elsewhere."""
    tree = copy.deepcopy(tree)
    nodes, todo = [], [tree]
    while todo:
        node = todo.pop()
        nodes.append(node)
        todo += [side for side in node[2:] if not isinstance(side, str)]
    leaves = [(node, k) for node in nodes for k in (2, 3) if isinstance(node[k], str)]
    how, node = rng.random(), rng.choice(nodes)
    if how < 0.35:
        node[1] = min(1.0, max(0.0, node[1] + rng.gauss(0, 0.25)))
    elif how < 0.5:
        node[0] = 'y' if node[0] == 'x' else 'x'
    elif how < 0.6:
        node[2], node[3] = node[3], node[2]
    elif how < 0.8 or len(leaves) < 4:
        (a, i), (b, k) = rng.sample(leaves, 2)
        a[i], b[k] = b[k], a[i]
    else:
        node, k = rng.choice(leaves)
        name, rest = node[k], node[5 - k]
        if isinstance(rest, str):
            return changed(tree, rng)
        node[:] = rest                                   # its neighbour gets its floor
        spots, todo = [], [tree]
        while todo:
            one = todo.pop()
            spots += [(one, 2), (one, 3)]
            todo += [side for side in one[2:] if not isinstance(side, str)]
        at, k = rng.choice(spots)
        at[k] = [rng.choice('xy'), rng.random(), *((name, at[k]) if rng.random() < 0.5 else (at[k], name))]
    return tree


def worked_on(box, names, rng, judged, best, starts, steps):
    """A better plan than the best one that chance gave, for a home of so many rooms that chance seldom gives a good one: from a division at random, one
    change after another is kept when it is no worse, or, at first, not much worse. judged: gives (cost, links) of rooms, or None."""
    def tried(tree):
        walls, rooms = [], {}
        if not cut_as(box, tree, (box.x0, box.x1, box.y0, box.y1), walls, rooms):
            return None
        found = judged(rooms)
        return found and (found[0], rooms, walls, found[1])
    for _ in range(starts):
        tree = now = None
        for _ in range(300):
            one = tree_of(names, rng)
            made = tried(one)
            if made and (now is None or made[0] < now[0]):
                tree, now = one, made
        if now is None:
            continue
        for step in range(steps):
            one = changed(tree, rng)
            made = tried(one)
            if made is None:
                continue
            warmth = WARM * (COLD / WARM) ** (step / steps)
            if made[0] <= now[0] or rng.random() < math.exp((now[0] - made[0]) / warmth):
                tree, now = one, made
                if best is None or now[0] < best[0]:
                    best = now
    return best


WORKING = [True]                                         # empty: only what chance gives, which is much faster


def best_plan(box, rng, names=None, tries=TRIES, entry=None, fits=None, shut=None, work=WORK):
    """work: how much to do on a plan that chance did not make good enough. entry: as for evaluate. fits: gives what rooms cost besides, None when they will not do. shut: gives {room: [(side, start, end)]}, where no door can be."""
    names, best = names or (program(box.area - GARAGE, rng) + ('garage',) if box.gates and box.area > 2 * GARAGE else program(box.area, rng)), None

    def judged(rooms):
        for room in rooms.values():
            room.doors, room.windows, room.gates = (openings_in(room, some, box) for some in (box.doors, box.windows, box.gates))
        more = fits(rooms) if fits else 0
        if more is None:
            return None
        cost, links = evaluate(box, rooms, entry)
        return cost + more, links
    for _ in range(tries if len(names) > 1 else 1):
        walls, rooms = [], {}
        if not cut_apart(box, names, (box.x0, box.x1, box.y0, box.y1), rng, walls, rooms):
            continue
        found = judged(rooms)
        if found and (best is None or found[0] < best[0]):
            best = found[0], rooms, walls, found[1]
    if WORKING and len(names) > 3 and (best is None or best[0] > ROUGH):
        best = worked_on(box, names, rng, judged, best, *work)
    if best is None or best[0] >= NEVER:
        return None
    return best if shut is KEEP else doors_in(box, best, rng, shut(best[1]) if shut else {})


def doors_in(box, cut, rng, shut):
    """The plan of rooms that are cut apart, with doors in their walls. None when there is only room for one where none can be."""
    cost, rooms, walls, links = cut
    doorways = {}
    for name, other in links:
        side, start, end = shared(rooms[name], rooms[other])
        middle = place_door(rooms, name, other, side, start, end, shut)
        if middle is None:
            return None
        opening = Opening(side, middle - DOOR / 2, middle + DOOR / 2)
        rooms[name].doors.append(opening)
        rooms[other].doors.append(Opening(OPPOSITE[side], opening.start, opening.end))
        at = rooms[name].wall(side) + (THICK / 2 if side in ('east', 'north') else -THICK / 2)
        doorways.setdefault(('y' if side in ('east', 'west') else 'x', round(at, 4)), []).append(middle)
    out = []
    for along, start, end, at in walls:
        out.append((along, start, end, at, sorted(m for m in doorways.get((along, round(at, 4)), ()) if start < m < end)))
    return Plan(rooms, out, cost, links)


def place_door(rooms, name, other, side, start, end, shut):
    """Near a corner, so that the walls stay whole, and away from other doors."""
    low, high = start + BESIDE_DOOR + DOOR / 2, end - BESIDE_DOOR - DOOR / 2
    places = [low, high, (low + high) / 2, *(low + (high - low) * i / 8 for i in range(1, 8))]

    def price(middle):
        out = 0.4 * min(middle - low, high - middle)
        for room, face in ((rooms[name], side), (rooms[other], OPPOSITE[side])):
            for door in room.doors:
                x, y = spot(room, door.side, door.middle)
                a, b = spot(room, face, middle)
                out += 6 * max(0, 1.5 - math.hypot(x - a, y - b))
        return out
    taken = [part[1:] for room, face in ((name, side), (other, OPPOSITE[side])) for part in shut.get(room, ()) if part[0] == face]
    if taken:
        places += [low + (high - low) * i / 24 for i in range(1, 24)]
        places = [middle for middle in places if not any(a - 0.05 < middle + DOOR / 2 and middle - DOOR / 2 < b + 0.05 for a, b in taken)]
    return min(places, key=price, default=None)


def spot(room, side, along):
    return (room.wall(side), along) if side in ('west', 'east') else (along, room.wall(side))


def drawing(box, plan, step=0.33):
    """The plan as text, to look at."""
    rows = []
    y = box.y1 - step / 2
    while y > box.y0:
        row, x = '', box.x0 + step / 4
        while x < box.x1:
            name = next((n for n, r in plan.rooms.items() if r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1), None)
            door = any(abs((x if along == 'x' else y) - m) < DOOR / 2 and abs((y if along == 'x' else x) - at) < THICK for along, _, _, at, ms in plan.walls for m in ms)
            row += ' ' if door else '#' if name is None else {'bath': 't', 'bath2': 'u', 'bed': 'b', 'bed2': 'c', 'bed3': 'd', 'hall': '.'}.get(name, name[0])
            x += step / 2
        rows.append(row)
        y -= step
    return '\n'.join(rows)


# What a mansion has more of than any other home; each is as the room that it is called after here.
AS = {'bed4': 'bed2', 'bed5': 'bed3', 'bath3': 'bath2', 'bath4': 'bath2', 'closet2': 'closet', 'den2': 'den', 'den3': 'den', 'den4': 'den', 'study2': 'study'}


def like(name):
    return AS.get(name, name)


def known(table):
    """The table with what it has for these rooms too."""
    table.update({one: table[other] for one, other in AS.items() if other in table and one not in table})
    return table


for _table in (KINDS, BACK_DOOR, SIDE_ROOM):
    known(_table)
_names = lambda name: [name, *(one for one, other in AS.items() if other == name)]  # noqa: E731
LINKS.update({(one, other): price for (a, b), price in list(LINKS.items()) for one in _names(a) for other in _names(b) if (one, other) not in LINKS})
