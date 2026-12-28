"""Counters that go round a corner, as in the game's own shops: a long one towards the customers with the till on it, and one square to it that ends
at the wall. Who works there comes in at the other end, and stands with the back to the wall. What shops had before was a small one out on the floor."""
from .special import M, P, piece

WAY_IN, TOP, REACH = 0.85, 0.905, 0.33                   # metres that stay free for who works there; of the top; from its edge to the middle of it
# As in three shops of the game. The middle of the long one is at 0, 0; y goes to where one works. [model, x, y, turn], where the till is, how far the one at
# the side reaches to the wall, and from where to where the whole goes along it.
SETS = {
    'long': ([[M + 'counter_conv_03a', 0, 0, 0], [M + 'counter_conv_01a', -1.14, 0.75, 270]], 0.36, 1.52, (-1.8, 1.8)),
    'shop': ([[M + 'counter_retail_18c', 0, 0, 0], [M + 'counter_retail_18d', 0.79, -0.1, 0], [P + 'counter_retail_08a', -1.5, -0.33, 0], [M + 'counter_retail_18b', -2.19, 0.63, 90]], 0.42, 1.4, (-2.2, 1.3)),
    'small': ([[P + 'counter_retail_10a', 0, 0, 0], [M + 'counter_retail_18d', -0.67, -0.01, 270], [P + 'counter_retail_10a', -0.67, 0.66, 270]], 0.36, 1.4, (-1.32, 0.67)),
}
AT_WALL = 2.5                                            # metres of wall that `behind` may take


def ell(name, on=(), behind=(), high=2.3):
    """[blocks.Piece]: one with its side to the left and one with it to the right. on: [model, turn] of what stands on it, turn 0 to the customers.
    behind: [model, x, y, z, turn] at the wall, as in a piece, in AT_WALL metres (what does not fit is left out)."""
    parts, till, deep, (low, high_) = SETS[name]
    out = []
    for way in (1, -1):
        first, last = sorted((low * way, high_ * way))
        middle = last + (WAY_IN if way > 0 else 0)       # x goes the other way in a piece, which is seen from the wall
        things = [[model, middle - x * way, deep - y, 0, (turn * way + 180) % 360] for model, x, y, turn in parts]
        things += [[P + 'till_01a', middle - till * way, deep, TOP, 0]]
        # To both sides of the till, along the long one.
        places = [x for x in (till + 0.45, till + 0.8, till - 0.45, till - 0.85, till - 1.25, till - 1.65) if low + 0.25 < x < high_ - 0.15]
        things += [[model, middle - x * way, deep + REACH, TOP, turn] for (model, turn), x in zip(on, places)]
        wide = last - first + WAY_IN
        start = wide - 0.7 - AT_WALL if way > 0 else 0.7
        things += [[model, start + x, y, z, turn] for model, x, y, z, turn in behind if 0.05 < start + x < wide - 0.05]
        out.append(piece(things, wide, deep + 0.67, high))
    return out


def stand(shops, hall, rng, ceiling, sets, on=(), behind=()):
    """Puts the largest of these that there is room for. Gives whether there is one."""
    behind = [one for one in behind if one[3] + hall.home.box_of(one[0])[1][2] < ceiling - 0.09]
    tall = max([1.4, *(one[3] + hall.home.box_of(one[0])[1][2] + 0.03 for one in behind)])
    return any(shops.counter(hall, [(hall.home.main, one) for one in ell(name, on, behind, tall)], rng, hall.home.main, ceiling) for name in sets)
