"""Plants in a pot: the furnishing puts the same one everywhere, and this makes others of them that stand in the same place. The last step of a building.

    greens.varied(layout, box_of, name)                  how many are another plant now
"""
import math
import random

USUAL = 'veg_pot_birdofparadise_sml_01'
OTHERS = ['veg_pot_' + one + '_01' for one in ('aspidistra_int', 'snakeplant_int', 'anthurium_int', 'birdsofpara_int', 'bromeliad_int')] + [
    'veg_pot_' + one + '_02' for one in ('snakeplant_int', 'corn_int')]           # not the croton: with it the game stops where many plants stand close by
BEFORE_GLASS = 0.7                                       # metres: what stands so near a window keeps under its sill, or a hand over it
OVER_SILL = 0.25
LEAVES = 0.08                                            # that may stick out a little further than those of the usual one


def rect_of(item, box, origin):
    """What it takes of the floor in the plan, and from what height to what."""
    turn = 2 * math.atan2(item['rotation'][2], item['rotation'][3])
    stretch = item.get('stretch') or (1, 1, 1)
    x, y, z = (a - b for a, b in zip(item['position'], origin))
    corners = [(u * math.cos(turn) - v * math.sin(turn), u * math.sin(turn) + v * math.cos(turn)) for u in (box[0][0] * stretch[0], box[1][0] * stretch[0]) for v in (box[0][1] * stretch[1], box[1][1] * stretch[1])]
    return x + min(u for u, _ in corners), x + max(u for u, _ in corners), y + min(v for _, v in corners), y + max(v for _, v in corners), z + box[0][2] * stretch[2], z + box[1][2] * stretch[2]


def headroom(layout, item, box_of):
    """How high it can be there: up to what hangs over it, or a little over the sill of a window behind it."""
    origin = layout['origin']
    x0, x1, y0, y1, foot, top = rect_of(item, box_of(USUAL), origin)
    most = 9.0
    for other in layout['items']:
        if other is item or max(abs(a - b) for a, b in zip(other['position'][:2], item['position'][:2])) > 4 or any(abs(v) > 0.01 for v in other['rotation'][:2]):
            continue
        a0, a1, b0, b1, low, _ = rect_of(other, box_of(other['model']), origin)
        if a0 < x1 - 0.03 and a1 > x0 + 0.03 and b0 < y1 - 0.03 and b1 > y0 + 0.03 and low > foot + 0.3:
            most = min(most, low - foot - 0.02)
    for opening in layout.get('openings', ()):
        low, high = ([v - o for v, o in zip(opening[end], origin)] for end in ('low', 'high'))
        if opening.get('window') and low[0] - BEFORE_GLASS < x1 and high[0] + BEFORE_GLASS > x0 and low[1] - BEFORE_GLASS < y1 and high[1] + BEFORE_GLASS > y0 and high[2] > foot + 0.3 and low[2] < foot + 2.4:
            axis = 0 if opening['side'] in ('north', 'south') else 1
            if low[axis] < (x1, y1)[axis] and high[axis] > (x0, y0)[axis]:
                most = min(most, max(low[2] - foot, 0) + OVER_SILL)
    return max(most, top - foot)


def varied(layout, box_of, name):
    """Gives others a turn: as many kinds as there are plants, before one comes back."""
    rng, count, left = random.Random('greens ' + name), 0, []
    low, high = box_of(USUAL)
    known = [one for one in OTHERS if (box := box_of(one)) and all(box[0][k] >= low[k] - LEAVES and box[1][k] <= high[k] + LEAVES for k in (0, 1))]
    for item in layout['items']:
        if item['model'] != USUAL:
            continue
        most = headroom(layout, item, box_of)
        left = left or rng.sample([USUAL, *known], len(known) + 1)
        fits = [one for one in left if box_of(one)[1][2] <= most]
        if not fits:
            continue
        left.remove(fits[0])
        count += fits[0] != USUAL
        item['model'] = fits[0]
    return count
