"""What the ground does under a building, as the game itself said (test in windows/README.md): the copies of its files do not have the bare ground. Where that, or a
slab of the building, is higher than our floor it would lie over the carpet, so there the floor comes up; and where weeds grow right under it they would stand in the
rooms, so there the mod asks the game to grow nothing (pengvin-mod/src/plants.rs)."""
import json
import math
from pathlib import Path

FILE = Path(__file__).with_name('ground.json')
MOST_UP = 0.16                                           # metres that a floor comes up at most: more would be a step at the door
SIZES = {15: 1.5, 20: 2.0, 25: 2.5, 30: 3.0, 35: 3.5}    # of the round places without plants that the mod knows, by the end of their names
MOST_PLACES = 9
LEANS = 0.8                                              # metres beside a room of a villa where nothing grows either: a palm there has its leaves in the room
WAY_OUT = 1.1                                            # metres beside a room where it does not matter that nothing grows


def of(name):
    known = json.loads(FILE.read_text(encoding='utf-8')) if FILE.exists() else {}
    return known.get(name, {})


def lifted(chosen, name):
    """A start with its floor over the ground. Its openings stay where the building has them."""
    known, (area, count, start, box, ceiling, *rest), why = of(name), *chosen
    x, y, z = start['origin']
    up = min(known['floor'] + known['up'] - z, MOST_UP) if 'up' in known else 0.0          # it was measured from the floor of then, which another front door can change
    if up < 0.004:
        return chosen
    return (area, count, {**start, 'origin': [x, y, round(z + up, 4)]}, box, ceiling - up, *rest), why


def places(wide, deep):
    """[(x, y)] from the middle and the size of the fewest round places that cover a floor and go little past it."""
    best = None
    for size, radius in SIZES.items():
        for across in range(1, 6):
            for along in range(1, 6):
                a, b = wide / across, deep / along
                if across * along > MOST_PLACES or math.hypot(a, b) / 2 > radius:
                    continue
                past = max(radius - a / 2, radius - b / 2)
                worth = across * along + 6 * max(0.0, past - WAY_OUT)
                if best is None or worth < best[0]:
                    best = worth, size, [((i + 0.5) * a - wide / 2, (k + 0.5) * b - deep / 2) for i in range(across) for k in range(along)]
    return best[1:] if best else (35, [(0.0, 0.0)])


def without_plants(layout, name, turned):
    """Adds to a layout what keeps the weeds out of its rooms on the ground. turned: gives where a place of the layout is on the map."""
    if not of(name).get('plants'):
        return 0
    floor, more = layout['origin'][2], []
    for room in (part for one in layout['rooms'] for part in one.get('boxes') or [one]):      # a villa has a box for each of its rooms
        if 'low' not in room or abs(room['low'][2] - floor) > 0.6:
            continue
        low, high = room['low'], room['high']
        beside = 2 * LEANS if 'boxes' in layout['rooms'][0] else 0.0
        size, spots = places(high[0] - low[0] + beside, high[1] - low[1] + beside)
        for x, y in spots:
            at = turned(layout, [(low[0] + high[0]) / 2 + x, (low[1] + high[1]) / 2 + y, room['low'][2] - 0.2])
            more.append({'model': 'vi_interiors_no_plants_%d' % size, 'position': [round(float(v), 3) for v in at]})
    layout['hidden'] = [*(one for one in layout.get('hidden', []) if not one['model'].startswith('vi_interiors_no_plants')), *more]
    return len(more)
