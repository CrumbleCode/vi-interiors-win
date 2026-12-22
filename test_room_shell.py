"""Checks of room_shell. usage: test_room_shell.py

The same sums are worked out for every group of a stock shell and compared with what it stores; then a shell of our own
is read back and asked, by its mesh alone, which points are inside.
"""
import json
import struct

import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
import room_shell
import rpf9_fs
from test_interior_pack import check

ROOMS, MESH = '0xcd20d7a8', '0x415dd96e'
CENTRES, NODES, SUMS, CORNERS, TRIANGLES = '0x3494302f', '0xc618b2b7', '0x4f3fa9f0', '0xc2515038', '0xe4c293ef'
OUR_ROOMS = [[([-3, -4, 0], [3, 4, 3]), ([0, 4, 0], [1, 4.2, 2])], [([3, -4, 0], [5, 4, 3])]]      # the first has a doorway


def mesh_of(room):
    mesh = room[MESH]
    corners = np.array([c[:3] for c in mesh[CORNERS]])
    triangles = np.array([list(t.values())[-1] for t in mesh[TRIANGLES]])
    nodes = [(n['0xe492ee45'], n['0xdf8f5d27']) for n in mesh[NODES]]
    centres = np.array([list(c.values())[-1] for c in mesh[CENTRES]])
    return corners, triangles, nodes, centres


def room_numbers(content, system_size):
    """From the bytes: the decoder shows these whole numbers as 0.0."""
    writer = layout_pack.BlockWriter(content, system_size)
    block = writer.resource.blocks[writer.block_of(room_shell.ROOM) - 1]
    records = range(block['pos'], block['pos'] + block['size'], room_shell.ROOM_SIZE)
    return [struct.unpack_from('<I', content, at + room_shell.ROOM_NUMBER_AT)[0] for at in records]


def triangles_under(nodes, i):
    first, count = nodes[i]
    if count:
        return list(range(first, first + count))
    held, part = [], i + 1
    while part < i + first:
        held += triangles_under(nodes, part)
        part += 1 if nodes[part][1] else nodes[part][0]
    return held


def groups_agree(room):
    corners, triangles, nodes, centres = mesh_of(room)
    ours = np.array([room_shell.group(corners, triangles[triangles_under(nodes, i)])[0] for i in range(len(nodes))])
    return np.allclose(ours, centres, rtol=2e-3, atol=2e-3)


def is_inside(room, point):
    """By the solid angle the mesh fills, seen from the point: all of it inside, none outside."""
    corners, triangles, _, _ = mesh_of(room)
    a, b, c = np.moveaxis(corners[triangles] - point, 1, 0)
    la, lb, lc = (np.linalg.norm(v, axis=1) for v in (a, b, c))
    top = np.einsum('ij,ij->i', a, np.cross(b, c))
    bottom = la * lb * lc + (a * b).sum(1) * lc + (b * c).sum(1) * la + (c * a).sum(1) * lb
    return abs(2 * np.arctan2(top, bottom).sum() / (4 * np.pi)) > 0.5


def main():
    browser = rpf9_fs.Browser()
    stock_content, stock, stock_system_size = pack.read_map(browser, room_shell.TEMPLATE)
    ok = check('our sums are those of a stock shell, for every group', all(map(groups_agree, stock[ROOMS])),
               '%d groups' % len(stock[ROOMS][0][MESH][NODES]))
    made = room_shell.shell_file(browser, OUR_ROOMS)
    with open(rpf9_fs.PSO_NAMES) as names_file:
        tree = rpf9_fs.decode_json(made, json.load(names_file), len(made))
    ok &= check('our shell has its rooms', len(tree[ROOMS]) == len(OUR_ROOMS))
    ok &= check('a stock shell numbers its rooms from 1, as 0 is the outside',
                room_numbers(stock_content, stock_system_size) == list(range(1, len(stock[ROOMS]) + 1)))
    ok &= check('and so does ours', room_numbers(made, len(made)) == [1, 2], room_numbers(made, len(made)))
    ok &= check('its groups agree with its mesh', all(map(groups_agree, tree[ROOMS])))
    points = {(0, 0, 1): 0, (-2.9, 3.9, 2.9): 0, (0.5, 4.1, 1): 0, (0.5, 4.1, 2.5): None, (4, 0, 1): 1, (0, 0, 3.5): None, (6, 0, 1): None}
    answers = {p: next((i for i, room in enumerate(tree[ROOMS]) if is_inside(room, np.array(p))), None) for p in points}
    ok &= check('points are inside the room they should be', answers == points, answers)
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
