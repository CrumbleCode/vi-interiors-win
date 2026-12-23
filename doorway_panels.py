"""Find what a stock building's collision has in the doorways and in the rooms, for the loader mod to move out of the way.

A piece belongs to the old doorway when it lies whole in the layout's "doorways": the fake door, its handle, frame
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
TRIANGLE = 0
CORNERS_OF = {0: (2, 3, 4), 1: (0,), 2: (0, 4), 3: (2, 3, 4, 5), 4: (0, 4)}     # 16-bit words of a piece, by its kind
STEP_LIMIT = 32767
REACH = 0.1                                              # metres a stock piece may reach into a room, as its outer walls do


class Pieces:
    """The solid pieces of one collision geometry, by the corners they stand on."""

    def __init__(self, layout, resource, part, at, transform):
        data = resource.data
        self.layout, self.part, self.transform = layout, part, transform
        count, pieces = struct.unpack_from('<2I', data, at + bounds.VERTEX_COUNT_AT)
        corners_at = resource.deref(at + bounds.VERTICES_AT)
        self.scale, self.offset = (np.array(struct.unpack_from('<3f', data, at + field)) for field in (bounds.SCALE_AT, bounds.OFFSET_AT))
        self.stored = np.frombuffer(data, '<i2', 3 * count, corners_at).reshape(-1, 3)
        self.places = self.placed(self.stored)
        words = np.frombuffer(data, '<u2', 8 * pieces, resource.deref(at + bounds.PRIMITIVES_AT)).reshape(-1, 8) if pieces else ()
        self.kinds = [int(piece[1] >> 8 & KIND_MASK) for piece in words]
        self.owned = [piece[list(CORNERS_OF[kind])] & INDEX_MASK for piece, kind in zip(words, self.kinds)]
        # The same in one list, for all pieces at once: their corners one after another, and where each piece's start.
        self.flat = np.concatenate(self.owned).astype(int) if self.owned else np.zeros(0, int)
        self.starts = np.cumsum([0, *(len(owned) for owned in self.owned)])[:-1].astype(int)
        self.lows, self.highs = ((end.reduceat(self.places[self.flat], self.starts) if self.owned else np.zeros((0, 3))) for end in (np.minimum, np.maximum))

    def placed(self, stored):
        """Where stored corners are, in the layout's coordinates."""
        world = np.c_[stored * self.scale + self.offset, np.ones(len(stored))] @ self.transform
        return room_pack.in_layout(self.layout, world[:, :3])

    def box(self, piece):
        """The corners of the box round a piece. A stock box is stored as four of its corners, no two on one edge."""
        return self.lows[piece], self.highs[piece]

    def that_have(self, corners, how):
        """For each piece, whether all or any of its corners are among those marked. how: np.logical_and or np.logical_or."""
        return how.reduceat(corners[self.flat], self.starts) if self.owned else np.zeros(0, bool)

    def corners_without(self, taken):
        """Marks the corners that the pieces other than the taken ones stand on."""
        marked = np.zeros(len(self.places), bool)
        marked[self.flat[~np.repeat(taken, [len(owned) for owned in self.owned])]] = True
        return marked

    def reaching_into(self, room):
        """The pieces that come further into a room than its outer walls do. Of a triangle, such as a sloping roof's, not only its box."""
        deep = (np.minimum(self.highs - room['low'], room['high'] - self.lows) > REACH).all(axis=1)
        low, high = np.add(room['low'], REACH), np.subtract(room['high'], REACH)
        return {int(i) for i in np.nonzero(deep)[0] if self.kinds[i] != TRIANGLE or cuts_box(self.places[self.owned[i]], low, high)}

    def corners_of(self, moving):
        """The corners of the moving pieces, which no other piece may stand on."""
        taken = np.zeros(len(self.owned), bool)
        taken[list(moving)] = True
        corners = np.unique(self.flat[np.repeat(taken, [len(owned) for owned in self.owned])])
        if self.corners_without(taken)[corners].any():
            raise ValueError('a piece of the wall shares a corner with one of the doorway or the rooms')
        return corners.tolist()

    def moved(self, corners, shift):
        """(which part of the file, shift in steps, {corner: its stored place})"""
        if np.abs(self.stored[corners] + shift).max() > STEP_LIMIT:
            raise ValueError('the pieces do not fit in the file at their new place')
        # As 16 bits, which wrap: the mod adds them so.
        return self.part, shift.astype('<i2').tolist(), {c: self.stored[c].tolist() for c in corners}


def clipped(points, axis, limit, side):
    """What of a polygon is on one side of a limit along an axis. side: 1 for what is above it, -1 for below."""
    kept = []
    for a, b in zip(points, np.roll(points, -1, axis=0)):
        before, after = side * (a[axis] - limit), side * (b[axis] - limit)
        if before >= 0:
            kept.append(a)
        if before * after < 0:
            kept.append(a + (b - a) * before / (before - after))
    return np.array(kept)


def cuts_box(triangle, low, high):
    """Whether any of a triangle is in a box."""
    for axis in range(3):
        for limit, side in ((low[axis], 1), (high[axis], -1)):
            triangle = clipped(triangle, axis, limit, side)
            if not len(triangle):
                return False
    return True


def in_doorway(pieces, doorway):
    """The pieces that lie whole in a doorway's box, but those that stand on the corners of one that does not: they are of the wall
    over the door, or of the frame of a window beside it."""
    inside = ((pieces.places >= doorway['low']) & (pieces.places <= doorway['high'])).all(axis=1)
    whole = pieces.that_have(inside, np.logical_and)
    while whole.any():
        alone = whole & ~pieces.that_have(pieces.corners_without(whole), np.logical_or)
        if (alone == whole).all():
            break
        whole = alone
    return {int(i) for i in np.nonzero(whole)[0]}


def out_of_doorway(pieces, doorway):
    """The old doorway's pieces moved aside, or out of the rooms any way when the file cannot hold them there; None without any."""
    moving = in_doorway(pieces, doorway)
    if not moving:
        return None
    way = np.array(layout_pack.rotated(room_pack.rotation_of(pieces.layout), doorway['aside']))
    shift = np.round(way @ np.linalg.inv(pieces.transform[:3, :3]) / pieces.scale).astype(int)
    corners = pieces.corners_of(moving)
    if np.abs(pieces.stored[corners] + shift).max() > STEP_LIMIT:
        shift = way_out(pieces, corners, must=True)
    return pieces.moved(corners, shift)


def out_of_rooms(pieces):
    """What the building has in the interior's rooms, moved right out of them, as panels. Many buildings are filled with solid
    blocks. The game looks for a piece only where it was, so one that is moved this far is nowhere."""
    rooms = pieces.layout['rooms']
    gone = set().union(*(in_doorway(pieces, doorway) for doorway in pieces.layout['doorways']))
    moving = set().union(*(pieces.reaching_into(room) for room in rooms)) - gone
    if not moving:
        return []
    everything = pieces.corners_of(moving)
    together = way_out(pieces, everything)
    if together is not None:
        return [pieces.moved(everything, together)]
    return [pieces.moved(corners, way_out(pieces, corners, must=True)) for corners in joined(pieces, moving)]


def way_out(pieces, corners, must=False):
    """The farthest shift that the file can hold and that leaves the corners out of every room, or None."""
    stored = pieces.stored[corners].astype(int)
    shifts = [np.eye(3, dtype=int)[axis] * steps for axis in range(3)
              for steps in (STEP_LIMIT - stored[:, axis].max(), -STEP_LIMIT - stored[:, axis].min())]
    for shift in sorted(shifts, key=lambda shift: -np.linalg.norm(shift * pieces.scale)):
        places = pieces.placed(stored + shift)
        if not any(reaches_into(places.min(axis=0), places.max(axis=0), room) for room in pieces.layout['rooms']):
            return shift
    if must:
        low, high = pieces.places[corners].min(axis=0), pieces.places[corners].max(axis=0)
        raise ValueError('a piece of the building, %s metres, cannot be moved out of the rooms' % ' x '.join('%.1f' % v for v in high - low))
    return None


def joined(pieces, moving):
    """The corners of the pieces, those of pieces that share one together."""
    groups = []
    for i in sorted(moving):
        corners = {int(c) for c in pieces.owned[i]}
        apart = [group for group in groups if not group & corners]
        groups = [*apart, corners.union(*(group for group in groups if group & corners))]
    return [sorted(group) for group in groups]


def reaches_into(low, high, room):
    """Whether a box comes further into a room than REACH, from the wall it is nearest to."""
    return bool((np.minimum(high - room['low'], room['high'] - low) > REACH).all())


def geometries(resource, at, transform, part=()):
    """(part, offset, transform) of every geometry of a bound. part: the number of the child to take at each composite on the way
    to it. The game does not keep a file in one piece, so in its memory only this leads there."""
    if resource.data[at + bounds.TYPE_AT] == bounds.GEOMETRY:
        yield part, at, transform
    if resource.data[at + bounds.TYPE_AT] != bounds.COMPOSITE:
        return
    children, transforms = resource.deref(at + bounds.CHILDREN_AT), resource.deref(at + bounds.TRANSFORMS_AT)
    for i in range(resource.u16(at + bounds.CHILD_COUNT_AT)):
        child = resource.deref(children + 8 * i)
        if child is None:
            continue
        own = np.frombuffer(resource.data, '<f4', 16, transforms + 64 * i).reshape(4, 4).astype(np.float64)
        own[:, 3] = 0, 0, 0, 1
        yield from geometries(resource, child, own @ transform, (*part, i))


def panels(layout, resource):
    """What has to move in one collision file."""
    found = []
    for part, at, transform in geometries(resource, 0, np.eye(4)):
        pieces = Pieces(layout, resource, part, at, transform)
        found += [*(out_of_doorway(pieces, doorway) for doorway in layout['doorways']), *out_of_rooms(pieces)]
    return [panel for panel in found if panel]
