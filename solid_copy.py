"""Make a stretched copy of a plain model (resource version 2) that stays solid.

The game drops a model's collision when a placement scales it. A copy with the new size in its own data is a normal
model. Every size in it is linear along x, y or z about the origin, so nothing has to be rebuilt:
  mesh       the origin and step of the packed positions, the boxes per geometry, the turned boxes, and the sphere round
             each meshlet: the game leaves out a meshlet whose sphere is out of view
  collision  a composite of boxes: their half sizes and places, and the box and step of the search tree over them
Normals are left alone, so the model must be made of faces along its axes, as walls and floors are.
"""
import itertools
import math
import struct

import toolset  # noqa: F401  puts the toolset on the path
import numpy as np
import rpf9_model
from rpf9_bounds import (BOX_MAX_AT, BOX_MIN_AT, CHILD_COUNT_AT, CHILDREN_AT, COMPOSITE, TRANSFORMS_AT, TYPE_AT)

SPHERE_AT, SPHERE_RADIUS_AT, DRAWABLE_BOX_AT = 0x20, 0x2C, 0x30
COLLISION_AT = 0xC8                                   # in a drawable: its collision, or null
MODEL_GEOMETRIES_AT, MODEL_BOXES_AT = 0x08, 0x18
BOX_PAIR = 32                                         # min and max, each xyz and x again
GEOMETRY_VERTICES_AT, GEOMETRY_INDICES_AT, VERTEX_DATA_AT = 0x08, 0x40, 0x18
ORIGIN_AT, NARROW_AXIS_AT, STEP_AT = 0x60, 0x6C, 0x70
# A meshlet: u16 unknown, half-float radius, two u16 starts, then the sphere's middle as 12-bit numbers from these
# bits on and, in the last 20 bits, the cone its faces point into, 0 for all ways.
MESHLET_INDICES_AT, MESHLETS_AT, MESHLET_RADIUS_AT, MESHLET_MIDDLE_AT = 0x40, 12, 2, 8
MIDDLE_FIRST_BITS, MIDDLE_LIMIT = (0, 12, 32), 1 << 12
MIDDLE_ZERO, MIDDLE_STEP = 2047.5, 1 / 16             # the number for 0; metres per step
TURNED_BOXES_AT = 0xB0                                # in a drawable: holder of {boxes, u16 count} at +0x40, or null
TURNED_LIST_AT, TURNED_COUNT_AT, TURNED_BOX = 0x40, 0x48, 80   # box: min, max, then its three axes, 16 bytes each

LIFTED = 0.005                                        # metres a part of the mesh reaches out of the model, to count as lifted off it
BOX_BOUND = 3
RADIUS_AT, MARGIN_AT, CENTRE_AT, MASS_CENTRE_AT, INERTIA_AT, VOLUME_AT = 0x14, 0x2C, 0x40, 0x50, 0x60, 0x6C
MARGIN_SHARE, MARGIN_MAX = 0.25, 0.04                 # of a box's thinnest half size; metres
TREE_AT = 0xA0
TREE_MIN, TREE_MAX, TREE_CENTRE, TREE_STEPS_PER_METRE, TREE_STEP = 0x00, 0x10, 0x20, 0x30, 0x40
TRANSFORM = 64
AXIS_TOLERANCE = 0.01                                 # how far a box may be turned from the model's axes


class Editor:
    def __init__(self, data, system_size, factors):
        self.out, self.factors = bytearray(data), np.array(factors, dtype=np.float64)
        self.resource = rpf9_model.Resource(data, system_size)

    def vector(self, at):
        return np.array(struct.unpack_from('<3f', self.resource.data, at), dtype=np.float64)

    def put(self, at, values):
        struct.pack_into('<%df' % len(values), self.out, at, *values)

    def scale(self, at, factors=None):
        self.put(at, self.vector(at) * (self.factors if factors is None else factors))


def stretch_mesh(edit):
    resource = edit.resource
    low, high = edit.vector(DRAWABLE_BOX_AT) * edit.factors, edit.vector(DRAWABLE_BOX_AT + 16) * edit.factors
    for at in (SPHERE_AT, DRAWABLE_BOX_AT, DRAWABLE_BOX_AT + 16):
        edit.scale(at)
    edit.put(SPHERE_RADIUS_AT, [float(np.linalg.norm(high - low)) / 2])
    for _, model in rpf9_model.lod_models(resource):
        geometries = resource.array(model + MODEL_GEOMETRIES_AT)
        boxes = resource.deref(model + MODEL_BOXES_AT)
        box_count = len(geometries) + (len(geometries) > 1)      # with several geometries, first one round them all
        for at in range(boxes, boxes + BOX_PAIR * box_count, 16):
            edit.scale(at)
            edit.put(at + 12, struct.unpack_from('<f', edit.out, at))
        for geometry in geometries:
            stretch_geometry(edit, geometry)


def lifted_off(edit, geometry):
    """(factors, shift) for a part of the mesh. What is seen from afar has its dirt some centimetres off the surface: such a part, which
    reaches further than the model, keeps that distance, or it would float in the air."""
    points = np.asarray(rpf9_model.geometry_mesh(edit.resource, geometry).positions)[:, :3].astype(np.float64)
    low, high = points.min(axis=0), points.max(axis=0)
    model_low, model_high = edit.vector(DRAWABLE_BOX_AT), edit.vector(DRAWABLE_BOX_AT + 16)
    under, over = np.minimum(low - model_low, 0), np.maximum(high - model_high, 0)
    apart = np.maximum(over, -under) > LIFTED
    if not apart.any():
        return edit.factors, np.zeros(3)
    new_low, new_high = (low - under) * edit.factors + under, (high - over) * edit.factors + over
    factors = np.where(apart, (new_high - new_low) / np.maximum(high - low, LIFTED), edit.factors)
    return factors, np.where(apart, new_low - low * factors, 0)


def stretch_geometry(edit, geometry):
    resource = edit.resource
    vertices = resource.deref(resource.deref(geometry + GEOMETRY_VERTICES_AT) + VERTEX_DATA_AT)
    order = rpf9_model.field_axes(resource.u32(vertices + NARROW_AXIS_AT))
    factors, shift = lifted_off(edit, geometry)
    edit.put(vertices + ORIGIN_AT, edit.vector(vertices + ORIGIN_AT) * factors[order] + shift[order])
    edit.scale(vertices + STEP_AT, factors[order])
    stretch_meshlets(edit, geometry, factors, shift)


def meshlets_of(resource, geometry):
    """[offset in the file] of the geometry's meshlets."""
    indices = resource.deref(geometry + MESHLET_INDICES_AT)
    if indices is None:
        return []
    at = resource.deref(resource.deref(indices) + VERTEX_DATA_AT)
    count = resource.u32(at) & rpf9_model.MESHLET_COUNT_MASK
    return [at + MESHLETS_AT + rpf9_model.MESHLET_BYTES * i for i in range(count)]


def meshlet_sphere(data, at):
    """(middle, radius) in metres."""
    packed = int.from_bytes(data[at + MESHLET_MIDDLE_AT:at + MESHLET_MIDDLE_AT + 8], 'little')
    steps = np.array([packed >> bit & MIDDLE_LIMIT - 1 for bit in MIDDLE_FIRST_BITS])
    return (steps - MIDDLE_ZERO) * MIDDLE_STEP, struct.unpack_from('<e', data, at + MESHLET_RADIUS_AT)[0]


def stretch_meshlets(edit, geometry, factors, shift):
    """A stretched sphere fits in one as much larger as the most stretched axis; its faces may point any way."""
    if (edit.factors == 1).all():
        return
    for at in meshlets_of(edit.resource, geometry):
        middle, radius = meshlet_sphere(edit.resource.data, at)
        steps = np.round((middle * factors + shift) / MIDDLE_STEP + MIDDLE_ZERO).astype(int)
        if steps.min() < 0 or steps.max() >= MIDDLE_LIMIT:
            raise ValueError('stretched too far: a part of the model is more than 128 metres from its origin')
        packed = sum(int(step) << bit for step, bit in zip(steps, MIDDLE_FIRST_BITS))
        edit.out[at + MESHLET_MIDDLE_AT:at + MESHLET_MIDDLE_AT + 8] = packed.to_bytes(8, 'little')
        struct.pack_into('<e', edit.out, at + MESHLET_RADIUS_AT, (radius + MIDDLE_STEP) * float(factors.max()) + MIDDLE_STEP)


def stretch_turned_boxes(edit):
    """Each box keeps its axes and is refitted round its stretched corners."""
    holder = edit.resource.deref(TURNED_BOXES_AT)
    if holder is None:
        return
    first = edit.resource.deref(holder + TURNED_LIST_AT)
    for i in range(struct.unpack_from('<H', edit.resource.data, holder + TURNED_COUNT_AT)[0]):
        at = first + TURNED_BOX * i
        low, high = edit.vector(at), edit.vector(at + 16)
        axes = np.array([edit.vector(at + 32 + 16 * k) for k in range(3)])
        corners = np.array(list(itertools.product(*zip(low, high))))
        turned = (corners @ axes * edit.factors) @ axes.T
        edit.put(at, turned.min(axis=0))
        edit.put(at + 16, turned.max(axis=0))


def box_axes(transform):
    """The model axis each axis of a box lies along; its transform's rows are its axes."""
    rows = np.abs(transform[:3, :3])
    axes = rows.argmax(axis=1)
    if sorted(axes) != [0, 1, 2] or np.abs(rows[range(3), axes] - 1).max() > AXIS_TOLERANCE:
        raise ValueError('a collision box is turned off the axes: this model cannot be stretched')
    return axes


def stretch_box(edit, at, factors):
    edit.scale(at + BOX_MIN_AT, factors)
    edit.scale(at + BOX_MAX_AT, factors)
    half = np.abs(edit.vector(at + BOX_MAX_AT) * factors)
    edit.put(at + RADIUS_AT, [float(np.linalg.norm(half))])
    edit.put(at + MARGIN_AT, [min(MARGIN_SHARE * half.min(), MARGIN_MAX)])
    squares = half ** 2 / 3
    edit.put(at + INERTIA_AT, squares.sum() - squares)
    edit.put(at + VOLUME_AT, [8 * half.prod()])


def stretch_collision(edit):
    resource, data = edit.resource, edit.resource.data
    root = resource.deref(COLLISION_AT)
    if root is None:                                  # only seen, as a floor's covering
        return
    if data[root + TYPE_AT] != COMPOSITE:
        raise ValueError('collision of type %d is not supported' % data[root + TYPE_AT])
    children, transforms = resource.deref(root + CHILDREN_AT), resource.deref(root + TRANSFORMS_AT)
    for i in range(struct.unpack_from('<H', data, root + CHILD_COUNT_AT)[0]):
        child = resource.deref(children + 8 * i)
        if data[child + TYPE_AT] != BOX_BOUND:
            raise ValueError('a collision part of type %d is not supported' % data[child + TYPE_AT])
        place = transforms + TRANSFORM * i
        transform = np.frombuffer(data, '<f4', 16, place).reshape(4, 4)
        stretch_box(edit, child, edit.factors[box_axes(transform)])
        edit.scale(place + 48)

    low, high = edit.vector(root + BOX_MIN_AT), edit.vector(root + BOX_MAX_AT)
    for at in (BOX_MIN_AT, BOX_MAX_AT, CENTRE_AT, MASS_CENTRE_AT):
        edit.scale(root + at)
    edit.put(root + RADIUS_AT, [float(np.linalg.norm((high - low) * edit.factors)) / 2])
    inertia = edit.vector(root + INERTIA_AT)
    squares = (inertia.sum() / 2 - inertia) * edit.factors ** 2
    edit.put(root + INERTIA_AT, squares.sum() - squares)
    volume = struct.unpack_from('<f', data, root + VOLUME_AT)[0]
    edit.put(root + VOLUME_AT, [volume * math.prod(edit.factors)])

    tree = resource.deref(root + TREE_AT)
    if tree is None:
        return
    for at in (TREE_MIN, TREE_MAX, TREE_CENTRE, TREE_STEP):
        edit.scale(tree + at)
    edit.scale(tree + TREE_STEPS_PER_METRE, 1 / edit.factors)


def stretched(data, system_size, factors):
    """The model's bytes at factors (x, y, z) times its size."""
    if min(factors) <= 0 or not all(map(math.isfinite, factors)):
        raise ValueError('bad stretch %r' % (factors,))
    edit = Editor(data, system_size, factors)
    stretch_mesh(edit)
    stretch_turned_boxes(edit)
    stretch_collision(edit)
    return bytes(edit.out)
