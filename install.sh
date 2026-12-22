#!/usr/bin/env bash
# Copy the interiors and the mod into place. Close the game first.
# usage: install.sh GAME_FOLDER MODS_FOLDER
set -euo pipefail
[ $# = 2 ] || { sed -n 2,3p "$0"; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
[ -f "$1/game_scarlett_master.exe" ] || { echo "$1 is not the game's folder: no game_scarlett_master.exe in it"; exit 1; }
[ -d "$2" ] || { echo "$2 is not a folder: give the mods folder set in PengVIn"; exit 1; }

# Each file goes in beside the old one, then takes its place, so nothing is ever half written.
put() {
	(cd "$1" && find . -type f) | while read -r file; do
		mkdir -p "$(dirname "$2/$file")"
		cp "$1/$file" "$2/$file.new"
		mv "$2/$file.new" "$2/$file"
	done
}
put "$here/game" "$1"
put "$here/mods" "$2"
echo "installed: $(cd "$here/mods/addon-packs/interiors" && ls | sed 's/^int_//; s/\.json$//' | tr '\n' ' ')"
