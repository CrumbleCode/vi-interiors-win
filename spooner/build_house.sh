#!/usr/bin/env bash
# Build and install an interior with what was saved in the Spooner (Save as Interior). Restart the game afterwards.
# usage: build_house.sh SAVE_NAME [ID]      ID: an interior in interiors/, farmhouse if not given
# Needs what make_interior.sh needs, and:
#   VI_SPOONER   the Spooner's interiors folder
#   VI_MODS      the mods folder
set -euo pipefail
name=${1:?usage: build_house.sh SAVE_NAME [ID]}
id=${2:-farmhouse}
cd "$(dirname "$0")/.."
python3 settings.py > /dev/null
[ ! -f settings.sh ] || . ./settings.sh
made=$(mktemp -d)
trap 'rm -rf "$made"' EXIT

PYTHONWARNINGS=ignore python3 spooner/add_to_layout.py "$VI_SPOONER/$name.txt" "interiors/$id.json" "$made/interior.json"
./make_interior.sh "$id" "$made/interior.json" "$made/release"
cp install.sh "$made/release/"
"$made/release/install.sh" "$RPF9_GAME" "$VI_MODS"
cp "$made/interior.json" "interiors/$id.json"
cp "$VI_SPOONER/$name.txt" "$VI_SPOONER/$name.built"      # what Edit Interior hides
python3 check_interiors.py
