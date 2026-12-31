"""What the room beside the living room is for. A home has one place to sit round a television; the other room goes with who lives there, and one without a window
is no room to live in: they keep things in it."""
import math

from windows.generator import kitchens, passions

P, M = 'prop_am_', 'mint_'
TURNS = {'north': 0.0, 'east': -math.pi / 2, 'south': math.pi, 'west': math.pi / 2}       # of what has its back to that wall
# For each household, what such a room can be, the likeliest first.
FOR = {'fisher': ('hobby', 'store'), 'fishing couple': ('hobby', 'guests'), 'divers': ('hobby', 'fitness', 'guests'), 'surfers': ('games', 'hobby', 'fitness'),
       'retired couple': ('guests', 'library', 'hobby'), 'widow': ('hobby', 'guests', 'library'), 'family': ('games', 'guests', 'hobby'),
       'poor family': ('store', 'hobby', 'guests'), 'farmers': ('hobby', 'library', 'guests'), 'hunter': ('hobby', 'games', 'store'), 'mechanic': ('hobby', 'fitness', 'store'),
       'drinker': ('games', 'store', 'hobby'), 'friends': ('games', 'fitness', 'hobby'), 'artist': ('hobby', 'library', 'guests'), 'on holiday': ('games', 'guests'),
       'well off': ('library', 'games', 'fitness'), 'cuban couple': ('hobby', 'guests', 'library'), 'cuban family': ('games', 'hobby', 'guests'),
       'cuban grandmother': ('hobby', 'guests'), 'cuban musician': ('hobby', 'games')}
USUAL = ('library', 'guests', 'hobby', 'store')
CUES = 0.75                                              # metres round a pool table
BOXES = tuple(P + 'box_cardboard_' + n for n in ('05a', '04a', '03a', '10a', '13b', '07a', '01a', '02a'))
HOLDS = tuple(P + n for n in ('shelf_plastic_01a', 'shelf_book_01a', 'shelf_book_res_01a'))


def along_wall(space, pieces, front=0.8):
    """Puts a set of passions.SETS against a wall, and gives (side, middle), or None. A set is of pieces [model, along, away, height, turn]."""
    boxes = []
    for model, along, away, height, turn in pieces:
        (x0, y0, _), (x1, y1, z1) = space.home.box_of(model)
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        ends = [(x * c - y * s, x * s + y * c) for x in (x0, x1) for y in (y0, y1)]
        boxes.append((min(e[0] for e in ends) + along, max(e[0] for e in ends) + along, away - min(e[1] for e in ends), height + z1))
    left, right, deep, high = min(b[0] for b in boxes), max(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    wide = right - left
    found = sorted(space.places(wide, deep, high, front), key=lambda at: space.corner(*at, wide) + space.rng.random() * 0.05)
    for side, middle in found[::max(1, len(found) // 40)][:12]:
        rect = space.strip(side, middle - wide / 2, middle + wide / 2, deep, 0.05)
        use = space.strip(side, middle - wide / 2, middle + wide / 2, front, deep + 0.05)
        if not kitchens.leaves_a_way(space, [rect], [use]):
            continue
        turned = TURNS[side]
        c, s = math.cos(turned), math.sin(turned)
        across = (c if side in ('north', 'south') else s)                # 1 or -1: which way along the wall is up in the numbers of the plan
        start = middle - across * (left + right) / 2
        for model, along, away, height, turn in pieces:
            at = start + across * along
            wall = space.room.wall(side)
            inward = -1 if side in ('north', 'east') else 1
            x, y = (at, wall + inward * (away + 0.05)) if side in ('north', 'south') else (wall + inward * (away + 0.05), at)
            low = space.home.box_of(model)[0][2]
            space.home.set(model, x, y, height - low if height else 0.0, facing=math.degrees(turned) + turn)
        space.take(rect, use)
        space.goals.append(use)
        space.before_wall.append((side, middle - wide / 2, middle + wide / 2, high))
        return side, middle
    return None


def seat(space, style, pick):
    chair = space.add(pick(space, style, 'armchair'), 0.7)
    space.add(pick(space, style, 'floor_lamp'), 0)
    return chair


def hobby(space, style, pick, **_):
    """The largest thing of what they do in their time, a chair, and what they need for it."""
    known = [name for name in style['story'].household.hobbies if name in passions.SETS and name != 'nursery']
    space.rng.shuffle(known)
    done = 0
    for name in known:
        if along_wall(space, passions.SETS[name]['floor']):
            space.home.hobbies = [*getattr(space.home, 'hobbies', []), name]
            done += 1
            if passions.SETS[name]['pictures']:
                space.bare_wall(passions.SETS[name]['pictures'], 1.65, count=2)
            if done == 2 or space.room.area < 14:
                break
    if not done:
        return False
    seat(space, style, pick)
    return True


def library(space, style, pick, **_):
    """Books along the walls, and a chair with a lamp to read them."""
    count = 0
    for _ in range(4 if space.room.area > 14 else 3):
        shelf = space.add(pick(space, style, 'bookcase'), 0.6)
        if shelf:
            space.home.books(shelf[0], (0.42, 0.72))
            count += 1
    return bool(seat(space, style, pick)) and count > 1


def guests(space, style, pick, sleeping=None, **_):
    """A bed for who comes to stay, and little more."""
    bed = space.add([*(pick(space, style, 'bed') if style.get('villa') else ()), *pick(space, style, 'bed_child')], 0.6, lambda s, m, w: 0.2 * space.corner(s, m, w))
    if not bed:
        return False
    space.add(pick(space, style, 'drawers'), 0.6)
    space.add(pick(space, style, 'armchair'), 0.5)
    return True


ARCADE = ('arcade_game_04a',)                            # the only one that works: all others have a note 'Out of order' on their screen


def games(space, style, pick, **_):
    """A pool table if one can play at it, else a machine; and darts."""
    room, table, played = space.room, P + 'pool_table_01a', False
    for turn in ((0, 90) if room.deep > room.wide else (90, 0)):
        wide, deep, _ = space.size(table)
        wide, deep = (deep, wide) if turn else (wide, deep)
        for off_x in (0.0, -0.4, 0.4, -0.8, 0.8):
            for off_y in (0.0, -0.4, 0.4, -0.8, 0.8):
                x, y = (room.x0 + room.x1) / 2 + off_x, (room.y0 + room.y1) / 2 + off_y
                rect = x - wide / 2, x + wide / 2, y - deep / 2, y + deep / 2
                around = rect[0] - CUES, rect[1] + CUES, rect[2] - CUES, rect[3] + CUES
                if not played and space.is_free(around) and kitchens.leaves_a_way(space, [rect], []):
                    space.home.set(table, x, y, facing=turn)
                    space.take(around)
                    played = True
    if not played and style.get('villa'):
        return False                                     # a pool table or nothing: no machine from an amusement hall
    if not played:
        machines = ARCADE
        played = any([bool(along_wall(space, [[P + model, 0, 0.03, 0, 0]])) for model in machines])
    if played:
        seat(space, style, pick)
        space.bare_wall([P + 'dartboard_01a'], 1.73, least=1.2)
        space.bare_wall(style['painting'] if style.get('villa') else passions.SETS['arcade']['pictures'], 1.65, count=2)
    return played


def fitness(space, style, pick, **_):
    done = [bool(along_wall(space, pieces, 0.6)) for pieces in ([[P + 'gym_treadmill_01a', 0, 1.1, 0, 180]], [[P + 'weight_rack_01a', 0, 0.36, 0, 0]], passions.SETS['fitness']['floor'],
                                                                [[P + 'weight_bench_01b', 0, 0.68, 0, 0]])]
    space.bare_wall(passions.SETS['fitness']['pictures'], 1.65, count=2)
    return sum(done) > 1


def store(space, style, pick, **_):
    """Shelves, and boxes on and beside them."""
    count = 0
    for _ in range(3):
        shelf = space.add(HOLDS, 0.6)
        if not shelf:
            break
        count += 1
        for height in (0.42, 0.72):
            if 'book' in shelf[0].house.items[-1]['model']:
                shelf[0].on(space.rng.choice((P + 'box_cardboard_19a', P + 'box_cardboard_01a')), space.rng.uniform(-0.15, 0.15), 0, z=height)
    for model in space.rng.sample(BOXES, 5):
        box = space.add((model,), 0)
        if box and space.rng.random() < 0.6:
            box[0].on(space.rng.choice((P + 'box_cardboard_19a', P + 'box_cardboard_02a')), 0, 0, turn=space.rng.randrange(-12, 12))
        count += bool(box)
    return count > 2


ROOMS = {'hobby': hobby, 'library': library, 'guests': guests, 'games': games, 'fitness': fitness, 'store': store}
DARK = 'store', 'games', 'fitness', 'library'            # what a room without a window can be


def furnish(space, style, pick, without=()):
    """What it has become. without: what it may not be."""
    story = style.get('story')
    wanted = [*FOR.get(getattr(story, 'called', None), USUAL), *USUAL]
    if not space.room.windows:
        wanted = [kind for kind in (*(DARK[:1] if space.room.area < 12 else ()), *wanted, *DARK) if kind in DARK]
    wanted = [kind for kind in wanted if kind not in without and not (kind in ('store', 'guests') and style.get('villa'))]
    kept = ('taken', 'clear', 'on_wall', 'goals', 'before_wall', 'hung')
    before = len(space.home.items), {name: list(getattr(space, name)) for name in kept}
    for kind in dict.fromkeys(wanted):
        if (kind != 'hobby' or story) and ROOMS[kind](space, style, pick):
            return kind
        del space.home.items[before[0]:]
        for name in kept:
            setattr(space, name, list(before[1][name]))
    return None
