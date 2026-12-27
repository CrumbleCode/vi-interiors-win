"""The doors of a building as one sees them. The survey only knows a door by a block of collision of the size of a leaf, and many front doors have none:
there the wall goes on behind the door. Here a door is a loose upright piece of the building's model, of the size of a door."""
import numpy as np

import build_room_pack as room_pack  # noqa: E402

JOINED = 0.005                                           # metres: corners this near are one
DEEPEST = 0.30
SINGLE, DOUBLE = (0.70, 1.55), (1.55, 2.2)               # how wide, with the frame that is often of one piece with it; the latter also slide, and are of glass
GATE = (2.7, 6.0), (2.3, 3.3)                            # a garage door: how wide and how high
HIGH = 1.85, 2.5
FILLED = 0.55                                            # of its outline, at least: a frame alone is no door
LEAF = 1.0, 2.13                                         # what hangs in such a frame
SAME = 0.9                                               # metres between two finds of one door
PLAIN = 4                                                # triangles: a pane of glass or a painted board, not a door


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


def seen(triangles, gates=False):
    """[(middle, size, how many triangles)] of what looks like a door, square to the axes that the triangles are in. gates: garage doors in place of those."""
    if not len(triangles):
        return []
    number, out = pieces(triangles), []
    order = np.argsort(number, kind='stable')
    for group in np.split(order, np.flatnonzero(np.diff(number[order])) + 1):
        corners = triangles[group]
        low, high = corners.reshape(-1, 3).min(axis=0), corners.reshape(-1, 3).max(axis=0)
        size = high - low
        along = int(np.argmax(size[:2]))
        wide, deep = size[along], size[1 - along]
        widths, heights = GATE if gates else ((SINGLE[0], DOUBLE[1]), HIGH)
        if deep > DEEPEST or not widths[0] <= wide <= widths[1] or not heights[0] <= size[2] <= heights[1] or (len(group) <= PLAIN and deep < 0.02):
            continue
        if np.abs(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])[:, 1 - along]).sum() / 2 < FILLED * wide * size[2]:
            continue
        leaf = size.copy()
        if gates and (size[2] < 2.5 and wide < 4.5 or np.median(corners[:, :, 2].max(axis=1) - corners[:, :, 2].min(axis=1)) > 1.6):
            continue                                     # large panes from the floor up
        if wide <= SINGLE[1]:
            leaf[along], leaf[2] = min(wide, LEAF[0]), min(size[2], LEAF[1])
        middle = (low + high) / 2
        middle[2] = low[2] + leaf[2] / 2
        out.append((middle, leaf, len(group)))
    return sorted(out, key=lambda one: -one[2])


def doors_of(building, known):
    """[(middle, size)] of the doors that one sees and that are not among the known ones, as the survey gives them."""
    found = []
    for middle, size, _ in seen(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3)):
        if all(np.linalg.norm(middle - other[0]) > SAME for other in (*known, *found)):
            found.append((middle, size))
    return found


def with_wide(building, known):
    """The known doors, with each glass door of two leaves as one: the survey takes its panes for two narrow doors side by side, or finds only one."""
    wide = []
    for middle, size, _ in seen(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3)):
        if max(size[:2]) > 1.9 and all(np.linalg.norm(middle - other[0]) > SAME for other in wide):
            wide.append((middle, size))
    out = list(wide)
    for middle, size in known:
        along = int(size[1] > size[0])
        if not any(abs(middle[along] - at[along]) < its[along] / 2 and abs(middle[1 - along] - at[1 - along]) < 0.35 and abs(middle[2] - at[2]) < 0.6 for at, its in wide):
            out.append((middle, size))
    return out


def gates_of(building):
    """[(middle, size)] of its garage doors, each once."""
    found = []
    for middle, size, _ in seen(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3), gates=True):
        if all(np.linalg.norm(middle - other[0]) > SAME for other in found):
            found.append((middle, size))
    return found
