"""A smooth panel of any size made of one of the game's own room walls, so that it takes the game's wall colours.

The walls that upstream's rooms are made of (rooms.WALL) are of a material that has no colours: a paper can be put on them, but the number of a
colour does nothing. The walls of the game's own homes do have them. Those have the shape of a room, with its doors and windows. This takes such
a file and moves its corners: six of its loose pieces become the sides of the panel, and all the others shrink to a point. The material, the
textures and the order of the triangles stay as they are.

In a layout, an item whose model is one of HOSTS has as its "stretch" the size of the panel in metres: along the wall, its thickness, its height.
Its origin is the middle of its foot. It is only seen: something solid has to be in it.
"""
import struct
from collections import defaultdict

import numpy as np

import rpf9_model
import solid_copy
import wall_paper

HOSTS = {                                                # by name: metres that its texture covers before it repeats
    'int_con_1_gfa_bathroom_wall_1': 1.5,                # smooth plaster
    'int_trl_3_gfa_bed_wall': 1.5,                       # wooden boards, dark
    'int_trl_3_gfa_bath_walls_3': 1.5,                   # painted boards
}
SCALED = 3.5                                             # times: the most that the game makes a panel longer or higher (fewer.py), and some more. It takes what is in
                                                         # view by the boxes of the model as it is, not as it is made: one saw the bare boards behind the panel
UNIT = [-0.5, -0.5, 0.0], [0.5, 0.5, 1.0]                # the box of a host, for who multiplies it by the stretch
FIELD_BITS = 24, 24, 16                                  # of a packed place, in the order of rpf9_model.field_axes
FLOATS, SHORTS = 0x10, 0x26                              # forms of texture coordinates
WHITE_CLEAN = bytes((255, 255, 0, 0))                    # a corner's colour: no shade, the first column of the colours, no dirt
UP = np.array([0.0, 0.0, 1.0])


def roomy(low, high):
    """The box of a panel with room for the most that it is made longer or higher."""
    middle, half = [(a + b) / 2 for a, b in zip(low, high)], [(b - a) / 2 * SCALED for a, b in zip(low, high)]
    return [a - b for a, b in zip(middle, half)], [a + b for a, b in zip(middle, half)]


def loose_quads(triangles, corners):
    """Of each piece of the mesh that hangs on no other and has two triangles side by side: (the corners round those two, in their order; {each
    other corner of the piece: the one of the four that it is laid on}, so that what else it has is as little as can be)."""
    parent = list(range(corners))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b, c in triangles:
        parent[root(b)] = parent[root(c)] = root(a)
    pieces = defaultdict(list)
    for triangle in triangles:
        pieces[root(triangle[0])].append(triangle)
    for piece in pieces.values():
        quad = next((quad for n, one in enumerate(piece) for other in piece[:n] for quad in [round_two(one, other)] if quad), None)
        if quad:
            on = {corner: corner for corner in quad}
            on.update({corner: quad[0] for triangle in piece for corner in triangle if corner not in on})
            others = [corner for corner in on if corner not in quad]
            for corner in others * 3:
                on[corner] = min(quad, key=lambda one: sum(len({one if c == corner else on[c] for c in triangle}) == 3 for triangle in piece if corner in triangle))
            yield quad, {corner: on[corner] for corner in others}


def round_two(one, other):
    """(r, p, d, q) round two triangles that share the side p-q; None if they do not, or face apart."""
    for i in range(3):
        r, p, q = one[i], one[(i + 1) % 3], one[(i + 2) % 3]
        for j in range(3):
            if (other[j], other[(j + 1) % 3]) == (q, p) and other[(j + 2) % 3] not in (r, p, q):
                return r, p, other[(j + 2) % 3], q
    return None


def sides(size):
    """The six sides of the panel: (outward, its four corners seen from outside going round against the clock, their texture coordinates in metres)."""
    x, y, z = size[0] / 2, size[1] / 2, size[2]
    for axis in range(3):
        for sign in (-1, 1):
            out = np.eye(3)[axis] * sign
            right, up = (np.cross(UP, out), UP) if axis < 2 else (np.eye(3)[0], np.eye(3)[1] * sign)
            half = np.array([x, y, z / 2])
            middle = np.array([0, 0, z / 2]) + out * half
            w, h = np.abs(right) @ half, np.abs(up) @ half
            corners = [middle - right * w - up * h, middle + right * w - up * h, middle + right * w + up * h, middle - right * w + up * h]
            yield out, np.array(corners), np.array([[0, 2 * h], [2 * w, 2 * h], [2 * w, 0], [0, 0]])


def packed(places, narrow, low, step):
    """Places as the eight bytes the game keeps them in."""
    order = rpf9_model.field_axes(narrow)
    a, b, c = (np.clip(np.round((places[:, axis] - low[axis]) / step[axis]), 0, (1 << bits) - 1).astype(np.uint64) for axis, bits in zip(order, FIELD_BITS))
    eight = np.uint64(8)
    return ((b & np.uint64(0xFF)) | a << eight | (b >> eight) << np.uint64(32) | c << np.uint64(48)).astype('<u8').tobytes()


def reshape(edit, geometry, size, tile, seen):
    """Makes the panel of one part of the mesh; of a part that is not to be seen a point."""
    resource, out = edit.resource, edit.out
    mesh = rpf9_model.geometry_mesh(resource, geometry)
    buffer = resource.deref(geometry + solid_copy.GEOMETRY_VERTICES_AT)
    data, form = resource.deref(buffer + solid_copy.VERTEX_DATA_AT), resource.deref(buffer + wall_paper.VERTEX_FORMAT_AT)
    count = resource.u32(form + rpf9_model.VERTEX_COUNT_AT) >> rpf9_model.VERTEX_COUNT_SHIFT
    places = np.tile([0.0, 0.0, size[2] / 2], (count, 1))
    if seen:
        triangles = np.asarray(mesh.triangles).tolist()
        quads = list(loose_quads(triangles, count))
        if len(quads) < 6:
            raise ValueError('a wall with %d loose sides cannot be a panel' % len(quads))
        normals = np.asarray(mesh.streams['normal'])[:, :3]
        r, p, d, _ = quads[0][0]
        old = np.asarray(mesh.positions)[:, :3]
        clockwise = np.cross(old[p] - old[r], old[d] - old[p]) @ normals[r] < 0
        words = np.frombuffer(resource.data, '<u4', count, data + resource.u32(form + 4 * rpf9_model.NORMAL_SLOT)).copy()
        new_words, paper = words.copy(), np.zeros((count, 2))
        for (quad, others), (outward, corners, metres) in zip(quads, sides(size)):
            if clockwise:
                corners, metres = corners[::-1], metres[::-1]
            places[list(quad)], paper[list(quad)] = corners, metres / tile
            new_words[[*quad, *others]] = words[np.argmax(normals @ outward)]
            for corner, one in others.items():
                places[corner], paper[corner] = places[one], paper[one]
        at = data + resource.u32(form + 4 * rpf9_model.NORMAL_SLOT)
        out[at:at + 4 * count] = new_words.astype('<u4').tobytes()
        at = data + resource.u32(form + 4 * wall_paper.COLOUR_SLOT)
        out[at:at + 4 * count] = WHITE_CLEAN * count
        for slot in wall_paper.TEXCOORD_SLOTS:
            at, kind = data + resource.u32(form + 4 * slot), resource.data[form + rpf9_model.FORMATS_AT + slot]
            made = {FLOATS: lambda: paper.astype('<f4'), SHORTS: lambda: np.round((paper - np.round(paper.max(axis=0) / 2)) * rpf9_model.TEXCOORD_ONE).astype('<i2')}[kind]().tobytes()
            out[at:at + len(made)] = made
    low, high = places.min(axis=0) - 0.001, places.max(axis=0) + 0.001
    narrow = resource.u32(data + solid_copy.NARROW_AXIS_AT)
    order = rpf9_model.field_axes(narrow)
    step = np.zeros(3)
    for axis, bits in zip(order, FIELD_BITS):
        step[axis] = (high[axis] - low[axis]) / ((1 << bits) - 1)
    edit.put(data + solid_copy.ORIGIN_AT, low[order])
    edit.put(data + solid_copy.STEP_AT, step[order])
    at = data + resource.u32(form + 4 * rpf9_model.POSITION_SLOT)
    out[at:at + 8 * count] = packed(places, narrow, low, step)
    middle, radius = np.array([0, 0, size[2] / 2]), float(np.linalg.norm(size)) / 2
    steps = np.round(middle / solid_copy.MIDDLE_STEP + solid_copy.MIDDLE_ZERO).astype(int)
    sphere = sum(int(one) << bit for one, bit in zip(steps, solid_copy.MIDDLE_FIRST_BITS))
    for at in solid_copy.meshlets_of(resource, geometry):
        out[at + solid_copy.MESHLET_MIDDLE_AT:at + solid_copy.MESHLET_MIDDLE_AT + 8] = sphere.to_bytes(8, 'little')
        struct.pack_into('<e', out, at + solid_copy.MESHLET_RADIUS_AT, SCALED * radius + 2 * solid_copy.MIDDLE_STEP)


def panel(data, system_size, size, tile):
    """The bytes of a host, in the shape of a panel of this size."""
    edit, size = solid_copy.Editor(data, system_size, (1, 1, 1)), np.array(size, float)
    resource, low, high = edit.resource, np.array([-size[0] / 2, -size[1] / 2, 0]), np.array([size[0] / 2, size[1] / 2, size[2]])
    low, high = map(np.array, roomy(low, high))
    shaders = resource.array(resource.deref(wall_paper.SHADERS_AT) + wall_paper.SHADER_LIST_AT)
    for _, model in rpf9_model.lod_models(resource):
        geometries, kinds = resource.array(model + solid_copy.MODEL_GEOMETRIES_AT), resource.deref(model + wall_paper.SHADER_OF_AT)
        plaster = [resource.u32(shaders[resource.u16(kinds + 2 * n)]) == wall_paper.PLASTER for n in range(len(geometries))]
        for n, geometry in enumerate(geometries):
            reshape(edit, geometry, size, tile, n == plaster.index(True))
        boxes = resource.deref(model + solid_copy.MODEL_BOXES_AT)
        for n in range(len(geometries) + (len(geometries) > 1)):
            edit.put(boxes + solid_copy.BOX_PAIR * n, [*low, low[0], *high, high[0]])
    edit.put(solid_copy.SPHERE_AT, [0, 0, size[2] / 2, float(np.linalg.norm(high - low)) / 2])
    edit.put(solid_copy.DRAWABLE_BOX_AT, low)
    edit.put(solid_copy.DRAWABLE_BOX_AT + 16, high)
    holder = resource.deref(solid_copy.TURNED_BOXES_AT)
    if holder is not None:
        first = resource.deref(holder + solid_copy.TURNED_LIST_AT)
        for n in range(resource.u16(holder + solid_copy.TURNED_COUNT_AT)):
            at = first + solid_copy.TURNED_BOX * n
            for where, values in ((0, low), (16, high), (32, (1, 0, 0)), (48, (0, 1, 0)), (64, (0, 0, 1))):
                edit.put(at + where, values)
    edit.out[solid_copy.COLLISION_AT:solid_copy.COLLISION_AT + 8] = bytes(8)
    return bytes(edit.out)
