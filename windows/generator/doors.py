"""Whether one can walk in through the outer doors, and what to do about the walls that are in the way.

Upstream's tools take the pieces of a building's collision away that lie whole in a doorway: a fake door. Many buildings have more there. A
door that is a bit larger than the opening, or a whole side of the house that is one box, right through the door. The door is moved aside
as upstream does, and of the wall the end is pulled back as far as the door post: a box is stored as four of its corners, so two of them move.
"""
import numpy as np

import build_layout_pack as layout_pack
import build_room_pack as room_pack
import doorway_panels
import loader_data

BOX = 3
HALF_WIDE, LOW, HIGH, BEFORE, BEHIND = 0.33, 0.3, 1.75, 1.0, 0.05     # of the space that somebody who walks in needs, round the middle
POST = 0.5                                              # from the middle of the door to its post
DOOR = 2.0                                              # what is not wider than this is a door, not a wall
REACH = 0.7                                             # how far a side of the house may go on beyond the rooms when it is taken away


class Way:
    """The way in through one doorway, in the layout's coordinates."""

    def __init__(self, layout, doorway):
        room = layout['rooms'][0]
        low, high = np.array(doorway['low'], float), np.array(doorway['high'], float)
        self.doorway, self.middle = doorway, (low + high) / 2
        self.across = 1 if high[0] - low[0] > high[1] - low[1] else 0       # the axis one walks along
        self.along = 1 - self.across
        self.inward = 1 if self.middle[self.across] < (room['low'][self.across] + room['high'][self.across]) / 2 else -1
        wall = room['low' if self.inward > 0 else 'high'][self.across]
        self.low, self.high = self.middle.copy(), self.middle.copy()
        self.low[self.along] -= HALF_WIDE
        self.high[self.along] += HALF_WIDE
        self.low[self.across], self.high[self.across] = sorted((wall - self.inward * BEFORE, wall + self.inward * BEHIND))
        self.low[2], self.high[2] = layout['origin'][2] + LOW, layout['origin'][2] + HIGH
        self.room = room['low'][self.along], room['high'][self.along]
        counts = [81 if axis == self.across else 13 for axis in range(3)]
        self.points = np.stack(np.meshgrid(*(np.linspace(self.low[a], self.high[a], counts[a]) for a in range(3))), -1).reshape(-1, 3)


def axes_of(corners):
    """The middle of a box and half of each of its sides, from the four corners it is stored as."""
    a, b, c, d = corners
    return corners.mean(axis=0), np.array([(a + b - c - d) / 4, (a + c - b - d) / 4, (a + d - b - c) / 4])


def in_the_way(pieces, way, gone):
    """The pieces that somebody who walks in runs into. gone: marks the corners that are moved."""
    if not pieces.owned:
        return []
    moved = pieces.that_have(gone, np.logical_and)
    out = []
    for piece in np.nonzero((pieces.lows <= way.high).all(axis=1) & (pieces.highs >= way.low).all(axis=1) & ~moved)[0]:
        corners = pieces.places[pieces.owned[piece]]
        if pieces.kinds[piece] == BOX:
            middle, sides = axes_of(corners)
            if not np.all([np.abs((way.points - middle) @ side) <= side @ side + 1e-9 for side in sides], axis=0).any():
                continue
        elif pieces.kinds[piece] == 0 and not doorway_panels.cuts_box(corners, way.low, way.high):
            continue
        out.append(int(piece))
    return out


def steps(pieces, way):
    """A move in metres, in the layout's coordinates, as whole steps of the file's."""
    return np.round(np.array(layout_pack.rotated(room_pack.rotation_of(pieces.layout), way)) @ np.linalg.inv(pieces.transform[:3, :3]) / pieces.scale).astype(int)


def cleared(pieces, way, piece):
    """[(corners, shift)] that take one box out of the way; None if that cannot be done."""
    owned = np.array(pieces.owned[piece])
    if pieces.kinds[piece] != BOX or np.isin(pieces.flat, owned).sum() != len(owned):
        return None
    corners = pieces.places[owned]
    ends = corners[:, way.along]
    low, high = ends.min(), ends.max()
    if high - low <= DOOR:
        return [(owned, steps(pieces, way.doorway['aside']))]
    _, sides = axes_of(corners)
    long = sides[np.argmax(np.linalg.norm(sides, axis=1))]
    if abs(long[way.along]) < 0.995 * np.linalg.norm(long):
        return None
    left, right = way.middle[way.along] - POST - low, high - way.middle[way.along] - POST
    # The shorter part goes. Behind it there have to be our own walls, or one could walk into the building there.
    if left < right:
        near, target, beyond = ends < (low + high) / 2, way.middle[way.along] + POST, way.room[0] - low
    else:
        near, target, beyond = ends > (low + high) / 2, way.middle[way.along] - POST, high - way.room[1]
    if beyond > REACH or near.sum() != 2:
        return None
    move = np.zeros(3)
    move[way.along] = target - ends[near].mean()
    return [(owned[near], steps(pieces, move))]


def clear(layout, data, files):
    """Adds to the building's panels what opens its doors. The doors that stay shut: [(which, how many pieces are in the way)]."""
    panels, shut = data['building']['panels'], []
    for number, doorway in enumerate(d for d in layout['doorways'] if 'aside' in d):
        way, left = Way(layout, doorway), 0
        for name, resource in files(layout, {'low': way.low, 'high': way.high}):
            for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
                pieces = doorway_panels.Pieces(layout, resource, part, at, transform)
                gone = np.zeros(len(pieces.stored), bool)
                for panel in panels:
                    if panel['file'] == name and tuple(panel['part']) == tuple(part):
                        gone[[corner[0] for corner in panel['corners']]] = True
                for piece in in_the_way(pieces, way, gone):
                    moves = cleared(pieces, way, piece)
                    if moves is None or gone[pieces.owned[piece]].any() or any(
                            np.abs(pieces.stored[corners] + shift).max() > doorway_panels.STEP_LIMIT for corners, shift in moves):
                        left += 1
                        continue
                    for corners, shift in moves:
                        panels.append({'file': name, 'part': list(part), 'shift': shift.astype('<i2').tolist(),
                                       'corners': [[int(c), *pieces.stored[c].tolist()] for c in corners]})
                        gone[corners] = True
        if left:
            shut.append((number, left))
    return shut
