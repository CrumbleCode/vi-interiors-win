"""Checks that a door can swing in the doorway cut into a stock building, and that nothing solid is left in the rooms.
usage: test_doorway_panels.py INTERIOR.json MEMBERS.tsv CHECKER        CHECKER: tools/doorcheck.c, compiled

Every collision file there is taken, also one in which nothing moves, with the pieces moved as the loader mod moves them. Then
the checker puts each door's leaf at angles from wide open inwards to wide open outwards: no triangle of the building may cut it.
Nor may any be in a room.
"""
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

import build_room_pack as room_pack
import doorway_panels
import loader_data
import rpf9_bounds as bounds
import rpf9_fs
from test_interior_pack import check

SLIDES = re.compile('_sliding_')
RIGHT_HAND = re.compile('_r$')                                                       # its leaf runs the other way from the hinge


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


def write_input(path, layout, stock, ours):
    """What tools/doorcheck.c reads: everything from the interior's origin and along its axes."""
    def here(corners):
        return room_pack.in_layout(layout, corners.reshape(-1, 3)) - layout['origin']
    doors = [[*np.subtract(item['position'], layout['origin']), *item['rotation'], -1 if RIGHT_HAND.search(item['model']) else 1]
             for item in layout['items'] if item.get('door') and not SLIDES.search(item['model'])]
    rooms = [[*np.subtract(room['low'], layout['origin']), *np.subtract(room['high'], layout['origin'])] for room in room_pack.spaces(layout)]
    with open(path, 'wb') as out:
        np.array([len(stock), len(ours), len(doors), len(rooms)], '<i4').tofile(out)
        for part in (here(stock), here(ours), doors, rooms):
            np.array(part, '<f8').tofile(out)


def main(layout_path, members_path, checker):
    layout, browser = room_pack.read_room_layout(layout_path), rpf9_fs.Browser()
    folder, stock, ours, moved = loader_data.building_archive(layout, members_path), [], [], 0
    for _, resource in loader_data.collision_files(browser, layout, folder):
        panels = doorway_panels.panels(layout, resource)
        moved += len(panels)
        stock.append(triangles_of(resource, []))
        ours.append(triangles_of(resource, panels))
    ok = check('the old doorway is in the collision', moved > 0, '%d files' % len(stock))
    with tempfile.TemporaryDirectory() as made:
        path = os.path.join(made, 'input')
        write_input(path, layout, np.concatenate(stock), np.concatenate(ours))
        sys.stdout.flush()
        ok &= subprocess.run([checker, path]).returncode == 0
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
