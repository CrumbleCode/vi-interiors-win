"""Whether one can walk in through the outer doors, and what to do about the walls that are in the way.

Upstream's tools take the pieces of a building's collision away that lie whole in a doorway: a fake door. Many buildings have more there. A
door that is a bit larger than the opening, or a whole side of the house that is one box, right through the door. The door is moved aside
as upstream does, and of the wall the end is pulled back as far as the door post: a box is stored as four of its corners, so two of them move.
"""
import math
import os
import re

import numpy as np

import build_layout_pack as layout_pack
import build_room_pack as room_pack
import doorway_panels
import loader_data
import rpf9_bounds as bounds
import survey_building as survey

from windows.generator import kept, pairs, stoop

TRIANGLE, CAPSULE, BOX, CYLINDER = 0, 2, 3, 4
HALF_WIDE, LOW, HIGH, BEFORE, BEHIND = 0.33, 0.3, 1.75, 1.0, 0.05     # of the space that somebody who walks in needs, round the middle
POST = 0.5                                              # from the middle of the door to its post
FRAME, FRAME_TALL = 2.4, 2.8                             # metres that such a group measures at most: across, and in height, as of the post of a sliding door
DOOR = 2.0                                              # what is not wider than this is a door, not a wall
ROUND, OVER, UNDER = 0.9, 1.5, 0.6                       # how far outside the rooms a piece of wall may lie that goes with one inside: beside, above, below
UNDER_FLOOR = 0.6                                        # metres below the floor that a loose rail goes
SLIVER, SHRUNK, INSIDE = 0.02, 0.01, 0.06               # metres that are left of a triangle; part that is left of a block; how far into a room something may still come
FLOOR_BEYOND, OUTSIDE, THICK = 0.35, 0.05, 0.2         # how far a room's own floor and somebody's feet reach over a gap; how far a sill goes outside; its thickness
STEP, DROP, FAR = 0.4, 0.55, (0.2, 0.4, 0.6, 0.8)        # how high somebody steps up; how far a threshold may be above what is outside; where to look, from the door
A_TREAD = 0.2                                            # how much lower the next place may be, 20 cm on, on a flight of steps
CELL, WIDE, AWAY = 0.2, 3.0, 2.6                         # looking for a way up to a door: size of a step, how far to look, how far off is outside
BODY, KNEE, HEAD, GAP = 0.27, 0.45, 1.7, 0.1             # half the width of somebody who walks; between which heights they run into something; metres between the points on a triangle
BESIDE, FRONT = 0.55, (-0.3, 1.3)                       # what stands this near the line one walks along, and so far before the door, is in the way
STEP_ROUND, STEP_OVER, FLAT = 0.5, 1.0, 0.15             # metres: what is narrower and lower than this, or as flat, one steps round or over
OVER_HEADS, SMALL_THING = 2.3, 0.7                       # metres: how far over a floor nothing is met any more, and how large a block may be that stays there
ROUND_HOUSE, COARSE, ON_LEGS = 14.0, 0.25, 1.8           # looking for a way to the ground: how far to look, in steps of so much; what is this much above the rest is a balcony
NICHE, LINTEL = 0.7, 0.04                                # a wall that goes on no further than this beside the doorway can go up, to so far above the door
YARD = 0.8                                               # metres: the least that is of any use before a door that is not the one to come in by
THICKEST, SQUARE, LEFT_OVER, WHOLE = 0.6, 0.998, 0.04, 0.85      # of a wall that can be built again: metres; how straight it stands; what is too little of it to matter; and
                                                        # what part of it a mesh has to fill
REACH = 0.7                                             # how far a side of the house may go on beyond the rooms when it is taken away


def floor_of(layout, doorway):
    """How high the floor is that a doorway leads to: that of the rooms, or of a storey above or a room below them that has a door of its own."""
    own = doorway['low'][2] + survey.THRESHOLD_DEEP + survey.ROUND_LEAF
    if doorway.get('raised'):                            # there are steps behind it (stoop.py)
        return own
    return layout['origin'][2] if abs(own - layout['origin'][2]) < 0.8 else own


def room_of(layout, doorway):
    """The room that a doorway leads to: the nearest that has its floor there."""
    middle, level = (np.array(doorway['low'], float) + doorway['high']) / 2, floor_of(layout, doorway) + 0.5
    rooms = [room for room in layout['rooms'] if 'low' in room]
    return min(rooms, key=lambda room: sum(max(low - v, 0, v - high) for v, low, high in zip((*middle[:2], level), room['low'], room['high'])))


def part_of(layout, doorway):
    """The part of its room that a doorway leads to: a villa has wings, and its rooms upstairs end before those below."""
    middle, level = (np.array(doorway['low'], float) + doorway['high']) / 2, floor_of(layout, doorway) + 0.5
    parts = room_of(layout, doorway).get('boxes') or [room_of(layout, doorway)]
    return min(parts, key=lambda part: sum(max(low - v, 0, v - high) for v, low, high in zip((*middle[:2], level), part['low'], part['high'])))


class Way:
    """The way in through one doorway, in the layout's coordinates."""

    def __init__(self, layout, doorway):
        room, level = part_of(layout, doorway), floor_of(layout, doorway)
        low, high = np.array(doorway['low'], float), np.array(doorway['high'], float)
        self.doorway, self.middle = doorway, (low + high) / 2
        self.across = 1 if high[0] - low[0] > high[1] - low[1] else 0       # the axis one walks along
        self.along = 1 - self.across
        self.inward = 1 if self.middle[self.across] < (room['low'][self.across] + room['high'][self.across]) / 2 else -1
        wall = room['low' if self.inward > 0 else 'high'][self.across]
        # From the middle to the posts: a doorway of two leaves is open as wide as they are.
        half = (high - low)[self.along] / 2 - survey.ROUND_FRAME
        self.post, free = (half, half - POST + HALF_WIDE) if 2 * half > pairs.WIDE else (POST, HALF_WIDE)
        self.top = high[2] - survey.ABOVE_FRAME
        self.low, self.high = self.middle.copy(), self.middle.copy()
        self.low[self.along] -= free
        self.high[self.along] += free
        self.low[self.across], self.high[self.across] = sorted((wall - self.inward * BEFORE, wall + self.inward * BEHIND))
        self.level, self.low[2], self.high[2] = level, level + LOW, level + HIGH
        self.room = room['low'][self.along], room['high'][self.along]
        counts = [81 if axis == self.across else 13 for axis in range(3)]
        self.apart = float((self.high - self.low)[self.across]) / (counts[self.across] - 1) / 2 + 1e-9
        self.points = np.stack(np.meshgrid(*(np.linspace(self.low[a], self.high[a], counts[a]) for a in range(3))), -1).reshape(-1, 3)


def sills(layout):
    """Adds the floor between the rooms and the outer doors. The rooms begin where all walls are clear, which can be 80 cm behind a door, and of a
    building that is one block inside nothing is left there: one fell through the ground."""
    for room in layout['rooms']:
        room.pop('floors', None)
    count = 0
    if layout.get('flight'):                             # the stairs of a villa (grand.py), as they are in the plan
        x, y, ground = layout['origin']
        layout['rooms'][0]['floors'] = [{'low': [round(a + x, 4), round(c + y, 4), round(ground - THICK, 4)], 'high': [round(b + x, 4), round(d + y, 4), round(ground + top, 4)]}
                                        for a, b, c, d, top in layout['flight']]
        count += len(layout['flight'])
    for a, b, c, d, foot, top in layout.get('outer_steps', ()):
        x, y, ground = layout['origin']
        layout['rooms'][0].setdefault('floors', []).append({'low': [round(a + x, 4), round(c + y, 4), round(ground + foot, 4)], 'high': [round(b + x, 4), round(d + y, 4), round(ground + top, 4)]})
        count += 1
    for doorway in layout['doorways']:
        if 'aside' not in doorway:
            continue
        way, room = Way(layout, doorway), room_of(layout, doorway)
        level = way.level
        wall = part_of(layout, doorway)['low' if way.inward > 0 else 'high'][way.across]
        ends = sorted((float(way.middle[way.across]) - way.inward * OUTSIDE, wall))
        if ends[1] - ends[0] - OUTSIDE < FLOOR_BEYOND and not doorway.get('raised'):       # steps are always needed, or one sinks into them
            continue
        low, high = [0.0, 0.0, level - THICK], [0.0, 0.0, level]
        low[way.across], high[way.across] = ends
        low[way.along], high[way.along] = float(way.middle[way.along]) - way.post - 0.1, float(way.middle[way.along]) + way.post + 0.1
        room.setdefault('floors', []).append({'low': [round(v, 4) for v in low], 'high': [round(v, 4) for v in high]})
        count += 1
        if doorway.get('raised'):
            part, ground = part_of(layout, doorway), layout['origin'][2]
            side = (('west', 'east') if way.across == 0 else ('south', 'north'))[way.inward < 0]
            wide = float(doorway['high'][way.along] - doorway['low'][way.along]) - 2 * survey.ROUND_FRAME
            x, y = layout['origin'][:2]                  # a whole hall (stoop.foyer) is kept as it is in the plan
            kept = [stoop.Block(a + x, b + x, c + y, d + y, top) for a, b, c, d, top in doorway.get('steps', ())]
            for block in kept or stoop.blocks(side, float(way.middle[way.along]), wall, wide, level - ground, (part['low'][0], part['high'][0], part['low'][1], part['high'][1])):
                room['floors'].append({'low': [block.x0, block.y0, round(ground - THICK, 4)], 'high': [block.x1, block.y1, round(ground + block.top, 4)]})
                count += 1
    return count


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
            # Half a step of the points to each side: some blocks are a centimetre thick, and would be between two points.
            if not np.all([np.abs((way.points - middle) @ side) <= side @ side + way.apart * np.linalg.norm(side) for side in sides], axis=0).any():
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
    if pieces.kinds[piece] in (CAPSULE, CYLINDER) and np.isin(pieces.flat, owned).sum() == len(owned):     # a rail across the glass: under the floor
        return [(owned, steps(pieces, np.array([0, 0, way.level - UNDER_FLOOR - pieces.places[owned][:, 2].max()])))]
    if pieces.kinds[piece] != BOX:
        return None
    if np.isin(pieces.flat, owned).sum() != len(owned):  # it shares a corner with the frame of a window beside it: the few that hang together go together
        group = together(pieces, piece)
        kinds = {kind for kind, of_it in zip(pieces.kinds, pieces.owned) if np.isin(of_it, group).any()}
        size = np.ptp(pieces.places[group], axis=0)
        return [(group, steps(pieces, way.doorway['aside']))] if kinds == {BOX} and size[:2].max() <= FRAME and size[2] <= FRAME_TALL else None
    corners = pieces.places[owned]
    ends = corners[:, way.along]
    low, high = ends.min(), ends.max()
    if high - low <= DOOR:
        return [(owned, steps(pieces, way.doorway['aside']))]
    beside = way.middle[way.along] - way.post - low, high - way.middle[way.along] - way.post
    ups = corners[:, 2]
    if max(beside) <= NICHE and ups.max() > way.top + 1 and way.room[0] < low and high < way.room[1]:
        near = ups < ups.mean()                          # the wall of a niche: what is above the door stays
        if near.sum() == 2 and np.ptp(ups[near]) < 0.05:
            return [(owned[near], steps(pieces, np.array([0, 0, way.top + LINTEL - ups[near].mean()])))]
    _, sides = axes_of(corners)
    long = sides[np.argmax(np.abs(sides[:, way.along]))]     # not the longest: a wall over two storeys is higher than it is wide
    if abs(long[way.along]) < 0.995 * np.linalg.norm(long):
        return None
    left, right = way.middle[way.along] - way.post - low, high - way.middle[way.along] - way.post
    # The shorter part goes. Behind it there have to be our own walls, or one could walk into the building there.
    if left < right:
        near, target, beyond = ends < (low + high) / 2, way.middle[way.along] + way.post, way.room[0] - low
    else:
        near, target, beyond = ends > (low + high) / 2, way.middle[way.along] - way.post, high - way.room[1]
    if beyond > REACH or near.sum() != 2:
        return None
    move = np.zeros(3)
    move[way.along] = target - ends[near].mean()
    return [(owned[near], steps(pieces, move))]


def filled(low, high, holes):
    """[(low, high)] of the rectangles that together are the one from low to high, without the holes [(low, high)] in it."""
    cuts = sorted({low[0], high[0], *(min(max(end[0], low[0]), high[0]) for hole in holes for end in hole)})
    out = []
    for first, last in zip(cuts, cuts[1:]):
        if last - first < 0.01:
            continue
        up = low[1]
        for a, b in sorted((hole[0][1], hole[1][1]) for hole in holes if hole[0][0] < (first + last) / 2 < hole[1][0]):
            if a - up > LEFT_OVER:
                out.append(((first, up), (last, a)))
            up = max(up, b)
        if high[1] - up > LEFT_OVER:
            out.append(((first, up), (last, high[1])))
    return out


def together(pieces, piece):
    """All corners of the triangles that hang together with one of them."""
    have = np.zeros(len(pieces.places), bool)
    have[pieces.owned[piece]] = True
    count = [len(owned) for owned in pieces.owned]
    while True:
        more = have.copy()
        more[pieces.flat[np.repeat(pieces.that_have(have, np.logical_or), count)]] = True
        if (more == have).all():
            return np.flatnonzero(have)
        have = more


def built_again(pieces, ways, way, piece):
    """For a block of wall that no shorter piece can be made of, as it goes on far beyond the rooms or has several doors in it: ([(corners, shift)] that take
    all of it away, the boxes that stand in its place: all of the wall, but for its doors, the pieces that are gone). None if that cannot be done."""
    along, across, mesh = way.along, way.across, pieces.kinds[piece] == TRIANGLE
    if not mesh and pieces.kinds[piece] != BOX:
        return None
    owned = together(pieces, piece) if mesh else np.array(pieces.owned[piece])
    corners = pieces.places[owned]
    low, high, ends = corners.min(axis=0), corners.max(axis=0), corners[:, along]
    if high[across] - low[across] > THICKEST:
        return None
    if mesh:
        its = np.nonzero(pieces.that_have(np.isin(np.arange(len(pieces.places)), owned), np.logical_or))[0]
        if any(pieces.kinds[one] != TRIANGLE for one in its):
            return None
        if high[along] - low[along] <= DOOR:             # a door leaf, or what is on one
            return [(owned, steps(pieces, way.doorway['aside']))], [], its
        flat = pieces.places[[pieces.owned[one] for one in its]][:, :, [along, 2]]
        (a, b), (c, d) = (flat[:, 1] - flat[:, 0]).T, (flat[:, 2] - flat[:, 0]).T
        if np.abs(a * d - b * c).sum() / 4 < WHOLE * (high[along] - low[along]) * (high[2] - low[2]):
            return None                                  # not one flat wall with two sides
        moves = []
        for end in np.unique(np.round(ends, 3)):
            move = np.zeros(3)
            move[along] = high[along] - end
            moves.append((owned[np.round(ends, 3) == end], steps(pieces, move)))
    else:
        its, (_, sides) = [piece], axes_of(corners)
        if high[along] - low[along] <= DOOR or (np.abs(sides).max(axis=1) < SQUARE * np.linalg.norm(sides, axis=1)).any():
            return None
        for axis, up in ((along, True), (along, False), (2, True), (2, False)):
            ends = corners[:, axis]
            side, target = (ends < ends.mean(), high[axis] - SLIVER) if up else (ends > ends.mean(), low[axis] + SLIVER)
            if side.sum() == 2 and np.isin(pieces.flat, owned[side]).sum() == 2:     # other pieces stand on the corners at the other end
                break
        else:
            return None
        move = np.zeros(3)
        move[axis] = target - ends[side].mean()
        moves = [(owned[side], steps(pieces, move))]
    holes = [((one.middle[along] - one.post, one.level - 0.02), (one.middle[along] + one.post, one.top + LINTEL)) for one in ways
             if one.along == along and low[across] - THICKEST < one.middle[across] < high[across] + THICKEST]
    boxes = []
    for first, last in filled((low[along], low[2]), (high[along], high[2]), holes):
        box = {'low': [0.0, 0.0, first[1]], 'high': [0.0, 0.0, last[1]]}
        for axis, a, b in ((along, first[0], last[0]), (across, low[across], high[across])):
            box['low'][axis], box['high'][axis] = float(a), float(b)
        boxes.append({end: [round(float(value), 3) for value in box[end]] for end in ('low', 'high')})
    return moves, boxes, its


def walls_again(layout, files):
    """The boxes that have to stand where walls of the building are taken away for its doors, as its open_building finds them again."""
    again, panels = [], moved_panels(layout, files)
    clear(layout, {'building': {'panels': panels}}, files, again)
    return again + (ground_again(layout, files, panels) if any(one.get('villa') for one in layout['openings']) else [])


TILE, ROUND_DOOR, FAR_OUT = 0.2, 1.4, 3.2                # looking for ground that went: size of a tile, how far beside a doorway, how far before it
WALKED, SUNK = (-1.2, 0.3), 0.08                         # metres from the threshold between which something is ground; how much lower it has to have become


def solid_of(layout, files, panels, low, high):
    """The triangles and the boxes of the collision round a place, as triangles: as they are in the game, and with what our panels move."""
    before, after = [np.zeros((0, 3, 3))], [np.zeros((0, 3, 3))]
    rotated = lambda way: np.array(layout_pack.rotated(room_pack.rotation_of(layout), way))
    turn = np.linalg.inv(np.array([rotated(np.eye(3)[k]) for k in range(3)]))
    for name, resource in files(layout, {'low': low, 'high': high}):
        for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
            pieces = doorway_panels.Pieces(layout, resource, part, at, transform)
            moved = pieces.places.copy()
            for panel in panels:
                if panel['file'] == name and tuple(panel['part']) == tuple(part):
                    moved[[corner[0] for corner in panel['corners']]] += (np.array(panel['shift']) * pieces.scale) @ np.asarray(pieces.transform)[:3, :3] @ turn
            near = (pieces.lows <= high).all(axis=1) & (pieces.highs >= low).all(axis=1)
            for places, out in ((pieces.places, before), (moved, after)):
                flat = [owned for owned, kind, close in zip(pieces.owned, pieces.kinds, near) if kind == TRIANGLE and close]
                blocks = [owned for owned, kind, close in zip(pieces.owned, pieces.kinds, near) if kind == BOX and close]
                if flat:
                    out.append(places[np.array(flat)])
                if blocks:
                    a, b, c, d = np.moveaxis(places[np.array(blocks)], 1, 0)
                    middle, sides = (a + b + c + d) / 4, ((a + b - c - d) / 4, (a + c - b - d) / 4, (a + d - b - c) / 4)
                    for x, y, z in (sides, (*sides[1:], sides[0]), (sides[2], *sides[:2])):
                        for end in (1, -1):
                            e = [middle + end * x + u * y + v * z for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                            out += [np.stack([e[0], e[1], e[2]], 1), np.stack([e[0], e[2], e[3]], 1)]
    return np.concatenate(before), np.concatenate(after)


def tiles_to_boxes(tiles, size, thick=0.12):
    """[(low, high)] of flat boxes over {(column, row): how high}: runs of tiles as high as each other, and runs as long as each other together."""
    runs, out = [], []
    for column in sorted({c for c, _ in tiles}):
        rows = sorted(r for c, r in tiles if c == column)
        start = rows[0]
        for one, after in zip(rows, [*rows[1:], None]):
            if after != one + 1 or abs(tiles[column, after] - tiles[column, start]) > 0.03:
                runs.append([column, column, start, one, max(tiles[column, r] for r in range(start, one + 1))])
                start = after
    for run in runs:
        same = next((one for one in out if one[1] == run[0] - 1 and one[2:4] == run[2:4] and abs(one[4] - run[4]) < 0.03), None)
        if same:
            same[1], same[4] = run[1], max(same[4], run[4])
        else:
            out.append(run)
    return [((a * size, c * size, top - thick), ((b + 1) * size, (d + 1) * size, top)) for a, b, c, d, top in out]


def closed(tiles):
    """The same tiles with the holes between them filled: a door mat of the building is there still, and nobody can stand on it."""
    out = dict(tiles)
    for column, row in list(tiles):
        for a, b in ((0, 1), (1, 0)):
            far = next((n for n in range(2, 9) if (column + a * n, row + b * n) in tiles), None)
            if far and (column + a, row + b) not in tiles and abs(tiles[column + a * far, row + b * far] - tiles[column, row]) < 0.05:
                for n in range(1, far):
                    out.setdefault((column + a * n, row + b * n), tiles[column, row])
    return out


def ground_again(layout, files, panels):
    """The boxes that have to lie where a landing or a balcony went with the wall that it was one piece with: one sank into it, or fell through."""
    out = []
    boxes = [box for room in layout['rooms'] for box in room.get('boxes', [room])]
    for doorway in (d for d in layout['doorways'] if 'aside' in d):
        way = Way(layout, doorway)
        low, high = way.middle.copy(), way.middle.copy()
        low[way.along], high[way.along] = way.middle[way.along] - way.post - ROUND_DOOR, way.middle[way.along] + way.post + ROUND_DOOR
        low[way.across], high[way.across] = sorted((way.middle[way.across], way.middle[way.across] - way.inward * FAR_OUT))
        low[2], high[2] = way.level + WALKED[0] - 0.1, way.level + 2
        before, after = solid_of(layout, files, panels, low, high)
        if len(before) == len(after) and np.allclose(before, after):
            continue
        tiles, sills = {}, {}
        for column in range(int((high[way.across] - low[way.across]) / TILE)):       # from the door on
            for row in range(int((high[way.along] - low[way.along]) / TILE)):
                place = [0.0, 0.0]
                place[way.across] = way.middle[way.across] - way.inward * (column + 0.5) * TILE
                place[way.along] = low[way.along] + (row + 0.5) * TILE
                if any(box['low'][0] < place[0] < box['high'][0] and box['low'][1] < place[1] < box['high'][1] and box['low'][2] - 0.5 < way.level < box['high'][2] for box in boxes):
                    continue
                was, now = ([z for z in heights(part, *place) - way.level if WALKED[0] < z < WALKED[1]] for part in (before, after))
                if was and (not now or max(now) < max(was) - SUNK):
                    (tiles if column else sills)[column, row] = float(max(was))
        for (column, row), z in sills.items():               # right at the wall: what goes on before it, not the foot of the old door
            if (1, row) in tiles:
                tiles[column, row] = min(z, tiles[1, row])
        for (a, c, bottom), (b, d, top) in tiles_to_boxes(closed(tiles), TILE) if len(tiles) > 2 else ():
            box = {'low': [0.0, 0.0, round(way.level + bottom, 3)], 'high': [0.0, 0.0, round(way.level + top, 3)]}
            ends = sorted((way.middle[way.across] - way.inward * a, way.middle[way.across] - way.inward * b))
            for axis, first, last in ((way.across, *ends), (way.along, low[way.along] + c, low[way.along] + d)):
                box['low'][axis], box['high'][axis] = round(float(first), 3), round(float(last), 3)
            out.append(box)
    return out


def thin_ones(layout, doorway, files, panels):
    """The panels that take away, into the ground or over the roof, all that is thin and reaches into a doorway, also what goes on beside it: a porch has one sheet from post to post."""
    out, low, high = [], np.array(doorway['low']) + 0.05, np.array(doorway['high']) - 0.05
    across = int(np.argmin((high - low)[:2]))
    low[across], high[across] = doorway['low'][across], doorway['high'][across]
    for name, resource in files(layout, {'low': low, 'high': high}):
        for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
            pieces = doorway_panels.Pieces(layout, resource, part, at, transform)
            gone = {corner[0] for panel in panels if panel['file'] == name and tuple(panel['part']) == tuple(part) for corner in panel['corners']}
            there = np.flatnonzero((pieces.lows < high).all(axis=1) & (pieces.highs > low).all(axis=1) & (pieces.highs[:, across] - pieces.lows[:, across] < THIN))
            for piece in there:
                corners = np.array([c for c in np.unique(pieces.owned[piece]) if int(c) not in gone], int)
                if not len(corners):
                    continue
                up = np.array([0.0, 0.0, 1.0]) @ np.linalg.inv(pieces.transform[:3, :3]) / pieces.scale              # as far down or up as the file can say
                shift = next((s for s in (np.round(up * metres).astype(int) for metres in (-8, 8, -6, 6, -4.5, 4.5, -3.5, 3.5)) if np.abs(pieces.stored[corners] + s).max() <= doorway_panels.STEP_LIMIT), None)
                if shift is not None:
                    gone |= {int(c) for c in corners}
                    out.append({'file': name, 'part': list(part), 'shift': shift.tolist(), 'corners': [[int(c), *pieces.stored[c].tolist()] for c in corners]})
    return out


THIN = 0.25                                              # metres


def clear(layout, data, files, again=None):
    """Adds to the building's panels what opens its doors. The doors that stay shut: [(which, how many pieces are in the way)]. again: a list that gets the boxes
    that have to stand in the place of walls that are taken away; without it no such wall is."""
    panels, shut, rebuilt = data['building']['panels'], [], set()
    ways = [Way(layout, doorway) for doorway in layout['doorways'] if 'aside' in doorway and not doorway.get('whole')]
    for doorway in layout['doorways']:
        if doorway.get('whole'):
            panels += thin_ones(layout, doorway, files, panels)
    for number, way in enumerate(ways):
        left = 0
        for name, resource in files(layout, {'low': way.low, 'high': way.high}):
            for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
                pieces = doorway_panels.Pieces(layout, resource, part, at, transform)
                gone = np.zeros(len(pieces.stored), bool)
                for panel in panels:
                    if panel['file'] == name and tuple(panel['part']) == tuple(part):
                        gone[[corner[0] for corner in panel['corners']]] = True
                for piece in in_the_way(pieces, way, gone):
                    if (name, tuple(part), piece) in rebuilt or gone[pieces.owned[piece]].all():       # went with the one before it
                        continue
                    moves = cleared(pieces, way, piece)
                    if again is not None and not gone[pieces.owned[piece]].any() and (moves is None or in_several(pieces, ways, way, piece)):
                        whole = built_again(pieces, ways, way, piece)
                        if whole:
                            moves = whole[0]
                            again += whole[1]
                            rebuilt.update((name, tuple(part), int(one)) for one in whole[2])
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
    if len(ways) > 1:
        against_the_posts(layout, panels, files, ways)
    return shut


BIN, BY_POST = 0.1, 0.17                                 # metres: strips of an old door that go to the same place; how far beside the doorway that is


def against_the_posts(layout, panels, files, ways):
    """In a row of garden doors each old door went aside into the next doorway, where nobody saw what they ran into. Those are pressed together against their own
    post. Gives how many panels it was."""
    count, out = 0, []
    low, high = np.min([way.low for way in ways], axis=0) - 0.5, np.max([way.high for way in ways], axis=0) + 0.5
    known = {(name, tuple(part)): doorway_panels.Pieces(layout, resource, part, at, transform) for name, resource in files(layout, {'low': low, 'high': high})
             for part, at, transform in doorway_panels.geometries(resource, 0, np.eye(4))}
    rotated = lambda way: np.array(layout_pack.rotated(room_pack.rotation_of(layout), way))
    turn = np.linalg.inv(np.array([rotated(np.eye(3)[k]) for k in range(3)]))
    for panel in panels:
        pieces = known.get((panel['file'], tuple(panel['part'])))
        if pieces is None:
            out.append(panel)
            continue
        corners = np.array([corner[0] for corner in panel['corners']])
        places = pieces.places[corners]
        shift = (np.array(panel['shift']) * pieces.scale) @ np.asarray(pieces.transform)[:3, :3] @ turn
        lands = [way for way in ways if lands_in(places + shift, way)]
        own = [way for way in ways if ((places > way.low - 0.4) & (places < way.high + 0.4)).all(axis=1).mean() > 0.2]
        own = min(own, key=lambda way: abs(places[:, way.along].mean() - way.middle[way.along]), default=None)
        if own is None or not any(way is not own for way in lands) or np.abs(shift[own.along]) < 0.5:
            out.append(panel)
            continue
        side = 1 if shift[own.along] > 0 else -1
        # beside the doorway, but never on into the next one
        goal = own.middle[own.along] + side * (own.post + BY_POST)
        strips = np.floor(places[:, own.along] / BIN).astype(int)
        for strip in np.unique(strips):
            move = np.zeros(3)
            move[own.along] = goal - (strip + 0.5) * BIN
            out.append({**panel, 'shift': steps(pieces, move).astype('<i2').tolist(), 'corners': [corner for corner, one in zip(panel['corners'], strips) if one == strip]})
        count += 1
    panels[:] = out
    return count


def lands_in(places, way):
    """Whether something of which these are the corners stands in a doorway."""
    low, high = places.min(axis=0), places.max(axis=0)
    return bool((low < way.high - 0.02).all() and (high > way.low + 0.02).all())


def in_several(pieces, ways, way, piece):
    """Whether a block is in the way in another door too: what is taken away for the one would leave the rest before the other."""
    return any(other is not way and other.along == way.along and piece in in_the_way(pieces, other, np.zeros(len(pieces.stored), bool)) for other in ways)


def with_neighbours(layout, pieces, orders):
    """Marks what stands on the same corners as something in the rooms: the walls of many buildings hang together with what fills them. It
    goes too, so it has to lie so near that the interior's own walls are there in its place."""
    rooms, ways = room_pack.spaces(layout), room_pack.ways_out(layout)
    boxes = [(np.array(box['low'], float), np.array(box['high'], float)) for box in (*rooms, *ways)]
    moving = orders == doorway_panels.MOVE
    for low, high in boxes:
        for piece in np.nonzero((pieces.lows < high).all(axis=1) & (pieces.highs > low).all(axis=1) & ~moving & (orders == doorway_panels.LOOK))[0]:
            moving[piece] = pieces.kinds[piece] != 0 or doorway_panels.cuts_box(pieces.places[pieces.owned[piece]], low, high)
    low, high = np.min([low for low, _ in boxes[:len(rooms)]], axis=0), np.max([high for _, high in boxes[:len(rooms)]], axis=0)
    count = [len(owned) for owned in pieces.owned]
    while True:
        marked = np.zeros(len(pieces.places), bool)
        marked[pieces.flat[np.repeat(moving, count)]] = True
        more = pieces.that_have(marked, np.logical_or) & ~moving
        if not more.any():
            break
        if (orders[more] == doorway_panels.LEAVE).any():
            raise ValueError('a piece of the wall shares a corner with the old door')
        far = (pieces.lows[more] < low - (ROUND, ROUND, UNDER)).any() or (pieces.highs[more] > high + (ROUND, ROUND, OVER)).any()
        if far:
            raise ValueError('a wall that goes on outside shares a corner with a piece in the rooms')
        orders[more] = doorway_panels.MOVE
        moving |= more


def in_boxes(pieces, boxes, places, which):
    """Those of some pieces that are in one of the boxes, with their corners at the given places."""
    out = []
    for piece in which:
        corners = places[pieces.owned[piece]]
        if any((corners.min(axis=0) < high).all() and (corners.max(axis=0) > low).all() and (pieces.kinds[piece] != 0 or doorway_panels.cuts_box(corners, low, high))
               for low, high in boxes):
            out.append(int(piece))
    return out


def out_of_reach(layout, pieces, piece):
    """Whether a block is a small thing over somebody's head, such as a lamp on the outer wall: that may stay in a room, where nobody meets it."""
    levels = {round(box['low'][2], 2) for box in room_pack.spaces(layout)}
    under = max((level for level in levels if level < pieces.lows[piece][2]), default=None)
    return under is not None and pieces.lows[piece][2] - under > OVER_HEADS and (pieces.highs[piece] - pieces.lows[piece]).max() < SMALL_THING


def over_heads(layout, lowest):
    """Whether what is this high or higher is over somebody's head on any storey, as an awning that comes a little through the wall is."""
    under = max((level for level in {box['low'][2] for box in room_pack.spaces(layout)} if level < lowest), default=None)
    return under is not None and lowest - under > OVER_HEADS


def shrunk(layout, pieces, orders):
    """What takes triangles out of the rooms that hang on a wall by some of their corners: the others go right up to those, so that only
    slivers are left in the wall, which itself stays as it is. Marks them as done."""
    boxes = [(np.array(box['low'], float), np.array(box['high'], float)) for box in (*room_pack.spaces(layout), *room_pack.ways_out(layout))]
    count = [len(owned) for owned in pieces.owned]
    inside = np.zeros(len(count), bool)
    inside[in_boxes(pieces, boxes, pieces.places, np.nonzero(orders == doorway_panels.LOOK)[0])] = True
    held = pieces.corners_without(inside)                # the corners that a wall stands on
    hanging = np.zeros(len(count), bool)
    while True:                                          # and what hangs on what hangs there
        corners = held.copy()
        corners[pieces.flat[np.repeat(hanging, count)]] = True
        more = inside & ~hanging & pieces.that_have(corners, np.logical_or)
        if not more.any():
            break
        hanging |= more
    if not hanging.any():
        return []
    blocks = {}                                          # the corners of a block all go to the same one, so that it stays a block
    for piece in np.nonzero(hanging)[0]:
        if pieces.kinds[piece] != 0:
            owned = pieces.owned[piece]
            if held[owned].all() and out_of_reach(layout, pieces, piece):
                hanging[piece], orders[piece] = False, doorway_panels.LEAVE
                continue
            shared = {blocks[int(c)] for c in owned if int(c) in blocks} | {int(c) for c in owned[held[owned]]}
            if len(shared) == 1:
                blocks.update(dict.fromkeys(map(int, owned), shared.pop()))
                continue
            # On two corners of the wall, or beside a block that goes to another: it stays as a line along the wall. What would cross a room is found below.
            fast = np.array(sorted(shared)) if shared else np.nonzero(held)[0]
            for corner in owned:
                blocks.setdefault(int(corner), int(fast[np.argmin(((pieces.places[fast] - pieces.places[corner]) ** 2).sum(axis=1))]))
    if not hanging.any():
        return []
    walls = np.unique(np.concatenate([pieces.owned[piece] for piece in np.nonzero(hanging)[0]]))
    fixed = walls[held[walls]]
    moves, places = [], pieces.places.copy()
    for corner in walls[~held[walls]]:
        away = pieces.places[corner] - pieces.places[fixed]
        nearest = blocks.get(int(corner), fixed[np.argmin((away ** 2).sum(axis=1))])
        way = pieces.stored[corner].astype(int) - pieces.stored[nearest]
        length = np.linalg.norm(way * pieces.scale)
        target = pieces.stored[nearest] + np.round(way * (SHRUNK if int(corner) in blocks else min(SLIVER / max(length, 1e-6), 1))).astype(int)
        shift = target - pieces.stored[corner]
        places[corner] = pieces.placed(target[None])[0]
        moves.append(pieces.moved([int(corner)], shift))
    left = in_boxes(pieces, [(low + INSIDE, high - INSIDE) for low, high in boxes], places, np.nonzero(hanging)[0])
    left = [piece for piece in left if not over_heads(layout, places[pieces.owned[piece]].min(axis=0)[2])]
    if left:
        origin = np.array(layout['origin'], float)
        where = sorted({tuple(v for end in (places[pieces.owned[piece]].min(axis=0), places[pieces.owned[piece]].max(axis=0)) for v in np.round(end - origin, 1).tolist()) for piece in left})
        raise ValueError('%d pieces between two walls go through the rooms: from and to %s' % (len(left), where[:6]))
    orders[hanging] = doorway_panels.LEAVE
    return moves


def left_outside(layout, pieces, orders):
    """Leaves what is round the outer doors but not in the rooms or the ways out: of a villa that hangs together with its front. Whether one can get through each door
    is looked at after this (clear)."""
    boxes = [(np.array(box['low'], float), np.array(box['high'], float)) for box in (*room_pack.spaces(layout), *room_pack.ways_out(layout))]
    look = np.nonzero(orders == doorway_panels.LOOK)[0]
    inside = set(in_boxes(pieces, boxes, pieces.places, look))
    orders[look] = [doorway_panels.MOVE if int(piece) in inside else doorway_panels.LEAVE for piece in look]      # all of them told: a hair's difference would part neighbours


def out_of_rooms(layout, geometries, real=doorway_panels.out_of_rooms):
    """As upstream's, but takes the neighbours along where that is needed."""
    try:
        return real(layout, geometries)
    except ValueError as problem:
        if 'shares a corner' not in str(problem):
            raise
    found = []
    for pieces, orders in geometries:
        try:
            found += real(layout, [(pieces, orders)])
        except ValueError as problem:
            if 'shares a corner' not in str(problem):
                raise
            before = orders.copy()
            try:
                with_neighbours(layout, pieces, orders)
                found += real(layout, [(pieces, orders)])
            except ValueError:
                orders[:] = before
                found += shrunk(layout, pieces, orders)
                try:
                    found += real(layout, [(pieces, orders)])
                except ValueError as still:
                    if 'shares a corner' not in str(still):
                        raise
                    left_outside(layout, pieces, orders)
                    found += real(layout, [(pieces, orders)])
    return found


def heights(triangles, x, y):
    """Where the vertical line at a place goes through triangles."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    twice = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    flat = np.abs(twice) > 1e-9
    a, b, c, twice = a[flat], b[flat], c[flat], twice[flat]
    u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / twice
    v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / twice
    hit = (u >= 0) & (v >= 0) & (u + v <= 1)
    return a[hit, 2] + u[hit] * (b[hit, 2] - a[hit, 2]) + v[hit] * (c[hit, 2] - a[hit, 2])


def triangles_in(layout, files, low, high):
    """The triangles and boxes of the collision that reach into a box, as triangles in the layout's coordinates."""
    out = [np.zeros((0, 3, 3))]
    for _, resource in files(layout, {'low': low, 'high': high}):
        for _, at, transform in doorway_panels.geometries(resource, 0, np.eye(4)):
            corners, of = bounds.geometry_mesh(bounds.read_bound(resource, at))
            if not len(corners) or not len(of):
                continue
            placed = room_pack.in_layout(layout, (np.c_[corners, np.ones(len(corners))] @ transform)[:, :3])[np.asarray(of).astype(int)]
            out.append(placed[(placed.min(axis=1) <= high).all(axis=1) & (placed.max(axis=1) >= low).all(axis=1)])
    return np.concatenate(out)


def stairs_down(went):
    """Whether the heights from the door on, one for each of FAR, are those of a flight of steps or a slope that starts at the door."""
    drops = [a - b for a, b in zip(went, went[1:])]
    return all(-0.01 <= drop <= A_TREAD for drop in drops) and sum(drop > 0.03 for drop in drops) >= 2


def outside(layout, files):
    """For every outer door how high one stands just outside, in metres from the threshold: what is highest there, going out step by step. None
    where nothing is found: that is the bare ground, which is in none of these files, so there the game has to say it (windows/README.md)."""
    found = []
    for doorway in (d for d in layout['doorways'] if 'aside' in d):
        way, level = Way(layout, doorway), floor_of(layout, doorway)
        low, high = way.middle.copy(), way.middle.copy()
        low[way.along] -= POST
        high[way.along] += POST
        low[way.across], high[way.across] = sorted((way.middle[way.across], way.middle[way.across] - way.inward * (FAR[-1] + 0.2)))
        low[2], high[2] = level - 4, level + 2
        triangles, at, went = triangles_in(layout, files, low, high), level, []
        for far in FAR:
            tops = []
            for aside in (-0.25, 0.0, 0.25):
                place = way.middle.copy()
                place[way.across] -= way.inward * far
                place[way.along] += aside
                every = heights(triangles, place[0], place[1])
                tops += every[every <= at + STEP].tolist()
            if not tops:
                at = None
                break
            at = max(tops)
            went.append(at)
        found.append(None if at is None else round((went[0] if stairs_down(went) else at) - level, 2))
    return found


def points_on(triangles):
    """Points all over triangles, at most GAP apart."""
    out = [np.zeros((0, 3))]
    longest = np.linalg.norm(np.roll(triangles, -1, axis=1) - triangles, axis=2).max(axis=1)
    counts = np.minimum(np.ceil(longest / GAP).astype(int) + 1, 400)
    for count in np.unique(counts):
        u, v = (w.ravel() for w in np.meshgrid(np.linspace(0, 1, count + 1), np.linspace(0, 1, count + 1)))
        kept = u + v <= 1 + 1e-9
        out.append(np.einsum('pk,tkd->tpd', np.c_[1 - u - v, u, v][kept], triangles[counts == count]).reshape(-1, 3))
    return np.concatenate(out)


def way_up(layout, files, level_outside):
    """For every outer door how far one can walk away from it, in metres, at most AWAY: a fence or a wall may shut off what is in front of it.
    level_outside: what outside() says. What stands there as a thing of its own, a plant or a car, is in none of these files."""
    found = []
    for doorway, first in zip((d for d in layout['doorways'] if 'aside' in d), level_outside):
        way, level = Way(layout, doorway), floor_of(layout, doorway)
        low, high = way.middle.copy(), way.middle.copy()
        low[way.along] -= WIDE + 0.5
        high[way.along] += WIDE + 0.5
        low[way.across], high[way.across] = sorted((way.middle[way.across] - way.inward * 0.3, way.middle[way.across] - way.inward * (WIDE + 0.5)))
        low[2], high[2] = level - 2.5, level + 2.2
        triangles = triangles_in(layout, files, low, high)
        solid = points_on(triangles)

        def stands(cell, at):
            """How high one stands in a cell, coming from a height; None if one cannot."""
            place = way.middle[:2].copy()
            place[way.across] -= way.inward * cell[0] * CELL
            place[way.along] += cell[1] * CELL
            tops = heights(triangles, *place)
            tops = tops[tops <= at + STEP]
            if len(tops) and tops.max() < at - DROP:
                return None
            new = tops.max() if len(tops) else at        # bare ground: about as high as before
            near = solid[((solid[:, :2] - place) ** 2).sum(axis=1) < BODY ** 2][:, 2]
            return None if ((near > new + KNEE) & (near < new + HEAD)).any() else new

        begin = (round(FAR[-1] / CELL), 0)
        at, best = stands(begin, level + (first or 0)), 0.0
        seen, todo = {begin}, [] if at is None else [(begin, at)]
        while todo and best < AWAY:
            (out, aside), at = todo.pop(0)
            best = max(best, math.hypot(out, aside) * CELL)
            for cell in ((out + 1, aside), (out, aside + 1), (out, aside - 1), (out - 1, aside)):
                if cell in seen or cell[0] < 2 or max(cell[0], abs(cell[1])) * CELL > WIDE + 1e-6:
                    continue
                new = stands(cell, at)
                if new is not None:
                    seen.add(cell)
                    todo.append((cell, new))
        found.append(round(min(best, AWAY), 1))
    return found


def way_down(layout, files, number):
    """What is wrong with a doorway that is on a balcony or a roof: nobody on the street can get there. None when one can walk far enough from it, over
    stairs too, or when what shuts it off is on the ground: over a fence one can climb."""
    way = Way(layout, [d for d in layout['doorways'] if 'aside' in d][number])
    level = way.level
    low, high = way.middle - ROUND_HOUSE, way.middle + ROUND_HOUSE
    low[2], high[2] = level - 9, level + 2.4
    triangles, count = triangles_in(layout, files, low, high), int(2 * ROUND_HOUSE / COARSE)
    if not len(triangles):
        return None
    across = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    flat = np.abs(across[:, 2]) > 0.55 * np.maximum(np.linalg.norm(across, axis=1), 1e-9)
    if not flat.any() or level + STEP + 0.1 - triangles[flat][:, :, 2].min() <= ON_LEGS:
        return None                                      # nothing here is that much lower

    def by_cell(some, step):
        found = {}
        for start in range(0, len(some), 4000):
            points = points_on(some[start:start + 4000])
            cells = np.floor((points[:, :2] - way.middle[:2] + ROUND_HOUSE) / COARSE).astype(int)
            kept = ((cells >= 0) & (cells < count)).all(axis=1)
            # One number for each: a list of those is sorted 50 times as fast as one of rows.
            z = np.round(points[kept, 2] / step).astype(np.int64)
            for one in np.unique(((cells[kept, 0] * count + cells[kept, 1]).astype(np.int64) << 32) + z + (1 << 31)).tolist():
                found.setdefault(divmod(one >> 32, count), set()).add(((one & 0xFFFFFFFF) - (1 << 31)) * step)
        return {cell: np.array(sorted(heights)) for cell, heights in found.items()}
    tops, solid = by_cell(triangles[flat], 0.05), by_cell(triangles, 0.1)

    def stands(cell, at):
        """How high one stands there, coming from a height; None if one cannot."""
        new = at                                         # bare ground is in none of the files: about as high as before
        if cell in tops:
            below = tops[cell][tops[cell] <= at + STEP + 0.05]
            new = below.max() if len(below) else at
        if new < at - DROP - 0.05:
            return None
        for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            near = solid.get((cell[0] + x, cell[1] + y))
            if near is not None and ((near > new + KNEE + 0.05) & (near < new + HEAD)).any():
                return None
        return new
    begin = way.middle[:2].copy()
    begin[way.across] -= way.inward * FAR[-1]
    begin = tuple(int(v) for v in np.floor((begin - way.middle[:2] + ROUND_HOUSE) / COARSE))
    at = stands(begin, level + 0.1)
    if at is None:
        return None                                      # way_up and outside look at what is right before it
    seen, todo, far = {begin: at}, [begin], 0.0
    while todo:
        cell = todo.pop()
        far = max(far, math.hypot(*((np.array(cell) + 0.5) * COARSE - ROUND_HOUSE)))
        if far > ROUND_HOUSE - 1:
            return None
        for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = cell[0] + x, cell[1] + y
            place = (np.array(other) + 0.5) * COARSE - ROUND_HOUSE
            behind = place[way.across] * way.inward > -0.1 and abs(place[way.along]) < 9 and place[way.across] * way.inward < 3
            if other in seen or not (0 <= other[0] < count and 0 <= other[1] < count) or behind:
                continue
            new = stands(other, seen[cell])
            if new is not None:
                seen[other] = new
                todo.append(other)
    around = [heights.min() for cell, heights in tops.items() if cell not in seen]
    lower = min(seen.values()) - (np.median(around) if around else level)
    return 'on a balcony, %.1f m above the rest, with no way down' % lower if lower > ON_LEGS else None


PUT_AWAY = re.compile(r'_chair_arm|_tool_(broom|rake|shovel|spade|hoe|sawhorse|pickaxe|dustpan)|_mop_|mopbucket|_bin_int|_umbrella|_crutch')     # what leans on a door or stands before it is not there any more


def put_away(layout, things):
    """[{model, position}] of the tools on the map that stand right before an outer door that opens: they go."""
    names, which, places = things
    near = np.nonzero((np.abs(places - layout['origin']) < 40).all(axis=1))[0]
    place, out = room_pack.in_layout(layout, places[near].astype(float)), {}
    for doorway in (d for d in layout['doorways'] if 'aside' in d):
        way = Way(layout, doorway)
        before = (way.middle[way.across] - place[:, way.across]) * way.inward
        for one in np.nonzero((before > FRONT[0]) & (before < FRONT[1]) & (np.abs(place[:, way.along] - way.middle[way.along]) < BESIDE) & (np.abs(place[:, 2] - way.level) < 1))[0]:
            name = str(names[which[near[one]]])
            if PUT_AWAY.search(name):
                out[near[one]] = {'model': name, 'position': [round(float(v), 4) for v in places[near[one]]]}
        low, high = np.array(doorway['low'], float) - (0.2, 0.2, 0.5), np.array(doorway['high'], float) + (0.2, 0.2, 0)
        for one in np.nonzero(((place > low) & (place < high)).all(axis=1))[0]:             # a door of the map's own, that is always shut
            if (name := str(names[which[near[one]]])).startswith('prop_am_door_'):
                out[near[one]] = {'model': name, 'position': [round(float(v), 4) for v in places[near[one]]]}
    return list(out.values())


def keeps_shut(name, boxes):
    """Whether one cannot step over a thing or push it aside: a cup, a drill or a bucket keeps no door shut, nor does a hose on the ground."""
    if PUT_AWAY.search(name):
        return False
    if name not in boxes:
        return True
    low, high = boxes[name]
    wide, high = max(high[0] - low[0], high[1] - low[1]), high[2] - low[2]
    return not (wide < STEP_ROUND and high < STEP_OVER or high < FLAT)


def in_front(layout, things):
    """{number of the outer door: what the map has standing right before it}. things: (names, which name, places) of everything on the map."""
    names, which, places = things
    near = np.nonzero((np.abs(places - layout['origin']) < 40).all(axis=1))[0]
    place, out = room_pack.in_layout(layout, places[near].astype(float)), {}
    for number, doorway in enumerate(d for d in layout['doorways'] if 'aside' in d):
        way = Way(layout, doorway)
        before = (way.middle[way.across] - place[:, way.across]) * way.inward
        found = (before > FRONT[0]) & (before < FRONT[1]) & (np.abs(place[:, way.along] - way.middle[way.along]) < BESIDE) & (np.abs(place[:, 2] - way.level) < 1)
        stand = [name for name in names[which[near[found]]] if not name.startswith('#') and not re.search('_mat_|_rug_|carpet|_decal|litter|_fakeint_', name)]
        stand = [name for name in stand if keeps_shut(str(name), kept.boxes(os.environ['VI_MAPDUMP']) if 'VI_MAPDUMP' in os.environ else {})]
        if stand:
            out[number] = str(stand[0])
    return out


def moved_panels(layout, files):
    """What of the building goes for its rooms and its fake doors, as in the file for the mod."""
    boxes = [*layout['doorways'], *room_pack.spaces(layout)]
    whole = {'low': np.min([box['low'] for box in boxes], axis=0), 'high': np.max([box['high'] for box in boxes], axis=0)}
    return [{'file': name, 'part': list(part), 'shift': shift, 'corners': [[corner, *place] for corner, place in corners.items()]}
            for name, resource in files(layout, whole) for part, shift, corners in doorway_panels.panels(layout, resource)]


def refused(layout, files, things=None, seconds=None):
    """{number of the outer door: why nobody can come in there}, before the building is opened. The layout needs its rooms, not their contents.
    files: what gives the collision files of the game in a box, by name. things: as for in_front. seconds: a list that gets the numbers of doors to a
    balcony or a closed yard: those are good doors for somebody who is inside already, as long as there is another one to come in by."""
    out = {number: '%d pieces stay in the way' % left for number, left in clear(layout, {'building': {'panels': moved_panels(layout, files)}}, files, [])}
    level, closed = outside(layout, files), {}
    for number, (z, far) in enumerate(zip(level, way_up(layout, files, level))):
        if z is not None and z < -DROP:
            out[number] = '%.2f m above what is outside' % -z
        elif far < AWAY:
            (closed if far >= YARD else out).setdefault(number, 'shut off from outside after %.1f m' % far)
    for number, name in (in_front(layout, things) if things else {}).items():
        out.setdefault(number, name + ' stands before it')
    for number in range(len(level)):
        if number not in out and number not in closed and (why := way_down(layout, files, number)):
            closed[number] = why
    if seconds is not None and any(number not in out and number not in closed for number in range(len(level))):
        seconds += [number for number in closed if number not in out]
    else:
        out = {**closed, **out}
    return out
