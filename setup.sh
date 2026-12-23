#!/usr/bin/env bash
# Set this computer up for making interiors, once. For the person whose copy of the game it is, not for their agent.
# usage: setup.sh GAME_FOLDER        the folder with game_scarlett_master.exe, Xbox build 1.0.2.1
# It gets OpenVI, has it find the keys to the game's encrypted archives in your own copy of the game, downloads the lists,
# and writes settings.sh. The keys stay in local/ here, which git ignores: do not share them. The game is only read.
set -euo pipefail
[ $# = 1 ] || { sed -n 2,5p "$0"; exit 2; }
game=$(realpath "$1") here=$(cd "$(dirname "$0")" && pwd)
exe=$game/game_scarlett_master.exe data=$game/data.rpf
lists_url=https://github.com/PhialsBasement/vi-interiors/releases/latest/download/vi-interiors-lists-1.0.2.1.tar.xz
[ -f "$exe" ] && [ -f "$data" ] || { echo "$game is not the game's folder: no game_scarlett_master.exe and data.rpf in it"; exit 1; }
cat <<TEXT
This prepares your own copy of the game for making interiors:
  - it gets OpenVI, and has it find the keys to the game's encrypted archives in
    $exe,
    so that the tools can read the game's models. The keys stay in $here/local: do not share them;
  - it downloads the lists of the map's buildings and objects, 59 MB.
Nothing in the game's folder is changed.
TEXT
[ -t 0 ] || { echo "Run this yourself, in a terminal: it wants your answer."; exit 1; }
read -r -p "Go on? [y/N] " answer
[[ $answer =~ ^[Yy]$ ]] || { echo "nothing was done"; exit 1; }
for program in git gcc python3 curl tar xz; do command -v "$program" > /dev/null || { echo "install $program first"; exit 1; }; done
command -v blender > /dev/null || echo "Blender is not installed: there will be no pictures to check interiors by"

openvi=${OPENVI:-$(dirname "$here")/OpenVI}
[ -d "$openvi/openvi" ] || git clone --depth 1 https://github.com/PhialsBasement/OpenVI "$openvi"
python3 -c 'import numpy, pefile, unicorn' || { echo "run first: pip install -r $openvi/requirements.txt"; exit 1; }

# Everything is made in a new folder, which takes the old one's place only when all of it worked.
new=$(mktemp -d "$here/local.XXXXXX")
trap 'rm -rf "$new"' EXIT
gcc -O2 -o "$new/find_keybank" "$openvi/tools/find_keybank.c"
gcc -O2 -o "$new/cryptfind" "$openvi/tools/cryptfind.c" -lcapstone || { echo "install Capstone (libcapstone) first"; exit 1; }
export RPF9_GAME=$game RPF9_EXE=$exe RPF9_KEYBANK=$new/keybank RPF9_CRYPT_CFG=$new/crypt.cfg RPF9_TOC_DIR=$new/toc
run() { "$@" > "$new/log" 2>&1 || { tail -5 "$new/log"; echo "this failed: $(basename "$1") $(basename "$2")"; exit 1; }; }
echo "finding the keys in your copy of the game"
run "$new/find_keybank" "$exe" "$RPF9_KEYBANK"
run "$new/cryptfind" "$exe" "$RPF9_CRYPT_CFG"
run python3 "$openvi/openvi/rpf9_roles.py" toc "$data"
run python3 "$openvi/openvi/rpf9_nested.py" "$data" "$new/data_index"
run python3 "$openvi/openvi/rpf9_roles.py" file "$data" "$new/data_index/index.tsv"
rm -rf "$new/data_index" "$new/log" "$new/find_keybank" "$new/cryptfind"

if [ -f "$here/local/lists/buildings.tsv" ]; then
	cp -r "$here/local/lists" "$new/"
else
	echo "downloading the lists, 59 MB"
	curl -fL --progress-bar "$lists_url" | tar -xJ -C "$new"
fi
rm -rf "$here/local"
mv "$new" "$here/local"
{
	echo "# Written by setup.sh; the scripts here read it by themselves"
	printf 'export OPENVI=%q RPF9_GAME=%q RPF9_EXE=%q\n' "$openvi" "$game" "$exe"
	printf 'export RPF9_KEYBANK=%q RPF9_CRYPT_CFG=%q VI_MAPDUMP=%q\n' "$here/local/keybank" "$here/local/crypt.cfg" "$here/local/lists"
} > "$here/settings.sh"
echo "set up. To see that it works: ./try_interior.sh farmhouse"
