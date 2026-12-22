# VI Interiors

Makes buildings of Leonida enterable, for GTA VI build 1.0.2.1 (Xbox) under PengVIn. The game loads the interiors itself,
with real doors and no loading screen. No stock file is changed.

[INTERIORS.md](INTERIORS.md) lists them and where they are.

## Install

1. Close the game.
2. Run `./install.sh GAME_FOLDER MODS_FOLDER`. The game folder has `game_scarlett_master.exe` in it; the mods folder is the
   one set in PengVIn's launcher, on the Mods tab. Or copy by hand: what is in `game/` into the game folder, what is in
   `mods/` into the mods folder.
3. On the Mods tab, switch `addon-packs` on.

## Remove one interior

Delete `mods/addon-packs/interiors/int_NAME.json` and `pack/int_NAME` in the game folder. The building is as it was.

## If something is wrong

The mod writes what it did to `MODS_FOLDER/.pengvin/logs/addon-packs.log`: each interior it loaded, and what is wrong with
any it left out. Another game build than 1.0.2.1 is refused there.

Native mods run code with your rights: only install a release from someone you trust. `SHA256SUMS` lets you check that the
files are the ones that were released.
