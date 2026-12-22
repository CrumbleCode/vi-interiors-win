#!/usr/bin/env bash
# Build and install an interior with what was saved in the Spooner (Save as Interior). Restart the game afterwards.
# usage: build_house.sh SAVE_NAME [LAYOUT]      LAYOUT: a name in layouts/, farmhouse if not given
# Needs RPF9_GAME, RPF9_CRYPT_CFG, RPF9_KEYBANK and RPF9_EXE, and:
#   VI_MAPDUMP   folder with levels.models.tsv and members.tsv
#   VI_SPOONER   the Spooner's interiors folder
set -euo pipefail
name=${1:?usage: build_house.sh SAVE_NAME [LAYOUT]}
layout=${2:-farmhouse}
cd "$(dirname "$0")/.."
made=$(mktemp -d)
trap 'rm -rf "$made"' EXIT
export PYTHONWARNINGS=ignore

python3 spooner/add_to_layout.py "$VI_SPOONER/$name.txt" "layouts/$layout.json" "$made/layout.json"
arguments=("int_$layout" "$made/layout.json" "$VI_MAPDUMP/levels.models.tsv" "$VI_MAPDUMP/members.tsv")
python3 build_room_pack.py "${arguments[@]}" "$made"
python3 test_room_pack.py "${arguments[@]}" "$made/pack/int_$layout" > "$made/checks.txt" || { grep FAIL "$made/checks.txt"; exit 1; }

# Beside the old file, then in its place: a running game keeps the one it has open.
target="$RPF9_GAME/pack/int_$layout"
(cd "$made/pack/int_$layout" && find . -type f) | while read -r file; do
	mkdir -p "$(dirname "$target/$file")"
	cp "$made/pack/int_$layout/$file" "$target/$file.new"
	mv "$target/$file.new" "$target/$file"
done
cp "$made/layout.json" "layouts/$layout.json"
cp "$VI_SPOONER/$name.txt" "$VI_SPOONER/$name.built"      # what Edit Interior hides
echo "installed int_$layout: restart the game"
