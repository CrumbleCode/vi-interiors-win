"""Tell what a new interior needs to know of a stock building: its place, its turn, its fake doors and the space inside.

usage: survey_building.py MODEL PLACEMENTS.tsv MEMBERS.tsv [X Y]       X Y: near which one, if the map has several

Printed for each door, in the coordinates of an interior file whose origin is on the floor behind it: the boxes for
"cutout" and "doorway", the opening, and how far the way is clear inside.
"""
import json
import math
import subprocess
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_interior_pack as pack
import build_layout_pack as layout_pack
import build_room_pack as room_pack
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
ABOVE_FRAME = 0.08                                       # metres the doorway's box reaches over the leaf
ASIDE = 1.6                                              # metres the old doorway's pieces move along the wall
REACH = 30.0
EYE = 1.2


def placement_of(model, path, near):
    """Where the building stands. The map lists millions of things, so grep looks for it."""
    found = subprocess.run(['grep', '-P', '^%s\t' % model, path], capture_output=True, text=True).stdout.splitlines()
    places = [[float(v) for v in line.split('\t')[2:11]] for line in found]
    if not places:
        raise ValueError('%s is not on the map' % model)
    if near is None and len(places) > 1:
        raise ValueError('the map has %d of it: say near which, X Y' % len(places))
    place = min(places, key=lambda p: math.dist(p[:2], near)) if near else places[0]
    if abs(abs(place[6]) - 1) > 1e-3 or place[7:] != [1, 1]:
        raise ValueError('it is placed turned or scaled, which a cutout cannot be yet')
    return place[:3]


def heading_of(triangles):
    """The turn of most of the wall area, in degrees from -45 to 45."""
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    areas = np.linalg.norm(normals, axis=1)
    walls = (areas > 1e-6) & (np.abs(normals[:, 2]) < STEEP * areas)
    turned = np.degrees(np.arctan2(normals[walls, 1], normals[walls, 0])) % 90
    # Four times the angle makes the four sides of a building one direction; its mean needs no bins.
    mean = (np.exp(4j * np.radians(turned)) * areas[walls]).sum()
    guess = np.degrees(np.angle(mean)) / 4
    close = np.abs((turned - guess + 45) % 90 - 45) < 2
    exact = guess + np.average((turned[close] - guess + 45) % 90 - 45, weights=areas[walls][close])
    return (exact + 45) % 90 - 45


def solid_pieces(browser, archive, low, high):
    """The corners of every box of collision in the archive's files round the building, in the world."""
    table = pack.stock_table(browser, archive)
    for row in loader_data.rows_reaching(table, loader_data.COLLISION_VERSION, room_collision.BOX_COLUMN, 0, low, high):
        resource = rpf9_model.Resource(pack.row_content(browser, archive, table, row), table.location(row).system_size)
        for at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
            geometry = bounds.read_bound(resource, at)
            for box in geometry.boxes:
                yield (np.c_[bounds.box_corners(geometry.vertices[box]), np.ones(8)] @ transform)[:, :3]


def doors_of(browser, archive, layout, low, high):
    """[(middle, size)] of what is the size of a door leaf and upright, in the layout's axes, each once."""
    doors = []
    for corners in solid_pieces(browser, archive, low, high):
        if (corners < low).any() or (corners > high).any():
            continue
        own = doorway_panels.in_layout(layout, corners)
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


class Building:
    """A stock building where it stands, with its triangles in the world."""

    def __init__(self, browser, model, placements_path, members_path, near=None):
        self.model, self.place = model, placement_of(model, placements_path, near)
        path = layout_pack.read_members(members_path, {(model, layout_pack.MODEL_VERSION)}).popitem()[1]
        self.archive = path.rpartition('/')[0]
        content, system_size = pack.read_content(browser, path)
        meshes = [m for lod, _, _, m in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)) if lod == 0]
        self.triangles = np.concatenate([np.asarray(m.positions)[:, :3][np.asarray(m.triangles)] for m in meshes]) + self.place
        self.low, self.high = self.triangles.min(axis=(0, 1)), self.triangles.max(axis=(0, 1))
        self.heading = round(heading_of(self.triangles), 4)
        self.layout = {'origin': [float(v) for v in (self.low + self.high) / 2], 'heading': self.heading}

    def clear_ways(self, start, inward, along):
        """{way: metres} from a point in the building's axes."""
        ways = {'in': inward, 'to one side': along, 'to the other': -along, 'up': np.array([0, 0, 1.0])}
        still = {**self.layout, 'origin': [0, 0, 0]}
        at = np.array(room_pack.turned(self.layout, start))
        return {name: clear_way(self.triangles, at, np.array(room_pack.turned(still, way))) for name, way in ways.items()}


def start_of_interior(building, at, size):
    """(what an interior file needs to know of a door, how far the way is clear behind it)"""
    axis = int(size[1] > size[0])                        # along the wall: 0 when it runs east and west
    through, along = 1 - axis, np.eye(3)[axis]
    inward = np.zeros(3)
    inward[through] = 1 if at[through] < building.layout['origin'][through] else -1
    side = {(1, 1): 'south', (1, -1): 'north', (0, 1): 'west', (0, -1): 'east'}[through, int(inward[through])]
    sill, half = at - [0, 0, size[2] / 2], size / 2
    new = {'origin': rounded(room_pack.turned(building.layout, sill + inward * BEHIND)), 'heading': building.heading}
    own = doorway_panels.in_layout(new, np.array([room_pack.turned(building.layout, at)]))[0]

    def round_leaf(wider, above):
        grown = np.array([wider, wider, ROUND_LEAF])
        grown[through] = DEEP
        return box(own - half - grown, own + half + [grown[0], grown[1], above])

    low, high = own - half, own + half
    low[through] = high[through] = own[through]
    start = {**new, 'openings': [{'room': 0, 'side': side, **box(low, high)}],
             'cutout': {'model': building.model, 'position': rounded(building.place), 'boxes': [round_leaf(ROUND_LEAF, ROUND_LEAF)]},
             'doorway': {**round_leaf(ROUND_FRAME, ABOVE_FRAME), 'aside': rounded(-ASIDE * along)}}
    return start, building.clear_ways(sill + inward + [0, 0, EYE], inward, along)


def main(model, placements_path, members_path, *near):
    browser = rpf9_fs.Browser()
    building = Building(browser, model, placements_path, members_path, [float(v) for v in near] or None)
    print('%s stands at %s, turned %.2f degrees, %s metres' % (
        model, rounded(building.place), building.heading, ' x '.join('%.1f' % v for v in building.high - building.low)))
    doors = doors_of(browser, building.archive, building.layout, building.low, building.high)
    if not doors:
        print('no fake door found in its collision')
    for number, (at, size) in enumerate(doors, 1):
        start, clear = start_of_interior(building, at, size)
        print('\ndoor %d, on the %s side, %.2f x %.2f metres; clear inside, from 1 m in: %s' % (
            number, start['openings'][0]['side'], max(size[:2]), size[2],
            ', '.join('%s %s' % (way, 'open' if metres >= REACH else '%.1f m' % metres) for way, metres in clear.items())))
        print(json.dumps(start, indent=1))


if __name__ == '__main__':
    if len(sys.argv) not in (4, 6):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
