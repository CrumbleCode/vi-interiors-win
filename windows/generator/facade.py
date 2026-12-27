"""The doors of a building as one sees them. The survey only knows a door by a block of collision of the size of a leaf, and many front doors have none:
there the wall goes on behind the door. Here a door is a loose upright piece of the building's model, of the size of a door."""
import math
from pathlib import Path

import numpy as np

import build_room_pack as room_pack  # noqa: E402
import rpf9_model
import survey_building as survey
from windows.generator import fakes
from windows.generator.loose import pieces

DEEPEST = 0.30
SINGLE, DOUBLE = (0.70, 1.55), (1.55, 2.2)               # how wide, with the frame that is often of one piece with it; the latter also slide, and are of glass
GATE = (2.7, 6.0), (2.3, 3.3)                            # a garage door: how wide and how high
HIGH = 1.85, 2.5
FILLED = 0.55                                            # of its outline, at least: a frame alone is no door
LEAF = 1.0, 2.13                                         # what hangs in such a frame
SAME = 0.9                                               # metres between two finds of one door
AWAY, BESIDE = 0.75, (0.3, 0.45)                         # metres: from how far outside one looks at a door, and at the wall on both sides of it
LOOKS = 0.25, 0.6, 1.0, 1.3, 1.6, 1.9                    # and at which heights
WALL = 0.6                                               # of what one sees in a doorway, at least, is of the wall beside it: that is no door
LEVEL = 0.03                                             # metres: a door of the same stuff as the wall lies deeper than that
SEEN_HERE = 1.1                                          # metres to a piece of the shape of a door
PANES, PANE_WIDE, PANE_HIGH, STILE = (0.15, 0.5), (0.48, 1.0), (1.7, 2.75), 0.1          # of a glass door of two leaves: metres between its panes, how wide and high
                                                        # each is, and how much frame there is beside and over them
PLAIN = 4                                                # triangles: a pane of glass or a painted board, not a door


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


def first_hits(triangles, points, way):
    """[(which triangle, how far)] that one sees first from each point, looking along way; (-1, 9) for none."""
    corner, one, two = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    across = np.cross(way, two)
    size = (one * across).sum(axis=1)
    sides = np.flatnonzero(np.abs(size) > 1e-9)
    corner, one, two, across, size, out = corner[sides], one[sides], two[sides], across[sides], size[sides], []
    for point in points:
        at = point - corner
        u, over = (at * across).sum(axis=1) / size, np.cross(at, one)
        v, far = over @ way / size, (two * over).sum(axis=1) / size
        hit = np.flatnonzero((u >= 0) & (v >= 0) & (u + v <= 1) & (far > 0))
        out.append((int(sides[hit[far[hit].argmin()]]), float(far[hit].min())) if len(hit) else (-1, 9.0))
    return out


def like_wall(triangles, stuff, middle, size, along, out):
    """(how much of what one sees in a doorway is of the same stuff as the wall beside it, how much of it is level with that wall too).
    stuff: the number of the material of each triangle. out: 1 or -1, the way out along the other axis."""
    way, low = np.zeros(3), middle[2] - size[2] / 2
    way[1 - along] = -out
    reach = np.array([size[along] / 2 + 1.0] * 2 + [size[2] / 2 + 0.6])
    near = (triangles.max(axis=1) > middle - reach).all(axis=1) & (triangles.min(axis=1) < middle + reach).all(axis=1)
    triangles, stuff = triangles[near], stuff[near]

    def looked(offsets):
        points = []
        for offset in offsets:
            for height in LOOKS:
                point = np.array([0, 0, low + height])
                point[along], point[1 - along] = middle[along] + offset, middle[1 - along] + AWAY * out
                points.append(point)
        return [(int(stuff[n]) if n >= 0 else -1, far) for n, far in first_hits(triangles, points, way)]

    half = size[along] / 2
    beside = [one for one in looked([side * (half + more) for side in (-1, 1) for more in BESIDE]) if one[0] >= 0]
    if not beside:
        return 0.0, 0.0
    kinds, counts = np.unique([kind for kind, _ in beside], return_counts=True)
    wall, level = set(kinds[counts >= 3].tolist()), float(np.median([far for _, far in beside]))
    inside = looked(half * np.linspace(-0.75, 0.75, 7))
    return float(np.mean([kind in wall for kind, _ in inside])), float(np.mean([kind in wall and abs(far - level) < LEVEL for kind, far in inside]))


def parts_of(building, game, shapes):
    """(its triangles in the numbers of its layout, the material of each): of both models, for a building in two of them."""
    places, model = fakes.of_buildings(str(Path(game.members_path).parent)), building.cutout['model']
    plain = fakes.PARTS.sub('', model)
    names, triangles, stuff = [name for name in dict.fromkeys((model, plain, *(plain + end for end in ('_dtl', '_details', '_detail')))) if name in places], [], []
    shapes.ready(names)
    for name in names:
        place = next((one for one in places[name] if math.dist(one[:2], building.cutout['position'][:2]) < 25), None)
        if place is None or shapes.members.get(name) is None:
            continue
        try:
            content, system_size = game.read_content(None, shapes.members[name])
        except (FileNotFoundError, KeyError, ValueError):
            continue
        for lod, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)):
            if lod == 0:
                own = np.asarray(mesh.positions)[:, :3][np.asarray(mesh.triangles)]
                triangles.append(fakes.in_the_map(building.layout, name, place, lambda _: own))
                stuff.append(np.full(len(own), len(stuff)))
    return (np.concatenate(triangles), np.concatenate(stuff)) if triangles else (np.zeros((0, 3, 3)), np.zeros(0, int))


def shown(building, doors, parts):
    """The doors that one sees as a door from outside. The others are only known by their collision: there the wall goes on, or an old door was closed up."""
    triangles, stuff = parts
    if not len(triangles):
        return doors
    pieces_there, out = [middle for middle, _, _ in seen(triangles)], []
    for middle, size in doors:
        along = int(size[1] > size[0])
        side = survey.Door(building, middle, size).side
        same, level = like_wall(triangles, stuff, np.asarray(middle, float), np.asarray(size, float), along, 1 if side in ('north', 'east') else -1)
        here = any(np.linalg.norm((middle - other)[:2]) < SEEN_HERE for other in pieces_there)
        if (level if here else same) < WALL:
            out.append((middle, size))
    return out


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


def french(building, known):
    """[(middle, size)] of the glass doors of two leaves: the survey takes the panes in them for two narrow windows side by side, that start just over the
    floor. known: the doors that are found already, that tell how high the floors are."""
    floors = [float(at[2] - size[2] / 2) for at, size in known]
    panes, out = survey.windows_of(building, building.layout), []
    for number, one in enumerate(panes):
        for other in panes[number + 1:]:
            if one['side'] != other['side']:
                continue
            axis = 0 if one['side'] in ('north', 'south') else 1
            first, last = sorted((one, other), key=lambda pane: pane['low'][axis])
            apart = last['low'][axis] - first['high'][axis]
            if abs(first['low'][1 - axis] - last['low'][1 - axis]) > 0.05 or not PANES[0] < apart < PANES[1] or any(abs(first[end][2] - last[end][2]) > 0.06 for end in ('low', 'high')):
                continue
            if any(not PANE_WIDE[0] < pane['high'][axis] - pane['low'][axis] < PANE_WIDE[1] for pane in (one, other)) or not PANE_HIGH[0] < one['high'][2] - one['low'][2] < PANE_HIGH[1]:
                continue
            floor = min(floors, key=lambda level: abs(first['low'][2] - level - 0.15), default=None)
            if floor is None or not 0.03 < first['low'][2] - floor < 0.32:
                continue
            middle, size = np.zeros(3), np.full(3, 0.08)
            middle[axis], middle[1 - axis] = (first['low'][axis] + last['high'][axis]) / 2, first['low'][1 - axis]
            size[axis], size[2] = last['high'][axis] - first['low'][axis] + 2 * STILE, first['high'][2] - floor + STILE
            middle[2] = floor + size[2] / 2
            if all(np.linalg.norm(middle - at) > SAME for at, _ in (*known, *out)):
                out.append((middle, size))
    return out


def gates_of(building):
    """[(middle, size)] of its garage doors, each once."""
    found = []
    for middle, size, _ in seen(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3), gates=True):
        if all(np.linalg.norm(middle - other[0]) > SAME for other in found):
            found.append((middle, size))
    return found
