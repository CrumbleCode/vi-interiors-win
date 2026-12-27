"""Which triangles of a model hang together."""
import numpy as np

JOINED = 0.005                                           # metres: corners this near are one


def pieces(triangles):
    """The number of the loose piece that each triangle is of."""
    _, corner = np.unique(np.round(triangles.reshape(-1, 3) / JOINED).astype(np.int64), axis=0, return_inverse=True)
    corner = corner.reshape(-1, 3)
    lowest = np.arange(corner.max() + 1)
    while True:                                          # every corner gets the lowest number that it is joined to
        found, least = lowest.copy(), lowest[corner].min(axis=1)
        for i in range(3):
            np.minimum.at(found, corner[:, i], least)
        while (found != found[found]).any():
            found = found[found]
        if (found == lowest).all():
            return lowest[corner[:, 0]]
        lowest = found
