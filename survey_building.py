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
    return [round(float(v), 4) for v in point]


def box(low, high):
    return {'low': rounded(low), 'high': rounded(high)}


def main(model, placements_path, members_path, *near):
    browser = rpf9_fs.Browser()
    place = placement_of(model, placements_path, [float(v) for v in near] or None)
    path = layout_pack.read_members(members_path, {(model, layout_pack.MODEL_VERSION)}).popitem()[1]
    content, system_size = pack.read_content(browser, path)
    meshes = [m for lod, _, _, m in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)) if lod == 0]
    triangles = np.concatenate([np.asarray(m.positions)[:, :3][np.asarray(m.triangles)] for m in meshes]) + place
    heading = round(heading_of(triangles), 4)
    corners = triangles.reshape(-1, 3)
    low, high = corners.min(axis=0), corners.max(axis=0)
    print('%s stands at %s, turned %.2f degrees, %s metres' % (model, rounded(place), heading, ' x '.join('%.1f' % v for v in high - low)))
    layout = {'origin': [float(v) for v in (low + high) / 2], 'heading': heading}
    middle = np.array(layout['origin'])
    doors = doors_of(browser, path.rpartition('/')[0], layout, low, high)
    if not doors:
        print('no fake door found in its collision')
    for number, (at, size) in enumerate(doors, 1):
        axis = int(size[1] > size[0])                    # along the wall: 0 when it runs east and west
        through = 1 - axis
        inward = np.zeros(3)
        inward[through] = 1 if at[through] < middle[through] else -1
        side = {(1, 1): 'south', (1, -1): 'north', (0, 1): 'west', (0, -1): 'east'}[through, int(inward[through])]
        sill = at - [0, 0, size[2] / 2]
        new = {'origin': rounded(room_pack.turned(layout, sill + inward * BEHIND)), 'heading': heading}
        own = doorway_panels.in_layout(new, np.array([room_pack.turned(layout, at)]))[0]
        half = size / 2

        def round_leaf(wider, deeper, above):
            grown = np.full(3, wider)
            grown[through] = deeper
            return own - half - [grown[0], grown[1], ROUND_LEAF], own + half + [grown[0], grown[1], above]

        aside = np.zeros(3)
        aside[axis] = -ASIDE
        flat_low, flat_high = own - half, own + half
        flat_low[through] = flat_high[through] = own[through]
        ways = {'in': inward, 'to one side': np.eye(3)[axis], 'to the other': -np.eye(3)[axis], 'up': np.array([0, 0, 1.0])}
        start = np.array(room_pack.turned(layout, sill + inward * 1.0 + [0, 0, EYE]))
        clear = {name: clear_way(triangles, start, np.array(room_pack.turned({**layout, 'origin': [0, 0, 0]}, way))) for name, way in ways.items()}
        print('\ndoor %d, on the %s side, %.2f x %.2f metres; clear inside, from 1 m in: %s' % (
            number, side, max(size[:2]), size[2], ', '.join('%s %s' % (n, 'open' if v >= REACH else '%.1f m' % v) for n, v in clear.items())))
        print(json.dumps({**new, 'openings': [{'room': 0, 'side': side, **box(flat_low, flat_high)}],
                          'cutout': {'model': model, 'position': rounded(place), 'boxes': [box(*round_leaf(ROUND_LEAF, DEEP, ROUND_LEAF))]},
                          'doorway': {**box(*round_leaf(ROUND_FRAME, DEEP, 0.08)), 'aside': rounded(aside)}}, indent=1))


if __name__ == '__main__':
    if len(sys.argv) not in (4, 6):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
