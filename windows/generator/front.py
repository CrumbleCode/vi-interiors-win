"""Which of a building's doors is its front door: by what the game put beside it, and by the side that the street is on."""
import collections
import csv
import math
import re
from pathlib import Path

import build_room_pack as room_pack  # noqa: E402
from windows.generator.kept import kept

STREET = re.compile(r'streetlight|parking_meter|sign_reg_|sign_street|sign_stop|hydrant|traffic_light|bus_stop|mailbox|letterbox|power_?pole|utility_?pole|telegraph|manhole|sign_parking')
BESIDE = [(re.compile(words), points) for words, points in (
    (r'menu_(?!table)', 4), (r'mat_door|doormat|mat_entrance|mat_welcome|mat_out', 4), (r'door_?bell|intercom|house_?num|housenum|sign_address', 4),
    (r'sign_(neon_)?open|sign_closed|opening_hours|open_24|sticker_card|sign_door_(open|push|pull)', 5), (r'awning|canopy', 2),
    (r'light_(wall|ext|porch|exterior|lantern|sconce)|wall_?light|porch_?light', 1), (r'pot_|planter|veg_pot|topiary', 0.7), (r'chair|bench|seat', 0.3),
    (r'wheelie|bin_|trash|rubbish|dumpster|gas_meter|meter_|ac_unit|aircon|_ac_|crate|pallet|barrel|drum_oil', -1.2), (r'no_access|staff|employee|sign_delivery|loading', -6))]
CELL = 20.0                                              # metres
STEP, UP = 2.4, 2.6                                      # what is so near a door, and so much higher or lower at most, is beside it
NEAR_STREET, FAR_STREET = 4.0, 40.0                      # what is on a street says where that is
MOST_STREET = 3.0                                        # points
WIDE, HIGHER = 1.0, 3.0                                  # points for a door of two leaves, and those that one a storey up loses
OUTWARD = 0.25


@kept('beside_doors_2', 'levels.placements.tsv')
def signs(lists):
    """{cell: [(x, y, z, whether it is of a street, points beside a door)]}"""
    out = collections.defaultdict(list)
    with open(Path(lists) / 'levels.placements.tsv', encoding='utf-8') as source:
        for row in csv.DictReader(source, delimiter='\t'):
            name = row['name']
            if 'lod' in name:
                continue
            street, points = bool(STREET.search(name)), next((points for words, points in BESIDE if words.search(name)), 0)
            if street or points:
                x, y = float(row['x']), float(row['y'])
                out[int(x // CELL), int(y // CELL)].append((x, y, float(row['z']), street, points))
    return dict(out)


def points_of(near, at, way):
    """(for what is beside a door at a place in the world, for how much it faces a street) when way is its way out."""
    beside = street = 0.0
    for x, y, z, of_street, points in near:
        dx, dy = x - at[0], y - at[1]
        far, ahead = math.hypot(dx, dy), dx * way[0] + dy * way[1]
        if points and far < STEP and abs(z - at[2]) < UP and ahead > -0.4:
            beside += points
        if of_street and NEAR_STREET < far < FAR_STREET:
            street += ahead / far * min(1, 12 / far)
    return beside, street


def scores(layout, doors, lists):
    """How much each door, (middle, size) in the numbers of the building's layout, looks like the front door."""
    if not doors:
        return []
    places, out, still = signs(str(lists)), [], {**layout, 'origin': [0, 0, 0]}
    lowest = min(middle[2] for middle, _ in doors)
    for middle, size in doors:
        at, best = room_pack.turned(layout, [float(v) for v in middle]), None
        cell = int(at[0] // CELL), int(at[1] // CELL)
        near = [one for a in range(-2, 3) for b in range(-2, 3) for one in places.get((cell[0] + a, cell[1] + b), ())]
        from_middle = [float(middle[k] - layout['origin'][k]) for k in (0, 1)]
        axis = 1 if size[0] >= size[1] else 0            # a door goes out across its wall
        for sign in (1, -1):
            way = [0.0, 0.0, 0.0]
            way[axis] = float(sign)
            beside, street = points_of(near, at, room_pack.turned(still, way))
            guess = street + OUTWARD * 4 * from_middle[axis] * sign / max(1.0, math.hypot(*from_middle))
            if best is None or guess > best[0]:
                best = guess, beside, street
        out.append(best[1] + max(-MOST_STREET, min(MOST_STREET, best[2])) + WIDE * (max(size[:2]) > 1.5) - HIGHER * (middle[2] > lowest + 1.8))
    return out


def best(layout, doors, lists):
    """The number of the front door."""
    found = scores(layout, doors, lists)
    return max(range(len(found)), key=lambda n: found[n]) if found else None
