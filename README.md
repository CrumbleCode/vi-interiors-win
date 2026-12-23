# vi-interiors

Makes buildings of Leonida enterable: add-on interiors for GTA VI (Xbox build 1.0.2.1) under PengVIn. The game loads them
itself, with real doors and no loading screen. No stock file is replaced.

- **Play:** install a release (its README says how). [The interiors](interiors/README.md).
- **Contribute:** [CONTRIBUTING.md](CONTRIBUTING.md), or give your agent [AGENTS.md](AGENTS.md). An interior is one JSON file.
- **Look into the game's files:** [OpenVI](https://github.com/PhialsBasement/OpenVI), which the builder here runs on.

A release has the packs built from `interiors/` and the mod. The packs hold models of the game's, changed; this repository
does not.

## The parts

- `interiors/`: the database; `check_interiors.py` checks it and writes its index, `test_check_interiors.py`, `test_fit_check.py` and `test_geometry.py` check the checks
- `setup.sh`: sets a computer up, once; `settings.py` tells whether it is
- `find_buildings.py`: lists every building of the map that an interior can go in
- `survey_building.py`: a stock building's place, turn, fake doors, windows and free space, as the start of an interior file
- `start_interior.py`, `rooms.py`: start one in a building, and make its rooms from a script (`examples/`)
- `lifts.py`, `stairwell.py`: a lift and fire stairs for tall buildings; `lift_file.py` writes the lift file that the game reads, `test_lift_file.py` checks it
- `try_interior.sh`: all that can be known without the game: builds it, `fit_check.py` walks it, `blender/pictures.py` shows it
- `submit_interior.sh`: opens the pull request
- `make_interior.sh`, `release.sh`, `install.sh`: build one, build the tested ones with the mod, put them in place
- `loader_data.py`: what the mod must open in the building an interior is in
- `kerosene/`: an optional patch that lets Kerosene's Spooner save an interior
- `spooner/`, `blender/`: furnish an interior in the game with Kerosene, or in Blender
- `build_interior_pack.py`: builds a pack with a copy of a stock interior, its doors and clutter at any position
- `test_interior_pack.py`: checks a built pack, including with the game's own table loader under emulation
- `build_layout_pack.py`: builds a pack that places any stock models, from a list of model, position, rotation and
  size (`layouts/` has two); `test_layout_pack.py` checks it
- `solid_copy.py`: the stretched copy of a model, collision included; `test_solid_copy.py` checks it
- `tools/mapdump.c`: writes every model definition and placement of an archive as text; the builder's model list
  (`gcc -O2 -I../OpenVI/tools -o mapdump tools/mapdump.c -lz`)
- `build_room_pack.py`: builds a pack with an interior of our own, at any heading, on its own or inside a stock building;
  `room_shell.py` and `room_collision.py` make its files, `building_cut.py` the building without its fake door;
  `test_room_pack.py` checks it
- `doorway_panels.py`: lists what a stock building's collision has in a doorway, for the mod to move aside;
  `tools/clearrooms.c` finds what is in the rooms; `test_doorway_panels.py` checks that a door can swing there
- `compiled.py`: compiles the tools in C that the scripts need, when they are first used
- `tools/doorscan.c`: how much clear space there is on both sides of map doors, to find buildings fit for an interior
  (`gcc -O3 -fopenmp -I../OpenVI/tools -o doorscan tools/doorscan.c -lz -lm`)
- `loader-mod/`: the PengVIn mod that mounts the packs; it loads every interior it has a file for
  (`src/interior.rs`), and opens the doorway of the building each is in (`src/doorway.rs`)

Needs [OpenVI](https://github.com/PhialsBasement/OpenVI) beside this folder (or `OPENVI`), and its `RPF9_GAME`, `RPF9_CRYPT_CFG`,
`RPF9_KEYBANK` and `RPF9_EXE`. The lists come with a release, so nobody has to make them. After an update of the game,
`tools/mapdump.c` writes new `levels.*.tsv` from the table folder that OpenVI's `rpf9_nested.py` makes, and
`find_buildings.py` a new `buildings.tsv`. There is no tool here yet for `members.tsv`, the names and paths of all files.

The mod builds against PengVIn's `pengvin-mod` crate: have PengVIn's source beside this folder, as `pengvin`.

A copy cannot be rotated yet, and has no low-detail stand-in, so nothing shows in its place from far away.

Picking models: general props (`prop_am_*`, `prefab_am_*` walls) carry their own collision. Pieces made for one room
(`int_*`, `mint_ky35_*` walls) have none in the model. Of the wall kit `prefab_am_wall_partition_*`, a to f have
plasterboard and g and h are bare studs. The game scales a model's width and depth together, its height on its own, and
a scaled plain model is not solid. An item's `stretch` makes a solid copy at that size instead, on each axis separately.

## What the mod and the set-up do

- **The mod** (`loader-mod/`) lets the game load packs that people built themselves. The game takes only archives signed by its
  maker, so while it runs, the mod makes that one check pass, in memory. It also moves collision out of the way in houses with an
  interior. No file of the game is changed.
- **`setup.sh`** has [OpenVI](https://github.com/PhialsBasement/OpenVI) find the keys to the game's encrypted archives in your own
  copy of the game, so that the tools can read its models. They stay in `local/`. No keys or game files are in this repository.
- **`try_interior.sh`** runs the game's own table reader in an emulator, with that same check passing, to see that a pack is well
  formed. It does not start the game or go online.

GPL, version 3 or later: [LICENSE](LICENSE).
