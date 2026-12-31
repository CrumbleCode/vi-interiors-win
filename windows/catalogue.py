"""Lists every building of this version for makers of other mods: where it is, what it is, its doors, its rooms and who lives there.

usage: catalogue.py      writes windows/catalogue/interiors.json, interiors.csv and INTERIORS.md, from the interiors and the people in this repository

The value of a home is a guess of ours, for the balance of a game: so much for a square metre, by what kind of home it is and where. It is not from the game."""
import csv
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'catalogue'
OUTWARDS = {'north': 0.0, 'west': 90.0, 'south': 180.0, 'east': 270.0}       # the game's headings: 0 is north, and they go counterclockwise
KEYS = re.compile(r'(home|shop)_ky_')
KINDS = (('floating home', r'floating'), ('trailer', r'trailer'), ('stilt house', r'stilt'), ('cabin', r'cabin|shack|slum'), ('motel room', r'motel'), ('farmhouse', r'frm|farm|orc_|orchard|ranch|rural|cottage'),
         ('mansion', r'lrghouse|villa_|mansion|seasidevillage'))
FOR_A_METRE = {'floating home': 5200, 'trailer': 1300, 'stilt house': 5200, 'cabin': 1500, 'motel room': 1800, 'farmhouse': 2200, 'mansion': 9500, 'house': 3400}
IN_THE_KEYS = 1.9
STOREYS = {'hotel': 12}
UPSTREAMS = {'asylum': 'asylum', 'church': 'church', 'hotel': 'hotel', 'motel': 'motel'}


def kind_of(name, text):
    if name in UPSTREAMS:
        return 'other', UPSTREAMS[name]
    if name.startswith('shop_'):
        return 'business', text.partition(': ')[2].rstrip('.')
    return 'home', next((kind for kind, words in KINDS if re.search(words, name)), 'house')


def doors_of(layout):
    """Each outer door: the middle of its foot, the heading of somebody who walks out through it, and how wide it is."""
    turn, (ox, oy, _), out = math.radians(layout.get('heading', 0)), layout['origin'], []
    for opening in layout['openings']:
        if opening.get('window') or 'to' in opening:
            continue
        x, y = ((a + b) / 2 - o for a, b, o in zip(opening['low'], opening['high'], (ox, oy)))
        out.append({'position': [round(ox + x * math.cos(turn) - y * math.sin(turn), 2), round(oy + x * math.sin(turn) + y * math.cos(turn), 2), round(opening['low'][2], 2)],
                    'heading_out': round((OUTWARDS[opening['side']] + layout.get('heading', 0)) % 360, 1),
                    'width': round(math.dist(opening['low'][:2], opening['high'][:2]), 2)})
    return out


def rooms_of(text):
    """What the description says that is in it: {room: how many}. Only the generator's own descriptions are lists."""
    found, words = {}, text.partition(': ')[2].rstrip('.') if 'made by the generator' in text and text.startswith(('A home', 'A villa')) else ''
    if words.startswith('one room to live'):
        found['studio'] = 1
        words = words.partition(' in, ')[2]
    for part in re.split(r'[,;]\s*(?:and )?(?:upstairs )?', words.replace(' with kitchen', ', kitchen')):
        match = re.match(r'(?:upstairs )?(?:(\d+|an?) )?(.+)$', part.strip())
        if match:
            room = re.sub(r's$', '', match[2])
            found[room] = found.get(room, 0) + (int(match[1]) if (match[1] or '').isdigit() else 1)
    return found


def never_locked():
    text = (HERE / 'pengvin-mod' / 'src' / 'locked.rs').read_text(encoding='utf-8')
    return set(re.findall(r'"int_(\w+)"', text.partition('NEVER_LOCKED: ')[2].partition('];')[0]))


def entry(name, layout, people, download, open_always):
    group, kind = kind_of(name, layout['description'])
    low, high = layout['rooms'][0]['low'], layout['rooms'][0]['high']
    storeys = STOREYS.get(name, 2 if re.search('two storeys|; upstairs', layout['description']) else 1)
    # The boxes of a home with several are its rooms' own ground, of every storey; without them it is one rectangle for each storey.
    boxes = [box for room in layout['rooms'] for box in room.get('boxes', ())]
    whole = 1 if boxes or len(layout['rooms']) > 1 else storeys
    area = sum((r['high'][0] - r['low'][0]) * (r['high'][1] - r['low'][1]) for r in boxes or layout['rooms']) * whole
    one = {'name': 'int_' + name, 'download': download, 'group': group, 'kind': kind, 'building': layout.get('cutout', {}).get('model'),
           'middle': None, 'doors': doors_of(layout), 'storeys': storeys, 'area_m2': round(area), 'rooms': rooms_of(layout['description'])}
    turn, (ox, oy, oz) = math.radians(layout.get('heading', 0)), layout['origin']
    x, y = (low[0] + high[0]) / 2 - ox, (low[1] + high[1]) / 2 - oy
    one['middle'] = [round(ox + x * math.cos(turn) - y * math.sin(turn), 2), round(oy + x * math.sin(turn) + y * math.cos(turn), 2), round(low[2], 2)]
    one['people'] = len(people.get('people', ())) if people else 0
    if group == 'home':
        worth = area * FOR_A_METRE[kind] * (IN_THE_KEYS if KEYS.match(name) and kind not in ('trailer', 'mansion') else 1)
        one['value_estimate'] = int(round(worth, -3))
        one['can_be_locked_at_start'] = name.startswith('home_') and name not in open_always
    return one


def all_of():
    layouts = {re.sub(r'\W+', '_', path.stem.lower()): path for folder in (HERE.parent / 'interiors', HERE / 'interiors') for path in folder.glob('*.json')}
    places = [('mod', HERE / 'recipes'), *((path.name, path) for path in sorted((HERE / 'more').iterdir()) if path.is_dir())]
    out, open_always = [], never_locked()
    for download, folder in places:
        for recipe in sorted(folder.glob('int_*.recipe')):
            name = recipe.stem[4:]
            if name not in layouts:
                raise SystemExit(f'no layout of {name}')
            who = next((path for path in (folder / f'{recipe.stem}.people.json', HERE / 'people' / f'{recipe.stem}.json') if path.is_file()), None)
            out.append(entry(name, json.loads(layouts[name].read_text(encoding='utf-8')), who and json.loads(who.read_text(encoding='utf-8')), download, open_always))
    return out


def main():
    every = all_of()
    OUT.mkdir(exist_ok=True)
    (OUT / 'interiors.json').write_text('[\n' + ',\n'.join(json.dumps(one) for one in every) + '\n]\n', encoding='utf-8', newline='\n')
    with open(OUT / 'interiors.csv', 'w', encoding='utf-8', newline='') as to:
        lines = csv.writer(to)
        lines.writerow('name download group kind x y z doors first_door_x first_door_y first_door_z first_door_heading_out storeys area_m2 rooms people value_estimate'.split())
        for one in every:
            first = one['doors'][0]
            lines.writerow([one['name'], one['download'], one['group'], one['kind'], *one['middle'], len(one['doors']), *first['position'], first['heading_out'], one['storeys'], one['area_m2'],
                            '; '.join(f'{n} {room}' for room, n in one['rooms'].items()), one['people'], one.get('value_estimate', '')])
    names = {'mod': 'The mod', 'homes': 'Extension: homes', 'shops': 'Extension: shops'}
    page = ['# Every building', '', f'{len(every)} buildings, made by `windows/catalogue.py`; do not change this by hand. For a program: [interiors.json](interiors.json) has all doors, [interiors.csv](interiors.csv) opens in a',
            'spreadsheet. The value is a guess of ours for the balance of a game, not something of the game. How to ask the running mod: [MODDERS.md](../MODDERS.md).', '']
    for download in dict.fromkeys(one['download'] for one in every):
        own = [one for one in every if one['download'] == download]
        page += [f'## {names.get(download, download)} ({len(own)})', '', '| Name | What | First door (x, y, z) | Doors | Floors | m² | People | Value |', '|---|---|---|---|---|---|---|---|']
        page += [f"| `{one['name']}` | {one['kind']} | {', '.join('%.1f' % v for v in one['doors'][0]['position'])} | {len(one['doors'])} | {one['storeys']} | {one['area_m2']} | {one['people']} | "
                 + (f"${one['value_estimate']:,}" if 'value_estimate' in one else '') + ' |' for one in own] + ['']
    (OUT / 'INTERIORS.md').write_text('\n'.join(page), encoding='utf-8', newline='\n')
    return every


if __name__ == '__main__':
    print(len(main()), 'buildings')
