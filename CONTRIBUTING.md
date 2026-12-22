# Contributing an interior

The aim: every building of Leonida enterable, one JSON file at a time. An interior is a file in [`interiors/`](interiors/)
that says what goes where. Everything the game loads is built from it, so you never touch a binary and nobody has to trust
one from you. People and their agents are both welcome.

## Rules

- **One interior, one pull request, one file** in `interiors/`, and the index that `check_interiors.py` writes.
- **Claim the building first.** Open an issue titled `Claim: MODEL_NAME`, or look whether there is one. A claim without a
  pull request for two weeks is free again. Two interiors at the same door cannot both be merged.
- **JSON only.** No packs, models, textures or anything else taken out of the game, in the pull request or linked from it.
- **Only the game's own models.** Say what a thing is by its model name.
- **Fit the building.** What it looks like from outside is what it should be inside: a shop is a shop. Keep doorways and
  the ways between rooms at least 0.9 m clear.
- **You walked through it.** Say so in the pull request, with a screenshot looking in from outside and one of each room.

## What you need

| To do | You need |
|---|---|
| Check a file (`check_interiors.py`) | Python 3.10, nothing else |
| Furnish an interior that exists | the game under PengVIn, a release of this mod, Kerosene with *Save as Interior* |
| Make a new interior, or build one | also Python with NumPy and Unicorn, the RPF9 toolset with its variables, and the lists below |

The game is build 1.0.2.1 (Xbox). `RPF9_TOOLSET` is the toolset's folder; `RPF9_GAME`, `RPF9_CRYPT_CFG`, `RPF9_KEYBANK` and
`RPF9_EXE` are explained in it. The lists have every model, place and file of the map by name. They are a download of their
own beside each release:

```sh
tar xf vi-interiors-lists-1.0.2.1.tar.xz
export VI_MAPDUMP=$PWD/lists
```

## Furnish an interior that exists

The easiest start, and it needs no tools.

1. In the game, go inside and open Kerosene > Spooner > **Edit Interior**, and type the interior's name.
2. Turn on Spooner Mode and place, move and delete things. Tab opens the list of every object; type to search.
3. **Save as Interior** under the same name. The file is in Kerosene's `interiors` folder.
4. With the tools: `spooner/build_house.sh NAME ID` builds and installs it. Without them: attach the save to an issue and
   someone will.

## Make a new interior

### 1. Pick a building

Stand in front of it, or choose one from the map. It must be hollow, and its door must be a piece of its own. The survey
tells you both:

```sh
python3 survey_building.py MODEL "$VI_MAPDUMP/levels.placements.tsv" "$VI_MAPDUMP/members.tsv" [X Y]
```

It prints the building's turn and, for each fake door it finds, the start of an interior file: `origin`, `heading`,
`openings`, `cutout` and `doorway`. It also says how far the way is clear inside. Look for:

- a door of about 1.1 x 2.2 m. Other sizes are often a window or a panel;
- several metres clear inwards and to the sides, and 2.5 m or more upwards. Under a metre means it is not hollow there.

The survey names candidates: look at the door in the game before you believe it. Not possible yet: a building whose model is
placed turned or scaled (the survey refuses it, which is common), one whose door is part of the wall, more than one outer
door, and seeing out of its windows.

### 2. Write the file

Copy what the survey printed for your door to `interiors/ID.json` and add the rest:

| Key | What it is |
|---|---|
| `name`, `author`, `description` | one line each |
| `outside` | `[x, y, z, heading]` of a spot in front of the door, in the world; heading in radians |
| `origin` | a point on the floor inside. Every other place is written as if the building were not turned about it |
| `heading` | how far the building is turned, in degrees, counterclockwise |
| `rooms` | one box from wall to wall and floor to ceiling. Inner walls are items: to the game it is all one room |
| `openings` | the outer doorway: a flat box where the door hangs, and the `side` it leads out of |
| `cutout` | the building's `model` and `position`, and `boxes` round what is cut out of what you see: door, threshold |
| `doorway` | a box round everything solid of the old doorway, frame and threshold too, and how far `aside` it goes, along the wall |
| `items` | everything else |

An item has a `model`, a `position` and a `rotation` (a quaternion, `[x, y, z, w]`), and may have:

- `stretch`: `[x, y, z]` factors that make a solid copy at another size. For walls and floors; not every model can be;
- `"outside": true, "door": true`: on the outer door, exactly one. A door like `prop_am_door_res_07a_l` has its hinge at
  its position and its leaf along its own x axis.

[`examples/farmhouse_rooms.py`](examples/farmhouse_rooms.py) makes walls, inner doorways, a ceiling and floors;
[`interiors/farmhouse.json`](interiors/farmhouse.json) is what came of it. `prefab_am_wall_partition_04c` is a clean wall on
both sides, `mint_doorframe_1m1_01a` fits a 1.22 x 2.26 m gap. Raise the door about 3 cm above the step, or it jams.

### 3. Check it

```sh
python3 check_interiors.py --write-index                       # the file itself
./make_interior.sh ID interiors/ID.json /tmp/try               # builds it and runs every check on the pack
```

For a building's door, also check that it can swing: `test_doorway_panels.py` puts the leaf at every angle against the
building's collision (its usage is at the top of the file).

### 4. Try it

```sh
cp install.sh /tmp/try/ && /tmp/try/install.sh "$RPF9_GAME" MODS_FOLDER
```

Restart the game and walk in, turn round, walk out, and close the door behind you.

| What you see | What it usually is |
|---|---|
| The fake door is still there | its box in `cutout` does not hold it whole |
| The door does not open | `doorway` leaves part of the frame or threshold, or the door hangs too low |
| An invisible wall in the doorway | the same, or `rooms` and `openings` do not meet |
| The room is empty until you are inside | an occluder: see the mod's log; tell us, it should have been found |
| Everything vanishes inside | `openings` is not on the side it says, or not at the door |

The mod's log, `MODS_FOLDER/.pengvin/logs/addon-packs.log`, has a line for each thing it opened.

### 5. Send it

Furnish it with the Spooner if you like, then open the pull request.

## Notes for agents

- Work on the file, not on the tools. A fix to a tool is a pull request of its own.
- Measure before you place: sizes are in `levels.models.tsv` (columns 6 to 11). Nearly every model faces south at rotation
  `[0, 0, 0, 1]`; render it if you are not sure.
- Check for overlaps, and for things in doorways, before you build. Look at the result in Blender (`blender/`).
- **Never write to the memory of a game someone is playing.** Say what you verified and what you did not; only a person who
  walked through it can say that it works in the game.

## How it is built

`build_room_pack.py` makes the pack: the interior's definition, shell, collision and map file. `loader_data.py` finds what
the mod must open in the stock building: the old doorway's collision, moved into the wall beside it, and the occluder that
would hide the room. The mod compares every byte with the game's before it changes any, and only in memory.
`release.sh VERSION OUT` builds the whole database.
