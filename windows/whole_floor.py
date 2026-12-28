"""Makes one whole rectangle of a floor of the game's, for a room of any size.

Those floors were made for one room each, with notches for its doorways, holes under its pipes and a part that goes on into the next room. Made to the size of
another room they left bare spots, and lay in the rooms beside it. Here two triangles that lie side by side become the part of the floor that a room is laid
with, and all the others have no area. The material and its textures stay as they are; the pattern is laid by floor_pattern.py afterwards.
"""
import struct

import numpy as np

import building_cut
import panel
import rpf9_model
import solid_copy
import wall_paper

UP = 0.95                                                # of a normal, for what one walks on


def rectangle_of(model):
    """(middle, size) of the part of a floor that rooms are laid with, or None for another model."""
    from generator import styles
    return next(((middle, size) for kinds in (styles.WHOLE, styles.MORE_FLOORS) for pieces in kinds.values() for name, middle, size in pieces if name == model), None)


def corners_of(middle, size, z=0.0):
    """Against the clock, seen from above."""
    (x, y), (wide, long) = middle, (size[0] / 2, size[1] / 2)
    return np.array([[x - wide, y - long, z], [x + wide, y - long, z], [x + wide, y + long, z], [x - wide, y + long, z]])


def turned_up(mesh):
    """The numbers of the triangles that lie flat with their face up, and the area of each."""
    at = np.asarray(mesh.positions)[:, :3][np.asarray(mesh.triangles)]
    across = np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0])
    flat = (np.asarray(mesh.streams['normal'])[:, 2][np.asarray(mesh.triangles)] > UP).all(axis=1) & (np.abs(across[:, 2]) > 1e-6)
    return np.nonzero(flat)[0], np.abs(across[:, 2]) / 2


def two_beside(mesh):
    """(numbers of two triangles that share a side, the corners round them in their order), the largest such two."""
    numbers, area = turned_up(mesh)
    triangles, sides = np.asarray(mesh.triangles), {}
    for number in numbers:
        for i in range(3):
            sides[int(triangles[number][i]), int(triangles[number][(i + 1) % 3])] = int(number)
    found = [(min(area[one], area[other]), one, other) for (a, b), one in sides.items() if (other := sides.get((b, a))) is not None and one < other]
    for _, one, other in sorted(found, reverse=True):
        round_them = panel.round_two(triangles[one].tolist(), triangles[other].tolist())
        if round_them:
            return (one, other), list(round_them)
    raise ValueError('the floor has no two triangles side by side')


def turns_back(places, quad):
    """Whether these corners go round with the clock. Not by any three of them: the four together can have a dent; the first, second and last are a triangle."""
    (ax, ay), (bx, by), (cx, cy) = (places[corner, :2] for corner in (quad[0], quad[1], quad[3]))
    return (bx - ax) * (cy - ay) - (cx - ax) * (by - ay) < 0


def without_area(edit, geometry, count, kept=()):
    first = building_cut.triangles_at(edit.resource, geometry)
    for number in range(count):
        if number not in kept:
            at = first + building_cut.TRIANGLE_BYTES * number
            edit.out[at:at + building_cut.TRIANGLE_BYTES] = building_cut.NO_AREA


def reshape(edit, geometry, mesh, middle, size):
    kept, quad = two_beside(mesh)
    old = np.asarray(mesh.positions)[:, :3]
    height = float(np.median(old[quad, 2]))
    corners = corners_of(middle, size, height)
    if turns_back(old, quad):
        corners = corners[::-1]
    places = np.tile(corners[0], (len(old), 1))
    places[quad] = corners
    resource, out = edit.resource, edit.out
    buffer = resource.deref(geometry + solid_copy.GEOMETRY_VERTICES_AT)
    data, form = resource.deref(buffer + solid_copy.VERTEX_DATA_AT), resource.deref(buffer + wall_paper.VERTEX_FORMAT_AT)
    narrow = resource.u32(data + solid_copy.NARROW_AXIS_AT)
    order = rpf9_model.field_axes(narrow)
    low, step = np.zeros(3), np.zeros(3)
    low[order], step[order] = edit.vector(data + solid_copy.ORIGIN_AT), edit.vector(data + solid_copy.STEP_AT)
    step[step == 0] = 1.0                                # a floor without any thickness
    at = data + resource.u32(form + 4 * rpf9_model.POSITION_SLOT)
    out[at:at + 8 * len(old)] = panel.packed(places, narrow, low, step)
    if resource.data[form + rpf9_model.FORMATS_AT + wall_paper.COLOUR_SLOT]:             # its shade and dirt: everywhere as they are on the whole
        at = data + resource.u32(form + 4 * wall_paper.COLOUR_SLOT)
        kinds = np.frombuffer(resource.data, np.uint8, 4 * len(old), at).reshape(-1, 4)
        out[at:at + 4 * len(old)] = bytes(np.round(kinds.mean(axis=0)).astype(np.uint8)) * len(old)
    without_area(edit, geometry, len(mesh.triangles), kept)
    steps = np.round(np.array([*middle, height]) / solid_copy.MIDDLE_STEP + solid_copy.MIDDLE_ZERO).astype(int)
    sphere = sum(int(one) << bit for one, bit in zip(steps, solid_copy.MIDDLE_FIRST_BITS))
    for at in solid_copy.meshlets_of(resource, geometry):
        out[at + solid_copy.MESHLET_MIDDLE_AT:at + solid_copy.MESHLET_MIDDLE_AT + 8] = sphere.to_bytes(8, 'little')
        struct.pack_into('<e', out, at + solid_copy.MESHLET_RADIUS_AT, float(np.hypot(*size)) / 2 + 2 * solid_copy.MIDDLE_STEP)


def whole(data, system_size, middle, size):
    """The bytes of the floor as one rectangle with that middle and size, in the model's own metres."""
    edit = solid_copy.Editor(data, system_size, (1, 1, 1))
    for _, model in rpf9_model.lod_models(edit.resource):
        parts = [(geometry, rpf9_model.geometry_mesh(edit.resource, geometry)) for geometry in edit.resource.array(model + solid_copy.MODEL_GEOMETRIES_AT)]
        areas = [found[1][found[0]].sum() for _, mesh in parts for found in [turned_up(mesh)]]
        for number, (geometry, mesh) in enumerate(parts):
            if number == int(np.argmax(areas)):
                reshape(edit, geometry, mesh, middle, size)
            else:
                without_area(edit, geometry, len(mesh.triangles))
    return bytes(edit.out)
