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
- **Any object of the game, and only those.** There are some 28,000 props, pieces of furniture and building parts to choose from,
  all in the lists. What the houses here use is only an example. Say what a thing is by its model name; no models of your own.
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

The game is build 1.0.2.1 (Xbox). Set your computer up once, before your agent starts:

```sh
./setup.sh GAME_FOLDER          # the folder with game_scarlett_master.exe
```

It gets OpenVI, finds the keys to the game's archives in your own copy of the game, and downloads the lists of every model, place
and file of the map. It takes a minute, most of it the download. The keys stay on your computer: do not share them.

## Furnish an interior that exists

The easiest start, and it needs no tools.

1. In the game, go inside and open Kerosene > Spooner > **Edit Interior**, and type the interior's name.
2. Turn on Spooner Mode and place, move and delete things. Tab opens the list of every object; type to search.
3. **Save as Interior** under the same name. The file is in Kerosene's `interiors` folder.
4. With the tools: `spooner/build_house.sh NAME ID` builds and installs it. Without them: attach the save to an issue and
   someone will.

## Make a new interior

### 1. Pick a building

Take one from `buildings.tsv`, which comes with the lists: every building of the map that an interior can go in as far as its
files tell, with its doors, how many windows it has on the same floor, and where it is. Or stand in front of one you like. Then
look at it closer:

```sh
python3 survey_building.py MODEL [X Y]        # X Y: near which one, if the map has several
```

It prints the building's turn and, for each fake door it finds, the start of an interior file, and how far the way is clear
inside. Then its windows. Look for:

- a door of about 1.1 x 2.2 m. Other sizes are often a window or a panel;
- several metres clear inwards and to the sides, and 2.5 m or more upwards. Under a metre means it is not hollow there;
- no `the game has a real door there`: that one would stay in the doorway, locked.

The survey names candidates: look at the doors in the game before you believe it. How the building is turned does not matter.
A house with windows on two floors should have two floors: `start_interior.py --storeys 2`.
Not possible yet: a door that is part of the wall, and windows of plain glass: only those with a room painted behind the glass
can be seen through.

### 2. Write the file

`python3 start_interior.py ID MODEL DOORS` writes `interiors/ID.json` with everything about the building, a hung door in each
of the doorways (`1` or `1,3`) and all windows of that floor; `shell` keeps those that are in its walls. Fill
in the rest with a script, as [`examples/orchard_house.py`](examples/orchard_house.py) does with [`rooms.py`](rooms.py), in
Blender (`blender/`), or by hand. The file has:

| Key | What it is |
|---|---|
| `name`, `author`, `description` | one line each |
| `outside` | `[x, y, z, heading]` of a spot in front of the door, in the world; heading in radians |
| `origin` | a point on the floor inside. Every other place is written as if the building were not turned about it |
| `heading` | how far the building is turned, in degrees, counterclockwise |
| `rooms` | a box from wall to wall and from the lowest floor to the highest ceiling. Inner walls, upper floors and stairs are items: to the game a house is all one room. Large buildings have one for each space of its own height, with an opening between them that says which room it leads `to`. One that is no single box has `boxes`, side by side; a stairwell has `floors`, what one stands on in it |
| `openings` | each outer doorway: a flat box where the door hangs, and the `side` it leads out of. With `"window": true` it is a window: a flat box at its glass. It stays solid. `"glass": true` with it is for clear glass; a `way` is the part of it with doors to a balcony |
| `hidden` | props of the map that stand where the rooms are, such as a fake lobby: `model` and `position` of each |
| `cutout` | the building's `model` and `position`, and `boxes` round what is cut out of what you see: doors, thresholds. A building placed turned or scaled has its `rotation` or `scale` too. The glass of the windows is cut out by itself |
| `doorways` | for each outer doorway, a box round everything solid of the old one, frame and threshold too, and how far `aside` it goes, along the wall |
| `items` | everything else |

An item has a `model`, a `position` and a `rotation` (a quaternion, `[x, y, z, w]`), and may have:

- `paper`: for a plastered wall, the model of the game's own rooms whose look it gets. `rooms.py` sets it: `house.paper('tiles', x0, x1, y0, y1)`
  before the walls; `WALLPAPERS` there lists them. Each piece with a paper is a model of its own;
- `stretch`: `[x, y, z]` factors that make a solid copy at another size. For walls and floors; not every model can be;
- `"outside": true, "door": true`: on each outer door. A door like `prop_am_door_res_07a_l` has its hinge at
  its position and its leaf along its own x axis.

`prefab_am_wall_partition_04c` is a clean wall on both sides, `mint_doorframe_1m1_01a` fits a 1.22 x 2.26 m gap. The door hangs
5 cm above the step, or it jams.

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
4. Look out of every window, and in through each from outside: the furniture must show, and nothing of the house may be missing.
5. Use every outer door, both ways. Then look at the house from all sides: nothing may stick out of it.
6. If it has stairs, go up and down them, also running, and walk all round upstairs: nothing may give way.
7. Go away from it slowly, up to some 150 m, watching the windows, come back, and go in again.

| What you see | What it usually is |
|---|---|
| The fake door is still there | its box in `cutout` does not hold it whole |
| The door does not open | its box in `doorways` leaves part of the frame or threshold, or the door hangs too low |
| An invisible wall in the doorway | the same, or `rooms` and `openings` do not meet |
| The room is empty until you are inside | something of the game's still hides it: tell us. Every occluder of the map is in `occluder_files.tsv`, and those in the rooms are taken away |
| An invisible wall in a room, or you float above the floor | the building's own hidden collision: see below |
| A wall or ceiling vanishes when you turn the camera | the game has a wrong size for that model: see below |
| Everything vanishes inside | `openings` is not on the side it says, or not at the door |

The mod's log, `MODS_FOLDER/.pengvin/logs/addon-packs.log`, has a line for each thing it opened.

### 5. Send it

`./submit_interior.sh ID` opens the pull request, with what the checks said.

## What stock buildings and models hide

Found the hard way. The tools take care of these, but know them when you see something odd or change a tool:

- **An empty-looking building is often solid.** Its model is hollow, but its collision may fill it with blocks, sometimes with
  only a corridor between two doors, and have a floor of its own at another height. Never judge by the model alone. The mod
  moves every piece away that reaches more than 10 cm into the rooms, and `test_doorway_panels.py` fails if any is left.
- **A model's size is written in many places.** The game skips what it thinks is out of view, down to small clusters of
  triangles that each have a middle and a radius. Whoever changes a model's shape has to change all of them, or parts of it
  vanish at some camera angles. `solid_copy.py` does so for `stretch`, and `test_solid_copy.py` checks it.
- **Where something lies in a file matters.** The game loads the whole 64 KB pages of a file in one piece and the rest somewhere
  else. Whatever lies across that last boundary loses its end, and the game crashes on it, or not, by how large the file
  happens to be. No stock file has such a block. `BlockWriter` and `room_collision.py` pad ours, and the tests of a pack check it.
  For the same reason the mod never looks for something at its place in the file: it follows the pointers the game has set.
- **So does where something lies in an archive's table.** The game can read the table in two pieces, the second from the trailing columns on, into
  memory that is not side by side. A list must be in the same piece as the value that says where it is: `attach_lists` puts it there, and
  `test_layout_pack.py` checks it. A list in the wrong piece works until the memory happens to lie otherwise.

If you see any of it in the game with an interior the checks passed, open an issue with a screenshot, where you stood and which
way you looked. That is a fault in the tools, and it is in other interiors too.

## How it is built

`build_room_pack.py` makes the pack: the interior's definition, shell, collision and map file. `loader_data.py` finds what
the mod must open in the stock building: the old doorway's collision, moved into the wall beside it, and whatever
would hide the room from outside: `occluder_files.tsv` lists every map file with such shapes (from `tools/occluders.c`). The mod compares every byte with the game's before it changes any, and only in memory.
`release.sh VERSION OUT` builds every tested interior, and writes the index.
