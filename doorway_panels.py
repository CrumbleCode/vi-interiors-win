"""List what a stock building's collision has in a doorway, for the loader mod to move out of the way.

A piece belongs to the old doorway when it lies whole in the layout's "doorway" box: the fake door, its handle, frame
and threshold. The walls round it reach further and stay. The pieces move sideways into the wall, by the layout's
"aside", in the building's own axes.

usage: doorway_panels.py LAYOUT.json FOLDER NAME...       prints the PANELS entries of loader-mod/src/doorway.rs
       FOLDER: the stock archive with the collision files; NAME: their 64-bit names as mapdump writes them
"""
import struct
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import rpf9_bounds as bounds
import rpf9_fs
import rpf9_model

INDEX_MASK, KIND_MASK = 0x7FFF, 7
CORNERS_OF = {0: (2, 3, 4), 1: (0,), 2: (0, 4), 3: (2, 3, 4, 5), 4: (0, 4)}     # 16-bit words of a piece, by its kind
STEP_LIMIT = 32767
LINE = 124


def in_layout(layout, points):
    """World points in the layout's own coordinates."""
    turn = np.array([room_pack.turned({**layout, 'origin': [0, 0, 0]}, axis) for axis in np.eye(3)])
    return (points - layout['origin']) @ turn.T + layout['origin']


def moved_corners(layout, resource, at, transform):
    """(offset of the corner list, shift in steps, {corner: its stored place}) for one geometry, or None."""
    data = resource.data
    count, pieces = struct.unpack_from('<2I', data, at + bounds.VERTEX_COUNT_AT)
    if not pieces:
        return None
    corners_at, pieces_at = resource.deref(at + bounds.VERTICES_AT), resource.deref(at + bounds.PRIMITIVES_AT)
    scale, offset = (np.array(struct.unpack_from('<3f', data, at + field)) for field in (bounds.SCALE_AT, bounds.OFFSET_AT))
    stored = np.frombuffer(data, '<i2', 3 * count, corners_at).reshape(-1, 3)
    world = np.c_[stored * scale + offset, np.ones(count)] @ transform
    places = in_layout(layout, world[:, :3])
    words = np.frombuffer(data, '<u2', 8 * pieces, pieces_at).reshape(-1, 8)
    owned = [words[i, list(CORNERS_OF[words[i, 1] >> 8 & KIND_MASK])] & INDEX_MASK for i in range(pieces)]
    low, high = layout['doorway']['low'], layout['doorway']['high']
    inside = ((places >= low) & (places <= high)).all(axis=1)
    moving = {i for i in range(pieces) if inside[owned[i]].all()}
    if not moving:
        return None
    corners = {int(c) for i in moving for c in owned[i]}
    if any(corners & {int(c) for c in owned[i]} for i in range(pieces) if i not in moving):
        raise ValueError('a piece of the wall shares a corner with one of the doorway')
    way = np.array(layout_pack.rotated(room_pack.rotation_of(layout), layout['doorway']['aside']))
    shift = np.round(way @ np.linalg.inv(transform[:3, :3]) / scale).astype(int)
    if np.abs(stored[sorted(corners)] + shift).max() > STEP_LIMIT:
        raise ValueError('the pieces do not fit in the file at their new place')
    return corners_at, shift.tolist(), {c: stored[c].tolist() for c in sorted(corners)}


def geometries(resource, at, transform):
    if resource.data[at + bounds.TYPE_AT] == bounds.GEOMETRY:
        yield at, transform
    if resource.data[at + bounds.TYPE_AT] != bounds.COMPOSITE:
        return
    children, transforms = resource.deref(at + bounds.CHILDREN_AT), resource.deref(at + bounds.TRANSFORMS_AT)
    for i in range(resource.u16(at + bounds.CHILD_COUNT_AT)):
        child = resource.deref(children + 8 * i)
        if child is None:
            continue
        own = np.frombuffer(resource.data, '<f4', 16, transforms + 64 * i).reshape(4, 4).astype(np.float64)
        own[:, 3] = 0, 0, 0, 1
        yield from geometries(resource, child, own @ transform)


def panels(browser, layout, folder, name):
    node = browser.resolve('%s/#%s' % (folder, name))
    resource = rpf9_model.Resource(node.archive.read(node.entry), node.entry.system_size)
    found = (moved_corners(layout, resource, at, transform) for at, transform in geometries(resource, 0, np.eye(4)))
    return [panel for panel in found if panel]


def as_rust(name, corners_at, shift, corners):
    lines = ['           ']
    for corner, place in corners.items():
        entry = ' (%d, %s),' % (corner, place)
        if len(lines[-1]) + len(entry) > LINE:
            lines.append('           ')
        lines[-1] += entry
    return '    Panel {\n        file: u64::from_le_bytes([%s]),\n        corners_at: %d,\n        shift: %s,\n        corners: &[\n%s\n        ],\n    },' % (
        ', '.join('0x%02X' % b for b in bytes.fromhex(name)), corners_at, shift, '\n'.join(lines))


def main(layout_path, folder, *names):
    layout, browser = room_pack.read_room_layout(layout_path), rpf9_fs.Browser()
    for name in names:
        for panel in panels(browser, layout, folder, name):
            print(as_rust(name, *panel))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
