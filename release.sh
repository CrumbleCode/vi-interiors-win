#!/usr/bin/env bash
# Build every interior that someone walked through ("tested"), and the mod, and pack them. usage: release.sh VERSION OUT
# Makes OUT/vi-interiors-VERSION and a .zip of it. Needs what make_interior.sh needs, and Rust.
set -euo pipefail
[ $# = 2 ] || { sed -n 2,3p "$0"; exit 2; }
[[ $1 =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "a version looks like 1.0.0"; exit 2; }
version=$1 release=$(realpath -m "$2")/vi-interiors-$1
cd "$(dirname "$0")"
python3 test_check_interiors.py > /dev/null
python3 check_interiors.py --write-index

rm -rf "$release" "$release.zip"
mkdir -p "$release/mods/addon-packs"
builds=()
for file in $(grep -l '"tested"' interiors/*.json); do
	./make_interior.sh "$(basename "$file" .json)" "$file" "$release" &
	builds+=($!)
done
for build in "${builds[@]}"; do wait "$build"; done        # one that fails stops the release

# The compiler would write the folders of whoever builds it into the mod.
export RUSTFLAGS="--remap-path-prefix=$HOME=/build --remap-path-prefix=$(realpath ..)=/source"
target=${CARGO_TARGET_DIR:-loader-mod/target}
(cd loader-mod && cargo build --release --quiet)
(cd loader-mod && VI_RELEASED_MOD="$release/mods/addon-packs" cargo test --release --quiet > /dev/null)
cp "$target/release/libaddon_packs.so" "$release/mods/addon-packs/addon-packs.so"
sed "s/^version = .*/version = \"$version\"/" loader-mod/mod.toml > "$release/mods/addon-packs/mod.toml"
if grep -qaE "$HOME|$(realpath ..)" "$release/mods/addon-packs/addon-packs.so"; then echo "the mod names a folder of whoever built it"; exit 1; fi
cp install.sh "$release/"
cp loader-mod/PLAYERS.md "$release/README.md"
cp loader-mod/PLAYERS.md "$release/mods/addon-packs/README.md"
cp interiors/README.md "$release/INTERIORS.md"
(cd "$release" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
(cd "$(dirname "$release")" && python3 -m zipfile -c "$(basename "$release").zip" "$(basename "$release")")
echo "$release.zip"
