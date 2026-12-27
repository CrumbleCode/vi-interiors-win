"""Tell what a new interior needs to know of a stock building: its place, its turn, its fake doors and
windows, and the space inside.

usage: survey_building.py MODEL [X Y]        X Y: near which one, if the map has several; needs VI_MAPDUMP

Printed for each door, in the coordinates of an interior file whose origin is on the floor behind it: the boxes for
"cutout" and "doorways", the opening, and how far the way is clear inside. Then its windows: only those with a room painted
behind the glass can be seen through.
"""
import json
import math
import os
import re
import subprocess
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_interior_pack as pack
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import building_cut
import doorway_panels
import loader_data
import room_collision
import rpf9_bounds as bounds
import rpf9_fs
import rpf9_model

LEAF_WIDTH, LEAF_HEIGHT, LEAF_DEPTH = (0.8, 1.4), (1.9, 2.5), 0.2          # metres a fake door measures
STEEP = 0.05                                             # a wall's normal has no more than this upwards
BEHIND = 3.0                                             # metres from the door to the origin
ROUND_LEAF, ROUND_FRAME, DEEP = 0.03, 0.22, 0.25          # metres the boxes reach round a door leaf, across and through
ABOVE_FRAME = 0.20                                       # metres the doorway's box reaches over the leaf
HUNG_DOOR = 1.10                                         # metres: how wide the door is that start_interior.py hangs
ASIDE = 1.6                                              # metres the old doorway's pieces move along the wall
REACH = 30.0
THRESHOLD_DEEP = 0.07                                    # metres further down that an old threshold can reach
LOOKS = 24                                               # directions looked in to tell inside from outside
EYE = 1.2
UNTURNED = 1e-6
WINDOW_SIZE = (0.35, 5.0)                                # metres, both ways
PANES_APART, PANE_FACES = 0.12, 0.95                     # metres between panes of one window; how squarely they face out
OWN_DOOR = re.compile(r'(prop|prefab|mint)_.*door_')     # a real door the game hangs there
OWN_DOOR_REACH = 1.9                                     # metres from its foot to the middle of the doorway


def placement_of(model, path, near):
    """Where the building stands, as a cutout has it. The map lists millions of things, so grep looks for it."""
    found = subprocess.run(['grep', '-P', '^%s\t' % model, path], capture_output=True, text=True).stdout.splitlines()
    places = [[float(v) for v in line.split('\t')[2:11]] for line in found]
    if not places:
        raise ValueError('%s is not on the map' % model)
    if near is None and len(places) > 1:
        raise ValueError('the map has %d of it: say near which, X Y' % len(places))
    return cutout_at(model, min(places, key=lambda p: math.dist(p[:2], near)) if near else places[0])


def cutout_at(model, place):
    """A building as a cutout has it, from the numbers of its line in the list: position, rotation and scale."""
    x, y, z, qx, qy, qz, qw, across, up = place
    cutout = {'model': model, 'position': rounded([x, y, z])}
    size = math.hypot(qx, qy, qz, qw)                    # the list has them rounded; a placement stores the inverse turn
    if abs(qw) / size < 1 - UNTURNED:
        cutout['rotation'] = [round(v / size, 8) + 0.0 for v in (-qx, -qy, -qz, qw)]
    if (across, up) != (1, 1):
        cutout['scale'] = [across, up]
    return cutout


def heading_of(triangles):
    """The turn of most of the wall area, in degrees from -45 to 45."""
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    areas = np.linalg.norm(normals, axis=1)
    walls = (areas > 1e-6) & (np.abs(normals[:, 2]) < STEEP * areas)
    if not walls.any():
        raise ValueError('it has no walls')
    turned = np.degrees(np.arctan2(normals[walls, 1], normals[walls, 0])) % 90
    # Four times the angle makes the four sides of a building one direction; its mean needs no bins.
    mean = (np.exp(4j * np.radians(turned)) * areas[walls]).sum()
    guess = np.degrees(np.angle(mean)) / 4
    close = np.abs((turned - guess + 45) % 90 - 45) < 2
    if not close.any():
        raise ValueError('its walls stand at no common angle')
    exact = guess + np.average((turned[close] - guess + 45) % 90 - 45, weights=areas[walls][close])
    return (exact + 45) % 90 - 45


def solid_pieces(browser, archive, low, high):
    """The corners of every box of collision in the archive's files round the building, in the world."""
    table = pack.stock_table(browser, archive)
    for row in loader_data.rows_reaching(table, loader_data.COLLISION_VERSION, room_collision.BOX_COLUMN, 0, low, high):
        resource = rpf9_model.Resource(pack.row_content(browser, archive, table, row), table.location(row).system_size)
        for _, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
            geometry = bounds.read_bound(resource, at)
            for box in geometry.boxes:
                yield (np.c_[bounds.box_corners(geometry.vertices[box]), np.ones(8)] @ transform)[:, :3]


def doors_of(browser, archive, layout, low, high):
    """[(middle, size)] of what is the size of a door leaf and upright, in the layout's axes, each once."""
    doors = []
    for corners in solid_pieces(browser, archive, low, high):
        if (corners < low).any() or (corners > high).any():
            continue
        own = room_pack.in_layout(layout, corners)
        size, middle = np.ptp(own, axis=0), (own.min(axis=0) + own.max(axis=0)) / 2
        across, depth = max(size[:2]), min(size[:2])
        if (LEAF_WIDTH[0] <= across <= LEAF_WIDTH[1] and LEAF_HEIGHT[0] <= size[2] <= LEAF_HEIGHT[1] and depth <= LEAF_DEPTH
                and all(np.linalg.norm(middle - other) > 0.5 for other, _ in doors)):
            doors.append((middle, size))
    return doors


def clear_way(triangles, start, way):
    """Metres from start to the first triangle."""
    a, e1, e2 = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    p = np.cross(way, e2)
    size = (e1 * p).sum(axis=1)
    flat = np.abs(size) < 1e-9
    size[flat] = 1
    s = start - a
    q = np.cross(s, e1)
    u, v, t = (s * p).sum(axis=1) / size, q @ way / size, (e2 * q).sum(axis=1) / size
    hits = t[~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)]
    return float(hits.min()) if len(hits) else REACH


def rounded(point):
    return [round(float(v), 4) + 0.0 for v in point]              # + 0.0 makes -0.0 a plain 0


def box(low, high):
    return {'low': rounded(low), 'high': rounded(high)}


def find_building(browser, model, lists, near=None):
    """The building on the map; lists: the folder with them; near: its x and y, if there are several."""
    path = layout_pack.read_members(lists + '/members.tsv', {(model, layout_pack.MODEL_VERSION)}).popitem()[1]
    return Building(browser, placement_of(model, lists + '/levels.placements.tsv', near), path)


class Building:
    """A stock building where it stands, with its triangles in the world."""

    def __init__(self, browser, cutout, path):
        """path: of its model in the archives."""
        self.cutout = cutout
        self.archive = path.rpartition('/')[0]
        content, system_size = pack.read_content(browser, path)
        meshes = [m for lod, _, _, m in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)) if lod == 0]
        self.triangles = np.concatenate([self.corners(m) for m in meshes])
        self.painted = [self.corners(m) for m in meshes if building_cut.is_painted_window(m)]
        self.glass = [self.corners(m) for m in meshes if building_cut.is_plain_glass(m)]
        self.low, self.high = self.triangles.min(axis=(0, 1)), self.triangles.max(axis=(0, 1))
        self.heading = round(heading_of(self.triangles), 4)
        self.layout = {'origin': [float(v) for v in (self.low + self.high) / 2], 'heading': self.heading}

    def corners(self, mesh):
        return building_cut.placed(self.cutout, np.asarray(mesh.positions)[:, :3])[np.asarray(mesh.triangles)]

    def clear_ways(self, start, inward, along):
        """{way: metres} from a point in the building's axes."""
        ways = {'in': inward, 'to one side': along, 'to the other': -along, 'up': np.array([0, 0, 1.0])}
        still = {**self.layout, 'origin': [0, 0, 0]}
        at = np.array(room_pack.turned(self.layout, start))
        return {name: clear_way(self.triangles, at, np.array(room_pack.turned(still, way))) for name, way in ways.items()}


def room_side(building, at, through):
    """1 when a door's room is towards the high end of an axis, else -1. The room is on the side where more of what is around
    is wall: a door can face a courtyard. When both are alike, it is on the side of the building's middle."""
    def enclosed(sign):
        spot = np.array(at) + np.eye(3)[through] * sign
        start = np.array(room_pack.turned(building.layout, spot))
        ways = [np.array([math.cos(turn), math.sin(turn), 0]) for turn in np.arange(LOOKS) * 2 * math.pi / LOOKS]
        return sum(clear_way(building.triangles, start, way) < REACH for way in ways)
    ahead, behind = enclosed(1), enclosed(-1)
    if ahead != behind:
        return 1 if ahead > behind else -1
    return 1 if at[through] < building.layout['origin'][through] else -1


SIDES = {(1, -1): 'south', (1, 1): 'north', (0, -1): 'west', (0, 1): 'east'}         # by axis and way out


def windows_of(building, layout):
    """The windows as openings in the layout's axes: the painted panes, those side by side as one."""
    panes = []
    for corners in building.painted:
        own = room_pack.in_layout(layout, corners.reshape(-1, 3)).reshape(-1, 3, 3)
        normals = np.cross(own[:, 1] - own[:, 0], own[:, 2] - own[:, 0])
        for triangle, normal in zip(own, normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]):
            axis = int(np.abs(normal).argmax())
            if axis < 2 and abs(normal[axis]) > PANE_FACES:
                panes.append([SIDES[axis, int(np.sign(normal[axis]))], triangle.min(axis=0), triangle.max(axis=0)])
    windows = []
    while panes:
        side, low, high = panes.pop()
        beside = next((p for p in panes if p[0] == side and (np.maximum(low, p[1]) - np.minimum(high, p[2]) < PANES_APART).all()), None)
        if beside is not None:
            beside[1], beside[2] = np.minimum(low, beside[1]), np.maximum(high, beside[2])
            continue
        axis = room_pack.WAY_OUT[side][0]
        size = np.delete(high - low, axis)
        if WINDOW_SIZE[0] <= size.min() and size.max() <= WINDOW_SIZE[1]:
            low[axis] = high[axis] = (low[axis] + high[axis]) / 2
            windows.append({'room': 0, 'side': side, **box(low, high), 'window': True})
    return sorted(windows, key=lambda w: (w['side'], w['low']))


class Door:
    """What an interior file needs to know of a fake door, given as doors_of gives it."""

    def __init__(self, building, at, size, layout=None):
        """layout: the interior's, when it has one: a further door of it."""
        self.building, axis = building, int(size[1] > size[0])     # along the wall: 0 when it runs east and west
        through, self.along = 1 - axis, np.eye(3)[axis]
        self.inward = np.zeros(3)
        self.inward[through] = room_side(building, at, through)
        self.side = SIDES[through, -int(self.inward[through])]
        self.sill, half = at - [0, 0, size[2] / 2], size / 2
        self.layout = layout or {'origin': rounded(room_pack.turned(building.layout, self.sill + self.inward * BEHIND)), 'heading': building.heading}
        own = room_pack.in_layout(self.layout, np.array([room_pack.turned(building.layout, at)]))[0]

        def round_leaf(wider, above):
            grown = np.array([wider, wider, ROUND_LEAF])
            grown[through] = DEEP
            return box(own - half - grown, own + half + [grown[0], grown[1], above])

        low, high = own - half, own + half
        low[through] = high[through] = own[through]
        self.opening = {'room': 0, 'side': self.side, **box(low, high)}
        self.cut = round_leaf(ROUND_LEAF, ROUND_LEAF)
        self.doorway = {**round_leaf(ROUND_FRAME, ABOVE_FRAME), 'aside': rounded(self.to_middle(at) * ASIDE * self.along)}
        self.doorway['low'][2] = round(self.doorway['low'][2] - THRESHOLD_DEEP, 4)

    def to_middle(self, at):
        """Which way along its wall is towards the middle of the building: the old pieces must not come out at a corner."""
        return 1 if (at - self.building.layout['origin']) @ self.along < 0 else -1

    def beside(self, places):
        """Which of these places in the world are in this doorway."""
        middle = room_pack.turned(self.layout, (np.array(self.opening['low']) + self.opening['high']) / 2)
        return np.linalg.norm(places - middle, axis=1) < OWN_DOOR_REACH

    def clear(self):
        return self.building.clear_ways(self.sill + self.inward + [0, 0, EYE], self.inward, self.along)


def start_of_interior(doors, windows=()):
    """The part of an interior file that is about the building; the first door says where the origin is."""
    return {**doors[0].layout, 'openings': [*(door.opening for door in doors), *windows],
            'cutout': {**doors[0].building.cutout, 'boxes': [door.cut for door in doors]}, 'doorways': [door.doorway for door in doors]}


def own_doors(lists):
    """([model], [position]) of every door the game itself hangs."""
    with open(lists + '/levels.placements.tsv') as lines:
        rows = [line.split('\t', 5) for line in lines if '_door_' in line and OWN_DOOR.match(line)]
    return [row[0] for row in rows], np.array([row[2:5] for row in rows], dtype=np.float64)


def main(model, *near):
    lists = os.environ['VI_MAPDUMP']
    browser = rpf9_fs.Browser()
    building = find_building(browser, model, lists, [float(v) for v in near] or None)
    print('%s stands at %s, turned %.2f degrees, %s metres' % (
        model, building.cutout['position'], building.heading, ' x '.join('%.1f' % v for v in building.high - building.low)))
    doors = [Door(building, *door) for door in doors_of(browser, building.archive, building.layout, building.low, building.high)]
    names, places = own_doors(lists)
    if not doors:
        print('no fake door found in its collision')
    for number, door in enumerate(doors, 1):
        opening, clear = door.opening, door.clear()
        size = np.subtract(opening['high'], opening['low'])
        print('\ndoor %d, on the %s side, %.2f x %.2f metres; clear inside, from 1 m in: %s' % (
            number, door.side, max(size[:2]), size[2],
            ', '.join('%s %s' % (way, 'open' if metres >= REACH else '%.1f m' % metres) for way, metres in clear.items())))
        if max(size[:2]) < HUNG_DOOR:
            print('  the door that is hung is %.2f metres wide, and would jam here' % HUNG_DOOR)
        for hung in np.nonzero(door.beside(places))[0]:
            print('  the game has a real door there, which would stay in the way: %s' % names[hung])
        print(json.dumps(start_of_interior([door]), indent=1))
    windows = windows_of(building, building.layout)
    print('\n%d windows that can be seen through%s' % (len(windows), ''.join('\n  %s side, %.1f x %.1f metres, %.1f above the foot of the building' % (
        w['side'], max(np.subtract(w['high'], w['low'])[:2]), w['high'][2] - w['low'][2], w['low'][2] - building.low[2]) for w in windows)))


if __name__ == '__main__':
    if len(sys.argv) not in (2, 4):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
