#!/usr/bin/env bash
# Everything that can be found out about an interior without the game: builds it, checks it and takes pictures of it.
# usage: try_interior.sh ID [OUT]        OUT: try/ID if not given. OUT/pictures has plan.png and view1.png to view6.png
# Install OUT with OUT/install.sh. Needs what make_interior.sh needs, and Blender for the pictures.
set -euo pipefail
[ $# = 1 ] || [ $# = 2 ] || { sed -n 2,4p "$0"; exit 2; }
id=$1 out=$(realpath -m "${2:-$(dirname "$0")/try/$1}")
cd "$(dirname "$0")"
python3 settings.py > /dev/null
[ ! -f settings.sh ] || . ./settings.sh
export PYTHONWARNINGS=ignore
interior=interiors/$id.json
[ -f "$interior" ] || { echo "there is no $interior"; exit 2; }

python3 check_interiors.py
./make_interior.sh "$id" "$interior" "$out"
cp install.sh "$out/"
fits=0
if grep -q '"cutout"' "$interior"; then python3 test_doorway_panels.py "$interior" "$VI_MAPDUMP/members.tsv" || fits=1; fi
rm -rf "$out/pictures"
mkdir -p "$out/pictures"
python3 blender/scene_meshes.py "int_$id" "$interior" "$VI_MAPDUMP/members.tsv" "$out/game/pack/int_$id" "$out/meshes"
python3 fit_check.py "$out/meshes" || fits=1
if command -v blender > /dev/null; then
	blender -b --factory-startup --python-exit-code 1 -P blender/pictures.py -- "$out/meshes" "$out/pictures" > "$out/blender.log" 2>&1 ||
		{ tail -5 "$out/blender.log"; exit 1; }
	echo "pictures: $out/pictures"
else
	echo "no pictures: Blender is not installed"
fi
[ $fits = 0 ] || { echo "it does not fit yet"; exit 1; }
echo "ready to be tried in the game"
