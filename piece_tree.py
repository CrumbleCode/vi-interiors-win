"""The search tree over numbered pieces that both the shell and the collision of an interior use.

A leaf is (first piece, count); a node above others is (nodes in it, itself included, 0), its parts following it.
"""
LEAF_PIECES = 4


def tree_over(count, first=0):
    """(nodes, the pieces each node holds)"""
    pieces = range(first, first + count)
    if count <= LEAF_PIECES:
        return [(first, count)], [pieces]
    half = (count // 2 + LEAF_PIECES - 1) // LEAF_PIECES * LEAF_PIECES
    left, left_pieces = tree_over(half, first)
    right, right_pieces = tree_over(count - half, first + half)
    nodes = left + right
    return [(len(nodes) + 1, 0)] + nodes, [pieces] + left_pieces + right_pieces
