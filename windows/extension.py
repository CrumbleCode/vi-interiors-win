"""From layouts to an extension that others can put in, in one go.

    python windows/extension.py WORK NAME ID...

WORK   the folder with what was copied from your own game (MODDERS.md tells how): copies, tables, release, lists. It is never given out.
NAME   of the extension; its recipes go in windows/more/NAME, and the zip is windows/out/vi-interiors-NAME.zip
OPENVI, an environment variable, is the folder of OpenVI: https://github.com/PhialsBasement/OpenVI
ID     of every building: its layout is windows/interiors/ID.json, written by hand or by generator/generate.py

For every building it finds out who is in there (kept when windows/people has them already), what opens the building, makes the pack and from that
the recipe, which holds nothing of the game. WORK/made/pack has the packs, to try them in your own game before you give anything out.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUTS = ('copies', 'tables', 'release', 'lists')


def missing(work, ids, here=HERE):
    """What is not there yet, in words."""
    openvi = os.environ.get('OPENVI')
    out = [] if openvi and Path(openvi).is_dir() else ['OPENVI: set this environment variable to the folder where OpenVI is']
    out += [f'{work / name}: not there' for name in INPUTS if not (work / name).is_dir()]
    return out + [f'{here / "interiors" / one}.json: no such layout' for one in ids if not (here / 'interiors' / f'{one}.json').is_file()]


def run(work, *words):
    """One of the tools. Gives what went wrong, or nothing."""
    environment = {**os.environ, 'VI_MAPDUMP': str(work / 'lists'), 'PYTHONWARNINGS': 'ignore', 'OPENBLAS_NUM_THREADS': '1'}
    done = subprocess.run([sys.executable, *map(str, words)], cwd=HERE.parent, env=environment, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return '' if done.returncode == 0 else ((done.stderr or done.stdout).strip().splitlines() or [f'code {done.returncode}'])[-1]


def build(work, one):
    """The pack of a building and what opens it. Gives what went wrong, or nothing."""
    inputs, made = [work / name for name in INPUTS], work / 'made'
    layout = HERE / 'interiors' / f'{one}.json'
    if not (HERE / 'people' / f'int_{one}.json').is_file():
        wrong = run(work, '-m', 'windows.generator.people', *inputs, one)
        if wrong:
            return 'people: ' + wrong
    wrong = run(work, '-m', 'windows.generator.open_building', *inputs, one, layout, made / f'int_{one}.json')
    if wrong:
        return 'opening: ' + wrong
    wrong = run(work, HERE / 'copied_game.py', *inputs, one, layout, made)
    return 'pack: ' + wrong if wrong else ''


def main(work, name, ids, workers):
    lacks = missing(work, ids)
    if lacks:
        sys.exit('\n'.join(lacks))
    made, more = work / 'made', HERE / 'more' / name
    made.mkdir(exist_ok=True)
    with ThreadPoolExecutor(workers) as pool:
        wrong = {one: text for one, text in zip(ids, pool.map(lambda one: build(work, one), ids)) if text}
    for one in ids:
        print(one, wrong.get(one, 'made'), flush=True)
    if wrong:
        sys.exit(1)
    # Only those of this time: recipe.py takes all packs of a folder.
    chosen, recipes = work / 'chosen', work / 'recipes'
    for folder in (chosen, recipes):
        shutil.rmtree(folder, ignore_errors=True)
    (chosen / 'pack').mkdir(parents=True)
    for one in ids:
        shutil.copytree(made / 'pack' / f'int_{one}', chosen / 'pack' / f'int_{one}')
        for path in made.glob(f'int_{one}.*'):
            shutil.copy(path, chosen)
    text = run(work, HERE / 'recipe.py', '--homes', work / 'copies', chosen, recipes)
    if text:
        sys.exit('recipes: ' + text)
    from outer_doors import inner_doors, outer_doors
    more.mkdir(parents=True, exist_ok=True)
    for one in ids:
        shutil.copy(recipes / f'int_{one}.recipe', more)
        people = json.loads((HERE / 'people' / f'int_{one}.json').read_text('utf-8'))
        people['doors'] = outer_doors(one)      # for the mod's lock
        people['ajar'] = inner_doors(one)       # the mod opens them
        (more / f'int_{one}.people.json').write_text(json.dumps(people, separators=(',', ':')), 'utf-8', newline='\n')
    readme = more / 'README.md'
    if not readme.exists():
        readme.write_text(f'# {name}\n\nAn extension for VI Interiors: {len(ids)} buildings. Put the folder `addon-packs` in `mods` of your build and start the game twice.\n',
                          'utf-8', newline='\n')
    import upstream
    upstream.homes(name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('work', type=lambda text: Path(text).resolve())
    parser.add_argument('name')
    parser.add_argument('ids', nargs='+', metavar='ID')
    parser.add_argument('--workers', type=int, default=2, help='how many buildings at once (2); each takes about 1.5 GB of memory')
    given = parser.parse_args()
    main(given.work, given.name, given.ids, given.workers)
