"""Checks that a door can swing in the doorway cut into a stock building, and that nothing solid is left in the rooms.
usage: test_doorway_panels.py INTERIOR.json MEMBERS.tsv

Each collision file is taken with the pieces moved as the loader mod moves them. Then the door leaf is put at angles from
wide open inwards to wide open outwards, and no triangle of the building may cut it. Nor may any be in a room.
"""
import re
import sys

import numpy as np

import build_layout_pack as layout_pack
import build_room_pack as room_pack
import doorway_panels
import fit_check
import loader_data
import rpf9_bounds as bounds
import rpf9_fs
import rpf9_model
from rooms import upright
from test_interior_pack import check

LEAF_LOW, LEAF_HIGH = np.array([0.0, -0.02, 0.0]), np.array([1.10, 0.02, 2.20])       # metres from the hinge; its panel
HINGE_ROOM = 0.10                                                                   # metres by the hinge left out: it sits in the frame
ANGLES = range(-80, 81, 10)                                                         # degrees
INTO_ROOM = doorway_panels.REACH + 0.02                                              # metres its outer walls may reach in
MOST_LEFT = 0.01                                                                    # square metres
MOST_NAMED = 4
SAMPLES = 23                                                                        # points along each side of the leaf


def triangles_of(resource, moved):
    """Every collision triangle, in the world, with the doorway's pieces at their new places."""
    parts = []
    for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
        geometry = bounds.read_bound(resource, at)
        for where, shift, corners in moved:
            if where == part:
                scale, offset = (np.frombuffer(resource.data, '<f4', 3, at + field) for field in (bounds.SCALE_AT, bounds.OFFSET_AT))
                places = np.array(list(corners.values())) + shift
                geometry.vertices[list(corners)] = places.astype('<i2') * scale.astype(float) + offset     # 16 bits wrap, as in the mod
        vertices, triangles = bounds.geometry_mesh(geometry)
        parts.append((np.c_[vertices, np.ones(len(vertices))] @ transform)[:, :3][triangles])
    return np.concatenate(parts)


def crossed(triangles, starts, ends):
    """How many of the lines go through a triangle."""
    a, e1, e2 = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    count = 0
    for start, end in zip(starts, ends):
        way = end - start
        p = np.cross(way, e2)
        size = (e1 * p).sum(axis=1)
        flat = np.abs(size) < 1e-12
        size[flat] = 1
        s = start - a
        q = np.cross(s, e1)
        u, v, t = (s * p).sum(axis=1) / size, q @ way / size, (e2 * q).sum(axis=1) / size
        count += bool((~flat & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).any())
    return count


def area_in(triangles, low, high):
    """Square metres of the triangles inside a box."""
    near = ((triangles.max(axis=1) > low) & (triangles.min(axis=1) < high)).all(axis=1)
    points, shares = fit_check.sampled(triangles[near])
    return float(shares[((points > low) & (points < high)).all(axis=1)].sum())


def leaf_lines():
    """Lines over the leaf's faces, up and across, from the hinge."""
    across, up = np.linspace(HINGE_ROOM, LEAF_HIGH[0], SAMPLES), np.linspace(LEAF_LOW[2], LEAF_HIGH[2], SAMPLES)
    lines = []
    for y in (LEAF_LOW[1], LEAF_HIGH[1]):
        lines += [([x, y, up[0]], [x, y, up[-1]]) for x in across] + [([across[0], y, z], [across[-1], y, z]) for z in up]
    return np.array(lines)


RIGHT_HAND = re.compile('_r$')                                                       # its leaf runs the other way from the hinge


def cuts_of(door, triangles):
    """{angle: how many lines over the door's leaf a triangle cuts there}, where any does."""
    middle, cuts = np.array(door['position']), {}
    near = triangles[(np.abs(triangles.mean(axis=1) - middle) < 30).all(axis=1)]
    for degrees in ANGLES:
        swing = upright(degrees)
        lines = [[np.add(middle, layout_pack.rotated(door['rotation'], layout_pack.rotated(swing, point))) for point in line]
                 for line in leaf_lines() * ((-1, 1, 1) if RIGHT_HAND.search(door['model']) else (1, 1, 1))]
        hits = crossed(near, *np.moveaxis(np.array(lines), 1, 0))
        if hits:
            cuts[degrees] = hits
    return cuts


def in_the_way(layout, door, triangles):
    """Where the triangles are that a door's leaf cuts, from the interior's origin."""
    found = set()
    for triangle in triangles[(np.abs(triangles.mean(axis=1) - door['position']) < 5).all(axis=1)]:
        if cuts_of(door, triangle[None]):
            own = room_pack.in_layout(layout, triangle) - layout['origin']
            found.add('%s to %s' % (own.min(axis=0).round(2).tolist(), own.max(axis=0).round(2).tolist()))
    return sorted(found)[:MOST_NAMED]


def main(layout_path, members_path):
    layout, browser, ok = room_pack.read_room_layout(layout_path), rpf9_fs.Browser(), True
    folder = loader_data.building_archive(layout, members_path)
    names = sorted({panel['file'] for panel in loader_data.collision_panels(browser, layout, folder)})
    ok &= check('the old doorway is in the collision', bool(names))
    room = layout['rooms'][0]
    low, high = np.add(room['low'], INTO_ROOM), np.subtract(room['high'], INTO_ROOM)
    doors = [room_pack.turned_item(layout, item) for item in layout['items'] if item.get('door')]
    for name in names:
        node = browser.resolve('%s/#%s' % (folder, name))
        resource = rpf9_model.Resource(node.archive.read(node.entry), node.entry.system_size)
        stock, ours = triangles_of(resource, []), triangles_of(resource, doorway_panels.panels(layout, resource))
        for number, door in enumerate(doors, 1):
            before, after = cuts_of(door, stock), cuts_of(door, ours)
            ok &= check('%s: nothing cuts door %d at any angle' % (name, number), not after, 'stock: %s; ours: %s' % (before, after))
            for place in in_the_way(layout, door, ours) if after else ():
                print('        in its way: %s. If it is of the old doorway, make the box in "doorways" hold it whole' % place)
        before, after = (area_in(room_pack.in_layout(layout, corners.reshape(-1, 3)).reshape(-1, 3, 3), low, high) for corners in (stock, ours))
        ok &= check('%s: nothing solid of the building is in the rooms' % name, after < MOST_LEFT,
                    'square metres, stock: %.1f; ours: %.1f' % (before, after))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
