"""Fewer models of our own. The game has room for about 33,000 of them beside its own, of all the mods together. Every
wall, board and frame of another size was one.

shared(items): the things of an interior as they are to be placed, after with_colours (copied_game.py):
- a painted panel (panel.HOSTS, of plaster without a pattern) that is square to the ground is one model for all of about its shape: the game can make a model higher, and
  wider, but wider is thicker too. (It does so along the axes of the world, whatever way the model is turned: not along its own.)
- the paper of a narrow piece, as beside a window, begins at the piece and not where the paper of the wall is.
- the solid wall inside a painted one is not seen, so it can be a few pieces of a usual size that go through one another."""
import math

import build_layout_pack as layout_pack
import rooms

PLASTER = 'int_con_1_gfa_bathroom_wall_1'
THICKER = 0.004                                          # metres that a panel can be thicker or thinner than asked
MOST = 3.0                                               # times as long as a model, or as short
HIGH = 0.4, 2.6                                          # metres of the models: the nearest is made higher or lower
NARROW = 0.35                                            # metres: on what is less wide nobody sees where a pattern begins, nor that it is drawn out
CORES = 0.15, 0.6, 2.4                                   # metres of the pieces of a solid wall, along it and up; the largest that fits
SHORTER = 0.004                                          # metres that a solid wall ends before the painted one round it, at both ends: its studs were seen at the end
THICK = 0.212                                            # metres of rooms.WALL


def moved(item, x, y, z):
    """Its place, so far from its origin along its own axes."""
    return [round(at + by, 4) for at, by in zip(item['position'], layout_pack.rotated(item['rotation'], [x, y, z]))]


def upright(item):
    """The same panel standing up, its longer side along x, however it was turned; None for one that is not square to the ground."""
    size = item['stretch']
    ways = [layout_pack.rotated(item['rotation'], [float(k == axis) for k in range(3)]) for axis in range(3)]
    up = next((axis for axis in range(3) if abs(ways[axis][2]) > 0.999999), None)
    if up is None:
        return None
    along, deep = sorted((axis for axis in range(3) if axis != up), key=lambda axis: -size[axis])
    middle = [at + way * size[2] / 2 for at, way in zip(item['position'], ways[2])]
    turn = math.atan2(ways[along][1], ways[along][0]) / 2
    return {**item, 'stretch': [size[along], size[deep], size[up]], 'position': [round(middle[0], 4), round(middle[1], 4), round(middle[2] - size[up] / 2, 4)],
            'rotation': [0.0, 0.0, math.sin(turn), math.cos(turn)]}


LENGTHS = 0.06, 0.54, 4.86                               # metres of the models: each does for what is up to MOST times as long, or as short
STEPS = 0.08, 0.04, 0.02, 0.01, 0.005                    # between the shapes that there are models of, as a part of them: the widest that keeps to THICKER


def models_for(panels):
    """{number of a panel: (length, thickness) of the model that it is made of}. A model that is made longer is thicker by as much, so it does for all that have about
    its shape from above. The shapes are the same ones in all buildings: a copy has one name in all of them (copied_game.py), and counts once."""
    out = {}
    for number, (along, deep, _) in panels.items():
        step = next((one for one in STEPS if deep * one / 2 <= THICKER), STEPS[-1])
        size = min(LENGTHS, key=lambda one: abs(math.log(along / one)))
        out[number] = size, round(size * math.exp(round(math.log(deep / along) / step) * step), 5)
    return out


MOST_THINGS = 1500                                       # in a building whose solid walls are of pieces: the game stops where four villas of 3,000 are near each other


def shared(items):
    out = pieces(items, True)
    return out if len(out) <= MOST_THINGS else pieces(items, False)


def pieces(items, split):
    """split: the solid walls inside painted ones are of usual sizes, and not one of its own size each."""
    stand = {n: upright(item) for n, item in enumerate(items) if item['model'] == PLASTER and 'stretch' in item and 'paper' not in item and item.get('scale', [1, 1]) == [1, 1]}
    panels = {n: tuple(item['stretch']) for n, item in stand.items() if item}
    models, out = models_for(panels), []
    for number, item in enumerate(items):
        if number in panels:
            item, (along, thick, high) = stand[number], panels[number]
            tall = min(HIGH, key=lambda one: abs(math.log(high / one))) if max(along, thick) > NARROW else HIGH[-1]
            out.append({**item, 'stretch': [*models[number], tall], 'scale': [round(along / models[number][0], 5), round(high / tall, 5)]})
        elif item['model'] == rooms.WALL and 'paper' in item and sorted((item['stretch'][0] * rooms.WALL_LONG, item['stretch'][1] * THICK, item['stretch'][2] * rooms.WALL_HIGH))[1] < NARROW:
            out.append({**item, 'paper_at': [0.0, 0.0, 0.0]})
        elif item.get('core'):
            whole = {k: v for k, v in item.items() if k != 'core'}
            out += cores(whole) if split else [{**whole, 'stretch': [round(max(whole['stretch'][0] - 2 * SHORTER / rooms.WALL_LONG, whole['stretch'][0] / 2), 5), *whole['stretch'][1:]]}]
        else:
            out.append(item)
    return out


def spread(size, middle):
    """(how long a piece is, where the middles are) of what covers a length: the largest usual size that fits in it, as often as needed."""
    piece = max((one for one in CORES if one <= size + 1e-6), default=None)
    if piece is None:
        return size, [middle]
    count, size = math.ceil((size - 1e-6) / piece), max(size - 2 * SHORTER, piece)
    return piece, [middle + (size - piece) * (k / (count - 1) - 0.5 if count > 1 else 0) for k in range(count)]


def cores(item):
    along, thick, high = item['stretch']
    wide, places = spread(along * rooms.WALL_LONG, 0.0)
    tall, feet = spread(high * rooms.WALL_HIGH, high * rooms.WALL_HIGH / 2)
    if tall > 2:                                         # up to the ceiling: that is the same for most, and one piece is enough
        tall, feet = high * rooms.WALL_HIGH, [high * rooms.WALL_HIGH / 2]
    return [{**item, 'stretch': [round(wide / rooms.WALL_LONG, 5), thick, round(tall / rooms.WALL_HIGH, 5)], 'position': moved(item, x, 0, z - tall / 2)} for x in places for z in feet]
