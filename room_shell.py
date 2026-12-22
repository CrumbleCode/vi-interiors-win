"""The shell file of an interior (resource version 11): a closed mesh round each room, for telling what is inside.

Every stock interior has one under its own name; the game crashes on an interior without it. A room's mesh has its
faces pointing inwards and a tree of triangle groups over it. Per group, checked on stock files:
  centre    the area-weighted centre of its triangles, and 4 times the squared distance to its farthest corner
  sums      the sum of its triangles' area vectors; the sum of (triangle centre - group centre) x area vector
  node      a leaf is {first triangle, count}; a group of groups {nodes in it, itself included, 0}, its parts following
Here a room is boxes side by side, itself and the depth of its doorways: 12 triangles each.
"""
import itertools
import struct

import toolset  # noqa: F401  puts the toolset on the path
import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
from piece_tree import tree_over

TEMPLATE = 'levels/levels/americas/map/environment/island_01/city/port/po_metadata/#50d17e1157c95681'
ROOM, CENTRE, NODE, SUMS, TRIANGLE, CORNER = 0x2A27943C, 0x960FA692, 0x7A8062AC, 0x789C82FA, 0xD4D0A753, 0x33
ROOM_LIST, ROOT_BOX = '0xcd20d7a8', 0xDE231D21
ROOM_SIZE, ROOM_NUMBER_AT, ROOM_LISTS_AT, ROOM_BOX_AT = 128, 0, 16, 96   # lists: centres, nodes, sums, corners, triangles
FIRST_ROOM = 1                                               # room 0 is the outside: the game takes nobody to be in it
BOX_MARGIN = 0.01                                            # metres the stock boxes stand off the mesh
REACH = 4                                                    # squared distances are stored times this


def box_mesh(low, high):
    """(8 corners, 12 triangles) of a box, its faces pointing inwards."""
    corners = np.array(list(itertools.product(*zip(low, high))), dtype=np.float64)
    triangles = []
    for axis, side in itertools.product(range(3), (0, 1)):
        face = [i for i in range(8) if (i >> (2 - axis) & 1) == side]
        for triangle in ((face[0], face[1], face[2]), (face[1], face[3], face[2])):
            a, b, c = corners[list(triangle)]
            inwards = corners.mean(axis=0) - a
            triangles.append(triangle if np.dot(np.cross(b - a, c - a), inwards) > 0 else triangle[::-1])
    return corners, np.array(triangles)


def group(corners, triangles):
    """(centre and reach, sums) of a group of triangles, as stored."""
    points = corners[triangles]
    areas = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]) / 2
    weights, centres = np.linalg.norm(areas, axis=1), points.mean(axis=1)
    centre = (centres * weights[:, None]).sum(axis=0) / weights.sum()
    reach = REACH * ((points.reshape(-1, 3) - centre) ** 2).sum(axis=1).max()
    total = areas.sum(axis=0)
    moments = (centres - centre).T @ areas
    sums = np.zeros((4, 4))
    sums[0] = [*total, total[0]]
    sums[1:, :3] = moments
    return [*centre, reach], sums


def box_bytes(low, high):
    return struct.pack('<8f', *(v - BOX_MARGIN for v in low), high[0], *(v + BOX_MARGIN for v in high), high[0])


def shell_file(browser, rooms):
    """The file's bytes; rooms: a list of boxes [(low, high)] for each, in the interior's own coordinates."""
    content, _, system_size = pack.read_map(browser, TEMPLATE)
    writer = layout_pack.BlockWriter(content, system_size)
    block = {kind: writer.block_of(kind) for kind in (ROOM, CENTRE, NODE, SUMS, TRIANGLE, CORNER)}
    for number in block.values():
        writer.clear(number)

    records = b''
    for number, boxes in enumerate(rooms, FIRST_ROOM):
        meshes = [box_mesh(low, high) for low, high in boxes]
        corners = np.concatenate([mesh[0] for mesh in meshes])
        triangles = np.concatenate([mesh[1] + 8 * i for i, mesh in enumerate(meshes)])
        nodes, held = tree_over(len(triangles))
        groups = [group(corners, triangles[list(h)]) for h in held]
        lists = ((CENTRE, len(nodes), b''.join(struct.pack('<4f', *centre) for centre, _ in groups)),
                 (NODE, len(nodes), b''.join(struct.pack('<2H', *node) for node in nodes)),
                 (SUMS, len(nodes), b''.join(sums.astype('<f4').tobytes() for _, sums in groups)),
                 (CORNER, len(corners), b''.join(struct.pack('<4f', *corner, 0) for corner in corners)),
                 (TRIANGLE, len(triangles), triangles.astype('<u2').tobytes()))
        record = bytearray(ROOM_SIZE)
        struct.pack_into('<I', record, ROOM_NUMBER_AT, number)
        for i, (kind, count, data) in enumerate(lists):
            struct.pack_into('<QHH', record, ROOM_LISTS_AT + 16 * i, writer.add(block[kind], data), count, count)
        record[ROOM_BOX_AT:] = box_bytes(corners.min(axis=0), corners.max(axis=0))
        records += record
    out = bytearray(writer.finish({ROOM_LIST: (writer.add(block[ROOM], records), len(rooms))}))

    root = writer.resource.root_block()
    at = root['pos'] + layout_pack.field_offsets(writer.resource.structs[root['type']])[ROOT_BOX]
    low, high = np.min([low for boxes in rooms for low, _ in boxes], axis=0), np.max([high for boxes in rooms for _, high in boxes], axis=0)
    out[at:at + 32] = box_bytes(low, high)
    return bytes(out)
