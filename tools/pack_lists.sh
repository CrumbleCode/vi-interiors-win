#!/usr/bin/env bash
# Pack the lists that contributors download: every model, place and file of the map, by name. No game data is in them.
# usage: pack_lists.sh LISTS OUT        LISTS: a folder with levels.models.tsv, levels.placements.tsv, members.tsv and buildings.tsv
set -euo pipefail
[ $# = 2 ] || { sed -n 2,3p "$0"; exit 2; }
made=$(mktemp -d)
trap 'rm -rf "$made"' EXIT
mkdir -p "$made/lists" "$2"
ln -s "$(realpath "$1")"/{levels.models,levels.placements,buildings}.tsv "$made/lists/"
# The map's own files; folders have no version.
awk -F'\t' '$3 ~ /^levels\// && $2 != "None"' "$1/members.tsv" > "$made/lists/members.tsv"
tar --owner=0 --group=0 --numeric-owner --sort=name --mtime=@0 -chf - -C "$made" lists | xz -T0 -6 > "$2/vi-interiors-lists-1.0.2.1.tar.xz"
ls -la "$2/vi-interiors-lists-1.0.2.1.tar.xz" | awk '{printf "%s: %.0f MB\n", $9, $5 / 1e6}'
