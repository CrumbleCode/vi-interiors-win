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
        if not fake and FRONT.search(str(names[i])):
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


def parts_of(cutout, lists):
    """The names of all that a building is made of: its walls, what is on them, and its shop front."""
    known, base = of_buildings(str(lists)), PARTS.sub('', cutout['model'])
    base = next((name for name in (SHOP_FRONT.sub('', base),) if name in known), base)
    names = [cutout['model'], base, *(name + end for name in (base, cutout['model']) for end in ('_dtl', '_details', '_detail'))]
    return dict.fromkeys(names + sorted(name for name in known if name.startswith(base + '_') and SHOP_FRONT.search(name)))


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


def left_over(triangles, boxes):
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
            hangs = one >= 0 and (new_high - new_low <= high - low + HANGS_BESIDE).all()
            if not hangs:
                new_low, new_high = triangles[stays & whole].min(axis=(0, 1)), triangles[stays & whole].max(axis=(0, 1))
            taken = wholly(new_low, new_high) & ~gone
            others = taken & ~whole if hangs else taken
            points = np.einsum('ks,nsx->nkx', SPREAD, triangles[others])     # a large triangle can be of the doorway and of the wall
            beside = ~((points > low - [0.05, 0.05, 1]) & (points < high + [0.05, 0.05, 0.05]))[..., [along, 2]].all(axis=2)
            goes = float((areas[others] * beside.mean(axis=1)).sum()) if others.any() else 0.0
            if goes > WALL_MAY_GO:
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
            more, told = left_over(in_the_map(layout, cutout['model'], place, shape), cutout['boxes'])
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


def cut_also(layout, lists, shape):
    """A building is in two parts or more: its walls, and what is on them. The ironwork and the panels of an old door can be in the second, and would hang in the
    open doorway. So that is cut too, in the same doorways."""
    cutout, also = layout['cutout'], []
    for model in parts_of(cutout, lists):
        for place in of_buildings(str(lists)).get(model, ()) if model != cutout['model'] else ():
            if math.dist(place[:2], cutout['position'][:2]) > 20:
                continue
            try:
                triangles = in_the_map(layout, model, place, shape)
            except (FileNotFoundError, KeyError, ValueError):
                break
            whole = [box for box in cutout['boxes'] if ((triangles >= np.array(box['low'])) & (triangles <= np.array(box['high']))).all(axis=(1, 2)).any()]
            boxes = whole + left_over(triangles, cutout['boxes'])[0]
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
