"""Find what a stock building's collision has in a doorway and in the rooms, for the loader mod to move out of the way.

A piece belongs to the old doorway when it lies whole in the layout's "doorway" box: the fake door, its handle, frame
and threshold. The walls round it reach further and stay. The pieces move sideways into the wall, by the layout's
"aside", in the building's own axes.
"""
import struct

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import rpf9_bounds as bounds

INDEX_MASK, KIND_MASK = 0x7FFF, 7
CORNERS_OF = {0: (2, 3, 4), 1: (0,), 2: (0, 4), 3: (2, 3, 4, 5), 4: (0, 4)}     # 16-bit words of a piece, by its kind
STEP_LIMIT = 32767
REACH = 0.1                                              # metres a stock piece may reach into a room, as its outer walls do


def in_layout(layout, points):
    """World points in the layout's own coordinates."""
    turn = np.array([room_pack.turned({**layout, 'origin': [0, 0, 0]}, axis) for axis in np.eye(3)])
    return (points - layout['origin']) @ turn.T + layout['origin']


class Pieces:
    """The solid pieces of one collision geometry, by the corners they stand on."""

    def __init__(self, layout, resource, at, transform):
        data = resource.data
        self.layout, self.transform = layout, transform
        count, pieces = struct.unpack_from('<2I', data, at + bounds.VERTEX_COUNT_AT)
        self.corners_at = resource.deref(at + bounds.VERTICES_AT)
        self.scale, self.offset = (np.array(struct.unpack_from('<3f', data, at + field)) for field in (bounds.SCALE_AT, bounds.OFFSET_AT))
        self.stored = np.frombuffer(data, '<i2', 3 * count, self.corners_at).reshape(-1, 3)
        self.places = self.placed(self.stored)
        words = np.frombuffer(data, '<u2', 8 * pieces, resource.deref(at + bounds.PRIMITIVES_AT)).reshape(-1, 8) if pieces else ()
        self.owned = [piece[list(CORNERS_OF[piece[1] >> 8 & KIND_MASK])] & INDEX_MASK for piece in words]

    def placed(self, stored):
        """Where stored corners are, in the layout's coordinates."""
        world = np.c_[stored * self.scale + self.offset, np.ones(len(stored))] @ self.transform
        return in_layout(self.layout, world[:, :3])

    def box(self, piece):
        """The corners of the box round a piece. A stock box is stored as four of its corners, no two on one edge."""
        return self.places[self.owned[piece]].min(axis=0), self.places[self.owned[piece]].max(axis=0)

    def corners_of(self, moving):
        """The corners of the moving pieces, which no other piece may stand on."""
        corners = {int(c) for i in moving for c in self.owned[i]}
        if any(corners & {int(c) for c in owned} for i, owned in enumerate(self.owned) if i not in moving):
            raise ValueError('a piece of the wall shares a corner with one of the doorway or the rooms')
        return sorted(corners)

    def moved(self, corners, shift):
        """(offset of the corner list, shift in steps, {corner: its stored place})"""
        if np.abs(self.stored[corners] + shift).max() > STEP_LIMIT:
            raise ValueError('the pieces do not fit in the file at their new place')
        # As 16 bits, which wrap: the mod adds them so.
        return self.corners_at, shift.astype('<i2').tolist(), {c: self.stored[c].tolist() for c in corners}


def in_doorway(pieces):
    """The pieces that lie whole in the doorway's box."""
    low, high = pieces.layout['doorway']['low'], pieces.layout['doorway']['high']
    inside = ((pieces.places >= low) & (pieces.places <= high)).all(axis=1)
    return {i for i, owned in enumerate(pieces.owned) if inside[owned].all()}


def out_of_doorway(pieces):
    """The old doorway's pieces moved aside, or None."""
    moving = in_doorway(pieces)
    if not moving:
        return None
    way = np.array(layout_pack.rotated(room_pack.rotation_of(pieces.layout), pieces.layout['doorway']['aside']))
    shift = np.round(way @ np.linalg.inv(pieces.transform[:3, :3]) / pieces.scale).astype(int)
    return pieces.moved(pieces.corners_of(moving), shift)


def out_of_rooms(pieces):
    """What the building has in the interior's rooms, moved right out of it, or None. Many buildings are filled with solid
    blocks. The game looks for a piece only where it was, so one that is moved this far is nowhere."""
    rooms, doorway = pieces.layout['rooms'], in_doorway(pieces)
    moving = {i for i in range(len(pieces.owned)) if i not in doorway and any(reaches_into(*pieces.box(i), room) for room in rooms)}
    if not moving:
        return None
    corners = pieces.corners_of(moving)
    stored = pieces.stored[corners].astype(int)
    shifts = [np.eye(3, dtype=int)[axis] * steps for axis in range(3)
              for steps in (STEP_LIMIT - stored[:, axis].max(), -STEP_LIMIT - stored[:, axis].min())]
    farthest = max(shifts, key=lambda shift: np.linalg.norm(shift * pieces.scale))
    places = pieces.placed(stored + farthest)
    if any(reaches_into(places.min(axis=0), places.max(axis=0), room) for room in rooms):
        raise ValueError('what the building has in the rooms cannot be moved out of them')
    return pieces.moved(corners, farthest)


def reaches_into(low, high, room):
    return bool((np.minimum(high, room['high']) - np.maximum(low, room['low']) > REACH).all())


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


def panels(layout, resource):
    """What has to move in one collision file."""
    found = []
    for at, transform in geometries(resource, 0, np.eye(4)):
        pieces = Pieces(layout, resource, at, transform)
        found += [out_of_doorway(pieces), out_of_rooms(pieces)]
    return [panel for panel in found if panel]
