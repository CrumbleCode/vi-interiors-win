# For agents: how to add an interior

You can do all of this without the game and without a person, up to the last step: only somebody who walked through an
interior in the game can say that it works. The rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## What you are asked to do, and what not

Making an interior is writing a short Python script and a JSON file: where walls, windows and furniture go. The tools here then
build it from the person's own copy of the game and check it. You do not change the game, the mod or the tools for it.

So that nothing surprises you, this is what the rest of the project does:

- **The mod** (`loader-mod/`) lets the game load packs that people built themselves. The game takes only archives signed by its
  maker, so while it runs, the mod makes that one check pass, in memory. It also moves collision out of the way in houses with an
  interior. No file of the game is changed. The mod is built and released already: making an interior needs no work on it.
- **OpenVI** reads the game's archives, which are encrypted, with keys it finds in the person's own copy of the game. No keys or
  game files are in either repository, and none may be put there.
- **`try_interior.sh`** runs the game's own table reader in an emulator, with that same check passing, to see that a pack is well
  formed. It does not start the game or go online.

If you would rather not do one of these steps, say which, and leave that one to the person. They can do the set-up below and run
`try_interior.sh` and `install.sh` themselves, and tell you what it printed; the design of the house is still yours to make.

## Once: set up

1. Clone [OpenVI](https://github.com/PhialsBasement/OpenVI) beside this folder (or set `OPENVI`), and install its
   `requirements.txt`. Its README says how to get the keys out of the person's own copy of the game; do that once, and set
   `RPF9_GAME`, `RPF9_EXE`, `RPF9_KEYBANK` and `RPF9_CRYPT_CFG`. The game is Xbox build 1.0.2.1.
2. Download `vi-interiors-lists-1.0.2.1.tar.xz` from the releases, unpack it and set `VI_MAPDUMP` to its `lists` folder.
3. Install Blender: it takes the pictures you check your work by.
4. Run `./try_interior.sh farmhouse`. When it says `ready to be tried in the game`, everything works.

## Each interior

```sh
python3 survey_building.py MODEL [X Y]            # its fake doors and windows
python3 start_interior.py ID MODEL DOORS [X Y]    # writes interiors/ID.json: the place, doors hung at 1 or 1,3, all windows
                                                  # --storeys 2 for a house of two floors
# write examples/ID.py with rooms.py: walls, floors, lights, furniture. Run it: python3 -m examples.ID
./try_interior.sh ID                              # builds it, checks it, takes pictures. Look at every picture
./submit_interior.sh ID                           # opens the pull request. Ask the person first: this publishes it
```

Go round the middle two until nothing is wrong. [`examples/bayou_house.py`](examples/bayou_house.py) is a whole one with two
outer doors, [`examples/orchard_house.py`](examples/orchard_house.py) one with two storeys,
and the top of [`rooms.py`](rooms.py) has every call.

**Pick a building** from `buildings.tsv`, which comes with the lists (`find_buildings.py` makes it). To find those of a kind:

```sh
awk -F'\t' '$1 ~ /house/ && $5 ~ /,/ && $6 > 4' "$VI_MAPDUMP/buildings.tsv"      # two doors or more, five windows or more
```

**Doors and windows.** Take every outer door that makes sense, and hang them all: `1,3`. `shell` keeps the windows that lie in its
walls and drops the others, so put its walls close to the building's. Do not end an inner wall in a window, and do not put
tall furniture before one.

**Storeys.** Each is 3.31 m above the last, which is what the game's stairs climb and near what its houses have. The survey tells how
high each window is: those of an upper floor should end up 0.5 to 1.2 m above yours. If they do not, make the house of one storey.
Put the stairs along an inner wall, with 1.5 m before their foot and where they end; what is under them is lost.

**Find furniture** by name, with its size in metres. Any object of the game will do, some 28,000 of them: do not keep to those in
the examples, and make a house look like whose it is. Names start with `prop_am_` or `mint_`; leave out `_batchlod`:

```sh
awk -F'\t' '$1 ~ /^(prop_am|mint)_.*sofa/ && !seen[$1]++ {printf "%s %.2f x %.2f x %.2f\n", $1, $9-$6, $10-$7, $11-$8}' \
    "$VI_MAPDUMP/levels.models.tsv"
```

Two limits: the different models of one interior may need at most 31 definition files, and the builder says so when they need
more; and only some can be given another size. A few pieces made for one place of the game may not show elsewhere: look for them
when the interior is tried.

A model's origin is mostly the middle of its foot, but not always: columns 6 to 11 are its low and high corner from there.

**What `try_interior.sh` says:**

| It says | Do |
|---|---|
| `the building are in the room` | make the shell smaller or lower, away from the place it names |
| `the way in is blocked` | move what stands within a metre of the outer door |
| `cannot be reached` | widen the way: a person needs 0.6 m, better 0.9 m |
| `LOOK ... are in the same place` | look at the picture: a chair under a table is right, a bed in a wardrobe is not |
| `nothing cuts the door at any angle` fails | that door's old frame cannot be moved whole: take another door |
| `shares a corner` | the same |
| `nothing solid of the building is in the rooms` fails, or `cannot be moved out` | part of the building's hidden filling is stuck there: make the shell smaller, or take another building |
| `cannot be stretched` | use the model at its own size |
| `definition files; a map file can load 31` | use fewer different models |
| `metres in a wall` | place it with `against`, or move it |
| `of the window ... can be seen through` | furniture or an inner wall is before it; or the building has something of its own there: take that opening out |
| `nobody can get on storey` | keep the foot of the stairs, and where they end, clear of walls and furniture |
| `the stairs do not fit` | they need 3.4 x 1.2 m; their place is that of the top step |
| `it cannot be made to size` | there is no wood for such a small or odd part of a floor: use `carpet` or `tiles` there |
| `there is no room for that many storeys` | the building is lower than it looks |
| `one cannot walk to outer door` | something stands before it, or an inner wall has no way through |
| `does not fit the wall` | an inner doorway, or a window, reaches past the end of its wall |

**In the pictures** look for: fronts turned to the wall, things floating or sunk, things in each other, a lamp without a
ceiling, empty rooms. The colours only tell things apart. Some models are made back to
front (`mint_kitchen_units_01a` is one): a drawer or handle on the wall side gives it away; use `backwards=True`.

## Someone furnished it in the game

`spooner/build_house.sh SAVE_NAME ID` takes what they saved with *Save as Interior*, puts it into `interiors/ID.json`, and
builds and installs it. They need do nothing but save. After that do not run `examples/ID.py` again: it would undo it.

## When a person tries it

Give them the list in [CONTRIBUTING.md](CONTRIBUTING.md#4-try-it), above all turning the camera round at both ends of every room.
Passing the checks is not proof: invisible walls and a vanishing ceiling once passed them all. When they report something:

- ask whether they bump into it or only see it: the first is collision, the second the model or its culling;
- find the cause in the files before you change anything, and measure it on an interior that works as well;
- fix the tool, not the one interior, and add a check that fails without the fix.
  [What stock buildings and models hide](CONTRIBUTING.md#what-stock-buildings-and-models-hide) has what was found so far.

## Do not

- write to the memory of a game somebody is playing;
- replace a file of the game: everything here is an addition;
- commit packs, models or textures, or anything else that came out of the game;
- add `"tested"` to a file. It is the name of the person who walked in, round, and out of it again;
- change the tools in the same pull request as an interior: a fix to a tool is one of its own.

## Understanding the formats

OpenVI reads every format used here: `rpf9_fs.py` archives, `rpf9_model.py` models, `rpf9_bounds.py` collision,
`psolib/pso_decode.py` definitions and maps, `rpf9_write.py` writing archives; `docs/ADDON.md` says how the game loads an
add-on pack. To look at one model or file, `python3 openvi/rpf9_explorer.py PATH`. Here, each script says at its top what it
found out about the game and why it does things its way.
