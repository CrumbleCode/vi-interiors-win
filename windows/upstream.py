#!/usr/bin/env python3
"""What the Windows version takes from upstream: its newest source, and the built interiors of its release.

    python windows/upstream.py merge        merge upstream's main branch
    python windows/upstream.py package      after build.py: check the mod against upstream's release of this version, and make the zip

The interiors themselves are not in our zip: they are models of the game's, changed, and stay where their author put them. The zip has
the address and the checksum of upstream's, and install.ps1 fetches it.
"""
import argparse
import hashlib
import io
import os
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import build

UPSTREAM = 'https://github.com/PhialsBasement/vi-interiors'
ROOT = build.HERE.parent
IN_ZIP = {build.OUT / 'addon-packs.asi': 'addon-packs.asi', build.HERE / 'install.ps1': 'install.ps1', build.HERE / 'PLAYERS.md': 'README.md',
          ROOT / 'LICENSE': 'LICENSE'}


def git(*words):
    return subprocess.run(['git', *words], cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8').stdout.strip()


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
    # Upstream's own reader, as it is in this version of the mod, has to understand every file.
    loader, _ = build.lay_out()
    build.cargo(loader, 'test', environment={'VI_RELEASED_MOD': str(interiors.parent)})

    out = build.OUT / f'vi-interiors-windows-{version}.zip'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as ours:
        for path, name in IN_ZIP.items():
            ours.write(path, name)
        ours.writestr('interiors.txt', f'{address}\n{hashlib.sha256(data).hexdigest()}\n')
    print(f'{out}: {len(packs)} interiors: {", ".join(sorted(packs))}')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as told:
            told.write(f'version={version}\nzip={out}\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('what', choices=('merge', 'package'))
    {'merge': merge, 'package': package}[parser.parse_args().what]()
