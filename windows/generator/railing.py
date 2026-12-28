"""A railing before a door upstairs that has nothing before it: a building of the game can have a door there without a balcony, and whoever went out fell."""
from . import reveals

HIGH, OUT, BESIDE = 1.05, 0.12, 0.02                     # metres: over the floor, from the leaf to the railing, and past the opening on both sides
RAIL, BOTTOM, BAR, POST, APART = 0.05, 0.14, 0.03, 0.045, 0.13


def add(home, along, first, last, across, out, floor, paper):
    """A railing along a wall from first to last. across: where the leaf hangs; out: 1 or -1, the way out of the house; floor: the height of its threshold."""
    up, down = (0, 0, 1), (0, 0, -1)
    way = (0, out, 0) if along == 'x' else (out, 0, 0)
    first, last = first - BESIDE, last + BESIDE
    middle, wide, at = (first + last) / 2, last - first, across + out * OUT
    reveals.board(home, along, middle, at, floor + HIGH - RAIL, up, way, RAIL, wide, 0.045, paper, True)
    reveals.board(home, along, middle, at, floor - BOTTOM + 0.02, up, way, BOTTOM, wide, 0.05, paper, True)       # the bare ends of the bars are behind it
    for end in (first + POST / 2, last - POST / 2):      # to the wall
        reveals.board(home, along, end, across + out * OUT / 2, floor + HIGH - 0.005, down, way, HIGH - 0.02, POST, OUT + 0.04, paper, True)
    count = max(1, round(wide / APART))
    for k in range(1, count):
        reveals.board(home, along, first + wide * k / count, at, floor + HIGH - RAIL / 2, down, way, HIGH - RAIL, BAR, BAR, paper, True)
    return count + 3
