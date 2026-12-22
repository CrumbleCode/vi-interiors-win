# Contributing an interior

The aim: every building of Leonida enterable, one JSON file at a time. An interior is a file in [`interiors/`](interiors/)
that says what goes where. Everything the game loads is built from it, so you never touch a binary and nobody has to trust
one from you. People and their agents are both welcome.

**Have an agent?** Point it at this folder and tell it which building: [AGENTS.md](AGENTS.md) takes it all the way, no clicking
in the game needed. The rest of this page is for people.

## Rules

- **One interior, one pull request, one file** in `interiors/`, and its script in `examples/` if it has one.
- **Claim the building first.** Open an issue titled `Claim: MODEL_NAME`, or look whether there is one. A claim without a
  pull request for two weeks is free again. Two interiors at the same door cannot both be merged.
- **JSON only.** No packs, models, textures or anything else taken out of the game, in the pull request or linked from it.
- **Only the game's own models.** Say what a thing is by its model name.
- **Fit the building.** What it looks like from outside is what it should be inside: a shop is a shop. Keep doorways and
  the ways between rooms at least 0.9 m clear.
- **Say whether it was tried in the game.** `"tested": "NAME"` names who walked in, round, and out of it again. Without it an
  interior is welcome and merged, but it is left out of releases until somebody has.
- Everything here is under the [GPL, version 3 or later](LICENSE), and so is what you add.

## What you need

| To do | You need |
|---|---|
| Check a file (`check_interiors.py`) | Python 3.10, nothing else |
| Furnish an interior that exists | the game under PengVIn, a release of this mod, Kerosene with [*Save as Interior*](kerosene/README.md) |
| Make a new interior, or build one | also [OpenVI](https://github.com/PhialsBasement/OpenVI) with its requirements, Blender for pictures, and the lists below |

The game is build 1.0.2.1 (Xbox). Clone OpenVI beside this folder, or set `OPENVI` to where it is. Its README explains
`RPF9_GAME`, `RPF9_EXE`, `RPF9_KEYBANK` and `RPF9_CRYPT_CFG`, and how to get the keys out of your own copy of the game.
The lists have every model, place and file of the map by name. They are a download of their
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

`python3 start_interior.py ID MODEL DOOR` writes `interiors/ID.json` with everything about the building and a hung door. Fill
in the rest with a script, as [`examples/orchard_house.py`](examples/orchard_house.py) does with [`rooms.py`](rooms.py), in
Blender (`blender/`), or by hand. The file has:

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

`prefab_am_wall_partition_04c` is a clean wall on both sides, `mint_doorframe_1m1_01a` fits a 1.22 x 2.26 m gap. The door hangs
3 cm above the step, or it jams.

### 3. Check it

```sh
./try_interior.sh ID
```

It builds the interior and tells, without the game, whether the door can swing, whether all of the floor can be reached,
whether the building or a wall is in the way, and what stands in what. It also takes a plan and six views, in `try/ID/pictures`.
What each message means is in [AGENTS.md](AGENTS.md#each-interior).

### 4. Try it

```sh
try/ID/install.sh "$RPF9_GAME" MODS_FOLDER
```

Restart the game. The checks cannot see everything: the first house made with them passed them all, and still had invisible
walls and a ceiling that came and went. So before you put your name under `tested`:

1. Look in through the open door from outside, then walk in.
2. Walk through every room and along every wall. Nothing invisible may stop you, and your feet must be on the floor, neither
   above it nor in it.
3. **Stand at both ends of every room and turn the camera all the way round, up and down too.** Walls, floor and ceiling must
   stay. What vanishes at some angles only is easy to miss.
4. Walk out, close the door, and look at the house from all sides: nothing may stick out of it.
5. Go some 150 m away, come back, and go in again.

| What you see | What it usually is |
|---|---|
| The fake door is still there | its box in `cutout` does not hold it whole |
| The door does not open | `doorway` leaves part of the frame or threshold, or the door hangs too low |
| An invisible wall in the doorway | the same, or `rooms` and `openings` do not meet |
| The room is empty until you are inside | an occluder: see the mod's log; tell us, it should have been found |
| An invisible wall in a room, or you float above the floor | the building's own hidden collision: see below |
| A wall or ceiling vanishes when you turn the camera | the game has a wrong size for that model: see below |
| Everything vanishes inside | `openings` is not on the side it says, or not at the door |

The mod's log, `MODS_FOLDER/.pengvin/logs/addon-packs.log`, has a line for each thing it opened.

### 5. Send it

`./submit_interior.sh ID` opens the pull request, with what the checks said.

## What stock buildings and models hide

Found the hard way. The tools take care of both, but know them when you see something odd or change a tool:

- **An empty-looking building is often solid.** Its model is hollow, but its collision may fill it with blocks, sometimes with
  only a corridor between two doors, and have a floor of its own at another height. Never judge by the model alone. The mod
  moves every piece away that reaches more than 10 cm into the rooms, and `test_doorway_panels.py` fails if any is left.
- **A model's size is written in many places.** The game skips what it thinks is out of view, down to small clusters of
  triangles that each have a middle and a radius. Whoever changes a model's shape has to change all of them, or parts of it
  vanish at some camera angles. `solid_copy.py` does so for `stretch`, and `test_solid_copy.py` checks it.

If you see either in the game with an interior the checks passed, open an issue with a screenshot, where you stood and which
way you looked. That is a fault in the tools, and it is in other interiors too.

## How it is built

`build_room_pack.py` makes the pack: the interior's definition, shell, collision and map file. `loader_data.py` finds what
the mod must open in the stock building: the old doorway's collision, moved into the wall beside it, and the occluder that
would hide the room. The mod compares every byte with the game's before it changes any, and only in memory.
`release.sh VERSION OUT` builds every tested interior, and writes the index.
