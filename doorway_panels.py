"""Find what a stock building's collision has in the doorways and in the rooms, for the loader mod to move out of the way.

A piece belongs to the old doorway when it lies whole in the layout's "doorways": the fake door, its handle, frame
and threshold. The walls round it reach further and stay. The pieces move sideways into the wall, by the layout's
"aside", in the building's own axes.
"""
import os
import struct
import subprocess
import tempfile

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import compiled
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import rpf9_bounds as bounds

INDEX_MASK, KIND_MASK = 0x7FFF, 7
TRIANGLE = 0
CORNERS_OF = {0: (2, 3, 4), 1: (0,), 2: (0, 4), 3: (2, 3, 4, 5), 4: (0, 4)}     # 16-bit words of a piece, by its kind
STEP_LIMIT = 32767
REACH = 0.1                                              # metres a stock piece may reach into a room, as its outer walls do
BALCONY = 3.5                                            # metres round a way to a balcony that nothing may be moved to
LOOK, LEAVE, MOVE = 0, 1, 2                              # what tools/clearrooms.c does with a piece: move it if it is in the way, or not, or in any case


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

    def for_checker(self, orders):
        """This geometry as tools/clearrooms.c reads it. orders: one of LOOK, LEAVE and MOVE for each piece."""
        origin, *ends = self.placed(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]))
        pieces = np.zeros((len(self.owned), 7), '<i4')
        for row, kind, owned, order in zip(pieces, self.kinds, self.owned, orders):
            row[0], row[1], row[2:2 + len(owned)], row[6] = kind, len(owned), owned, order
        return (struct.pack('<2i', len(self.stored), len(pieces)) + np.array([*(end - origin for end in ends), origin, self.scale], '<f8').tobytes()
                + self.stored.astype('<i2').tobytes() + pieces.tobytes())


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


def out_of_doorway(pieces, doorway, orders):
    """The old doorway's pieces moved aside; None without any. Those that the file cannot hold there are left for out_of_rooms, in orders."""
    moving = in_doorway(pieces, doorway)
    if not moving:
        return None
    way = np.array(layout_pack.rotated(room_pack.rotation_of(pieces.layout), doorway['aside']))
    shift = np.round(way @ np.linalg.inv(pieces.transform[:3, :3]) / pieces.scale).astype(int)
    corners = pieces.corners_of(moving)
    fits = np.abs(pieces.stored[corners] + shift).max() <= STEP_LIMIT
    orders[list(moving)] = LEAVE if fits else MOVE
    return pieces.moved(corners, shift) if fits else None


def balcony(way):
    """A box round where one stands outside a way."""
    return {'low': np.subtract(way['low'], [BALCONY, BALCONY, 0]), 'high': np.add(way['high'], [BALCONY, BALCONY, 0])}


def written(boxes):
    return np.array([[*box['low'], *box['high']] for box in boxes], '<f8').tobytes()


def out_of_rooms(layout, geometries_of_file):
    """What the building has in the interior's rooms and across its ways out, moved right out of them, as panels. Many buildings are
    filled with solid blocks. The game looks for a piece only where it was, so one that is moved this far is nowhere. tools/clearrooms.c
    does the work."""
    rooms, ways = room_pack.spaces(layout), room_pack.ways_out(layout)
    clear = [*rooms, *(balcony(way) for way in ways)]
    with tempfile.TemporaryDirectory() as made:
        given, found = os.path.join(made, 'given'), os.path.join(made, 'found')
        with open(given, 'wb') as out:
            out.write(struct.pack('<4i', len(rooms), len(ways), len(clear), len(geometries_of_file)) + written(rooms) + written(ways) + written(clear))
            for pieces, orders in geometries_of_file:
                out.write(pieces.for_checker(orders))
        done = subprocess.run([compiled.program('clearrooms'), given, found], capture_output=True, text=True)
        if done.returncode:
            raise ValueError(done.stderr.strip() or 'clearrooms failed')
        with open(found) as lines:
            groups = [[int(word) for word in line.split()] for line in lines]
    # A group is a geometry's number, its shift, how many corners it has, and those.
    return [geometries_of_file[group[0]][0].moved(group[5:], np.array(group[1:4])) for group in groups]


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
    found, parts = [], []
    for part, at, transform in geometries(resource, 0, np.eye(4)):
        pieces = Pieces(layout, resource, part, at, transform)
        orders = np.full(len(pieces.owned), LOOK)
        found += [out_of_doorway(pieces, doorway, orders) for doorway in layout['doorways']]
        parts.append((pieces, orders))
    return [panel for panel in found if panel] + out_of_rooms(layout, parts)
