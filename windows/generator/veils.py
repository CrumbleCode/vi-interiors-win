"""What hangs before a window hangs there after the furniture is in: beside a wardrobe it is a little narrower, over a table a little shorter, and where that
would show too much it is left out. Curtains used to go into wardrobes, wall cabinets and lamps."""
import math
import re

DEEP = 0.2                                               # metres from the wall that a curtain needs at most
APART = 0.01                                             # metres between it and the furniture
NARROWER, SHORTER = 0.8, 0.8                             # what part of its width and of its height has to be left
SMALL = 0.25                                             # metres: what is smaller, as a vase on the sill, may stand before it
PASSED = re.compile(r'wall|floor|ceiling|frame|glass|socket|switch|plinth|paint|skirting|curtain|blind|rug|beam|cornice')
ODD = re.compile(r'kitchen|cab1b')                       # kitchens in one piece: their box is mostly air, home.cabinets says where they are


def box(home, item):
    """(x0, x1, y0, y1, z0, z1) from the origin of the layout, or None for what is no furniture."""
    if item.get('stretch') or item.get('outside') or PASSED.search(item['model']) or ODD.search(item['model']):
        return None
    try:
        low, high = home.box_of(item['model'])
    except ValueError:
        return None
    if max(high[0] - low[0], high[1] - low[1]) < SMALL:
        return None
    _, _, sine, cosine = item['rotation']
    turn = 2 * math.atan2(sine, cosine)
    x, y, z = (a - b for a, b in zip(item['position'], home.interior['origin']))
    ends = [(x + a * math.cos(turn) - b * math.sin(turn), y + a * math.sin(turn) + b * math.cos(turn)) for a in (low[0], high[0]) for b in (low[1], high[1])]
    return min(e[0] for e in ends), max(e[0] for e in ends), min(e[1] for e in ends), max(e[1] for e in ends), z + low[2], z + high[2]


def before(home, side):
    """[(first, last, bottom, top)] along a side of a room, of all that stands or hangs within a curtain's depth of it; heights are above the storey's floor."""
    near, far = sorted((side.at, side.at + side.into * DEEP))
    out = []
    for x0, x1, y0, y1, z0, z1 in [*filter(None, (box(home, item) for item in home.items)), *getattr(home, 'cabinets', ())]:
        along, off = ((x0, x1), (y0, y1)) if side.along == 'x' else ((y0, y1), (x0, x1))
        if off[0] < far and off[1] > near + 0.02:
            out.append((*along, z0 - home.base, z1 - home.base))
    return out


def room_for(things, first, last, low, high):
    """(first, last, low) of what can hang there, or None. It stays in the middle of its window as far as it can."""
    left, right, bottom = first, last, low
    for start, end, foot, top in sorted(things, key=lambda t: t[3]):
        if end <= left or start >= right or foot >= high or top <= bottom:
            continue
        if high - top - APART >= SHORTER * (high - low):
            bottom = top + APART
        elif (start + end) / 2 < (first + last) / 2 and end < last:
            left = max(left, end + APART)
        elif start > first:
            right = min(right, start - APART)
        else:
            return None
    return (left, right, bottom) if right - left >= NARROWER * (last - first) else None
