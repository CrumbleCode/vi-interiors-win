"""Checks of room_collision. usage: test_room_collision.py

The file made for a room with a doorway is read back with the toolset's collision reader, and compared with the rules
seen in the stock file it comes from.
"""
import struct

import numpy as np

import build_interior_pack as pack
import room_collision
import rpf9_bounds
import rpf9_fs
import rpf9_model
from pres_decode import VIRTUAL_BASE
from solid_copy import TREE_CENTRE, TREE_STEPS_PER_METRE
from test_interior_pack import check, MILLIMETRE

ROOM_LOW, ROOM_HIGH = (-3, -4, 0), (3, 4, 3)
DOORWAY = (1, True, np.array([0, 4.1, 0]), np.array([1.2, 4.1, 2.2]))      # in the north wall
NEXT_ROOM = ((3.4, -4, 0), (6, 4, 3), [])
MANY_FLOORS = 1500                             # enough for a file of more than one page


def part_of(data):
    resource = rpf9_model.Resource(data, len(data))
    return resource, resource.deref(resource.deref(rpf9_bounds.CHILDREN_AT))


def boxes_of(data):
    """[(low, high, material)] of the collision's boxes."""
    resource, part = part_of(data)
    bound = rpf9_bounds.read_bound(resource, part)
    indices = resource.deref(part + room_collision.MATERIAL_INDICES_AT)
    materials = resource.deref(part + room_collision.MATERIALS_AT)
    found = []
    for i, corners in enumerate(bound.boxes):
        points = rpf9_bounds.box_corners(bound.vertices[corners])
        material = struct.unpack_from('<Q', data, materials + 8 * data[indices + i])[0]
        found.append((points.min(axis=0), points.max(axis=0), material))
    return found


def solid_at(boxes, point):
    return any((low <= point).all() and (point <= high).all() for low, high, _ in boxes)


def tree_holds(data, boxes):
    """Whether every box lies in the leaf that lists it and in every node above it, and is listed once."""
    resource, part = part_of(data)
    tree = resource.deref(part + room_collision.TREE_AT)
    nodes = resource.deref(tree + room_collision.TREE_NODES_AT)
    count = struct.unpack_from('<I', data, tree + room_collision.TREE_COUNTS_AT)[0]
    centre, steps = (np.array(struct.unpack_from('<3f', data, tree + at)) for at in (TREE_CENTRE, TREE_STEPS_PER_METRE))
    listed, above = [], []
    for i in range(count):
        *ends, first, held = struct.unpack_from('<6h2H', data, nodes + 16 * i)
        low, high = np.array(ends[:3]) / steps + centre - MILLIMETRE, np.array(ends[3:]) / steps + centre + MILLIMETRE
        above = [node for node in above if i < node[0]]
        if not held:
            above.append((i + first, low, high))
            continue
        for box in range(first, first + held):
            listed.append(box)
            if not all((a <= boxes[box][0]).all() and (boxes[box][1] <= b).all() for a, b in [(low, high)] + [n[1:] for n in above]):
                return False
    return sorted(listed) == list(range(len(boxes)))


def main():
    donor = room_collision.donor_file(rpf9_fs.Browser())[2]
    made, low, high = room_collision.collision_file(donor, [([(ROOM_LOW, ROOM_HIGH, [DOORWAY])], []), ([NEXT_ROOM], [])])
    boxes = boxes_of(made)
    ok = check('the file can be read back', len(boxes) > 0, '%d boxes' % len(boxes))
    wall = room_collision.THICKNESS / 2
    solid = {'floor': (0, 0, -wall), 'ceiling': (0, 0, 3 + wall), 'west wall': (-3 - wall, 0, 1), 'south wall': (0, -4 - wall, 1),
             'beside the door': (-1, 4 + wall, 1), 'over the door': (0.6, 4 + wall, 2.6), 'floor of the doorway': (0.6, 4 + wall, -wall)}
    open_space = {'middle of the room': (0, 0, 1), 'doorway': (0.6, 4 + wall, 1), 'outside': (0, 6, 1)}
    ok &= check('floor, ceiling and walls are solid', all(solid_at(boxes, np.array(p)) for p in solid.values()), list(solid))
    ok &= check('the room and its doorway are open', not any(solid_at(boxes, np.array(p)) for p in open_space.values()), list(open_space))
    rooms = [material >> room_collision.ROOM_SHIFT for _, _, material in boxes]
    in_first = [room for room, (box_low, box_high, _) in zip(rooms, boxes) if box_high[0] <= 3 + 2 * wall + MILLIMETRE]
    ok &= check('each surface is marked with the number of its room', set(rooms) == {1, 2} and set(in_first) == {1}, sorted(set(rooms)))
    ok &= check('its search tree holds every box once', tree_holds(made, boxes))
    resource, part = part_of(made)
    sizes = [struct.unpack_from('<3f', made, at + field) for at in (0, part) for field in (rpf9_bounds.BOX_MIN_AT, rpf9_bounds.BOX_MAX_AT)]
    ok &= check('its boxes are those of what it holds', np.allclose(sizes, [low, high] * 2, atol=MILLIMETRE))
    floors = [(np.array([-3, -4, 0.1 * i]), np.array([3, 4, 0.1 * i + 0.05])) for i in range(MANY_FLOORS)]
    large = room_collision.collision_file(donor, [([(ROOM_LOW, ROOM_HIGH, [])], floors)])[0]
    ok &= check('a large one is whole pages, for nothing to lie across the last', len(large) > pack.PAGE and not len(large) % pack.PAGE, '%d bytes' % len(large))
    ok &= check('and has all its boxes', len(boxes_of(large)) == 6 + MANY_FLOORS)
    changed = [at for at in range(0, len(donor), 8) if donor[at:at + 8] != made[at:at + 8]]
    pointers = [struct.unpack_from('<Q', made, at)[0] for at in range(0, len(donor), 8)]
    ok &= check('no pointer leads out of the file', all(p < VIRTUAL_BASE + len(made) for p in pointers if VIRTUAL_BASE <= p < VIRTUAL_BASE + (1 << 24)),
                '%d of %d words changed' % (len(changed), len(pointers)))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
