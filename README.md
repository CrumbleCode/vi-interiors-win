# vi-interiors

Add-on interiors for GTA VI (Xbox build 1.0.2.1) under PengVIn. No stock file is replaced.

- `build_interior_pack.py`: builds a pack with a copy of a stock interior, its doors and clutter at any position
- `test_interior_pack.py`: checks a built pack, including with the game's own table loader under emulation
- `build_layout_pack.py`: builds a pack that places any stock models, from a list of model, position, rotation and
  size (`layouts/`); `test_layout_pack.py` checks it
- `solid_copy.py`: the stretched copy of a model, collision included; `test_solid_copy.py` checks it
- `tools/mapdump.c`: writes every model definition and placement of an archive as text; the builder's model list
  (`gcc -O2 -I../rpf9-toolset-private/rpf9 -o mapdump tools/mapdump.c -lz`)
- `loader-mod/`: the PengVIn mod that mounts the packs; `PACKS` in `src/lib.rs` lists them

Needs `rpf9-toolset-private` beside this folder (or `RPF9_TOOLSET`), and its `RPF9_GAME`, `RPF9_CRYPT_CFG`,
`RPF9_KEYBANK` and `RPF9_EXE` variables. The mod builds against the `pengvin-mod` crate named in `loader-mod/Cargo.toml`.

A copy cannot be rotated yet, and has no low-detail stand-in, so nothing shows in its place from far away.

Picking models: general props (`prop_am_*`, `prefab_am_*` walls) carry their own collision. Pieces made for one room
(`int_*`, `mint_ky35_*` walls) have none in the model. Of the wall kit `prefab_am_wall_partition_*`, a to f have
plasterboard and g and h are bare studs. The game scales a model's width and depth together, its height on its own, and
a scaled plain model is not solid. An item's `stretch` makes a solid copy at that size instead, on each axis separately.
