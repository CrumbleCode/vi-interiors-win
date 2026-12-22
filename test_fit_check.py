"""Checks of fit_check.py on a made-up room, and of how rooms.py lays pieces. Needs no game. usage: test_fit_check.py"""
import contextlib
import io
import json
import os
import tempfile

import numpy as np

import fit_check
import rooms

ROOM = {'low': [0, 0, 0], 'high': [6, 4, 2.5]}                               # metres
DOOR = {'side': 'south', 'low': [2.5, 0, 0], 'high': [3.5, 0, 2.2]}
WALL, CHEST = 'prefab_am_wall_partition_04c', 'prop_am_chest'
CUBE = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
CUBE_FACES = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])


def box(model, low, high):
    return {'model': model, 'position': low, 'rotation': [0, 0, 0, 1], 'size': [b - a for a, b in zip(low, high)]}


def verdict(items, building=None):
    """What fit_check prints about a room with these boxes in it; building: a box of the stock building."""
    with tempfile.TemporaryDirectory() as folder:
        arrays = {name: value for model in (WALL, CHEST) for name, value in ((model + '_points', CUBE), (model + '_triangles', CUBE_FACES))}
        if building:
            low, high = np.array(building)
            arrays.update(building_points=low + CUBE * (high - low), building_triangles=CUBE_FACES)
        np.savez(os.path.join(folder, 'meshes.npz'), **arrays)
        with open(os.path.join(folder, 'scene.json'), 'w') as out:
            json.dump({'building': 'house' if building else None, 'items': items, 'rooms': [ROOM], 'openings': [DOOR]}, out)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            fit_check.main(folder)
        return printed.getvalue()


def covers(pieces, low, length, piece):
    ends = [low, *(start + piece for start in pieces)]
    return pieces[0] <= low and ends[-1] >= low + length and all(start <= end for start, end in zip(pieces, ends))


def main():
    chest = box(CHEST, [5, 3, 0], [5.8, 3.8, 1])
    inner_wall = box(WALL, [0, 2.4, 0], [6, 2.6, 2.5])
    results = {
        'a right room has no problems': 'PROBLEM' not in verdict([chest]),
        'a chest before the door blocks it': 'the way in is blocked' in verdict([box(CHEST, [2, 0.2, 0], [4, 1.5, 1])]),
        'a room without a doorway cannot be reached': 'cannot be reached' in verdict([inner_wall]),
        'a chest in a wall is found': 'in a wall' in verdict([inner_wall, box(CHEST, [1, 2, 0], [2, 3, 1])]),
        'two chests in one place are listed': 'LOOK' in verdict([chest, box(CHEST, [5.2, 3.1, 0], [5.9, 3.9, 1])]),
        'a pillar of the building in the room is found': 'of the building are in the room' in verdict([chest], ([1, 1, 0], [1.5, 1.5, 2])),
        'a building round the room is no problem': 'PROBLEM' not in verdict([chest], ([-1, -1, -1], [7, 5, 4])),
        'pieces cover a length of 7.8 with 4.1 each': covers(rooms.starts(-2, 7.8, 4.1), -2, 7.8, 4.1),
        'one piece covers a shorter length': covers(rooms.starts(-2, 3, 4.1), -2, 3, 4.1),
    }
    for label, passed in results.items():
        print('PASS ' if passed else 'FAIL ', label)
    print('ALL OK' if all(results.values()) else 'FAILED')
    return 0 if all(results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
