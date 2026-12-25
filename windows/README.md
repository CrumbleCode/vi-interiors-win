# The Windows version

Everything Windows needs is in this folder, in `.github/README.md` and in `.github/workflows/windows.yml`. **No file of upstream's is changed**, so its
new interiors and fixes always merge without a conflict.

## How it fits

Upstream's mod, `loader-mod/`, is written against one small crate of PengVIn's: `pengvin-mod`. `pengvin-mod/` here is a crate of the
same name with the same types, made of what Windows builds have:

| PengVIn gives | Here |
|---|---|
| loading of the mod | an `.asi`, loaded by VISE or ViceHook (`runtime.rs`) |
| the address of the game | looked up by the game's header, as it is no module of Windows' (`image.rs`) |
| hooks and patches | our own, placed all at once or not at all (`hooks.rs`) |
| natives and a tick | the exports of `ViceHook.dll`, which VISE has too (`vicehook.rs`) |
| a log | `mods/addon-packs/addon-packs.log` (`log.rs`) |

`build.py` lays the two out as `loader-mod/Cargo.toml` expects and builds `out/addon-packs.asi`. When upstream starts to use more of
PengVIn's crate, the build stops at the name that is missing here.

## What it does more

- **Nothing of the game is in the download** (`recipe.py`, `recipe.rs`, `borrow.rs`, `made.rs`). Upstream's packs hold models of the game: the
  building without its fake doors, and one wall in hundreds of sizes. A recipe has only what is new in a pack, and says which bytes of
  which files of the game go in between: 2.7 MB for 26 MB of packs. At the first start the mod has the game load those 25 files, copies them as
  the game takes them in, and makes the packs; the next start uses them. No keys are needed, as it is the game that reads its files. Every
  file that comes out is checked against upstream's.
- **The packs stay out of the game's folder** (`packs.rs`). The game opens `G:/pack/int_NAME/...`, and the last step before Windows
  gets the path puts the mod's folder there. It has to be that step: only for paths on `G:` does the game use DirectStorage, and with
  a pack from any other path it crashes as soon as it streams from it.
- **Files with data where the game does not expect it are kept whole** (`kept_whole.rs`). A `..._metadata.rpf` says how many of its pages
  to keep after loading (the 16 bits at +0x4E of the `0DRP` header; 0 is all); the game frees the rest. Up to 0.7.1 the packs have their lists
  after those pages, so the game reads them out of freed memory: a crash within a minute on VODKA, or an empty interior.
- **The lamps of an unloaded model stay until nothing uses them** (`held_lights.rs`). The game lists the lamps to draw early in a frame
  and may unload models before it draws them, so a building with lamps that is swapped right beside the player is drawn from data that is
  gone. The hotel has six spots, and one time in ten that the player appeared next to it VODKA crashed; they turned out to be in use for up
  to 171 frames more. Nothing in the packs can prevent that.
- **A building with an interior is made without its fake doors** (`fake_doors.rs`). A stock building's definition lists places where the
  player pushes a door and finds it locked. The game makes them with the building, and they stay when the building is swapped for its copy
  95 m before the player gets there. The player then goes to push the fake door, and stops on the threshold, even with the real door open.
  Coming from 100 m or more, no door could be walked through (hotel, church and motel, 6 of 6 times); appearing right at the door hides it.
- **After loading a save** the game has forgotten its model swaps and hides. They are asked for again (`after_load.rs`); without that,
  the hotel's stand-in lobby is back in the middle of the real one.
- **A door on the map** at every interior (`markers.rs`).
- **A log to find faults with** (`log.rs`, `diary.rs`): the build and its other mods, which interior the player goes into and leaves, and
  what the parts above did. With `log = full` in `settings.ini` also a line every minute with the place, the frame rate and the memory. The
  log of the start before is kept.
- **ViceHook's reload key** loads the mod again without harm: the first copy stays, as the game's code leads to it.

## Build

Needs Rust and Python 3, on Windows.

    python windows/build.py --test      test and build
    python windows/upstream.py merge    take in what is new upstream
    python windows/upstream.py package  check against upstream's release of this version, and make the zip

The workflow does the same every few hours. When upstream has a new version it opens an issue, as somebody with the game has to make the
recipes. With those it leaves a draft release, to be tried in the game and then published.

## New recipes

    python windows/build.py --copies

makes a mod for yourself only, that also copies the files of the game that `copies.txt` in its folder asks for. Put it in a build, with
[`copies.txt`](copies.txt) in `mods/addon-packs`, start the game, and after a minute they are in `mods/addon-packs/copies`. Do not share them. When new
interiors use other models, for their walls, their paper or as the building, add those to the list. Then, with
[OpenVI](https://github.com/PhialsBasement/OpenVI) in the folder that `OPENVI` names:

    python windows/recipe.py vi-interiors-VERSION.zip mods/addon-packs/copies
