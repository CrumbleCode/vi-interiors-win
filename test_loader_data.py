"""Check that an occluder box, which is stored along its own axes, is found where it is on the map.

usage: test_loader_data.py
"""
import numpy as np

import loader_data

QUARTER_TURN = [[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0]]    # the box's own x runs along the map's y, its y along minus x


def test_a_turned_box_is_found_where_it_is_on_the_map():
    low, high = [10, 20, 1, 1], [12, 25, 4, 1]                # along its own axes
    corners = loader_data.box_corners(np.array([low, high, *QUARTER_TURN], dtype='f4'))
    assert corners.min(axis=0).tolist() == [-25, 10, 1]
    assert corners.max(axis=0).tolist() == [-20, 12, 4]


if __name__ == '__main__':
    test_a_turned_box_is_found_where_it_is_on_the_map()
    print('PASS')
