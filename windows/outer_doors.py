"""Where the doors to the outside of our buildings are, for the mod's lock.

    python windows/outer_doors.py        writes pengvin-mod/src/doors.txt for every building that is given out
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def outer_doors(one):
    """The middle of every doorway to the outside of a building, on the floor, from its layout; none without a layout."""
    path = HERE / 'interiors' / f'{one}.json'
    if not path.exists():
        return []
    layout = json.loads(path.read_text('utf-8'))
    origin, turn = layout['origin'], math.radians(layout.get('heading', 0))
    doors = []
    for opening in layout['openings']:
        if opening.get('window') or 'to' in opening:
            continue
        x, y = ((low + high) / 2 - zero for low, high, zero in zip(opening['low'][:2], opening['high'][:2], origin[:2]))
        doors.append([round(value, 2) for value in (origin[0] + x * math.cos(turn) - y * math.sin(turn),
                                                    origin[1] + x * math.sin(turn) + y * math.cos(turn), opening['low'][2])])
    return doors


def main():
    recipes = [*HERE.glob('recipes/int_*.recipe'), *HERE.glob('more/homes/int_*.recipe'), *HERE.glob('more/shops/int_*.recipe')]
    names = sorted({path.stem for path in recipes})
    lines = [' '.join([name, *(f'{value:.2f}' for value in door)]) for name in names for door in outer_doors(name[4:])]
    (HERE / 'pengvin-mod/src/doors.txt').write_text('\n'.join(lines) + '\n', 'utf-8', newline='\n')
    print(len(names), 'buildings,', len(lines), 'doors; without:', *(name for name in names if not outer_doors(name[4:])))


if __name__ == '__main__':
    main()
