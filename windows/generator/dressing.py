"""What lies on a piece of furniture, as the game itself put it on the same piece in one of its own rooms: where, how turned, how far tilted.

    things = Dressing(lists).on(model, rng, most=5, wanted=lambda name: ...)      # [(model, (x, y, z), (qx, qy, qz, qw))] in the furniture's own frame

A file of the map can hold every state of a room at once, with three bags on one spot of a sofa. So a set is not taken as it is: only things that do not go
through each other, that lie on something, and that stay within the edge. What is read from the game's map is kept in work/, which is not given out."""
import collections
import json
import math
import re
from pathlib import Path

from .blocks import spun, times

HERE = Path(__file__).resolve().parents[1]
THING = re.compile(r'(mint|prop_am)_')
FURNITURE = re.compile(r'^(mint|prop_am)_.*(sofa|chair_arm|armchair|_bed_|drawers_unit|table_(side|coffee|console|dining|bed)|desk_|tv_stand|sideboard|shelf_book|bookcase|kitchen|ottoman|sink_unit|counter|garage_shelf|workbench|shelf_metal_(11|16)a|tool_table)')
NOT_FURNITURE = re.compile(r'lod|cushion|pillow|blanket|light_|poster|painting|bedside_lamp|fan_desk|phone_desk|lamp_desk')
# Not in anybody's home: what belongs to a mission or to the player, what a room has of itself, and what is for sale.
# A single compact disc is so thin that the physics of the game went away on it, in one home each time (28 December 2026).
CRASHES = re.compile(r'cd_disc|_cs_photo|pot_croton')                    # the game stops as it loads a room with one, or may: they belong to a scene of the story
NEVER = re.compile(r'lod|cd_disc|erotic|adult|condom|dildo|weapon|_gun_|ammo|grenade|explosive|_drug|cocaine|meth_|heroin|money|cash|_gold_|_rob_|safe_|_mis_|csc|_ld_|toiletroll|sofa|chair|_door|window|shelf_wall|debris|dirt|stain|decal|blood|'
                   r'rubbish|_conv_|display|price|_ped_|backpack|_bag_|tv_0|_tv_|kitchen|cooker|fridge|table_(side|coffee|dining|console)|desk_wood|drawers|cable|socket|box_cardboard|tool_|plaster')
TRIES, MANY = 5, 12                                          # sets to choose the richest from, and how many of its own are enough
REST, EDGE, THROUGH = 0.035, 0.015, 0.012                    # metres: how far a thing may be above what it lies on, over the edge, and into another


def read(lists):
    """[{furniture: [set, ...]}, boxes]; a set: [[thing, x, y, z, qx, qy, qz, qw], ...]"""
    kept = HERE / 'work' / 'dressings_of_the_game.json'
    if kept.exists():
        return json.loads(kept.read_text())
    boxes, files = {}, collections.defaultdict(list)
    with open(Path(lists) / 'levels.models.tsv', encoding='utf-8') as lines:
        for line in lines:
            f = line.split('\t', 11)
            if THING.match(f[0]) and f[0] not in boxes:
                try:
                    boxes[f[0]] = [float(v) for v in f[5:11]]
                except ValueError:
                    pass
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as lines:
        for line in lines:
            if THING.match(line):
                f = line.rstrip('\n').split('\t')
                x, y, z, qx, qy, qz, qw, across, up = map(float, f[2:11])
                if f[0] in boxes and abs(across - 1) < 0.02 and abs(up - 1) < 0.02:
                    files[f[-1]].append((f[0], x, y, z, -qx, -qy, -qz, qw))              # the list has rotations the wrong way round
    sets, used = collections.defaultdict(set), set()
    for all_of in files.values():
        pieces = [t for t in all_of if FURNITURE.search(t[0]) and not NOT_FURNITURE.search(t[0]) and abs(t[4]) + abs(t[5]) < 0.02]
        if not pieces:
            continue
        near = collections.defaultdict(list)
        for thing in all_of:
            if not NEVER.search(thing[0]):
                near[int(thing[1] // 3), int(thing[2] // 3)].append(thing)
        for piece in pieces:
            box, back, one = boxes[piece[0]], (-piece[4], -piece[5], -piece[6], piece[7]), []
            for i in (-1, 0, 1):
                for k in (-1, 0, 1):
                    for t in near.get((int(piece[1] // 3) + i, int(piece[2] // 3) + k), ()):
                        x, y, z = spun(back, (t[1] - piece[1], t[2] - piece[2], t[3] - piece[3]))
                        if box[0] < x < box[3] and box[1] < y < box[4] and 0.12 < z < box[5] + 0.12:
                            one.append((t[0], round(x, 3), round(y, 3), round(z, 3), *(round(v, 4) for v in times(back, t[4:]))))
            if one:
                sets[piece[0]].add(tuple(sorted(set(one))))
                used |= {t[0] for t in one} | {piece[0]}
    out = [{model: sorted(all_of) for model, all_of in sets.items()}, {name: box for name, box in boxes.items() if name in used or FURNITURE.search(name)}]
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(out))
    return json.loads(kept.read_text())


def around(box, thing):
    """The upright box round a thing as it lies: low and high."""
    corners = [spun(thing[4:], (box[i], box[j], box[k])) for i in (0, 3) for j in (1, 4) for k in (2, 5)]
    return [min(c[n] for c in corners) + thing[1 + n] for n in range(3)], [max(c[n] for c in corners) + thing[1 + n] for n in range(3)]


def meets(a, b):
    return all(a[0][n] < b[1][n] - THROUGH and a[1][n] > b[0][n] + THROUGH for n in range(3))


SOFT = re.compile(r'sofa|chair_arm|armchair|_bed_')
ON_SOFT = re.compile(r'cushion|pillow|blanket|throw|magazine|tv_remote|game_controller|book_|headphones|laptop|tablet_|towel|newspaper')
# What the generator itself puts on furniture at one fixed place: the game's own things come instead.
OURS = re.compile(r'cushion|pillow|magazine|cup_mug|tv_remote|orn_|bowl_|books?_|frame_photo|basket_wicker|radio_|vase|clock_|candle|plant_|plate|laptop|game_|toy_teddy_01')
FEW = {'sofa': 4, 'chair_arm': 1, 'armchair': 1, 'table_coffee': 6, 'drawers': 5, 'table_side': 3, 'console': 5, 'desk': 6, 'garage_shelf': 4, 'shelf_metal': 7, 'workbench': 7}


SCREEN = re.compile(r'laptop|monitor_lcd|com_monitor')


LEANING = 0.07                                           # metres: the box round what leans goes a little into what it is on
ON_BENCH = re.compile(r'tool|hammer|wrench|spanner|screw|drill|saw|plier|paint|spray|oil|can_|tin_|jar_|glue|tape|bolt|nail|clamp|vice|grinder|brush|box_|crate|cable|battery_car|gloves|rag_|torch|spark|jerry|bucket|cup_|mug|radio|bottle|beer|soda|ashtray|clutter_work|clutter_garage')
NOT_ON_BENCH = re.compile(r'microphone|toy|camera|phone|makeup|perfume|jewel|cosmetic|cat_|paint(?:ing|ball)|toothbrush|hairbrush')


def on_bench(name):
    return bool(ON_BENCH.search(name)) and not NOT_ON_BENCH.search(name)


def leans(thing):
    return abs(thing[4]) + abs(thing[5]) > 0.05


class Dressing:
    def __init__(self, lists):
        self.sets, self.boxes = read(lists)
        self.known = {}

    def on(self, model, rng, most=5, wanted=lambda name: True):
        """Things for this piece of furniture, all from one that the game furnished. Empty when it never furnished one."""
        best = []
        sets = [s for s in self.alike(model) if any(wanted(t[0]) for t in s)]
        for one in rng.sample(sets, min(TRIES, len(sets))):
            things = [t for t in one if wanted(t[0])]
            rng.shuffle(things)
            chosen = self.together(model, things, most)
            if len(chosen) > len(best):
                best = chosen
        return best

    def alike(self, model):
        """The sets of this piece, or when there are few also those of pieces of the same kind and size: a thing that lies well on one does so on the other."""
        if model in self.known:
            return self.known[model]
        own, box = list(self.sets.get(model, ())), self.boxes.get(model)
        kind = re.search('sofa|chair|drawers|coffee|console|side|desk|dining', model)
        if box and kind and len(own) < MANY:
            for other in sorted(self.sets):
                their = self.boxes[other]
                if other != model and kind[0] in other and abs(their[5] - box[5]) < 0.12 and all(abs(a - b) < 0.12 for a, b in zip(their[:5], box[:5])):
                    up = box[5] - their[5]
                    own += [[[t[0], t[1], t[2], round(t[3] + up, 3), *t[4:]] for t in s] for s in self.sets[other]]
        self.known[model] = own
        return own

    def together(self, model, things, most):
        """Of these things as many as can be there at the same time."""
        base, chosen, kinds = self.boxes[model], [], collections.Counter()
        soft = bool(re.search('sofa|_bed_|chair', model))
        lying = [around(self.boxes[t[0]], t) for t in things]
        order = sorted(range(len(things)), key=lambda i: round(lying[i][0][2], 1))           # from below, as a thing can lie on another
        for i in order:
            thing, (low, high) = things[i], lying[i]
            kind = re.sub(r'_\d+\w*$', '', thing[0])
            if len(chosen) >= most or kinds[kind] >= (2 if 'cushion' in kind else 1):
                continue
            if any(low[n] < base[n] - EDGE or high[n] > base[3 + n] + EDGE for n in (0, 1)):
                continue
            if any(meets((low, high), other) for _, other in chosen):
                continue
            tops = [base[5]] + [other[1][2] for _, other in chosen if all(other[0][n] < thing[1 + n] < other[1][n] for n in (0, 1))]
            if not soft and min(abs(low[2] - top) for top in tops) > (LEANING if leans(thing) else REST) and 'shelf' not in model and 'kitchen' not in model:
                continue
            kinds[kind] += 1
            chosen.append((thing, (low, high)))
        return [(t[0], tuple(t[1:4]), tuple(t[4:])) for t, _ in chosen]

    def seat(self, model):
        """How high one sits on it, from what lies there flat; None when the game never laid anything on it."""
        flat = [around(self.boxes[t[0]], t)[0][2] for s in self.sets.get(model, ()) for t in s if re.search('magazine|tv_remote|blanket_fold|book_|laptop', t[0]) and not leans(t)]
        flat = sorted(v for v in flat if 0.25 < v < 0.75)
        return flat[len(flat) // 2] if flat else None


def to_the_chair(box, at, q):
    """The place and turn of a screen on a desk so that who sits before it sees the screen: the back of all furniture is at y = 0. In the game some desks are
    sat at from behind, as in an office with a counter, and from there our things come."""
    if spun(q, (0, 1, 0))[1] >= 0:
        return at, q
    middle, turned = [(box[n] + box[3 + n]) / 2 for n in (0, 1)] + [0], times((0, 0, 1, 0), q)
    return tuple(a + b - c for a, b, c in zip(at, spun(q, middle), spun(turned, middle))), turned


# What not everybody has lying about: the game's own rooms are mostly those of criminals.
DRUGS = re.compile(r'syringe|weed|bong|cocaine|_coke_(?!can|bottle)|meth_|crack_|drug|joint_|crystals')
GROWN_UP = re.compile(r'beer|wine|liquor|tequila|champagne|rum_|vodka|whisk|gin_|cigar|ashtray|lighter|pills|razor|erotic|pistol|revolver|knife|ammo')
LOOSE_LIVING = {'friends', 'drinker', 'squatters', 'biker', 'mechanic'}


def fits_them(called=None, state=0, childs=()):
    """wanted(name, base): whether these people have such a thing on that piece of furniture. childs: (low x, high x, low y, high y, low z, high z) of the rooms
    of their children, in the frame of the items."""
    def wanted(name, base):
        if DRUGS.search(name) and state < 2 and called not in LOOSE_LIVING:
            return False
        x, y, z = base['position']
        return not (GROWN_UP.search(name) and any(a <= x <= b and c <= y <= d and e <= z <= f for a, b, c, d, e, f in childs))
    return wanted


def dress(items, lists, rng, theirs=lambda name, base: True):
    """Lays the game's own things on the furniture of a home, for those that the generator puts at one fixed place. How many went and how many came."""
    own, went, came = Dressing(lists), 0, 0
    for base in [item for item in items if FURNITURE.search(item['model']) and not NOT_FURNITURE.search(item['model'])]:
        model, turn = base['model'], base['rotation']
        if model not in own.boxes or abs(turn[0]) + abs(turn[1]) > 0.02 or 'stretch' in base or re.search('kitchen|sink|counter|tv_stand|dining|shelf_(book|wall)|bookcase', model):
            continue
        soft, box, back = SOFT.search(model), own.boxes[model], (-turn[0], -turn[1], -turn[2], turn[3])
        lying = []
        for item in items:
            if item is not base and item['model'] in own.boxes:
                x, y, z = spun(back, [a - b for a, b in zip(item['position'], base['position'])])
                if box[0] - 0.05 < x < box[3] + 0.05 and box[1] - 0.05 < y < box[4] + 0.05 and 0.12 < z < box[5] + 0.12:
                    lying.append((item, (item['model'], x, y, z, *times(back, item['rotation']))))
        most = next((n for kind, n in FEW.items() if kind in model), 3)
        low = own.seat(model) or 0.36
        kind = (lambda name: ON_SOFT.search(name)) if soft else on_bench if re.search('workbench|garage_shelf', model) else lambda name: not re.search('light_|cushion|pillow', name)
        new = own.on(model, rng, most, lambda name: kind(name) and theirs(name, base))
        stays = [around(own.boxes[t[0]], t) for item, t in lying if not OURS.search(item['model'])]
        new = [t for t in new if not (soft and around(own.boxes[t[0]], (t[0], *t[1], *t[2]))[0][2] < low - 0.08) and not any(meets(around(own.boxes[t[0]], (t[0], *t[1], *t[2])), other) for other in stays)]
        old = [item for item, t in lying if OURS.search(item['model'])]
        if not new and not soft:                              # ours may stay, where they are within the edge
            old = [item for item, t in lying if OURS.search(item['model']) and any(a < box[n] - EDGE or b > box[3 + n] + EDGE for n in (0, 1) for a, b in [(lambda q: (q[0][n], q[1][n]))(around(own.boxes[t[0]], t))])]
        for item in old:
            items[:] = [other for other in items if other is not item]
        went, came = went + len(old), came + len(new)
        for name, at, q in new:
            if 'desk' in model and SCREEN.search(name):
                at, q = to_the_chair(own.boxes[name], at, q)
            x, y, z = spun(turn, at)
            items.append({'model': name, 'position': [round(a + b, 4) for a, b in zip(base['position'], (x, y, z))], 'rotation': [round(v, 6) for v in times(turn, q)]})
    return went, came
