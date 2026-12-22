# vi-interiors

Add-on interiors for GTA VI (Xbox build 1.0.2.1) under PengVIn. No stock file is replaced.

- `build_interior_pack.py`: builds a pack with a copy of a stock interior, its doors and clutter at any position
- `test_interior_pack.py`: checks a built pack, including with the game's own table loader under emulation
- `loader-mod/`: the PengVIn mod that mounts the packs; `PACKS` in `src/lib.rs` lists them

Needs `rpf9-toolset-private` beside this folder (or `RPF9_TOOLSET`), and its `RPF9_GAME`, `RPF9_CRYPT_CFG`,
`RPF9_KEYBANK` and `RPF9_EXE` variables. The mod builds against the `pengvin-mod` crate named in `loader-mod/Cargo.toml`.

A copy cannot be rotated yet, and has no low-detail stand-in, so nothing shows in its place from far away.
