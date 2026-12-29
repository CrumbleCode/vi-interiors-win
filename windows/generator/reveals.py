"""What closes the space round an outer door: between the wall of the building and our own, and beside the door's frame.

A door hangs in the building's wall, and our wall is 30 to 80 cm further in. Upstream leaves what is between them open: who walks in looks between the
two walls, at nothing. The frame has one size too, 1.22 by 2.26 metres, but the doorways of the game are up to 1.4 metres wide and 2.5 high.
While a door is shut, the game shows nothing of the interior to who is outside, and nothing of what stands in its doorway to who is inside. So the frame, the
threshold and the strips beside them are there twice: in the interior, and on the open map, as the door is.
"""
import math

import rooms as walls

from . import pairs, styles

HIGH = walls.DOOR_HIGH
BOARD = 0.02                                             # metres that a board is thick
SHOWS = 0.005                                            # it comes so far out of the end of our own wall, not to flicker with it
FRAME_TOP, FRAME_DEEP = walls.SILL + 2.261, 0.033        # of the frame: its top, and half its depth
BEYOND, BEHIND, UNDER = 0.12, 0.02, 0.01                 # a strip beside the frame: how far it goes on behind the building's wall, how far behind the glass it is, and under the frame's top
BESIDE_LEAF = 0.05                                       # and how far under the frame's sides: who looks along the wall sees past less
STEP_LOW, STEP_HIGH, STEP_DEEP = -0.05, 0.046, 0.13      # the threshold below the door
FLOOR_HIGH = 0.016                                       # the boards on the floor behind it
WOOD, PLASTER = styles.MORE_PAPERS['panels'], walls.CEILING_PAPER   # what is called plain among the wallpapers has small flowers, and one sees it from outside
OVER = 0.0015                                            # metres that what is in the interior covers its double by, not to flicker with it while the door is open
JAMB = 0.005                                             # metres that the strip beside a pair of leaves comes before their edge
NEAR = 0.4                                               # metres from the middle of a doorway to its frame
LEAST = 0.04                                             # metres; a narrower board is not worth it


def board(home, along, place, across, z, long_way, flat_way, length, wide, thick, paper, at_door=False):
    """A board from a place (along the wall, through it, up) in the direction long_way. Its bare end runs on for a seventh, so that has to be out of sight."""
    x, y = (place, across) if along == 'x' else (across, place)
    if at_door:
        board(home, along, place, across, z, long_way, flat_way, length, wide - 2 * OVER, thick - 2 * OVER, paper)
        home.items[-1]['at_door'] = True
    home.add(walls.WALL, x, y, z, walls.turn_of(walls.cross(flat_way, long_way), flat_way, long_way),
             (wide / walls.WALL_LONG, thick / walls.WALL_THICK, length / walls.PLASTERED / walls.WALL_HIGH), paper)


def close(home):
    """Adds the boards of all outer doors. After home.shell, which knows which doors there are."""
    up, made = (0, 0, 1), 0
    openings = [(opening, [[v - o for v, o in zip(opening[end], home.interior['origin'])] for end in ('low', 'high')]) for opening in pairs.joined(home.interior['openings'])]
    for opening, (low, high) in openings:
        if opening.get('window'):
            continue
        # A balcony door upstairs: everything of it is as far up as its floor.
        # And one that is higher than the floor behind it (stoop.py): else the board over a door of the usual height went through its pane.
        base = walls.STOREY * round(low[2] / walls.STOREY) if low[2] > 1.5 else opening.get('raised', 0.0)
        low, high = [*low[:2], low[2] - base], [*high[:2], high[2] - base]
        x0, x1, y0, y1 = home.space_of(opening) if hasattr(home, 'space_of') else home.space
        side = opening['side']
        along = 'x' if side in ('north', 'south') else 'y'
        axis = 'xy'.index(along)
        inner = {'west': x0, 'east': x1, 'south': y0, 'north': y1}[side]
        out = 1 if side in ('north', 'east') else -1
        glass, middle, sideways = low[1 - axis], (low[axis] + high[axis]) / 2, walls.UNIT[along]
        # A pair of leaves without a frame fills its doorway, and the wall is open a little further.
        framed = pairs.frame_of({**opening, 'low': low, 'high': high})
        pair, HALF, model = opening.get('pair') and not framed, framed[0] if framed else walls.DOOR_WIDE / 2, framed[2] if framed else walls.FRAME
        x, y = (middle, glass) if along == 'x' else (glass, middle)
        frame = min((item for item in home.items if item['model'] == model and not item.get('outside') and abs(item['position'][2] - home.place(0, 0, base)[2]) < 1),
                    key=lambda item: math.dist(item['position'][:2], home.place(x, y, 0)[:2]), default=None)
        if not pair and (frame is None or math.dist(frame['position'][:2], home.place(x, y, 0)[:2]) > NEAR):
            continue                                     # a door of another kind, with a frame of its own
        wide_half, tall = ((high[axis] - low[axis]) / 2 + walls.BESIDE_LEAF, high[2]) if opening.get('pair') else (HALF, HIGH)
        head = high[2] if pair else FRAME_TOP
        depth = (glass - inner) * out - FRAME_DEEP + 0.004
        beside = inner - out * walls.BESIDE
        paper = walls.WALLPAPERS[home.paper_at(*((middle, beside) if along == 'x' else (beside, middle)))]
        if depth > LEAST:
            across = inner + out * depth / 2
            for way in (-1, 1):
                board(home, along, middle + way * (wide_half - SHOWS + BOARD / 2), across, base, up, sideways, tall + BOARD, depth, BOARD, paper)
            edge = wide_half + BOARD
            board(home, along, middle - edge, across, base + tall - 0.003 + BOARD / 2, sideways, up, 2 * edge, depth, BOARD, paper)
            board(home, along, middle - edge, across, base + FLOOR_HIGH - BOARD / 2, sideways, up, 2 * edge, depth, BOARD, WOOD)
        step = min(STEP_LOW, low[2] + STEP_LOW)               # the old door went further down than the new one
        board(home, along, middle - wide_half, glass, base + (step + STEP_HIGH) / 2, sideways, up, 2 * wide_half, STEP_DEEP, STEP_HIGH - step, WOOD, True)
        # Beside and above the frame, no further than the next window.
        half, top, strip = (high[axis] - low[axis]) / 2, high[2], glass - out * BEHIND
        for way in (-1, 1):
            near = [min(way * (first[axis] - middle), way * (last[axis] - middle)) for other, (first, last) in openings if other is not opening and other['side'] == side and first[2] - base < HIGH and last[2] > base]
            # Also where the old door was no wider than the frame: the hole in the wall can be, and daylight then falls on the frame.
            end = min([max(half, wide_half) + BEYOND, *(one for one in near if one > 0)])
            start = (high[axis] - low[axis]) / 2 - pairs.BESIDE - JAMB if pair else HALF - BESIDE_LEAF
            end = wide_half + BEYOND if opening.get('pair') else end
            if end - start > LEAST:
                board(home, along, middle + way * (start + end) / 2, strip, base, up, walls.UNIT['y' if along == 'x' else 'x'], max(top, head) + BEYOND, end - start, BOARD, PLASTER, True)
        if top > head - UNDER:
            wide = max(half, wide_half) + BEYOND
            board(home, along, middle - wide, strip, base + (head - UNDER + top + BEYOND) / 2, sideways, walls.UNIT['y' if along == 'x' else 'x'], 2 * wide, top + BEYOND - head + UNDER, BOARD, PLASTER, True)
        made += 1
        if pair:
            continue
        home.items.append({**frame, 'outside': True})
        frame['stretch'] = [round(1 - OVER / HALF, 5), round(1 + OVER / FRAME_DEEP, 5), round(1 - OVER / walls.DOOR_HIGH, 5)]
    return made
