# The Windows version

Everything Windows needs is in this folder, in `.github/README.md` and in `.github/workflows/windows.yml`. **No file of upstream's is changed**, so what
is new there can be taken without a conflict. We do not take all of it: this version goes its own way, and we choose what fits.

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
- **The copies are right under cnf too** (`borrow.rs`, `put_in_place`). cnf loads the part of a file that is for the graphics card into memory of its
  own, and leaves zeros in its place. The mod has it put that part there first; without that, each file with such a part is "another one than expected".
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
- **People who live there** (`people.rs`, `generator/people.py`). See below.
- **More buildings, and furniture in bare ones** (`generator/`, `homes/`). See below.
- **A log to find faults with** (`log.rs`, `diary.rs`): the build and its other mods, which interior the player goes into and leaves, and
  what the parts above did. With `log = full` in `settings.ini` also a line every minute with the place, the frame rate and the memory. The
  log of the start before is kept.
- **Locked homes** (`locked.rs`, `outer_doors.py`): about 80 of every hundred ordinary homes, or as many as `locked_homes` in `settings.ini` says. The
  doors of a pack are in the game's own list of doors, so the mod finds the outer ones there by their place and has the game mark them as it marks
  a shut house of its own. The breaking open is the game's. Every outer
  door was run into in the game; the eight homes whose door does not give way are never locked.
- **Functions for other mods** (`share.rs`, `sdk/vi_interiors.h`): which interior the player is in, who is there, and its lock. [For modders](MODDERS.md).
- **ViceHook's reload key** loads the mod again without harm: the first copy stays, as the game's code leads to it.

## Homes of our own

Three of upstream's houses were bare; `homes/*.py` furnish them by hand. The generator makes whole homes in buildings of the game that upstream
has not opened:

    python -m windows.generator.generate COPIES TABLES RELEASE LISTS ID MODEL    rooms, walls, windows and furniture: interiors/ID.json
    python -m windows.generator.generate ... ID MODEL --shop KIND                 a shop, a bar, a clinic or an office in place of a home
    python -m windows.generator.people COPIES TABLES RELEASE LISTS ID...         who lives there: people/int_ID.json
    python -m windows.generator.open_building ... ID LAYOUT OUT                  what the mod changes in the building, to open it
    python windows/copied_game.py COPIES TABLES RELEASE LISTS ID LAYOUT OUT      the pack, made by upstream's builder
    python windows/recipe.py ... OUT                                             the recipes of upstream's packs and those in OUT
    python windows/map_pack.py SQUARES TABLE OUT LAYOUT...                       the darker buildings on the map, with a recipe: into windows/recipes

It works from the building itself:

1. **The shell.** The building's fake doors, its windows and the largest empty box inside its walls come from its own model and collision.
2. **The plan** (`plans.py`). The box is cut into rooms 40,000 times by chance, and the best plan stays. What counts: which rooms a home of that size
   has and how large they are (of what American builders report, by the NAHB), the least sizes of the building code (IRC: 7 ft wide, 70 sq ft, halls of
   3 ft), which rooms lead to which (Mirahmadi and Shami: nobody walks through a bathroom or a bedroom), windows in the rooms that need them, and a front
   door that does not open into a bedroom.
3. **The furniture** (`furnish.py`), by the distances designers keep: 42 in before a worktop, 36 in to walk, 24 in beside a bed, 18 in
   from sofa to table, 21 in before a toilet. What it is depends on the building: a trailer has other things than a house in a suburb
   (`styles.py`), and each style has several looks (`LOOKS`): which wallpaper, floors and kitchen go together. A home always gets the same
   look, by its name; `--look` asks for another. A bathroom is tried in several ways until a toilet, a basin and a bath fit; what a room lacks
   counts against the plan. At the end somebody has to be able to walk from the front door into every room.
   Everything is then put on the real top of the floor (`set_on_floor`): pieces of floor lie over each other, up to 6 cm above the room's own
   height, and a rug would lie under it.
4. **The people** (`people.py`). One for every place to sleep, at most three, of a kind that the game has on the streets there. What
   they can do comes from the furniture: watch television on the sofa, eat, read, cook, wash their hands, sweep, sleep at night. The ways
   between are looked up in advance, past the furniture, as the game has no walking map indoors. Upstream's hotel, motel and church get their
   people from the same program: somebody at the desk, guests in some of the rooms, a congregation (`PUBLIC`).

`open_building.py` also opens doorways that upstream's tools leave blocked (`doors.py`): when a whole side of the house is one box right through the
door, its end is pulled back to the door post. And what fills many buildings shares corners with their walls, so it cannot be moved away: its
triangles are drawn in to those corners, and the wall stays as it is. A home whose door stays blocked is refused.
Where the rooms begin further behind a door, there is a piece of floor of our own between them: in a building that was one block, one fell through the
ground on the doorstep (`sills`).
A door whose threshold is more than 55 cm above what is just outside is refused too (`outside`): it goes out step by step over the stairs and porches in
the game's collision. On 103 doors that agreed with the game to within 17 cm. The bare ground is in none of those files: then `open_building.py`
says `MEASURE THE GROUND at door N`, and somebody has to be put outside that door in the game to see how high they stand.

Before it plans anything, the generator tries all that on every fake door of the building (`refused`), and also whether one can walk away from the door
to the outside (`way_up`: a fence or a wall may shut it off) and whether the map has a bin or a box standing right before it (`in_front`). A door that
fails stays as the game has it, and the home is made with the others; of two doors side by side it takes one, as the old leaf of the one is moved into
the other. Its last line says which doors stay shut and why. On the 133 homes that were walked into it refuses no door. It does not know everything:
of a porch that is closed off with lattice, and of a letter box in a doorway, the copies of the files say nothing. So every door still has to be
walked through in the game.

**Shops** (`shops.py`, `--shop KIND`). The game has some 500 shops, bars, clinics and offices of its own that one can walk into. `blocks.py` cuts them
into pieces: stretches of wall with all that stands and hangs there, counters with what is behind them, stands. A shop of ours is put together from
the pieces of its own kind, so what is on a shelf belongs on that shelf, and two shops of a kind still differ. Behind the shop are a store room or a
kitchen, an office and a toilet; the windows are for the customers. What kind a building is comes from its name on the map and from what is painted on
its front: look at a photo first. Some are made by hand, each like no other (`special.py`; `row.py` for small shops in a row, each with a door of its own;
`water.py` for tackle and boats). The room that the game fakes behind the shop window (`prefab_am_fakeint_cafe_5m`) tells it too.
- *Front doors* are of glass and often have two leaves. The survey finds each leaf as a door of its own, 0.83 m wide and 1.00 m apart
  (`pairs.of_glass`), or none at all when they are one piece with the wall (`find_pairs.py`). Such a door comes before the one for those who work there.
- *What the map has in our rooms* (`fakes.py`): the fake room behind the glass, which there often is twice, once without a name and a few
  centimetres off, and what stands in the shop window. All of it goes into `"hidden"`. This holds for homes as well.
  The mod asks the game to hide those things, but the game takes a hidden thing for one that is not there yet, and then it shows the far model of the
  whole block, with the same fake rooms in it. So `emptied.rs` changes them for a model of a centimetre instead.

**Colours.** Most furniture, doors and door frames of the game come in several colours, and so do the walls of its own homes: the number of the colour is
with each thing that is placed. An item of a layout can have it as `"tint"` (`copied_game.py`); 0 is the plain one. Upstream's walls ignore it, so a
wall that has a `tint` and one of the papers in `panel.py` is made as two things: the solid wall, a little thinner, and round it a panel with the material
of a wall of the game. There are 64 colours for smooth plaster. A layout without `tint` gives the same pack as before, byte for byte.

The generator picks one of a few schemes for each look (`colours.py`): two or three wall colours that go together and the colours of the furniture beside
them. The numbers in `colours.json` are those the game itself uses for each model.

**The doorways are closed** (`reveals.py`). A door hangs in the building's wall and our own wall is 30 to 80 cm further in; between them one looked at
nothing. There are boards on all sides now, a threshold, and strips where the building's opening is larger than the frame. While a door is shut the game
draws nothing of the interior to somebody outside, and nothing of what stands in the doorway to somebody inside, so most of it is there twice.

**Two storeys** (`storeys.py`, `make_two`). Where a building is empty high enough and has windows on both floors, the rooms to live in are
downstairs and the bedrooms upstairs round a landing. How high the lower floor is comes from the windows and from doors on balconies. The stairs are a
model of the game, stretched to that height; its collision is stored in another way than that of a wall, and `copied_game.py` stretches that too.

**Doors that nobody can get to.** `way_down` looks 14 m round a door for a way to the ground, over stairs as well. A door on a balcony is refused.

**Doors of two leaves** (`pairs.py`). The survey finds a door by the size of its collision. A large front door is often one shape with its frame, so those are
measured by hand and listed there. A wall that is one box all over a niche is lifted to above the door (`doors.cleared`).

`check.py` finds what floats or where a floor is bare, `plan.py` draws a home from above. All of them read copies of the game's files, which only somebody
with the game can make (`build.py --copies`) and which are never shared.

The mod makes the people when the player is within 60 m and takes them away at 90 m. A shot nearby, or a weapon aimed at them, makes them cower or
put their hands up, for 25 seconds. When somebody flees, fights, falls or dies the mod leaves them to the game. Without a file in `recipes/int_NAME.people.json` (or `people/int_NAME.json`) a building stays empty.

Only the people of the player's own floor exist, as the hotel has 41 of them.

**One building, one interior.** When a home of the generator is in a building that has another interior too, the mod switches the home off (`made.rs`):
its recipe gets the ending `.off`. So what upstream opens goes before what the generator made of it. The generator refuses such a
building (`interior_in`): by its model and place, and by whether the rooms would be in each other.

**A home can be added without a new version of the mod**: its two files in `recipes/` are enough, from the next start but one. `more/NAME` holds homes that
are given out like that; `python windows/upstream.py homes NAME` tests them and makes their zip.

## Build

Needs Rust and Python 3, on Windows.

    python windows/build.py --test      test and build
    python windows/upstream.py news     what is new upstream since we last looked (windows/upstream-seen.txt)
    python windows/upstream.py merge    take in all of it; to take one change, git cherry-pick -x it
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
