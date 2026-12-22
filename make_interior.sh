#!/usr/bin/env bash
# Build and check one interior. usage: make_interior.sh ID INTERIOR.json OUT
# Makes OUT/game/pack/int_ID (for the game's folder) and OUT/mods/addon-packs/interiors/int_ID.json (for the mod).
# Needs RPF9_GAME, RPF9_CRYPT_CFG, RPF9_KEYBANK, RPF9_EXE, and VI_MAPDUMP: a folder with levels.models.tsv and members.tsv
set -euo pipefail
[ $# = 3 ] || { sed -n 2,4p "$0"; exit 2; }
name=int_$1 interior=$(realpath "$2") out=$(realpath -m "$3")
cd "$(dirname "$0")"
export PYTHONWARNINGS=ignore
arguments=("$name" "$interior" "$VI_MAPDUMP/levels.models.tsv" "$VI_MAPDUMP/members.tsv")
checks=$(mktemp)
trap 'rm -f "$checks"' EXIT

rm -rf "$out/game/pack/$name"
mkdir -p "$out/game" "$out/mods/addon-packs/interiors"
python3 build_room_pack.py "${arguments[@]}" "$out/game" > /dev/null
python3 test_room_pack.py "${arguments[@]}" "$out/game/pack/$name" > "$checks" || { grep -v ^PASS "$checks"; exit 1; }
python3 loader_data.py "$name" "$interior" "$VI_MAPDUMP/members.tsv" "$out/mods/addon-packs/interiors/$name.json"
