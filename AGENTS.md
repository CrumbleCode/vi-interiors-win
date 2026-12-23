# For agents: how to add an interior

You can do all of this without the game and without a person, up to the last step: only somebody who walked through an
interior in the game can say that it works. The rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Before you start

You write where walls, windows and furniture go: a short Python script, and the JSON file that comes of it. The tools build and
check it. Nothing in the game, the mod or the tools has to be changed or gone through for that.

```sh
python3 settings.py
```

When it does not say `set up`, show the person what it says and wait: setting up is theirs to do, not yours.

## Each interior

Look whether the building is claimed in the repository's issues, and ask the person to open one titled `Claim: MODEL` before you
start. To start over, delete `interiors/ID.json`; for other doors too.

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
awk -F'\t' '$1 ~ /house/ && $5 ~ /,/ && $6 > 4' "local/lists/buildings.tsv"      # two doors or more, five windows or more
```

**Doors and windows.** Take every outer door that makes sense, and hang them all: `1,3`. `shell` keeps the windows that lie in its
walls and drops the others, so put its walls close to the building's. What
`start_interior.py` suggests is safe but small: each side can often go 0.1 to 0.4 m further, until `try_interior.sh` says the building is
in the room. A wall with an outer door goes 0.32 m inside that door, or there is a gap at the threshold. Do not end an inner wall in a window, and do not put
tall furniture before one.

**Storeys.** Each is 3.31 m above the last, which is what the game's stairs climb and near what its houses have. The survey tells how
high each window is: those of an upper floor should end up 0.5 to 1.2 m above yours. If they do not, make the house of one storey.
Give each room a wallpaper that suits it, before the walls: `house.paper('bedroom', x0, x1, y0, y1)`; `WALLPAPERS` in `rooms.py` lists them.
Put the stairs along an inner wall, with 1.5 m before their foot and where they end; what is under them is lost.

**Large buildings.** One room for each space of its own height: `house.way('west', middle=0, width=3, high=2.8)` before `shell`, then
`house.hall('west', -3.7, 3.7, length=26, eaves=6, ridge=7.8)`. [`examples/church.py`](examples/church.py) is a whole one. Furniture goes
in after the hall it stands in. `start_interior.py` knows single doors only: for a pair, write two openings side by side with
`"pair": true`, one leaf in each, and one box in `doorways` round all of the old door, as in `interiors/church.json`.

Rooms that are not joined, as in a motel: `shell` for the first, then `house.room(x0, x1, y0, y1, ceiling)` for each other one, every one
round its own outer door. [`examples/motel.py`](examples/motel.py) furnishes thirteen from one design. When `door N swings freely` fails by a
centimetre or two at the top, `house.hang_doors(0.005)` before `shell` hangs them lower. A window that can hardly be seen through though
nothing of yours is before it is boarded up: leave it out of `house.candidates`.

**Tall buildings.** [`examples/hotel.py`](examples/hotel.py) is a whole one: a lobby, twelve floors of guest rooms, a lift, fire stairs and balconies.

- `house.floor_at(height, parts, ceiling)` is a floor of any shape: `parts` are the boxes it is made of, side by side. Make its walls with
  `house.wall` and `house.outer_wall`; `leaves=True` hangs doors that open. Floors can be as near as 2.6 m: put them at the building's balconies.
- `lifts.py` has the game's own lift. Make it before `shell`. Every room with its wall at the lift gets a door. It has up to 13 stops.
- `stairwell.py` makes fire stairs to those floors, with a way out at the bottom.
- `outer_wall` gives windows that reach down to the floor doors to the balcony. Say `balcony=False` where there is none.
- Give `floor_at` a `paper_shift`, its height above the first floor like it: what they have alike is made once. Use one wallpaper for a floor:
  a wall between two papers is two walls.
- An interior can have 31 rooms and 166 openings. A floor is one room, whatever walls are in it.

**A fake room behind the glass** of a lobby is a prop of the map and shows through yours. Name it under `"hidden"` with its position. There are often two
at one place, one of them without a name: give that as `#` and its number from the list of placements.

**Find furniture** by name, with its size in metres. Any object of the game will do, some 28,000 of them: do not keep to those in
the examples, and make a house look like whose it is. Names start with `prop_am_` or `mint_`; leave out all with `batch` or `lod` in them:

```sh
awk -F'\t' '$1 ~ /^(prop_am|mint)_.*sofa/ && $1 !~ /batch|lod/ && !seen[$1]++ {printf "%s %.2f x %.2f x %.2f\n", $1, $9-$6, $10-$7, $11-$8}' \
    "local/lists/levels.models.tsv"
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
| `door N swings freely` fails | it says what is in the way. A piece of the old doorway just outside its box in `doorways`: make the box larger. The wall itself: take another door |
| `shares a corner` | the same |
| `nothing solid of the building is in the rooms` fails, or `cannot be moved out` | part of the building's hidden filling is stuck there: make the shell smaller, or take another building |
| `cannot be stretched` | use the model at its own size |
| `definition files; a map file can load 31` | use fewer different models |
| `metres in a wall` | place it with `against`, or move it |
| `of the window ... can be seen through` | furniture or an inner wall is before it; or the building has something of its own there: take that opening out |
| `nobody can get on storey` | keep the foot of the stairs, and where they end, clear of walls and furniture |
| `the stairs do not fit` | they need 3.4 x 1.2 m; their place is that of the top step |
| `metres of headroom on the stairs` | keep 2.3 m over the steps clear, also of the next flight: the game throws one off |
| `is in the way of the door at` | an inner door opens both ways, 1.1 m from its hinge: move what stands there, or the door |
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
