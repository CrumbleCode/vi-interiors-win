"""The collision file of an interior (resource version 6): solid boxes round each room, marked with its number.

Every furnished stock interior has one under its own name. Bits 16 to 20 of a surface's material are the number of the
room it faces; without them the game does not take the player or the camera to be in the room.

The file is a stock one (a composite with one part) whose part gets our corners, boxes, materials and search tree,
appended at the end. A box is stored as four of its corners, no two of them neighbours.
"""
import struct

import toolset  # noqa: F401  puts the toolset on the path
import numpy as np
from rpf9_bounds import (BOX_MAX_AT, BOX_MIN_AT, CHILDREN_AT, OFFSET_AT, PRIMITIVE_COUNT_AT, PRIMITIVES_AT, SCALE_AT,
                         VERTEX_COUNT_AT, VERTICES_AT)
import rpf9_model
from pres_decode import VIRTUAL_BASE
from rpf9_namehash import name_hash

import build_interior_pack as pack
from solid_copy import CENTRE_AT, MASS_CENTRE_AT, RADIUS_AT, TREE_CENTRE, TREE_MAX, TREE_MIN, TREE_STEP, TREE_STEPS_PER_METRE
from piece_tree import tree_over

DONOR_FOLDER = 'levels/levels/americas/interiors/instanced/int_brm_interiors'
DONOR = name_hash('int_brm_2_gfa_bespoke')
BOX_COLUMN = 0x354D34A2F99040D1               # of the archive table: the collision's box, min and max, and a zero

CORNER_COUNT_AGAIN_AT, MATERIALS_AT, MATERIAL_INDICES_AT, MATERIAL_COUNT_AT, TREE_AT = 0x84, 0xF0, 0x118, 0x120, 0x130
TREE_NODES_AT, TREE_COUNTS_AT = 0x50, 0x58
STEPS = 32767                                 # corners and tree boxes are 16-bit steps from the centre
BOX_KIND = 3
ALTERNATE_CORNERS = ((1, 1, 0), (0, 1, 1), (1, 0, 1), (0, 0, 0))      # of (low, high) on each axis, as stock boxes turn
WALL_SURFACE, FLOOR_SURFACE = 0x5C6E, 0x63BE  # those of the donor
ROOM_SHIFT = 16
SAME_PLACE = 1e-3                             # metres between two boxes of a room that touch
THICKNESS = 0.2                               # metres, outwards from the room


def without(pieces, hole_low, hole_high):
    """Rectangles [(low, high)] with a rectangular hole cut out of them."""
    left = []
    for low, high in pieces:
        a, b = np.maximum(low, hole_low), np.minimum(high, hole_high)
        if (a >= b).any():
            left.append((low, high))
            continue
        for piece_low, piece_high in (((low[0], low[1]), (a[0], high[1])), ((b[0], low[1]), (high[0], high[1])),
                                      ((a[0], low[1]), (b[0], a[1])), ((a[0], b[1]), (b[0], high[1]))):
            if piece_low[0] < piece_high[0] and piece_low[1] < piece_high[1]:
                left.append((np.array(piece_low), np.array(piece_high)))
    return left


def joins(low, high, others):
    """Openings, as plates takes them, where a box of a room meets the others of the same room."""
    found = []
    for axis in range(3):
        for top, face, facing in ((True, high, 0), (False, low, 1)):
            found += [(axis, top, other[0], other[1]) for other in others if abs(other[facing][axis] - face[axis]) < SAME_PLACE]
    return found


def plates(low, high, openings, corners=THICKNESS):
    """[(box low, box high, surface)] round a box of a room, with its openings left out.
    openings: [(axis they lead out along, whether towards its high end, low, high)]
    corners: how far upright plates go on beyond the box's edges; 0 for one of several, where they would stand in the next."""
    boxes = []
    for axis in range(3):
        across = [k for k in range(3) if k != axis]
        for top in (False, True):
            more = THICKNESS if axis == 2 else np.array([corners, THICKNESS])
            grown_low, grown_high = low[across] - more, high[across] + more
            pieces = [(grown_low, grown_high)]
            for way, end, hole_low, hole_high in openings:
                if (way, end) == (axis, top):
                    pieces = without(pieces, hole_low[across], hole_high[across])
            for piece_low, piece_high in pieces:
                box_low, box_high = np.empty(3), np.empty(3)
                box_low[across], box_high[across] = piece_low, piece_high
                box_low[axis] = high[axis] if top else low[axis] - THICKNESS
                box_high[axis] = box_low[axis] + THICKNESS
                boxes.append((box_low, box_high, FLOOR_SURFACE if axis == 2 else WALL_SURFACE))
    return boxes


def donor_file(browser):
    table, row = pack.stock_row(browser, DONOR_FOLDER, DONOR, BOX_COLUMN)
    return table, row, pack.row_content(browser, DONOR_FOLDER, table, row)


def collision_file(donor, rooms):
    """(file bytes, low, high); rooms: for each its boxes, [(low, high, openings)], and its floors above the lowest, [(low, high)], in the
    interior's own coordinates."""
    boxes = []
    for number, (parts, floors) in enumerate(rooms, 1):
        boxes += [(np.array(low), np.array(high), FLOOR_SURFACE | number << ROOM_SHIFT) for low, high in floors]
        ends = [(np.array(low), np.array(high)) for low, high, _ in parts]
        for i, (own, (_, _, openings)) in enumerate(zip(ends, parts)):
            boxes += [(low, high, surface | number << ROOM_SHIFT) for low, high, surface in plates(
                *own, [*openings, *joins(*own, ends[:i] + ends[i + 1:])], corners=0 if len(parts) > 1 else THICKNESS)]
    low, high = np.min([b[0] for b in boxes], axis=0), np.max([b[1] for b in boxes], axis=0)
    centre, half = (low + high) / 2, (high - low) / 2
    step = half / STEPS
    tree, leaves = tree_over(len(boxes))
    materials = sorted({b[2] for b in boxes})

    corners = np.array([[(ends[corner[k]][k]) for k in range(3)] for *ends, _ in boxes for corner in ALTERNATE_CORNERS])
    corner_steps = np.rint((corners - centre) / step).astype('<i2')
    primitives = b''.join(struct.pack('<I4HI', BOX_KIND << 24, *range(4 * i, 4 * i + 4), 0xFFFFFFFF) for i in range(len(boxes)))
    nodes = b''
    for node, held in zip(tree, leaves):
        node_low = np.min([boxes[i][0] for i in held], axis=0)
        node_high = np.max([boxes[i][1] for i in held], axis=0)
        steps = [*np.floor((node_low - centre) / step), *np.ceil((node_high - centre) / step)]
        nodes += struct.pack('<6h2H', *(int(max(-STEPS, min(STEPS, s))) for s in steps), *node)

    out = bytearray(donor)
    resource = rpf9_model.Resource(donor, len(donor))
    part = resource.deref(resource.deref(CHILDREN_AT))
    part_tree = resource.deref(part + TREE_AT)

    def append(pointer_at, data):
        struct.pack_into('<Q', out, pointer_at, VIRTUAL_BASE + len(out))
        out.extend(data + bytes(pack.align(len(data)) - len(data)))

    def put(at, layout, *values):
        struct.pack_into(layout, out, at, *values)

    append(part + PRIMITIVES_AT, primitives)
    append(part + VERTICES_AT, corner_steps.tobytes())
    append(part + MATERIALS_AT, struct.pack('<%dQ' % len(materials), *materials))
    append(part + MATERIAL_INDICES_AT, bytes(materials.index(b[2]) for b in boxes))
    append(part_tree + TREE_NODES_AT, nodes)
    for at, count in ((CORNER_COUNT_AGAIN_AT, len(corners)), (VERTEX_COUNT_AT, len(corners)), (PRIMITIVE_COUNT_AT, len(boxes)),
                      (MATERIAL_COUNT_AT, len(materials))):
        put(part + at, '<I', count)
    put(part + SCALE_AT, '<3f', *step)
    put(part + OFFSET_AT, '<3f', *centre)
    put(part_tree + TREE_COUNTS_AT, '<2I', len(tree), len(tree))
    for at, values in ((TREE_MIN, low), (TREE_MAX, high), (TREE_CENTRE, centre), (TREE_STEPS_PER_METRE, 1 / step), (TREE_STEP, step)):
        put(part_tree + at, '<3f', *values)
    for bound in (0, part):
        put(bound + RADIUS_AT, '<f', float(np.linalg.norm(half)))
        for at, values in ((BOX_MAX_AT, high), (BOX_MIN_AT, low), (CENTRE_AT, centre), (MASS_CENTRE_AT, centre)):
            put(bound + at, '<3f', *values)
    if len(out) > pack.PAGE:
        out += bytes(-len(out) % pack.PAGE)               # nothing may lie across the last whole page: see BlockWriter.finish
    return bytes(out), low, high
