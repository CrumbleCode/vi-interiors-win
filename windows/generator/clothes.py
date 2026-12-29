"""Clothes on hangers hang on something. Those that were copied from a shop of the game without the rail they had, or under one that is higher, did not."""
import math
import re

HANGS, RAIL = re.compile(r'^gmt_.*_hang_'), re.compile(r'rail_|_rail|rack_clothes|clothes_rack|slat|hook|pipe')
UNDER = 0.03                                             # metres from the top of a rail to where a hanger is
OFF, HIGHER, LOWER = 0.25, 0.12, 0.75                    # metres: beside its rail, over the top of it, under it; farther away it is not on it


def rail_of(item, rails, box_of):
    """(how far under the top of the nearest rail it hangs, or None when there is none)."""
    best = None
    for rail in rails:
        (x0, y0, _), (x1, y1, top) = box_of(rail['model'])
        turn = 2 * math.atan2(rail['rotation'][2], rail['rotation'][3])
        dx, dy = (a - b for a, b in zip(item['position'][:2], rail['position'][:2]))
        x, y = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
        off = max(x0 - x, x - x1, y0 - y, y - y1, 0)
        under = rail['position'][2] + top - item['position'][2]
        if off < OFF and -HIGHER < under < LOWER and (best is None or off + abs(under) < best[0]):
            best = off + abs(under), under, off, 'stand' in rail['model']
    return best


def to_the_hangers(items, box_of):
    """Rails on a wall that hangers are over: copied from a shop with a second rail higher up, they ran through the middle of the clothes. They come up to them.
    What hung on the low one goes."""
    hangers = [item for item in items if HANGS.search(item['model'])]
    for rail in list(items):
        if not LOW_RAIL.search(rail['model']):
            continue
        (x0, y0, _), (x1, y1, top) = box_of(rail['model'])
        turn, over, on = 2 * math.atan2(rail['rotation'][2], rail['rotation'][3]), [], []
        for item in hangers:
            dx, dy = (a - b for a, b in zip(item['position'][:2], rail['position'][:2]))
            x, y = dx * math.cos(turn) + dy * math.sin(turn), dy * math.cos(turn) - dx * math.sin(turn)
            if x0 - 0.2 < x < x1 + 0.2 and y0 - 0.1 < y < y1 + 0.1:
                higher = item['position'][2] + UNDER - rail['position'][2] - top
                over += [higher] if HIGHER < higher < LOWER and x0 - 0.05 < x < x1 + 0.05 else []
                on += [id(item)] if -0.1 < higher <= HIGHER else []
        if len(over) >= 2 and not any(other is not rail and LOW_RAIL.search(other['model']) and math.dist(other['position'][:2], rail['position'][:2]) < 0.3
                                      and abs(other['position'][2] - rail['position'][2] - min(over)) < 0.1 for other in items) and len(on) < len(over):
            rail['position'] = [*rail['position'][:2], round(rail['position'][2] + min(over), 4)]
            items[:] = [item for item in items if id(item) not in on]


LOW_RAIL = re.compile(r'gmt_rail_wall_(low|high)')


def hung(items, box_of):
    """(the things with every hanger on its rail, how many came up to it, how many had none and are gone)."""
    to_the_hangers(items, box_of)
    rails, out, up, gone = [item for item in items if RAIL.search(item['model']) and not HANGS.search(item['model'])], [], 0, 0
    for item in items:
        if HANGS.search(item['model']):
            found = rail_of(item, rails, box_of)
            if found is None:
                gone += 1
                continue
            if found[3] and found[1] > 0.15:             # of a stand; on a wall there can be a second rail under the first, which is one model with it
                x, y, z = item['position']
                item = {**item, 'position': [x, y, round(z + found[1] - UNDER, 4)]}
                up += 1
        out.append(item)
    return out, up, gone
