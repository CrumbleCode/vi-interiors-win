"""What the map already has in the space of our rooms: the fake rooms behind the windows of shops and trailers, and what stands in a shop
window. It would show through our own rooms, so the layout names it under "hidden", as upstream does for the lobby of its hotel. So it does with what
stands before a door that did not open.

    fakes.py LISTS LAYOUT.json...        puts "hidden" into these layouts, and tells what was found
"""
import csv, functools, json, math, re, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
import building_cut  # noqa: E402
import interior_files  # noqa: E402
from windows.generator.kept import kept  # noqa: E402
from windows.generator.loose import pieces  # noqa: E402

KEPT = Path(__file__).resolve().parent.parent / 'work' / 'standing.npz'
LOOSE = ('prop_am_', 'mint_', 'gmt_', 'prefab_')
FAKE = 'fakeint'
HEAPS = re.compile(r'_(cages|props?|clutter|junk|crates|racks?|shelves|debris|trash|goods)(_\d+\w?)?$')      # of one building, by its name, but not a part of it
NEAR, ALIKE = 0.6, 0.35                 # metres between a fake room and its double without a name, and how much their sizes differ
MUCH = 0.2                              # the part of a thing that has to be in a room for it to be hidden
INSIDE = 0.12                           # metres: what reaches less far into a room belongs to the front of the building
FRONT = re.compile(r'window|door_|kayak|porch|carport|ceilinglight|walllight|awning|canopy|shade_|shutter|fence|aircon|_vent|cable|gutter|pipe|satellite|electric|meter_|cctv|alarm|sign_')          # hangs outside, though its middle can be past the wall


@functools.lru_cache(maxsize=None)
def standing(lists):
    """All that stands on the map and could be in a room: names, places, turns, and the lowest and highest corner of each model."""
    if not KEPT.exists():
        KEPT.parent.mkdir(exist_ok=True)
        KEPT.with_suffix('.part.npz').unlink(missing_ok=True)
        names, places, nameless, fakes = [], [], [], {}
        with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as source:
            for row in csv.DictReader(source, delimiter='\t'):
                name, at = row['name'], [float(row[k]) for k in ('x', 'y', 'z', 'qz', 'qw')]
                if name == '?':
                    nameless.append(('#' + row['hash'], at))
                elif FAKE in name or name.startswith(LOOSE) or HEAPS.search(name):
                    names.append(name), places.append(at)
                    if FAKE in name:
                        fakes.setdefault((round(at[0]), round(at[1])), []).append((name, at))
        doubles = []
        for name, at in nameless:
            around = [one for i in (-1, 0, 1) for k in (-1, 0, 1) for one in fakes.get((round(at[0]) + i, round(at[1]) + k), ()) if math.dist(one[1][:3], at[:3]) < NEAR]
            if around:
                doubles.append((name, at, around))
        wanted, sizes = {n.lstrip('#') for n in names} | {name[1:] for name, _, _ in doubles}, {}
        with open(Path(lists) / 'levels.models.tsv', encoding='utf-8') as source:
            for line in source:
                f = line.split('\t')
                for key in (f[0], f[1]):
                    if key in wanted and key not in sizes:
                        sizes[key] = [float(v) for v in f[5:11]]
        for name, at, around in doubles:
            size = np.array(sizes.get(name[1:], [math.nan] * 6))
            if any(np.abs((size[3:] - size[:3]) - np.subtract(sizes[one][3:], sizes[one][:3])).max() < ALIKE for one, _ in around if one in sizes):
                names.append(name), places.append(at)
        known = [i for i, n in enumerate(names) if n.lstrip('#') in sizes]
        np.savez(KEPT.with_suffix('.part.npz'), names=np.array([names[i] for i in known]), places=np.array([places[i] for i in known]),
                 sizes=np.array([sizes[names[i].lstrip('#')] for i in known]))
        KEPT.with_suffix('.part.npz').replace(KEPT)
    with np.load(KEPT) as kept:
        return kept['names'], kept['places'], kept['sizes']


def rooms_of(layout):
    return [(np.array(room['low']) + (INSIDE, INSIDE, 0), np.array(room['high']) - INSIDE) for room in layout['rooms']]


def paths_of(layout):
    """What has to be clear before every outer door: as wide as the door, as far as a step, from the shins to the head."""
    out = []
    for o in layout['openings']:
        if o.get('window') or 'to' in o:
            continue
        low, high = np.array(o['low'], float), np.array(o['high'], float)
        axis, way = {'north': (1, 1), 'south': (1, -1), 'east': (0, 1), 'west': (0, -1)}[o['side']]
        near, far = sorted((low[axis] + way * 0.65, low[axis] + way * 1.5))
        low[axis], high[axis], low[2], high[2] = near, far, low[2] + 0.2, low[2] + 1.8
        out.append((low, high))
    return out


def found(layout, lists):
    """[{"model", "position"}] of what the map has in the rooms of a layout."""
    names, places, sizes = standing(str(lists))
    origin, turn = np.array(layout['origin']), math.radians(layout['heading'])
    rooms, paths, out = rooms_of(layout), paths_of(layout), []
    for i in np.flatnonzero((np.abs(places[:, :3] - origin) < (45, 45, 12)).all(axis=1)):
        x, y, z, qz, qw = places[i]
        low, high, own = sizes[i][:3], sizes[i][3:], 2 * math.atan2(-qz, qw)               # the list has turns the wrong way round
        fake = FAKE in names[i] or names[i][0] == '#' or HEAPS.search(str(names[i]))
        steps = [np.linspace(a, b, max(3, int((b - a) / 0.4) + 1)) if fake else a + (b - a) * np.arange(0.1, 1, 0.2) for a, b in zip(low, high)]
        points = np.stack(np.meshgrid(*steps, indexing='ij'), -1).reshape(-1, 3)
        points = np.stack([points[:, 0] * math.cos(own) - points[:, 1] * math.sin(own) + x,
                           points[:, 0] * math.sin(own) + points[:, 1] * math.cos(own) + y, points[:, 2] + z], -1) - origin
        points = np.stack([points[:, 0] * math.cos(turn) + points[:, 1] * math.sin(turn),
                           points[:, 1] * math.cos(turn) - points[:, 0] * math.sin(turn), points[:, 2]], -1) + origin
        if not fake and FRONT.search(str(names[i])):                  # a ceiling light that is changed for a speck shows as a white tube, so those stay too
            continue
        within = np.any([((points > a) & (points < b)).all(axis=1) for a, b in rooms], axis=0).mean()
        before = not fake and high[2] - low[2] > 0.6 and np.any([((points > a) & (points < b)).all(axis=1) for a, b in paths], axis=0).any() if paths else False
        if within > (0 if fake else MUCH) or before:
            out.append({'model': str(names[i]), 'position': [float(v) for v in places[i][:3]]})
    return out


def hide(layout, lists):
    """Puts them into the layout, and gives how many."""
    layout.pop('hidden', None)
    if things := found(layout, lists):
        layout['hidden'] = things
    return len(things)


PARTS = re.compile(r'_(dtl|details|detail)(?=(_cln)?$)')      # of a building that is in two models: the walls in the one, what is on them in the other


@kept('parts_of_buildings_2', 'levels.placements.tsv')
def of_buildings(lists):
    """{model: its places} of all that is in two parts or could be."""
    out = {}
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as source:
        for row in csv.DictReader(source, delimiter='\t'):
            if row['name'][:1].islower() and not row['name'].startswith((*LOOSE, 'veg_', 'rock_')):
                x, y, z, qz, qw = (float(row[k]) for k in ('x', 'y', 'z', 'qz', 'qw'))
                out.setdefault(row['name'], []).append([x, y, z, -qz, qw])                 # the list has turns the wrong way round
    return out


SHOP_FRONT = re.compile(r'_(shopfront(_[a-z])?|shop[a-z]|dtl\d?|details?\d?|glass|windows?)$')      # the front of a shop can be a model of its own


WINGS, WING = re.compile('mansion|villa|lrghouse'), re.compile(r'_([a-z]|\d\d)(_dtl|_details?)?$')      # a large house can have each of its wings as a model of its own


def parts_of(cutout, lists):
    """The names of all that a building is made of: its walls, what is on them, and its shop front."""
    known, base = of_buildings(str(lists)), PARTS.sub('', cutout['model'])
    base = next((name for name in (SHOP_FRONT.sub('', base),) if name in known), base)
    if WINGS.search(base) and WING.sub('', base) in known:
        base = WING.sub('', base)                            # the layout was found with one of the wings
    names = [cutout['model'], base, *(name + end for name in (base, cutout['model']) for end in ('_dtl', '_details', '_detail'))]
    wings = WING if WINGS.search(base) and base in known else None
    return dict.fromkeys(names + sorted(name for name in known if name.startswith(base + '_') and (SHOP_FRONT.search(name) or wings and wings.fullmatch(name[len(base):]))))


def turned_as(place):
    """What a cut says of how a part stands: each can be turned in its own way."""
    return {} if abs(place[3]) < 1e-6 else {'rotation': [0.0, 0.0, round(place[3], 8), round(place[4], 8)]}


def right_part(layout, lists, shape):
    """The old doors have to be taken out of the part of the building that they are in. The rooms can have been found with the other part. shape: gives
    the triangles of a model. Puts the right part in the layout, and gives its name if that is another."""
    cutout, origin, turn = layout['cutout'], np.array(layout['origin']), math.radians(layout['heading'])
    best = None
    for model in parts_of(cutout, lists):
        for x, y, z, qz, qw in of_buildings(str(lists)).get(model, ()):
            if math.dist((x, y), cutout['position'][:2]) > 20:
                continue
            try:
                triangles = np.asarray(shape(model), float)
            except (FileNotFoundError, KeyError, ValueError):
                break
            own = 2 * math.atan2(qz, qw)
            at = np.stack([triangles[..., 0] * math.cos(own) - triangles[..., 1] * math.sin(own) + x,
                           triangles[..., 0] * math.sin(own) + triangles[..., 1] * math.cos(own) + y, triangles[..., 2] + z], -1) - origin
            at = np.stack([at[..., 0] * math.cos(turn) + at[..., 1] * math.sin(turn), at[..., 1] * math.cos(turn) - at[..., 0] * math.sin(turn), at[..., 2]], -1) + origin
            large = np.linalg.norm(np.cross(at[:, 1] - at[:, 0], at[:, 2] - at[:, 0]), axis=1) / 2
            area = sum(float(large[((at > np.array(box['low']) - 0.02) & (at < np.array(box['high']) + 0.02)).all(axis=(1, 2))].sum()) for box in cutout['boxes'])
            if best is None or area > best[0] + 1:           # square metres: a door has two sides of two
                best = area, model, [x, y, z], turned_as((x, y, z, qz, qw))
    if best and best[1] != cutout['model']:
        cutout['model'], cutout['position'] = best[1:3]
        cutout.pop('rotation', None)
        cutout.update(best[3])
        return best[1]
    return None


def in_the_map(layout, model, place, shape):
    """The triangles of a part of the building where it stands, turned back as the layout's own numbers are."""
    x, y, z, qz, qw = place
    origin, turn, own = np.array(layout['origin']), math.radians(layout['heading']), 2 * math.atan2(qz, qw)
    triangles = np.asarray(shape(model), float)
    at = np.stack([triangles[..., 0] * math.cos(own) - triangles[..., 1] * math.sin(own) + x,
                   triangles[..., 0] * math.sin(own) + triangles[..., 1] * math.cos(own) + y, triangles[..., 2] + z], -1) - origin
    cutout = layout.get('cutout') or {}
    if model == cutout.get('model') and max(map(abs, cutout.get('rotation', (0, 0))[:2])) > 1e-4:      # a trailer that has sunk at one end
        at = building_cut.placed(cutout, triangles.reshape(-1, 3)).reshape(-1, 3, 3) - origin
    return np.stack([at[..., 0] * math.cos(turn) + at[..., 1] * math.sin(turn), at[..., 1] * math.cos(turn) - at[..., 0] * math.sin(turn), at[..., 2]], -1) + origin


def large(triangles):
    return np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) / 2


SPREAD = np.array([[a, b, 11 - a - b] for a in range(12) for b in range(12 - a)]) / 11      # points all over a triangle
WALL_MAY_GO = 0.3                                            # square metres beside a doorway that a cut may take with it: a blind is wider than its door

SMALL = 0.002                                                # square metres that nobody sees


HANGS_BESIDE = np.array([1.2, 1.2, 0.5])                 # metres that a loose thing in a doorway may be larger than it, both sides together
LOOSE_BESIDE = 1.5


STEP_DEEP, STEP_OVER = 0.6, 0.15                         # metres that a step before a door is deep at least, and that the middle of it can be over the threshold


def is_step(low, high, foot, across):
    """Whether a loose thing in a doorway is the step before it: most of it lies under the threshold, and one stands on it. low, high: of the thing; foot: of the doorway."""
    return bool((low[2] + high[2]) / 2 < foot[2] + STEP_OVER and high[across] - low[across] > STEP_DEEP and high[2] - foot[2] < 0.35)


TRANSOM = 0.1, 1.2, 0.4                                  # metres: how far such a pane may reach beside the doorway and above it, and how thick it is at most


def left_over(triangles, boxes, transoms=False):
    """(more boxes, what cannot be cut) for what still hangs in the doorways after the cut, as that takes only the triangles that are wholly in a box: a blind
    or a panel that sticks out of it stays. A box that would take the wall beside the door too is not given, but told: (which doorway, square metres)."""
    more, told, areas = [], [], large(triangles)

    def wholly(low, high):
        return ((triangles >= low - 1e-3) & (triangles <= high + 1e-3)).all(axis=(1, 2))

    gone = np.zeros(len(triangles), bool)
    for box in boxes:
        gone |= wholly(np.array(box['low']), np.array(box['high']))
    for number, box in enumerate(boxes):
        low, high = np.array(box['low']), np.array(box['high'])
        along = int(np.argmax((high - low)[:2]))
        inner_low, inner_high = low.copy(), high.copy()
        inner_low[[along, 2]] += 0.12, 0.15
        inner_high[[along, 2]] -= 0.12, 0.12
        inner_low[1 - along] -= 0.25
        inner_high[1 - along] += 0.25
        near = np.flatnonzero(((triangles.min(axis=1) < inner_high) & (triangles.max(axis=1) > inner_low)).all(axis=1) & ~gone)
        points = np.einsum('ks,nsx->nkx', SPREAD, triangles[near])           # not its middle: a wall can go right through a doorway
        inside = ((points > inner_low) & (points < inner_high)).all(axis=2).mean(axis=1)
        stays = np.zeros(len(triangles), bool)
        stays[near[inside * areas[near] > SMALL]] = True
        if not stays.any():
            continue
        spots, wall = np.flatnonzero(stays), 0.0
        loose = pieces(triangles[around := np.flatnonzero(((triangles.min(axis=1) < high + LOOSE_BESIDE) & (triangles.max(axis=1) > low - LOOSE_BESIDE)).all(axis=1))])
        piece = np.full(len(triangles), -1)
        piece[around] = loose
        for one in sorted(np.unique(piece[spots]), key=lambda one: -areas[piece == one].sum()):         # the largest first, as the bars of a door go with it. Each loose thing by itself: a blind that is wider than its door hangs before the wall and is not of it
            whole = piece == one
            if not (stays & whole & ~gone).any():
                continue
            new_low, new_high = triangles[whole].min(axis=(0, 1)), triangles[whole].max(axis=(0, 1))
            if one >= 0 and is_step(new_low, new_high, low, 1 - along):
                continue
            hangs = one >= 0 and (new_high - new_low <= high - low + HANGS_BESIDE).all()
            if not hangs:
                new_low, new_high = triangles[stays & whole].min(axis=(0, 1)), triangles[stays & whole].max(axis=(0, 1))
            taken = wholly(new_low, new_high) & ~gone
            others = taken & ~whole if hangs else taken
            points = np.einsum('ks,nsx->nkx', SPREAD, triangles[others])     # a large triangle can be of the doorway and of the wall
            beside = ~((points > low - [0.05, 0.05, 1]) & (points < high + [0.05, 0.05, 0.05]))[..., [along, 2]].all(axis=2)
            goes = float((areas[others] * beside.mean(axis=1)).sum()) if others.any() else 0.0
            with_transom = transoms and new_low[along] > low[along] - TRANSOM[0] and new_high[along] < high[along] + TRANSOM[0] and new_high[2] < high[2] + TRANSOM[1] \
                and new_high[1 - along] - new_low[1 - along] < TRANSOM[2]       # a pane or a post that is as wide as the door at most, and goes on over it
            if goes > WALL_MAY_GO and not with_transom:
                wall += goes
                continue
            gone |= taken
            more.append({'low': [round(float(v) - 2e-3, 4) for v in new_low], 'high': [round(float(v) + 2e-3, 4) for v in new_high]})
        if wall:
            told.append((number, round(wall, 2)))
    return more, told


def clean_doorways(layout, lists, shape):
    """Adds to the cut what it leaves in the doorways. What could not be cut."""
    cutout = layout['cutout']
    for place in of_buildings(str(lists)).get(cutout['model'], ()):
        if math.dist(place[:2], cutout['position'][:2]) < 20:
            more, told = left_over(in_the_map(layout, cutout['model'], place, shape), cutout['boxes'], bool(WINGS.search(cutout['model'])))
            cut_also(layout, lists, shape)
            cutout['boxes'] += more
            # What is only in the other part cannot be taken out of this one, nor what an earlier box has taken already.
            own, held = in_the_map(layout, cutout['model'], place, shape), []
            for box in cutout['boxes']:
                inside = ((own >= np.array(box['low']) + 2e-4) & (own <= np.array(box['high']) - 2e-4)).all(axis=(1, 2))
                if inside.any() or not (more or 'also' in cutout):
                    held.append(box)
                    own = own[~((own >= np.array(box['low']) - 1e-3) & (own <= np.array(box['high']) + 1e-3)).all(axis=(1, 2))]
            cutout['boxes'] = held or cutout['boxes']
            return told
    return []


IN_ROOM, OF_ROOM, STICKS_OUT = 0.12, 0.15, 0.5           # metres off the walls; how large at least; and how far it may go on into a wall, or under the floor
MOSTLY, SEEN = 0.75, 0.1                                  # share of a piece that is in the rooms, for one that goes on further than that; and square metres of it in them
STRIP = 0.05                                             # metres: what is narrower than this nobody sees, and the cut finds nothing of it


def take_out(layout, lists, shape, boxes):
    """Cuts boxes out of every part of a building that has something in them. How many cuts."""
    cutout, count = layout['cutout'], 0
    for model in dict.fromkeys([cutout['model'], *parts_of(cutout, lists)]) if boxes else ():
        for place in of_buildings(str(lists)).get(model, ()):
            if math.dist(place[:2], cutout['position'][:2]) > (40 if WINGS.search(model) else 20):
                continue
            try:
                found = that_cut(in_the_map(layout, model, place, shape), boxes)
            except (FileNotFoundError, KeyError, ValueError):
                break
            own = cutout if model == cutout['model'] else next((one for one in cutout.get('also', ()) if one['model'] == model), None)
            if found and own:
                own['boxes'] += found
            elif found:
                cutout.setdefault('also', []).append({'model': model, 'position': [round(v, 4) for v in place[:3]], 'boxes': found, **turned_as(place)})
            count += len(found)
            break
    return count


def clean_rooms(layout, lists, shape):
    """Adds to the cut of a villa the pieces of the building that are left inside a room: a stump of a wall hung in the hall. How many there were."""
    cutout, boxes = layout['cutout'], [(np.array(box['low']) + IN_ROOM, np.array(box['high']) - IN_ROOM) for room in layout['rooms'] for box in room.get('boxes', ())]
    more = []
    for place in of_buildings(str(lists)).get(cutout['model'], ()) if boxes else ():
        if math.dist(place[:2], cutout['position'][:2]) < 20:
            left = in_the_map(layout, cutout['model'], place, shape)
            for box in cutout['boxes']:
                left = left[~((left >= np.array(box['low']) - 1e-3) & (left <= np.array(box['high']) + 1e-3)).all(axis=(1, 2))]
            for low, high in boxes:
                middle = left.mean(axis=1)
                inside = left[((middle > low) & (middle < high)).all(axis=1) & ((left > low - STICKS_OUT) & (left < high + STICKS_OUT)).all(axis=(1, 2))]
                which = pieces(inside) if len(inside) else np.zeros(0, int)
                for one in np.unique(which):
                    a, b = inside[which == one].min(axis=(0, 1)), inside[which == one].max(axis=(0, 1))
                    if (b - a).max() > OF_ROOM and np.sort(b - a)[1] > STRIP:
                        more.append({'low': [round(float(v) - 2e-3, 4) for v in a], 'high': [round(float(v) + 2e-3, 4) for v in b]})
            more = that_cut(left, more + curtains(layout, in_the_map(layout, cutout['model'], place, shape)))
            break
    cutout['boxes'] += more
    count = len(more)
    for model in parts_of(cutout, lists) if boxes else ():
        for place in of_buildings(str(lists)).get(model, ()):
            if math.dist(place[:2], cutout['position'][:2]) > (40 if WINGS.search(model) else 20):
                continue
            try:
                triangles = in_the_map(layout, model, place, shape)
            except (FileNotFoundError, KeyError, ValueError):
                break
            own = cutout if model == cutout['model'] else next((one for one in cutout.get('also', ()) if one['model'] == model), None)
            for box in own['boxes'] if own else ():
                triangles = triangles[~((triangles >= np.array(box['low']) - 1e-3) & (triangles <= np.array(box['high']) + 1e-3)).all(axis=(1, 2))]
            if found := that_cut(triangles, across_rooms(triangles, boxes)):
                count += len(found)
                if own:
                    own['boxes'] += found
                else:
                    cutout.setdefault('also', []).append({'model': model, 'position': [round(v, 4) for v in place[:3]], 'boxes': found, **turned_as(place)})
            break
    return count


def across_rooms(triangles, rooms):
    """The boxes of the pieces that stand in more than one room, or partly in the wall between two: a face of the building right through an open living has its
    middle in none of them. rooms: (low, high) of each, already IN_ROOM smaller. A piece that is seen outside as well stays."""
    near = triangles[((triangles.max(axis=1) > np.min([low for low, _ in rooms], axis=0)) & (triangles.min(axis=1) < np.max([high for _, high in rooms], axis=0))).all(axis=1)]
    if not len(near):
        return []
    points = np.einsum('ks,nsx->nkx', SPREAD, near)

    def held(more):
        out = np.zeros(points.shape[:2], bool)
        for low, high in rooms:
            out |= ((points > low - more) & (points < high + more)).all(axis=2)
        return out.mean(axis=1)

    area, within, about, around = large(near), held(0.0), held(IN_ROOM + 0.05), held(IN_ROOM + STICKS_OUT)
    keeps = within > 0.15
    if not keeps.any():
        return []
    near, area, within, about, around, out = near[keeps], area[keeps], within[keeps], about[keeps], around[keeps], []
    which = pieces(near)
    for one in np.unique(which):
        mine = which == one
        low, high = near[mine].min(axis=(0, 1)), near[mine].max(axis=(0, 1))
        if (area * within)[mine].sum() > SEEN and np.sort(high - low)[1] > STRIP and ((around[mine] > 0.999).all() or (area * about)[mine].sum() > MOSTLY * area[mine].sum()):
            out.append({'low': [round(float(v) - 2e-3, 4) for v in low], 'high': [round(float(v) + 2e-3, 4) for v in high]})
    return out


def that_cut(triangles, boxes):
    """The boxes that take something that no box before them took already: the cut stops at one that finds nothing."""
    held = []
    for box in boxes:
        low, high = np.array(box['low']), np.array(box['high'])
        if ((triangles >= low + 2e-4) & (triangles <= high - 2e-4)).all(axis=(1, 2)).any():
            held.append(box)
            triangles = triangles[~((triangles >= low - 1e-3) & (triangles <= high + 1e-3)).all(axis=(1, 2))]
    return held


CURTAIN = (0.07, 0.35), (0.2, 0.8), 1.5                  # metres: how thick and how wide it is, and how high at least; a post beside a door is thinner, a leaf wider
ASIDE_OF_DOOR, OVER_DOOR = 0.45, 0.75


def curtains(layout, triangles):
    """The boxes of the curtains that the building has behind its doors that open now: each fold as a whole, as the doorway's own cut took half of them."""
    faces = [(np.array(box['low']), np.array(box['high'])) for room in layout['rooms'] for box in room.get('boxes', ())]
    out = []
    for door in (one for one in layout['openings'] if not one.get('window') and 'to' not in one):
        axis, way = {'north': (1, 1), 'south': (1, -1), 'east': (0, 1), 'west': (0, -1)}[door['side']]
        low, high = np.array(door['low'], float), np.array(door['high'], float)
        glass, middle = low[axis], (low + high) / 2
        walls = [end[axis] for a, b in faces for end in ((b,) if way > 0 else (a,)) if a[1 - axis] - 0.1 < middle[1 - axis] < b[1 - axis] + 0.1 and a[2] - 0.5 < middle[2] < b[2] and abs(end[axis] - glass) < 1.2]
        if not walls:
            continue
        wall = min(walls, key=lambda at: abs(at - glass))
        near, far = sorted((wall - way * 0.35, glass + way * 0.02))
        low[1 - axis], high[1 - axis] = low[1 - axis] - ASIDE_OF_DOOR, high[1 - axis] + ASIDE_OF_DOOR
        low[axis], high[axis], low[2], high[2] = near, far, low[2] - 0.3, high[2] + OVER_DOOR
        there = triangles[((triangles > low) & (triangles < high)).all(axis=(1, 2))]
        which = pieces(there) if len(there) else np.zeros(0, int)
        for one in np.unique(which):
            a, b = there[which == one].min(axis=(0, 1)), there[which == one].max(axis=(0, 1))
            size, deep = b - a, ((a + b)[axis] / 2 - wall) * way
            if CURTAIN[0][0] < size[axis] < CURTAIN[0][1] and CURTAIN[1][0] < size[1 - axis] < CURTAIN[1][1] and size[2] > CURTAIN[2] and deep < 0.7 * abs(glass - wall):
                out.append({'low': [round(float(v) - 2e-3, 4) for v in a], 'high': [round(float(v) + 2e-3, 4) for v in b]})
    return out


def cut_also(layout, lists, shape):
    """A building is in two parts or more: its walls, and what is on them. The ironwork and the panels of an old door can be in the second, and would hang in the
    open doorway. So that is cut too, in the same doorways."""
    cutout, also = layout['cutout'], []
    for model in parts_of(cutout, lists):
        for place in of_buildings(str(lists)).get(model, ()) if model != cutout['model'] else ():
            if math.dist(place[:2], cutout['position'][:2]) > (40 if WINGS.search(model) else 20):
                continue
            try:
                triangles = in_the_map(layout, model, place, shape)
            except (FileNotFoundError, KeyError, ValueError):
                break
            whole = [box for box in cutout['boxes'] if ((triangles >= np.array(box['low'])) & (triangles <= np.array(box['high']))).all(axis=(1, 2)).any()]
            boxes = whole + left_over(triangles, cutout['boxes'], bool(WINGS.search(model)))[0]
            if boxes:
                also.append({'model': model, 'position': [round(v, 4) for v in place[:3]], 'boxes': boxes, **turned_as(place)})
            break
    cutout.pop('also', None)
    if also:
        cutout['also'] = also


if __name__ == '__main__':
    for path in sys.argv[2:]:
        layout = json.loads(Path(path).read_text(encoding='utf-8'))
        before = layout.get('hidden')
        print(Path(path).stem, hide(layout, sys.argv[1]), sorted({t['model'] for t in layout.get('hidden', [])})[:8])
        if layout.get('hidden') != before:
            Path(path).write_text(interior_files.text_of(layout), encoding='utf-8', newline='\n')


HIDES = 1.0                                              # metres: how far the mod hides a model round the place of a hidden prop, ours as well (HIDE_RADIUS in doorway.rs)


def swept_away(layout):
    """The things of ours that the mod would hide with a prop of the map: the same model on the same place. The door of a villa was not there because of it."""
    turn, (ox, oy, _) = math.radians(layout.get('heading', 0)), layout['origin']

    def placed(at):
        x, y = at[0] - ox, at[1] - oy
        return ox + x * math.cos(turn) - y * math.sin(turn), oy + x * math.sin(turn) + y * math.cos(turn), at[2]
    return [item for item in layout['items'] if any(prop['model'] == item['model'] and math.dist(placed(item['position']), prop['position']) < HIDES + 0.1
                                                    for prop in layout.get('hidden', ()))]


def other_doors(layout, others):
    """Hangs a door of another model where the map has the very same one. Gives how many."""
    ours = [item for item in swept_away(layout) if item.get('door')]
    for item in ours:
        item['model'] = others[item['model'][:-2]] + item['model'][-2:]
    return len(ours)
