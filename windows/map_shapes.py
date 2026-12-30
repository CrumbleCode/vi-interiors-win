"""Writes the shapes of our buildings for the game's map: a dictionary with a block per building, in world coordinates.

The game draws the buildings one can enter darker, each from a drawing of its own. The mod (map_shapes.rs) adds these to them. map_pack.py gives them the
corners of the game's own drawings; shape() makes one from the rooms of an interior, for a building that the game's map does not have.
"""
import math
import struct
import zlib

import numpy as np

SYSTEM, GRAPHICS = 0x50000000, 0x60000000
WALL = 0.45                                              # metres round the rooms: the outer wall and a little, to cover the ordinary drawing
ABOVE, BELOW = 1.2, 1.0                                  # metres over the ceiling, for the roof, and under the floor
GRID = 0.5                                               # metres: outlines are made of such squares
MOST_CORNERS, MOST_TRIANGLES = 128, 126                  # of a meshlet
AXES = {0: [2, 1, 0], 1: [2, 0, 1], 2: [0, 1, 2]}         # which axis each field of a place is, by the one of 16 bits
NONE = 0x80
MEMORY_BLOCK = 0x10000
BLOCK = 0x5D0                                            # bytes of the system part per building
UP, PLAIN, TINT = b'\x80\x80\x40\x20', b'\xff' * 4, bytes.fromhex('14050014')
NO_HANDLE = 0xFFFFFFFFFFFF0214                         # of what is not on the graphics card yet
SHADER = bytes.fromhex('f5f3883d6174656d')               # what all buildings of the map are drawn with


def joaat(text):
    value = 0
    for byte in text.lower().encode():
        value = (value + byte) & 0xFFFFFFFF
        value = (value + (value << 10)) & 0xFFFFFFFF
        value ^= value >> 6
    value = (value + (value << 3)) & 0xFFFFFFFF
    value ^= value >> 11
    return (value + (value << 15)) & 0xFFFFFFFF


class Shape:
    """What a building looks like on the map. places: 8 bytes per corner, as numbers of steps from the origin; axis: the one of 16 bits."""

    def __init__(self, places, normals, triangles, origin, step, axis=2):
        self.places, self.normals, self.triangles, self.origin, self.step, self.axis = places, normals, np.asarray(triangles), np.asarray(origin, float), np.asarray(step, float), axis

    @property
    def corners(self):
        """The corners in the world."""
        words = np.frombuffer(self.places, '<u8')
        fields = [words >> np.uint64(8) & np.uint64(0xFFFFFF), words & np.uint64(0xFF) | (words >> np.uint64(32) & np.uint64(0xFFFF)) << np.uint64(8), words >> np.uint64(48)]
        out = np.empty((len(words), 3))
        out[:, AXES[self.axis]] = self.origin + np.stack(fields, axis=1).astype(float) * self.step
        return out


def rectangles(boxes):
    """The area under the boxes as few rectangles (x0, y0, x1, y1) side by side."""
    low, high = np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)
    size = np.maximum(np.ceil((high - low) / GRID).astype(int), 1)
    full = np.zeros(size, bool)
    for a, b in boxes:
        x0, y0 = np.floor((a - low) / GRID + 0.25).astype(int)
        x1, y1 = np.ceil((b - low) / GRID - 0.25).astype(int)
        full[x0:x1, y0:y1] = True
    out = []
    while full.any():
        x0, y0 = np.argwhere(full)[0]
        y1 = y0
        while y1 < size[1] and full[x0, y1]:
            y1 += 1
        x1 = x0
        while x1 < size[0] and full[x1, y0:y1].all():
            x1 += 1
        full[x0:x1, y0:y1] = False
        out.append((*(low + np.array([x0, y0]) * GRID), *np.minimum(low + np.array([x1, y1]) * GRID, high)))
    return out


def side(normal):
    """A level direction as the two bytes of an octahedral normal."""
    x, y = normal / np.abs(normal).sum()
    return bytes(int(round((v + 1) * 127.5)) for v in (x, y)) + UP[2:]


def shape(layout):
    """The outline of a building's rooms with a flat roof, for one that the game's map does not have."""
    boxes = [box for room in layout['rooms'] for box in (room.get('boxes') or [room])]
    flat = [(np.array(box['low'][:2]) - WALL, np.array(box['high'][:2]) + WALL) for box in boxes]
    bottom, top = min(box['low'][2] for box in boxes) - BELOW, max(box['high'][2] for box in boxes) + ABOVE
    origin, angle = np.array(layout['origin'][:2]), math.radians(layout.get('heading', 0))
    turn = np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])      # rows times this
    corners, normals, triangles = [], [], []

    def face(points, normal):
        first = len(corners)
        corners.extend(points)
        normals.extend([normal] * 4)
        triangles.extend([(first, first + 1, first + 2), (first, first + 2, first + 3)])

    for x0, y0, x1, y1 in rectangles(flat):
        around = (np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) - origin) @ turn + origin       # counterclockwise from above
        face([(*p, top) for p in around], UP)
        for a, b in zip(around, np.roll(around, -1, axis=0)):
            along = (b - a) / np.linalg.norm(b - a)
            face([(*a, bottom), (*b, bottom), (*b, top), (*a, top)], side(np.array([along[1], -along[0]])))
    corners = np.array(corners)
    low, span = corners.min(0), np.maximum(np.ptp(corners, axis=0), 1e-3)
    step = span / [0xFFFFFF, 0xFFFFFF, 0xFFFF]
    a, b, c = np.minimum(np.round((corners - low) / step), [0xFFFFFF, 0xFFFFFF, 0xFFFF]).astype(np.uint64).T
    words = a << np.uint64(8) | b & np.uint64(0xFF) | (b >> np.uint64(8)) << np.uint64(32) | c << np.uint64(48)
    return Shape(words.astype('<u8').tobytes(), b''.join(normals), triangles, low, step)


def aligned(data, size=16):
    return data + bytes(-len(data) % size)


def vertex_data(shape):
    """A head that says how places are packed, then the places, normals and two colours of all."""
    count, head = len(shape.places) // 8, bytearray(0x80)
    for at, start, kind in ((0x00, NONE, 0x42), (0x04, NONE + 12 * count, 0x26), (0x08, NONE + 8 * count, 0x21), (0x30, NONE + 16 * count, 0x26)):
        struct.pack_into('<I', head, at, start << 7 | kind)                                         # the same streams, for the graphics card
    struct.pack_into('<I', head, 0x5C, 0x200)
    struct.pack_into('<3fI4f', head, 0x60, *shape.origin, shape.axis, *shape.step, 4.0)
    return bytes(head) + shape.places + shape.normals + PLAIN * count + TINT * count


def groups_of(triangles):
    """The triangles in groups of few enough corners, which the game can leave out by themselves: [(its corners, its triangles)]."""
    out, held, group = [], {}, []
    for triangle in triangles.tolist():
        if group and (len(held.keys() | set(triangle)) > MOST_CORNERS or len(group) == MOST_TRIANGLES):
            out.append((list(held), group))
            held, group = {}, []
        for corner in triangle:
            held.setdefault(corner, len(held))
        group.append([held[corner] for corner in triangle])
    return [*out, (list(held), group)]


def index_data(corners, triangles):
    """(bytes, how many groups, how many corners these name together)."""
    groups = groups_of(triangles)
    named, records, local, first = sum(len(held) for held, _ in groups), b'', [], 0
    names = b''
    for held, group in groups:
        points = corners[held]
        middle = (points.min(0) + points.max(0)) / 2
        reach = float(np.linalg.norm(points - middle, axis=1).max())
        power = 0
        while np.abs(middle).max() / 2.0 ** (power - 4) > 2046:
            power += 1
        step = 2.0 ** (power - 4)
        x, y, z = (int(round(v / step + 2047.5)) for v in middle)
        sphere = x | y << 12 | power << 28 | z << 32     # no cone: seen from all ways
        records += struct.pack('<HeHHQ', len(held) - 1 | (len(group) - 1) << 7, reach + step * 1.8, len(names) // 2, first, sphere)
        local += [a | b << 7 | c << 14 for a, b, c in group]
        names += struct.pack('<%dH' % len(held), *held)
        first += len(group)
    head = struct.pack('<3I', 0x80000000 | len(groups), len(triangles), named)
    return head + records + struct.pack('<%dI' % len(local), *local) + names, len(groups), named


def room_for(part, size):
    """Fills the part up to its next memory block if what comes does not fit in this one: the game crashes on what lies across two."""
    if size > MEMORY_BLOCK:
        raise ValueError('%d bytes do not fit in a memory block' % size)
    if len(part) % MEMORY_BLOCK + size > MEMORY_BLOCK:
        part += bytes(-len(part) % MEMORY_BLOCK)


def block(at, name, shape, vertices_at, indices_at):
    """(system part at offset `at`, corners, triangles) of one building; the last two arguments: where these come in the graphics part."""
    out = bytearray(BLOCK)

    def put(offset, form, *values):
        struct.pack_into('<' + form, out, offset, *values)

    def pointer(offset, to):
        put(offset, 'Q', SYSTEM + at + to)

    def listed(offset, to, count=1):
        pointer(offset, to)
        put(offset + 8, 'HH', count, count)

    def buffer(offset, data, kind, flags, graphics, handle):
        put(offset + 8, 'IHHI', len(data) // 4, 4, kind, flags)
        put(offset + 0x18, 'Q', GRAPHICS + graphics)
        pointer(offset + 0x28, handle)

    corners, triangles = shape.corners, shape.triangles
    count = len(corners)
    vertices, (indices, groups, listed_corners) = aligned(vertex_data(shape)), index_data(corners, triangles)
    indices = aligned(indices)
    low, high = corners.min(0), corners.max(0)
    middle = (low + high) / 2
    # the format of the corners: where each stream starts, then its size and kind
    put(0, '52I', *[NONE] * 52)
    for slot, offset, size, kind in ((0, NONE, 8, 0x10), (4, NONE + 8 * count, 4, 0x29), (24, NONE + 12 * count, 4, 0x1C), (25, NONE + 16 * count, 4, 0x1C)):
        put(4 * slot, 'I', offset)
        out[0xD0 + slot], out[0x104 + slot] = size, kind
    put(0x138, 'I', count << 10 | 0x51)
    drawable = 0x140
    pointer(drawable + 0x10, 0x3E0)                      # its shaders
    put(drawable + 0x20, '4f', *middle, np.linalg.norm(high - middle) + 0.01)
    put(drawable + 0x30, '3f', *low)
    put(drawable + 0x40, '3f', *high)
    pointer(drawable + 0x50, 0x570)                      # its one level of detail
    put(drawable + 0x70, '4f', *[9998.0] * 4)
    put(drawable + 0x80, 'H', 0xFF01)
    pointer(drawable + 0xA8, 0x540)                      # its name
    pointer(drawable + 0xB0, 0x220)
    put(drawable + 0xB8, 'H', 0x103)
    listed(0x220, 0x590, 4)
    for offset, to in ((0x230, 0x5C4), (0x240, 0x5C8), (0x250, 0x5CC)):
        listed(offset, to)
    listed(0x260, 0x390)
    buffer(0x290, indices, 8, 0x1380, indices_at, 0x2D0)
    put(0x2E0, 'Q', NO_HANDLE)
    geometry = 0x2F0
    pointer(geometry + 0x08, 0x340)
    put(geometry + 0x30, 'II', zlib.crc32(vertices) & ~0xFF, zlib.crc32(vertices + indices))        # what tells it from others
    pointer(geometry + 0x40, 0x4E0)
    buffer(0x340, vertices, 9, 0x1601, vertices_at, 0x500)
    pointer(0x380, 0)
    put(0x390, '8I', *[0x7F7FFFFF] * 4, *[0xFF7FFFFF] * 4)                                          # no box that is turned
    put(0x3B0, '12I', *[0x7FC00000, 0x7FC00000, 0x7FC00000, 0] * 3)
    listed(0x3F0, 0x5A8)
    out[0x420:0x428] = SHADER
    pointer(0x428, 0x4A0)
    pointer(0x440, 0x560)
    put(0x458, 'II', 0x200000, 0xFF01)
    model = 0x460
    listed(model + 0x08, 0x5B8)
    put(model + 0x14, 'HH', 0, 1)
    pointer(model + 0x18, 0x4C0)
    pointer(model + 0x20, 0x580)
    put(model + 0x30, 'II', 0x2400, 0x102FF)
    put(0x4C0, '8f', *low, low[0], *high, high[0])
    pointer(0x4E0, 0x290)
    put(0x4E8, 'HHI', groups, len(triangles), listed_corners << 8)
    put(0x510, 'Q', NO_HANDLE)
    put(0x528, 'I', 0x101)
    label = name.encode()[:27] + b'.#dr'
    out[0x540:0x540 + len(label)] = label
    put(0x564, 'I', 0x08000000)
    listed(0x570, 0x5B0)
    pointer(0x5A8, 0x420)
    pointer(0x5B0, 0x460)
    pointer(0x5B8, 0x2F0)
    put(0x5C4, '3I', *[0x10000] * 3)
    return bytes(out), vertices, indices


def dictionary(shapes):
    """(bytes, size of the system part) of a dictionary with {name: Shape}."""
    named = sorted(shapes.items(), key=lambda item: joaat(item[0]))
    if len({joaat(name) for name in shapes}) != len(shapes) or not 0 < len(shapes) < 0x10000:
        raise ValueError('none, too many, or two with the same short name')
    system, graphics, places = bytearray(0x40), bytearray(), []
    for name, made in named:
        room_for(system, BLOCK)
        places.append(len(system))
        _, vertices, indices = block(0, name, made, 0, 0)
        room_for(graphics, len(vertices))
        vertices_at = len(graphics)
        graphics += vertices
        room_for(graphics, len(indices))
        system += block(len(system), name, made, vertices_at, len(graphics))[0]
        graphics += indices
    addresses = aligned(b''.join(struct.pack('<Q', SYSTEM + at + 0x140) for at in places))
    hashes = aligned(b''.join(struct.pack('<I', joaat(name)) for name, _ in named))
    room_for(system, len(addresses))
    addresses_at = len(system)
    system += addresses
    room_for(system, len(hashes))
    hashes_at = len(system)
    system += hashes
    struct.pack_into('<Q', system, 0x08, SYSTEM + places[0] + 0x520)
    struct.pack_into('<I', system, 0x18, 1)
    struct.pack_into('<QHH', system, 0x20, SYSTEM + hashes_at, len(named), len(named))
    struct.pack_into('<QHH', system, 0x30, SYSTEM + addresses_at, len(named), len(named))
    return bytes(system + graphics), len(system)
