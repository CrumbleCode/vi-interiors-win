"""Checks of the places and turns the builders work with. Needs no game. usage: test_geometry.py"""
import itertools
import math

import numpy as np

import build_layout_pack as layout_pack
import building_cut
import rooms

QUARTER_TURN = [0, 0, math.sqrt(0.5), math.sqrt(0.5)]                      # counterclockwise
POINT, PLACE = [1.0, 2.0, 3.0], [100.0, 200.0, 300.0]


def close(a, b):
    return np.allclose(a, b, atol=1e-6)


def main():
    axes = [np.array(axis) * sign for axis in np.eye(3) for sign in (1, -1)]
    frames = [(x, y, np.cross(x, y)) for x, y in itertools.product(axes, axes) if abs(np.dot(x, y)) < 0.5]
    results = {
        'a building placed straight is only moved': close(building_cut.placed({'position': PLACE}, [POINT]), [[101, 202, 303]]),
        'a turned one is turned about its own origin': close(building_cut.placed({'position': PLACE, 'rotation': QUARTER_TURN}, [POINT]), [[98, 201, 303]]),
        'a scaled one is scaled before it is turned': close(building_cut.placed(
            {'position': PLACE, 'rotation': QUARTER_TURN, 'scale': [2, 3]}, [POINT]), [[96, 202, 309]]),
        'turn_of lays the axes along any of the 24 ways a box can lie': len(frames) == 24 and all(
            close([layout_pack.rotated(rooms.turn_of(*frame), axis) for axis in np.eye(3)], frame) for frame in frames),
    }
    for label, passed in results.items():
        print('PASS ' if passed else 'FAIL ', label)
    print('ALL OK' if all(results.values()) else 'FAILED')
    return 0 if all(results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
