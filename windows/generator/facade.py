"""The doors of a building as one sees them. The survey only knows a door by a block of collision of the size of a leaf, and many front doors have none:
there the wall goes on behind the door. Here a door is a loose upright piece of the building's model, of the size of a door."""
import math
import re
from pathlib import Path

import numpy as np

import build_room_pack as room_pack  # noqa: E402
import building_cut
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


FEW, SHALLOW, BEHIND_DOOR = 60, (0.4, 2.6), 0.25          # triangles, and metres deep, of a box behind a glass door; metres between the door and where it starts


def boxes_behind(building, doors):
    """[(low, high)] from the middle of the building's layout, of what the game has behind a glass door that does not open: a box with nothing in it, so that one
    does not look into the building. The triangles of each are taken from the building."""
    own = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3) - building.layout['origin']
    piece, out, gone = pieces(own), [], np.zeros(len(own), bool)
    count = np.bincount(piece)
    for number in np.flatnonzero((count > 4) & (count <= FEW)):
        of_it = piece == number
        low, high = own[of_it].min(axis=(0, 1)), own[of_it].max(axis=(0, 1))
        for middle, size in doors:
            at = np.asarray(middle, float) - building.layout['origin']
            along = int(size[1] > size[0])
            through = 1 - along
            if not (low[along] < at[along] - 0.3 and high[along] > at[along] + 0.3 and low[2] < at[2] < high[2] and SHALLOW[0] < high[through] - low[through] < SHALLOW[1]):
                continue
            if min(abs(low[through] - at[through]), abs(high[through] - at[through])) < BEHIND_DOOR and high[along] - low[along] < 4:
                out.append((low, high))
                gone |= of_it
                break
    if out:
        building.triangles = building.triangles[~gone]
        building.__dict__.pop('points', None), building.__dict__.pop('walls_known', None)
    return out


POCKET_FEW, POCKET_DEEP, POCKET_AT = (4, 120), (0.25, 1.3), 0.12      # triangles, and metres deep, of a box behind a window; metres between its front and the glass

ROUND_POCKET, MOST_THERE = (0.35, 0.45), 4000                                 # metres beside a pane, and over and under it, that such a box can be larger; triangles


def panes_of(building):
    """[(low, high, axis through it)] of the panes of a building, from the middle of its layout."""
    out = []
    for corners in [*building.painted, *building.glass]:
        if not len(corners):
            continue
        own = room_pack.in_layout(building.layout, np.asarray(corners).reshape(-1, 3)).reshape(-1, 3, 3) - building.layout['origin']
        number = pieces(own)
        for one in np.unique(number):
            low, high = own[number == one].min(axis=(0, 1)), own[number == one].max(axis=(0, 1))
            size, through = high - low, int(np.argmin((high - low)[:2]))
            if size[through] < 0.12 and size[1 - through] > 0.35 and size[2] > 0.3:
                out.append((low, high, through))
    for one in survey.windows_of(building, building.layout):      # those of a few slats or panes too, as a whole
        out.append((np.array(one['low'], float) - building.layout['origin'], np.array(one['high'], float) - building.layout['origin'], 0 if one['side'] in ('west', 'east') else 1))
    return out


def is_pocket(low, high, pane):
    """Whether a loose piece is the box that the game has behind a pane: it starts at the glass, goes on away from it, and is as wide and as high or more."""
    first, last, through = pane
    size, along = high - low, 1 - through
    if not POCKET_DEEP[0] <= size[through] <= POCKET_DEEP[1] or size[along] > 4:
        return False
    over = [min(high[k], last[k]) - max(low[k], first[k]) for k in (along, 2)]
    if over[0] < 0.7 * (last[along] - first[along]) or over[1] < 0.7 * (last[2] - first[2]):
        return False
    middle = (first[through] + last[through]) / 2
    return min(abs(low[through] - middle), abs(high[through] - middle)) < POCKET_AT


def pockets_behind(building):
    """[(low, high)] from the middle of the building's layout, of the boxes that the game has behind windows, with a painted room or nothing in them. A room of
    ours had to stay behind them, so that all its walls looked as thick as a box is deep. Their triangles are taken from the building."""
    panes = panes_of(building)
    own = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3) - building.layout['origin']
    piece, out, gone = pieces(own), [], np.zeros(len(own), bool)
    count = np.bincount(piece)
    for number in np.flatnonzero((count >= POCKET_FEW[0]) & (count <= POCKET_FEW[1])):
        of_it = piece == number
        low, high = own[of_it].min(axis=(0, 1)), own[of_it].max(axis=(0, 1))
        if any(is_pocket(low, high, pane) for pane in panes):
            out.append((low, high))
            gone |= of_it
    # One that is joined to the wall is no loose piece of the building, but it is one of what lies wholly behind the window.
    lowest, highest = own.min(axis=1), own.max(axis=1)
    for pane in panes:
        if any(is_pocket(low, high, pane) for low, high in out):
            continue
        reach = np.array([ROUND_POCKET[0], ROUND_POCKET[0], ROUND_POCKET[1]])
        reach[pane[2]] = POCKET_DEEP[1]
        there = np.flatnonzero(~gone & (lowest > pane[0] - reach).all(axis=1) & (highest < pane[1] + reach).all(axis=1))
        if not POCKET_FEW[0] <= len(there) <= MOST_THERE:
            continue
        number = pieces(own[there])
        for one in np.unique(number):
            of_it = there[number == one]
            low, high = lowest[of_it].min(axis=0), highest[of_it].max(axis=0)
            if len(of_it) <= POCKET_FEW[1] and is_pocket(low, high, pane):
                out.append((low, high))
                gone[of_it] = True
                break
    if out:
        building.triangles = building.triangles[~gone]
        building.__dict__.pop('points', None), building.__dict__.pop('walls_known', None)
    return out


def without_pockets(layout, pockets, near=0.3):
    """Takes the boxes behind windows out of the building where a room of the layout is: (how many, places of those with no opening before them)."""
    if not pockets:
        return 0, []
    middle, count, blind = np.zeros(3), 0, []
    rooms = [part for room in layout['rooms'] for part in (room, *room.get('boxes', ()))]
    for low, high in pockets:
        if not any((np.array(low) < np.array(part['high']) + near).all() and (np.array(high) > np.array(part['low']) - near).all() for part in rooms):
            continue
        layout['cutout']['boxes'].append({'low': [round(float(v) - 0.01, 4) for v in low], 'high': [round(float(v) + 0.01, 4) for v in high]})
        count += 1
        if not any((np.array(low) - 0.1 < o['high']).all() and (np.array(high) + 0.1 > o['low']).all() for o in layout['openings'] if o.get('window')):
            blind.append([round(float(v), 1) for v in (np.array(low) + high) / 2 - layout['origin']])
    return count, blind


WIDEST, PIER, TALLEST = 3.2, 0.1, 5.0                    # metres of glass that is one window; half of what stays between two; what is higher is none


def fronts_of(building, game, shapes):
    """[(n, 3, 3) corners in the world] of the plain glass in the models that a building has beside its own."""
    places, model, out = fakes.of_buildings(str(Path(game.members_path).parent)), building.cutout['model'], []
    plain = fakes.PARTS.sub('', model)
    names = [name for name in places if name.startswith(plain + '_') and name != model and fakes.SHOP_FRONT.search(name)]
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
            if lod == 0 and building_cut.is_plain_glass(mesh):
                own, turn = np.asarray(mesh.positions, float)[:, :3][np.asarray(mesh.triangles)], 2 * math.atan2(place[3], place[4])
                out.append(np.stack([own[..., 0] * math.cos(turn) - own[..., 1] * math.sin(turn) + place[0], own[..., 0] * math.sin(turn) + own[..., 1] * math.cos(turn) + place[1], own[..., 2] + place[2]], -1))
    return out


def panes_in(layout, part, game, shapes):
    """How many windows of a layout have their glass in a part of the building."""
    place = min((one for one in fakes.of_buildings(str(Path(game.members_path).parent)).get(part['model'], ())), key=lambda one: math.dist(one[:2], part['position'][:2]), default=None)
    shapes.ready([part['model']])
    if place is None or shapes.members.get(part['model']) is None:
        return 0
    content, system_size = game.read_content(None, shapes.members[part['model']])
    glass = [fakes.in_the_map(layout, part['model'], place, lambda _, mesh=mesh: np.asarray(mesh.positions, float)[:, :3][np.asarray(mesh.triangles)])
             for lod, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size))
             if lod == 0 and (building_cut.is_plain_glass(mesh) or building_cut.is_painted_window(mesh))]
    if not glass:
        return 0
    glass = np.concatenate(glass)
    return sum(bool(((glass >= np.subtract(o['low'], 0.06)) & (glass <= np.add(o['high'], 0.06))).all(axis=(1, 2)).any()) for o in layout['openings'] if o.get('window'))


def windows_first(layout, game, shapes):
    """The glass of the windows is taken out of the first part of the building only. In some the front door is in the part with the details, and the glass in the
    walls: then the walls come first."""
    cut = layout['cutout']
    if not cut.get('also') or not any(o.get('window') for o in layout['openings']) or panes_in(layout, cut, game, shapes):
        return False
    other = max(cut['also'], key=lambda part: panes_in(layout, part, game, shapes))
    if not panes_in(layout, other, game, shapes):
        return False
    layout['cutout'] = {**other, 'also': [{key: value for key, value in cut.items() if key != 'also'}, *(part for part in cut['also'] if part is not other)]}
    return True


def glass_of_wings(layout, game, shapes):
    """The glass of the windows is taken out of the first part of the building only, and a large house can have a wing in another. Adds that glass to what is cut
    out of that part, as tight as it is so that the frame stays, and gives how many windows it was."""
    cut, lists, count = layout['cutout'], str(Path(game.members_path).parent), 0
    if not fakes.WINGS.search(cut['model']):
        return 0
    windows = [o for o in layout['openings'] if o.get('window') and not o.get('glass')]
    known = fakes.of_buildings(lists)
    names = [name for name in fakes.parts_of(cut, lists) if name != cut['model'] and name in known]
    shapes.ready(names)
    for name in names:
        place = min(known[name], key=lambda one: math.dist(one[:2], cut['position'][:2]))
        if math.dist(place[:2], cut['position'][:2]) > 40 or shapes.members.get(name) is None:
            continue
        try:
            content, system_size = game.read_content(None, shapes.members[name])
        except (FileNotFoundError, KeyError, ValueError):
            continue
        boxes = []
        for lod, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)):
            painted, plain = building_cut.is_painted_window(mesh), building_cut.is_plain_glass(mesh)
            if lod or not (painted or plain):
                continue
            glass = fakes.in_the_map(layout, name, place, lambda _, mesh=mesh: np.asarray(mesh.positions, float)[:, :3][np.asarray(mesh.triangles)])
            for o in windows:
                there = glass[((glass >= np.subtract(o['low'], 0.06)) & (glass <= np.add(o['high'], 0.06))).all(axis=(1, 2))] if painted or o.get('plain') else ()
                if len(there):
                    boxes.append({'low': [round(float(v) - 2e-3, 4) for v in there.min(axis=(0, 1))], 'high': [round(float(v) + 2e-3, 4) for v in there.max(axis=(0, 1))]})
        if boxes:
            part = next((one for one in cut.get('also', ()) if one['model'] == name), None)
            if part is None:
                part = {'model': name, 'position': [round(v, 4) for v in place[:3]], 'boxes': [], **fakes.turned_as(place)}
                cut.setdefault('also', []).append(part)
            part['boxes'] += boxes
            count += len(boxes)
    return count


COVERS, FURTHER, THIN = 0.03, 0.6, 0.01                  # metres: how far glass must come over an opening to count, how far it may go on beside it, and round what is cut


def rest_of_the_glass(opening, panes):
    """The box round the painted glass that is before an opening and goes on beside it, or None. A window that ends before a door is narrower than its glass:
    what is not wholly in the opening is not cut out with it."""
    out = room_pack.WAY_OUT[opening['side']][0]
    flat = [axis for axis in range(3) if axis != out]
    low, high = np.array(opening['low'], float), np.array(opening['high'], float)
    first, last = panes.min(axis=1), panes.max(axis=1)
    before = (np.abs(first[:, out] - low[out]) < 0.059) & (np.abs(last[:, out] - low[out]) < 0.059)
    before &= ((np.minimum(last, high) - np.maximum(first, low))[:, flat] > COVERS).all(axis=1)
    beside = (np.maximum(low - first, last - high)[:, flat]).max(axis=1)
    found = before & (beside > 0.029) & (beside < FURTHER)
    if not found.any():
        return None
    return {'low': [round(float(v), 4) for v in first[found].min(axis=0) - THIN], 'high': [round(float(v), 4) for v in last[found].max(axis=0) + THIN]}


def rest_of_the_blind(opening, triangles):
    """The box round the slats that hang behind a pane and go on past its edges, or None: cut with the opening alone, a fringe of them stays at the top and the foot."""
    out, towards_high = room_pack.WAY_OUT[opening['side']]
    flat = [axis for axis in range(3) if axis != out]
    low, high, at = np.array(opening['low'], float), np.array(opening['high'], float), opening['low'][out]
    first, last = triangles.min(axis=1), triangles.max(axis=1)
    behind = (at - triangles[:, :, out]) * (1 if towards_high else -1)
    found = (behind.min(axis=1) > -0.01) & (behind.max(axis=1) < BEHIND_PANE) & (np.maximum(low - first, last - high)[:, flat].max(axis=1) < FRINGE) & (np.maximum(low - first, last - high)[:, flat].max(axis=1) > 0.029)
    found &= ((np.minimum(last, high) - np.maximum(first, low))[:, flat] > 0).all(axis=1) & ((last - first)[:, 2] < 0.12)      # slats lie flat; a frame stands up
    if found.sum() < MANY_SLATS:
        return None
    return {'low': [round(float(v), 4) for v in first[found].min(axis=0) - THIN], 'high': [round(float(v), 4) for v in last[found].max(axis=0) + THIN]}


BEHIND_PANE, FRINGE, MANY_SLATS = 0.2, 0.25, 12           # metres behind the glass; past the opening; triangles that are more than a bit of frame


def glass_stays(layout, game, shapes, shop=False):
    """The panes that are not in the part of the building that is cut stay where they are: one looks through them. Gives how many."""
    cut, panes, painted = layout['cutout'], [], []
    place = min((one for one in fakes.of_buildings(str(Path(game.members_path).parent)).get(cut['model'], ())), key=lambda one: math.dist(one[:2], cut['position'][:2]), default=None)
    shapes.ready([cut['model']])
    if place is None or shapes.members.get(cut['model']) is None:
        return 0
    content, system_size = game.read_content(None, shapes.members[cut['model']])
    others = []
    for lod, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(content, system_size)):
        if shop and lod == 0 and not building_cut.is_plain_glass(mesh) and not building_cut.is_painted_window(mesh):
            own = np.asarray(mesh.positions, float)[:, :3][np.asarray(mesh.triangles)]
            others.append(fakes.in_the_map(layout, cut['model'], place, lambda _: own))
        if lod == 0 and (building_cut.is_plain_glass(mesh) or building_cut.is_painted_window(mesh)):
            own = np.asarray(mesh.positions, float)[:, :3][np.asarray(mesh.triangles)]
            panes.append(fakes.in_the_map(layout, cut['model'], place, lambda _: own))
            painted.append(np.full(len(own), bool(building_cut.is_painted_window(mesh))))
    panes, painted, count = np.concatenate(panes) if panes else np.zeros((0, 3, 3)), np.concatenate(painted) if painted else np.zeros(0, bool), 0
    for box in cut['boxes'] if fakes.WINGS.search(cut['model']) else ():      # what an earlier cut takes is there no more
        left = ~((panes >= np.array(box['low']) - 1e-3) & (panes <= np.array(box['high']) + 1e-3)).all(axis=(1, 2))
        panes, painted = panes[left], painted[left]
    for opening in layout['openings']:
        if not opening.get('window') or opening.get('glass'):
            continue
        grown = np.full(3, 0.029)
        grown[room_pack.WAY_OUT[opening['side']][0]] = 0.059
        if box := rest_of_the_glass(opening, panes[painted]):
            layout['cutout']['boxes'].append(box)
            left = ~((panes >= box['low']) & (panes <= box['high'])).all(axis=(1, 2))
            panes, painted = panes[left], painted[left]
        there = ((panes >= np.subtract(opening['low'], grown)) & (panes <= np.add(opening['high'], grown))).all(axis=(1, 2))
        if not (there if opening.get('plain') else there & painted).any():
            opening.pop('plain', None)
            opening['glass'] = True
            count += 1
        elif others and (box := rest_of_the_blind(opening, np.concatenate(others))):
            layout['cutout']['boxes'].append(box)
    return count


def windows_of(building, layout):
    """As upstream's, but glass that is wider than a window can be is several, parted where its panes are."""
    panes = []
    for corners in building.painted:
        own = room_pack.in_layout(layout, corners.reshape(-1, 3)).reshape(-1, 3, 3)
        normals = np.cross(own[:, 1] - own[:, 0], own[:, 2] - own[:, 0])
        for triangle, normal in zip(own, normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]):
            axis = int(np.abs(normal).argmax())
            if axis < 2 and abs(normal[axis]) > survey.PANE_FACES:
                panes.append([survey.SIDES[axis, int(np.sign(normal[axis]))], triangle.min(axis=0), triangle.max(axis=0), None])
    for pane in panes:
        pane[3] = [(pane[1], pane[2])]
    windows = []
    while panes:
        side, low, high, of_it = panes.pop()
        beside = next((p for p in panes if p[0] == side and (np.maximum(low, p[1]) - np.minimum(high, p[2]) < survey.PANES_APART).all()), None)
        if beside is not None:
            beside[1], beside[2], beside[3] = np.minimum(low, beside[1]), np.maximum(high, beside[2]), beside[3] + of_it
            continue
        axis = room_pack.WAY_OUT[side][0]
        along = 1 - axis
        for first, last in parted(of_it, along, low[along], high[along]):
            a, b = low.copy(), high.copy()
            a[along], b[along] = first, last
            size = np.delete(b - a, axis)
            if survey.WINDOW_SIZE[0] <= size.min() and size.max() <= survey.WINDOW_SIZE[1]:
                a[axis] = b[axis] = (a[axis] + b[axis]) / 2
                windows.append({'room': 0, 'side': side, **survey.box(a, b), 'window': True})
    return sorted(windows, key=lambda w: (w['side'], w['low']))


def parted(panes, along, low, high):
    """[(first, last)] of the windows that glass from low to high makes: one, or when it is wider than can be, some as wide as a few of its panes."""
    if high - low <= survey.WINDOW_SIZE[1]:
        return [(low, high)]
    edges = sorted({round(float(end[along]), 2) for pane in panes for end in pane} | {round(float(low), 2), round(float(high), 2)})
    edges = [edge for edge in edges if all(not (a[along] + 0.02 < edge < b[along] - 0.02) for a, b in panes)]     # where no pane goes on
    out, start = [], edges[0]
    while start < edges[-1] - 0.05:
        end = max((edge for edge in edges if start + 0.05 < edge <= start + WIDEST), default=min(edge for edge in edges if edge > start + 0.05))
        count = max(1, math.ceil((end - start) / WIDEST - 1e-6))
        out += [(start + (end - start) * k / count + PIER, start + (end - start) * (k + 1) / count - PIER) for k in range(count)]
        start = end
    return out


survey.windows_of = windows_of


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
            if floor is None or not 0.03 < first['low'][2] - floor < 0.32 or any(HIGHER_SILL[0] < floor - level < 2 for level in floors):   # no door between two floors
                continue
            middle, size = np.zeros(3), np.full(3, 0.08)
            middle[axis], middle[1 - axis] = (first['low'][axis] + last['high'][axis]) / 2, first['low'][1 - axis]
            size[axis], size[2] = last['high'][axis] - first['low'][axis] + 2 * STILE, first['high'][2] - floor + STILE
            middle[2] = floor + size[2] / 2
            if all(np.linalg.norm(middle - at) > SAME for at, _ in (*known, *out)):
                out.append((middle, size))
    return out


KNEE = 0.6                                               # metres that the glass of a window starts above the floor, and that of a door does not
NO_STEPS, STEPS_FROM = 1.1, 0.45                         # metres of wall between two doors that leave no room for steps, and what they differ in height then
AT_A_SHOP = 2.0, 0.25                                    # the same two for the glass front of a shop, whose panes are as large as its door: a kerb is lower than that
HIGHER_SILL, IN_A_ROW = (0.3, 1.2), 3                   # metres that such a window is over the foot of the real door, and how many there are at least


def hung_up(doors, no_steps=None, steps_from=None):
    """Numbers of the doors that are windows right beside a real door: in the same wall, so near that no steps go up to them, and their foot well above it."""
    no_steps, steps_from, out = no_steps or NO_STEPS, steps_from or STEPS_FROM, set()
    for number, (at, size) in enumerate(doors):
        axis = int(size[1] > size[0])
        for other, (place, measure) in enumerate(doors):
            if other != number and int(measure[1] > measure[0]) == axis and abs(at[1 - axis] - place[1 - axis]) < 0.6 and abs(at[axis] - place[axis]) - (size[axis] + measure[axis]) / 2 < no_steps \
                    and steps_from < (at[2] - size[2] / 2) - (place[2] - measure[2] / 2) < HIGHER_SILL[1]:
                out.add(number)
    return out


def not_doors(building, doors):
    """The doors without those that are narrow windows down to the knee: several of one size, all as high over the foot of the building's lowest door, with a pane in them."""
    panes, foot = survey.windows_of(building, building.layout), [float(at[2] - size[2] / 2) for at, size in doors]

    def alike(a, b):
        return np.abs(np.sort(doors[a][1]) - np.sort(doors[b][1])).max() < 0.1 and abs(foot[a] - foot[b]) < 0.12

    def has_pane(number):
        at, size = doors[number]
        axis = int(size[1] > size[0])
        return any(abs((pane['low'][axis] + pane['high'][axis]) / 2 - at[axis]) < 0.1 and abs(pane['low'][1 - axis] - at[1 - axis]) < 0.2
                   and pane['low'][2] - foot[number] > 0.05 and pane['low'][2] < at[2] and pane['high'][axis] - pane['low'][axis] < size[axis] - 0.1
                   and any(KNEE < pane['low'][2] - one < 1.5 for one in foot) for pane in panes)
    windows = hung_up(doors)
    return [door for number, door in enumerate(doors)
            if number not in windows and not (has_pane(number) and HIGHER_SILL[0] < min((foot[number] - one for one in foot if foot[number] - one > 0.12), default=0) < HIGHER_SILL[1] and sum(alike(number, other) for other in range(len(doors))) >= IN_A_ROW)]


def gates_of(building):
    """[(middle, size)] of its garage doors, each once."""
    found = []
    for middle, size, _ in seen(room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3), gates=True):
        if all(np.linalg.norm(middle - other[0]) > SAME for other in found):
            found.append((middle, size))
    return found
