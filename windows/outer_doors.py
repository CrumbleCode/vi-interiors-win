"""Where the doors to the outside of our buildings are, for the mod's lock, and how far the doors between their rooms stand open.

    python windows/outer_doors.py        writes pengvin-mod/src/doors.txt for every building that is given out
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def layout_of(one):
    """(the layout, what gives a place of it in the world), or None."""
    path = HERE / 'interiors' / f'{one}.json'
    if not path.exists():
        path = HERE.parent / 'interiors' / f'{one}.json'
    if not path.exists():
        return None
    layout = json.loads(path.read_text('utf-8'))
    origin, turn = layout['origin'], math.radians(layout.get('heading', 0))

    def placed(x, y, z):
        x, y = x - origin[0], y - origin[1]
        return [round(value, 2) for value in (origin[0] + x * math.cos(turn) - y * math.sin(turn), origin[1] + x * math.sin(turn) + y * math.cos(turn), z)]

    return layout, placed


def outer_doors(one):
    """The middle of every doorway to the outside of a building, on the floor; the hinges of the doors where the layout does not have the doorways."""
    found = layout_of(one)
    if not found:
        return []
    layout, placed = found
    if 'openings' in layout:
        ways = [way for way in layout['openings'] if not way.get('window') and 'to' not in way]
        return [placed((way['low'][0] + way['high'][0]) / 2, (way['low'][1] + way['high'][1]) / 2, way['low'][2]) for way in ways]
    return [placed(*item['position']) for item in layout['items'] if item.get('door') and item.get('outside')]



def inner_doors(one):
    """[the hinge, and how far it stands open: degrees, against the clock] of the doors between the rooms that are not shut."""
    found = layout_of(one)
    return [[*found[1](*item['position']), item['open']] for item in found[0]['items'] if item.get('open')] if found else []


def main():
    recipes = [*HERE.glob('recipes/int_*.recipe'), *HERE.glob('more/homes/int_*.recipe'), *HERE.glob('more/shops/int_*.recipe')]
    names = sorted({path.stem for path in recipes})
    lines = [' '.join([name, *(f'{value:.2f}' for value in door)]) for name in names for door in outer_doors(name[4:])]
    (HERE / 'pengvin-mod/src/doors.txt').write_text('\n'.join(lines) + '\n', 'utf-8', newline='\n')
    print(len(names), 'buildings,', len(lines), 'doors; without:', *(name for name in names if not outer_doors(name[4:])))


if __name__ == '__main__':
    main()
