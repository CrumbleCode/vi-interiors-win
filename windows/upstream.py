#!/usr/bin/env python3
"""What the Windows version takes from upstream: its newest source, and the built interiors of its release.

    python windows/upstream.py news         what is new there since the commit in upstream-seen.txt, which says up to where we chose what fits
    python windows/upstream.py merge        merge upstream's main branch
    python windows/upstream.py package      after build.py: check the mod against upstream's release of this version, and make the zip

The interiors themselves are not in our zip, as they hold models of the game's, changed. It has recipes: the mod makes the interiors out of them
on the player's computer (recipe.py). For a new version of upstream's, somebody with the game has to make new ones.
"""
import argparse
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path

import build

UPSTREAM = 'https://github.com/PhialsBasement/vi-interiors'
ROOT = build.HERE.parent
IN_ZIP = {build.OUT / 'addon-packs.asi': 'addon-packs.asi', build.OUT / 'addon-packs-early.dll': 'addon-packs-early.dll', build.HERE / 'install.ps1': 'install.ps1', build.HERE / 'install.cmd': 'install.cmd', build.HERE / 'PLAYERS.md': 'README.md',
          ROOT / 'LICENSE': 'LICENSE'}
RECIPES = build.HERE / 'recipes'


def git(*words):
    return subprocess.run(['git', *words], cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8').stdout.strip()


def news():
    """Prints the newest commit, and a line for each that we have not looked at. Nothing when there is none."""
    git('fetch', '--no-tags', UPSTREAM, 'main')
    seen = (build.HERE / 'upstream-seen.txt').read_text().split()[0]
    lines = git('log', '--format=%h %s', seen + '..FETCH_HEAD').splitlines()
    if lines:
        print(git('rev-parse', '--short', 'FETCH_HEAD').strip())
        print('\nChoose what fits, `git cherry-pick -x` that, and put the newest one in `windows/upstream-seen.txt`.\n')
        print('\n'.join('- ' + line for line in lines))


def merge():
    git('fetch', '--no-tags', UPSTREAM, 'main')
    new = git('log', '--oneline', 'HEAD..FETCH_HEAD')
    if not new:
        return print('nothing new upstream')
    print(new)
    ours = [name for name in git('diff', '--name-only', 'FETCH_HEAD...HEAD').splitlines() if git('ls-tree', '--name-only', 'FETCH_HEAD', '--', name)]
    if ours:
        sys.exit('upstream has files of the same name as ours: ' + ', '.join(ours))
    git('merge', '--no-edit', '-m', 'Merge upstream ' + git('rev-parse', '--short', 'FETCH_HEAD'), 'FETCH_HEAD')


def fetch(version):
    address = f'{UPSTREAM}/releases/download/v{version}/vi-interiors-{version}.zip'
    kept = build.OUT / f'vi-interiors-{version}.zip'
    if not kept.exists():
        try:
            data = urllib.request.urlopen(address, timeout=60).read()
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            print(f'upstream has not released {version} yet: no zip')
            sys.exit()
        kept.write_bytes(data)
    return address, kept.read_bytes()


def package():
    version = build.version()
    address, data = fetch(version)
    release = zipfile.ZipFile(io.BytesIO(data))
    top = f'vi-interiors-{version}/'
    sums = dict(reversed(line.split('  ./', 1)) for line in release.read(top + 'SHA256SUMS').decode().splitlines())
    interiors = build.OUT / 'release' / 'interiors'
    interiors.mkdir(parents=True, exist_ok=True)
    for old in interiors.iterdir():
        old.unlink()
    packs = set()
    for name, wanted in sums.items():
        content = release.read(top + name)
        if hashlib.sha256(content).hexdigest() != wanted:
            sys.exit(f'{name} in {address} is not as its SHA256SUMS says')
        if name.startswith('mods/addon-packs/interiors/'):
            (interiors / Path(name).name).write_bytes(content)
        if name.startswith('game/pack/') and name.endswith('/setup2.xml'):
            packs.add(name.split('/')[2])
    named = {path.stem for path in interiors.iterdir()}
    if not named or named != packs:
        sys.exit(f'the interiors and the packs of {address} differ: {sorted(named ^ packs)}')
    made = {path.stem: path for path in RECIPES.glob('int_*.recipe')}
    for name, path in made.items():
        (interiors / (name + '.json')).write_bytes(interior_in(path))
    # Upstream's own reader, as it is in this version of the mod, has to understand every file.
    loader, _ = build.lay_out()
    build.cargo(loader, 'test', environment={'VI_RELEASED_MOD': str(interiors.parent)})

    if (RECIPES / 'release.txt').read_text().strip() != hashlib.sha256(data).hexdigest() or packs - set(made):
        tell(version=version, recipes='old')
        return print(f'{address} is newer than the recipes: make them with recipe.py')
    out = build.OUT / f'vi-interiors-windows-{version}.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as ours:
        for path, name in IN_ZIP.items():
            ours.write(path, name)
        for name in sorted(made):
            ours.write(made[name], f'addon-packs/recipes/{name}.recipe')
            if (people := build.HERE / 'people' / f'{name}.json').is_file():
                ours.writestr(f'addon-packs/recipes/{name}.people.json', json.dumps(json.loads(people.read_text(encoding='utf-8')), separators=(',', ':')))
        for path in RECIPES.glob('vi_map*.recipe'):                         # our buildings on the map: no interior
            ours.write(path, f'addon-packs/recipes/{path.name}')
    print(f'{out}: {len(made)} interiors, of which {len(packs)} of upstream\'s: {", ".join(sorted(made))}')
    tell(version=version, zip=out)


def homes(name):
    """The zip of homes that are given out by themselves: windows/more/NAME, with the recipes and who lives there. The mod need not be new for them."""
    folder = build.HERE / 'more' / name
    made = sorted(folder.glob('int_*.recipe'))
    known = {path.stem for path in RECIPES.glob('*.recipe')} | {path.stem for path in folder.parent.glob('*/*.recipe') if path.parent != folder}
    if not made or known & {path.stem for path in made}:
        sys.exit(f'{folder}: no recipes, or some that are given out already')
    interiors = build.OUT / 'homes' / 'interiors'
    interiors.mkdir(parents=True, exist_ok=True)
    for old in interiors.iterdir():
        old.unlink()
    for path in made:
        (interiors / (path.stem + '.json')).write_bytes(interior_in(path))
    loader, _ = build.lay_out()
    build.cargo(loader, 'test', environment={'VI_RELEASED_MOD': str(interiors.parent)})
    files = made + sorted(folder.glob('int_*.people.json'))
    out = build.OUT / f'vi-interiors-{name}.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as ours:
        for path in files:
            ours.write(path, 'addon-packs/recipes/' + path.name)
        # What the installer of the mod leaves alone.
        ours.writestr(f'addon-packs/recipes/{name}.pack', ''.join(path.name + '\n' for path in files))
        ours.write(folder / 'README.md', 'README.md')
    print(f'{out}: {len(made)} homes')


def interior_in(path):
    """The interior's own file, which is the first in a recipe."""
    # As recipe.py writes it, which itself needs more than Python alone.
    body = zlib.decompress(path.read_bytes()[len(b'VIR1') + 4:])
    name = bytes([len('interior.json')]) + b'interior.json'
    at = body.index(name) + len(name) + 1
    return body[at + 4:at + 4 + struct.unpack_from('<I', body, at)[0]]


def tell(**values):
    """For the workflow."""
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as told:
            told.writelines(f'{name}={value}\n' for name, value in values.items())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('what', choices=('news', 'merge', 'package', 'homes'))
    parser.add_argument('name', nargs='?', help='of the folder in windows/more, for homes')
    wanted = parser.parse_args()
    if wanted.what == 'homes':
        homes(wanted.name or parser.error('homes: which?'))
    else:
        {'news': news, 'merge': merge, 'package': package}[wanted.what]()
