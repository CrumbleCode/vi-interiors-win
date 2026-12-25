"""Draws the plan of an interior: its walls, openings and furniture, each storey by itself, with what is in something else in red.

usage: plan.py LAYOUT.json LISTS OUT.png [FLOOR ...]      FLOOR: heights above the interior's origin; 0 and 3.31 by default when it is that high
"""
import itertools
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SCALE, EDGE, HIGH = 78, 30, 2.6                          # pixels to a metre; round the plan; metres of a storey that are drawn
FLAT = ('floor', 'rug', 'mat_', 'light_', 'carpet', 'ceiling')


def boxes(lists, wanted):
    found = {}
    with open(Path(lists) / 'levels.models.tsv', encoding='utf-8') as lines:
        for line in lines:
            name = line[:line.index('\t')]
            if name in wanted and name not in found:
                found[name] = [float(v) for v in line.split('\t')[5:11]]
    return found


def turned(q, v):
    x, y, z, w = q
    t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0]]


def shape(item, box, origin):
    """(its foot as a polygon, low z, high z), from the origin."""
    stretch, scale = item.get('stretch', (1, 1, 1)), item.get('scale', (1, 1))
    size = [stretch[0] * scale[0], stretch[1] * scale[0], stretch[2] * scale[1]]
    corners = [turned(item['rotation'], [c * s for c, s in zip(corner, size)]) for corner in itertools.product(*zip(box[:3], box[3:]))]
    corners = [[p + c - o for p, c, o in zip(item['position'], corner, origin)] for corner in corners]
    middle = [sum(c[k] for c in corners) / 8 for k in range(2)]
    points = sorted({(round(c[0], 3), round(c[1], 3)) for c in corners}, key=lambda p: math.atan2(p[1] - middle[1], p[0] - middle[0]))
    return points, min(c[2] for c in corners), max(c[2] for c in corners)


def overlap(a, b):
    """How deep two things are in each other, by their upright boxes."""
    return min(min(max(p[k] for p in a[0]), max(p[k] for p in b[0])) - max(min(p[k] for p in a[0]), min(p[k] for p in b[0])) for k in range(2)), \
        min(a[2], b[2]) - max(a[1], b[1])


def draw(layout, found, height):
    origin = layout['origin']
    rooms = [[[v - o for v, o in zip(room[end], origin)] for end in ('low', 'high')] for room in layout['rooms']]
    x0, y0, x1, y1 = min(r[0][0] for r in rooms), min(r[0][1] for r in rooms), max(r[1][0] for r in rooms), max(r[1][1] for r in rooms)
    image = Image.new('RGB', (int((x1 - x0 + 1) * SCALE) + 2 * EDGE, int((y1 - y0 + 1) * SCALE) + 2 * EDGE), 'white')
    pen, font = ImageDraw.Draw(image), ImageFont.load_default(11)
    at = lambda x, y: (EDGE + (x - x0 + .5) * SCALE, EDGE + (y1 + .5 - y) * SCALE)
    things = []
    for item in layout['items']:
        if item['model'] not in found:
            continue
        form = shape(item, found[item['model']], origin)
        if form[2] < height + 0.02 or form[1] > height + HIGH:
            continue
        name = item['model']
        if name.startswith('prefab_') or name.startswith('int_') and 'stretch' in item:
            if form[2] - form[1] > 0.5 and form[1] < height + 1.5:
                pen.polygon([at(*p) for p in form[0]], fill=(90, 90, 90) if form[1] < height + 0.3 else (190, 190, 190))
            continue
        things.append((name, form))
    for opening in layout['openings']:
        low, high = ([v - o for v, o in zip(opening[end], origin)] for end in ('low', 'high'))
        if height - 0.3 < low[2] < height + HIGH:
            pen.line([at(*low[:2]), at(*high[:2])], fill=(0, 110, 255) if opening.get('window') else (0, 170, 0), width=7)
    order = sorted(things, key=lambda t: t[1][2])
    for name, form in order:
        flat = any(word in name for word in FLAT) or 'doorframe' in name or 'door_' in name
        clash = [other for other, theirs in things if theirs is not form and not flat and not any(w in other for w in FLAT) and 'door' not in other
                 and overlap(form, theirs)[0] > 0.04 and overlap(form, theirs)[1] > 0.04]
        pen.polygon([at(*p) for p in form[0]], outline=(220, 0, 0) if clash else (150, 150, 150) if flat else (0, 0, 0), width=3 if clash else 1,
                    fill=None if flat else (255, 235, 200) if form[1] < height + 0.4 else (210, 240, 210))
    for name, form in order:
        middle = at(sum(p[0] for p in form[0]) / len(form[0]), sum(p[1] for p in form[0]) / len(form[0]))
        if 'floor_' not in name and 'doorframe' not in name:
            pen.text(middle, name.replace('prop_am_', '').replace('mint_', ''), fill=(60, 60, 160), font=font, anchor='mm')
    return image


def main(path, lists, out, *floors):
    layout = json.loads(Path(path).read_text(encoding='utf-8'))
    found = boxes(lists, {item['model'] for item in layout['items']})
    high = max(room['high'][2] for room in layout['rooms']) - layout['origin'][2]
    images = [draw(layout, found, float(f)) for f in floors or ((0, 3.31) if high > 4.5 else (0,))]
    sheet = Image.new('RGB', (sum(i.width for i in images), max(i.height for i in images)), 'white')
    x = 0
    for image in images:
        sheet.paste(image, (x, 0))
        x += image.width
    sheet.save(out)


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
