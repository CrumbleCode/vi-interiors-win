#!/usr/bin/env python3
"""Build the mod for Windows from upstream's own source, unchanged.

    python windows/build.py             build it, into windows/out/addon-packs.asi
    python windows/build.py --test      run the tests of the mod and of the Windows layer first
    python windows/build.py --copies    one that also copies files of the game that copies.txt asks for: for making recipes, not for players

loader-mod/ looks for PengVIn's `pengvin-mod` crate two folders up. This lays out a copy of loader-mod/ in windows/work with our
crate of that name in that place, so nothing of upstream's has to be edited and a merge cannot clash.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import outer_doors

HERE = Path(__file__).resolve().parent
LOADER = HERE.parent / 'loader-mod'
CRATE = HERE / 'pengvin-mod'
WORK = HERE / 'work'
OUT = HERE / 'out'
TARGET = 'x86_64-pc-windows-msvc'


# The number of our own release, for the log: raise it with every one.
OURS = 21


def version():
    return re.search(r'^version = "(.+)"', (LOADER / 'Cargo.toml').read_text(encoding='utf-8'), re.M)[1]


def lay_out():
    """The copies, with only what changed written again, so that cargo builds only that."""
    for source, target in ((LOADER, WORK / 'mod' / 'loader-mod'), (CRATE, WORK / 'pengvin' / 'crates' / 'pengvin-mod')):
        wanted = {path.relative_to(source) for path in source.rglob('*') if path.is_file() and 'target' not in path.relative_to(source).parts}
        for path in list(target.rglob('*')):
            if path.is_file() and path.relative_to(target) not in wanted and path.name != 'Cargo.lock':
                path.unlink()
        for name in wanted:
            data = (source / name).read_bytes()
            if not (target / name).exists() or (target / name).read_bytes() != data:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                (target / name).write_bytes(data)
    return WORK / 'mod' / 'loader-mod', WORK / 'pengvin' / 'crates' / 'pengvin-mod'


def target():
    return Path(os.environ.get('CARGO_TARGET_DIR') or WORK / 'target').resolve()


def cargo(where, *words, environment=None, copies=False):
    # The compiler would write the folders of whoever builds it into the mod.
    home = Path(os.environ.get('CARGO_HOME') or Path.home() / '.cargo').resolve()
    flags = [f'--remap-path-prefix={home}=/cargo', f'--remap-path-prefix={WORK}=/source', '-Ctarget-feature=+crt-static', *(['--cfg=copy_files'] if copies else [])]
    settings = {'CARGO_TARGET_DIR': str(target()), 'VI_INTERIORS_VERSION': version(), 'VI_INTERIORS_OURS': f'win.{OURS}', 'CARGO_ENCODED_RUSTFLAGS': '\x1f'.join(flags)}
    subprocess.run(['cargo', *words, '--target', TARGET], cwd=where, env={**os.environ, **settings, **(environment or {})}, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--copies', action='store_true')
    arguments = parser.parse_args()
    loader, crate = lay_out()
    if arguments.test:
        outer_doors.check()
        cargo(crate, 'test', copies=arguments.copies)
        cargo(loader, 'test', copies=arguments.copies)
    cargo(loader, 'build', '--release', copies=arguments.copies)
    OUT.mkdir(exist_ok=True)
    built = OUT / ('addon-packs-copies.asi' if arguments.copies else 'addon-packs.asi')
    shutil.copyfile(target() / TARGET / 'release' / 'addon_packs.dll', built)
    early = OUT / 'addon-packs-early.dll'
    subprocess.run(['rustc', '--edition=2024', '--crate-type=cdylib', '--crate-name=addon_packs_early', '-Copt-level=z', '-Cpanic=abort', '-Cstrip=symbols', '-Ctarget-feature=+crt-static',
                    f'--remap-path-prefix={HERE}=/source', '--target', TARGET, '-o', str(early), str(HERE / 'early.rs')], check=True)
    for file in (built, early):
        if str(Path.home()).encode() in file.read_bytes():
            sys.exit(f'{file} has the path of your home folder in it')
    print(f'{built}: {version()}, {built.stat().st_size} bytes')


if __name__ == '__main__':
    main()
