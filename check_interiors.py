"""Check every interior in the database, and write its index. Needs neither the game nor any package.

usage: check_interiors.py [--write-index]        the index is written with a release, so that contributions do not meet in it
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER, INDEX = os.path.join(HERE, 'interiors'), os.path.join(HERE, 'interiors', 'README.md')
ID = re.compile(r'[a-z0-9_]{3,40}$')
MODEL = re.compile(r'[a-z0-9_]{3,80}$')
NUMBERED = re.compile(r'#[0-9a-f]{16}$')                 # a model whose name nobody knows
SIDES = ('north', 'south', 'east', 'west')
MOST_ROOMS = 31                                          # their number has five bits
NEEDED = {'name', 'author', 'description', 'outside', 'origin', 'heading', 'rooms', 'openings', 'items'}
IN_A_BUILDING, HIDDEN = {'cutout', 'doorways'}, 'hidden'
TESTED = 'tested'                                        # who walked through it in the game; only such ones are released
ITEM_KEYS = {'model', 'position', 'rotation', 'scale', 'stretch', 'laid', 'holes', 'paper', 'outside', 'door', 'lift', 'paper_at', 'spooner'}
MOST_TEXT, MOST_ITEMS, MOST_OPENINGS = 300, 6000, 166    # stock interiors have as many openings; the game has room for tens of thousands of things
MAP_LIMIT = 20000                                        # metres from the middle of the map
WALL_MARGIN = 2.0                                        # metres an item's origin may be outside the rooms: deep windows, lamps under a ridge
DOOR_REACH = 0.5                                         # metres an outer door's hinge can be from its opening
LIFT_STOPS = (2, 13)                                     # how many doors a lift can have (lift_file.py)
DOORS_APART = 1.5                                        # metres: nearer than this, two interiors claim one door
UNIT_TOLERANCE = 1e-3


def is_numbers(value, count):
    return (isinstance(value, list) and len(value) == count
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < MAP_LIMIT for v in value))


def is_box(value):
    return isinstance(value, dict) and all(is_numbers(value.get(end), 3) for end in ('low', 'high')) and all(
        a <= b for a, b in zip(value['low'], value['high']))


def boxes_of(room):
    """The boxes that a room is made of."""
    return room.get('boxes', [room])


def gap(point, box):
    """Metres from a point to a box."""
    return math.dist(point, [min(max(v, low), high) for v, low, high in zip(point, box['low'], box['high'])])


def problems_of_item(item, rooms):
    if not isinstance(item, dict) or not MODEL.match(str(item.get('model'))):
        return ['has no model name']
    found = ['has unknown keys: %s' % ', '.join(sorted(set(item) - ITEM_KEYS))] if set(item) - ITEM_KEYS else []
    if not is_numbers(item.get('position'), 3):
        return found + ['has no position']
    if not is_numbers(item.get('rotation'), 4) or abs(math.hypot(*item['rotation']) - 1) > UNIT_TOLERANCE:
        found.append('has no unit quaternion as its rotation')
    for key, count in (('scale', 2), ('stretch', 3)):
        if key in item and (not is_numbers(item[key], count) or min(item[key]) <= 0):
            found.append('has a bad %s' % key)
    inside = any(all(low - WALL_MARGIN <= v <= high + WALL_MARGIN for low, v, high in zip(r['low'], item['position'], r['high'])) for r in rooms)
    if not item.get('outside') and not inside:
        found.append('is outside the rooms')
    return found


def problems_of_lifts(items, openings):
    """items: those with a position. A lift is all items with its number, one in each opening to its shaft."""
    found, stops = [], {}
    for item in items:
        if 'lift' in item:
            stops.setdefault(str(item['lift']), []).append(item)
    for number, doors in sorted(stops.items()):
        if not number.isdigit() or not LIFT_STOPS[0] <= len(doors) <= LIFT_STOPS[1]:
            found.append('lift %s: it needs a number, and %d to %d doors' % (number, *LIFT_STOPS))
        if any(all('to' not in o or gap(door['position'], o) > DOOR_REACH for o in openings) for door in doors):
            found.append('lift %s has a door that hangs in no opening "to" its shaft' % number)
    return found


def problems_of(name, interior):
    """What is wrong with one interior, as sentences."""
    found = [] if ID.match(name) else ['its file name can have a to z, 0 to 9 and _, 3 to 40 of them']
    if not isinstance(interior, dict):
        return found + ['it is not an object']
    missing, unknown = NEEDED - set(interior), set(interior) - NEEDED - IN_A_BUILDING - {TESTED, HIDDEN}
    found += ['it lacks %s' % ', '.join(sorted(missing))] if missing else []
    found += ['it has unknown keys: %s' % ', '.join(sorted(unknown))] if unknown else []
    if len(IN_A_BUILDING & set(interior)) == 1:
        found.append('one in a stock building needs both a cutout and doorways')
    if missing:
        return found
    for key in ('name', 'author', 'description', *({TESTED} & set(interior))):
        text = interior[key]
        if not isinstance(text, str) or not text.strip() or len(text) > MOST_TEXT or '\n' in text or '|' in text:
            found.append('its %s must be one line of 1 to %d characters, without |' % (key, MOST_TEXT))
    if not is_numbers(interior['outside'], 4) or not is_numbers(interior['origin'], 3) or not is_numbers([interior['heading']], 1):
        found.append('outside, origin or heading is not in numbers')
    rooms, openings, items = interior['rooms'], interior['openings'], interior['items']
    if not isinstance(rooms, list) or not 1 <= len(rooms) <= MOST_ROOMS or not all(is_box(room) and all(map(is_box, boxes_of(room))) for room in rooms):
        return found + ['its rooms are not boxes, or more than %d' % MOST_ROOMS]
    if not isinstance(openings, list) or not 1 <= len(openings) <= MOST_OPENINGS or not all(is_box(o) and o.get('side') in SIDES for o in openings):
        return found + ['it needs 1 to %d openings: boxes with a side' % MOST_OPENINGS]
    if 'cutout' in interior and not (MODEL.match(str(interior['cutout'].get('model'))) and is_numbers(interior['cutout'].get('position'), 3)
                                     and interior['cutout'].get('boxes') and all(map(is_box, interior['cutout']['boxes']))):
        found.append('its cutout is not a model, a position and boxes')
    if 'doorways' in interior and not (isinstance(interior['doorways'], list) and all(is_box(d) and is_numbers(d.get('aside'), 3) for d in interior['doorways'])):
        found.append('its doorways are not boxes with an aside')
    if not all(isinstance(prop, dict) and (MODEL.match(str(prop.get('model'))) or NUMBERED.match(str(prop.get('model')))) and is_numbers(prop.get('position'), 3) for prop in interior.get(HIDDEN, [])):
        found.append('what it hides is not models with positions')
    if not isinstance(items, list) or not 1 <= len(items) <= MOST_ITEMS:
        return found + ['it needs 1 to %d items' % MOST_ITEMS]
    for number, item in enumerate(items, 1):
        found += ['item %d (%s) %s' % (number, item.get('model') if isinstance(item, dict) else '?', p) for p in problems_of_item(item, rooms)]
    found += problems_of_lifts([i for i in items if isinstance(i, dict) and is_numbers(i.get('position'), 3)], openings)
    doors = [i for i in items if isinstance(i, dict) and i.get('door') and i.get('outside') and is_numbers(i.get('position'), 3)]
    doorways = [o for o in openings if not o.get('window') and 'to' not in o]
    if not doors:
        found.append('it needs an outer door: an item with "outside" and "door"')
    if any(all(gap(d['position'], o) > DOOR_REACH for o in doorways) for d in doors):
        found.append('an outer door hangs in no opening')
    if any(all(gap(d['position'], o) > DOOR_REACH for d in doors) for o in doorways):
        found.append('an opening has neither a door nor "window": true')
    return found


def turned_doors(interior):
    """Where the outer doors are in the world."""
    (ox, oy, _), turn = interior['origin'], math.radians(interior['heading'])
    places = [i['position'] for i in interior['items'] if i.get('door')]
    return [(ox + (x - ox) * math.cos(turn) - (y - oy) * math.sin(turn), oy + (x - ox) * math.sin(turn) + (y - oy) * math.cos(turn), z)
            for x, y, z in places]


def shared_doors(interiors):
    doors = [(name, turned_doors(interior)) for name, interior in sorted(interiors.items())]
    return ['%s and %s have the same door' % (a, b) for i, (a, own) in enumerate(doors) for b, others in doors[i + 1:]
            if any(math.dist(at, other) < DOORS_APART for at in own for other in others)]


def index_of(interiors):
    lines = ['# Interiors', '', 'Made by `check_interiors.py --write-index`; do not edit. A release has only those tested in the game.', '',
             '| Interior | In | Where | Author | Tested in the game by | |', '|---|---|---|---|---|---|']
    for name, interior in sorted(interiors.items()):
        building = '`%s`' % interior['cutout']['model'] if 'cutout' in interior else 'a building of its own'
        lines.append('| [%s](%s.json) | %s | %.0f, %.0f | %s | %s | %s |' % (
            interior['name'], name, building, *interior['outside'][:2], interior['author'], interior.get(TESTED, 'nobody yet'), interior['description']))
    return '\n'.join(lines) + '\n'


def read_all():
    """({name: interior}, problems)"""
    interiors, problems = {}, []
    for file in sorted(os.listdir(FOLDER)):
        if not file.endswith('.json'):
            continue
        name = file[:-len('.json')]
        try:
            with open(os.path.join(FOLDER, file), encoding='utf-8') as f:
                interior = json.load(f)
        except ValueError as error:
            problems.append('%s: not JSON: %s' % (name, error))
            continue
        found = problems_of(name, interior)
        problems += ['%s: %s' % (name, problem) for problem in found]
        if not found:
            interiors[name] = interior
    return interiors, problems


def main(arguments):
    interiors, problems = read_all()
    problems += shared_doors(interiors)
    if arguments == ['--write-index'] and not problems:
        with open(INDEX, 'w', encoding='utf-8') as out:
            out.write(index_of(interiors))
    for problem in problems:
        print('PROBLEM ', problem)
    print('%d interiors, %d problems' % (len(interiors), len(problems)))
    return 1 if problems else 0


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--write-index']):
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
