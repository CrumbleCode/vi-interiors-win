"""Check that the paper runs on from one piece of wall to the next, at one size. Needs no game.

usage: test_wall_paper.py
"""
import numpy as np

import wall_paper

UPRIGHT, FRONT = np.eye(3), np.array([[0.0, -1.0, 0.0]])
ON_ITS_HEAD = np.diag([-1.0, 1.0, -1.0])                 # half a turn round the line that sticks out of the wall


def paper_at(place, turn=UPRIGHT):
    """Where in the paper a place on the front of a wall is, in tiles, from the tile's corner; and whether it is upside down."""
    ends = np.array([place, place])
    coordinates, upside_down = wall_paper.laid(ends, np.repeat(FRONT, len(ends), axis=0), turn)
    return coordinates[0], upside_down[0]


def test_a_tile_has_its_size_in_metres():
    foot, head = [0, 0, 0], [wall_paper.TILE * 2, 0, wall_paper.TILE]
    coordinates, _ = wall_paper.laid(np.array([foot, head], dtype=float), np.repeat(FRONT, 2, axis=0), UPRIGHT)
    assert np.abs(coordinates[1] - coordinates[0]).tolist() == [2, 1]


def test_a_hanging_piece_continues_the_one_beside_it():
    seam = [1.3, 0, 0.8]
    upright, _ = paper_at(seam)
    hanging, upside_down = paper_at(seam, ON_ITS_HEAD)
    assert upside_down                                   # so its normals are turned too
    difference = upright - hanging
    assert np.allclose(difference, np.round(difference))    # whole tiles apart: the same spot of the paper


if __name__ == '__main__':
    test_a_tile_has_its_size_in_metres()
    test_a_hanging_piece_continues_the_one_beside_it()
    print('PASS')
