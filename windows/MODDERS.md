# For modders

VI Interiors is open: you can add buildings of your own, and your mod can use the interiors that are there.

- [Add a building](#add-a-building): you write what is in it, and it becomes an extension that anybody can put in.
- [Use the interiors in your own mod](#use-the-interiors-in-your-own-mod): which building the player is in, and who is there.
- [Every building](catalogue/INTERIORS.md): where it is, what it is, its doors, its rooms and how many people live there.

## Add a building

A building is one text file, `windows/interiors/ID.json`: where its door is, its rooms, and what stands in them. All that stands there is made of
pieces that the game has itself, so nobody needs a 3D program. Look at a small one first, such as
[`shop_ky_42_supply.json`](interiors/shop_ky_42_supply.json).

| In the file | What it is |
|---|---|
| `name`, `author`, `description` | `name` is the same as the name of the file, in small letters |
| `origin`, `heading` | a corner of the building on the map, and how many degrees it is turned |
| `openings` | the holes in the walls: doors, and windows (`"window": true`) |
| `rooms` | boxes, each from `low` to `high`, with the materials of floor, walls and ceiling |
| `items` | everything in it: the `model`, its `position` and `rotation`, and if you like the number of a colour (`tint`) |
| `cutout`, `doorways` | the building itself, and where the player walks in |
| `hidden` | things of the map that would stand in your rooms |

Places are written as if the building were not turned: the mod turns all of it round `origin` by `heading`.

**There are two ways.**

**1. You make the file, we do the rest.** Write one, or change one that is there, and send it in a pull request or an
[issue](https://github.com/CrumbleCode/vi-interiors-win/issues), with a picture of the front of the building. We make the pack, walk through its
doors in the game and tell you what we see. Your name goes with it.

**2. You do all of it.** Then you also need Python with NumPy, Rust, [OpenVI](https://github.com/PhialsBasement/OpenVI), and copies of files of
your own game in one folder: `copies`, `tables`, `release` and `lists` ([New recipes](README.md#new-recipes)). Never give those out. Set the environment variable `OPENVI` to the folder of OpenVI. After that it is

    python windows/extension.py WORK NAME ID...

This finds out who is in the building, what opens it, makes the pack and the recipe, and puts them in `windows/out/vi-interiors-NAME.zip`. The
recipe says which bytes of the player's own game go where, so the zip holds nothing of the game.

The generator can give you a first version of a home or a shop, to go on with by hand:

    python -m windows.generator.generate COPIES TABLES RELEASE LISTS ID MODEL [--shop KIND]

**Before you give it out**, try it in the game: walk in and out through every outer door, look into every room, and see whether everybody has a floor
under their feet. What went wrong for us most often:

- The building has a room of the game itself already, or somebody else's interior. Two in one place are both seen at once.
- The door is higher above the street than a step, or something stands before it.
- Something of the map stands in your room: put it in `hidden`.
- A thing hangs a few centimetres in the air. `python windows/check.py` finds those.

## Use the interiors in your own mod

From version **0.7.1-win.9** on, `addon-packs.asi` has functions that other mods may call. In C and C++, take
[`sdk/vi_interiors.h`](sdk/vi_interiors.h), which you may use in any mod, whatever its licence:

    ViInteriors vi;
    if (ViInteriorsFind(&vi)) {
        int now = vi.PlayerInterior();              // -1: outside, or in one of the game's own
        char name[64];
        if (now >= 0 && vi.Name(now, name, sizeof name) >= 0) { /* "int_church" */ }
    }

| Function | What it gives |
|---|---|
| `ViInteriorsApi()` | 6; 5 in win.14 to win.17, which do not have `ViInteriorMarkers`; 4 in win.13, which does not have `ViInteriorPeopleYours`; 3 in win.11 and win.12, which do not have `ViInteriorPeopleAway`; 2 in win.10, which does not have `ViInteriorLockAs` either; 1 in win.9, which has none of the four for locks |
| `ViInteriorCount()` | how many interiors there are, with the extensions that the player has |
| `ViInteriorName(index, out, size)` | its name. That stays the same between versions; the number may differ after a new start |
| `ViInteriorPlace(index, out)` | a place on its floor, a step inside the door |
| `ViPlayerInterior()` | the number of the interior that the player is in, or -1 |
| `ViInteriorPeople(index, out, most)` | who of our people is there now, as handles that the game's own calls take |
| `ViInteriorPeopleAway(index, away)` | with 1 nobody is at home, with 0 they are again: 1, or 0 when there is no such interior |
| `ViInteriorPeopleYours(index, yours)` | with 1 your mod says what its people do, with 0 this one does again: 1, or 0 when there is no such interior |
| `ViInteriorMarkers(show, 0)` | with 0 the icons of the mod are taken off the map until the game stops, with 1 they come back, unless the player has `map_markers = 0`: 1. It needs Api 6 |
| `ViInteriorLocked(index)` | 1 when the building is locked |
| `ViInteriorLock(index)` | locks it: 1, or 0 when the mod knows no door of it |
| `ViInteriorLockAs(index, kind)` | locks it with `kind` 1 as `ViInteriorLock` does, or 2: the player cannot break the door open and needs a snap gun |
| `ViInteriorUnlock(index)` | unlocks it: 1, or 0 when it was not locked |

[`sdk/example.rs`](sdk/example.rs) is a whole small mod that uses them, in Rust, with nothing else needed to build it.

### On the map

The mod draws its buildings in the darker colour that the game's map has for buildings one can enter (`map_shapes.rs`). `ViInteriorMarkers(0, 0)` takes only the
icons away, for a mod with icons of its own at these buildings: the colour stays.

An extension can do that for its buildings too, with a pack whose name begins with `vi_map_`, `vi_map_NAME`. `map_pack.py` makes the game's own drawing of each building
into one, with a recipe; there its `NAME` is still the constant `vi_map`, so give it yours.

### Locked doors

You can lock **every building**, a shop, the church or the hotel too, and not only homes. By itself the mod locks about 80 of every hundred ordinary homes (`locked_homes` in the player's `settings.ini`) and nothing else.

Eight homes have a door that the game does not let the player run down; the mod leaves those open by itself (`NEVER_LOCKED` in `locked.rs`). `ViInteriorLockAs` does lock
them, so only do that when your mod has another way in. At one of them, `home_tw4_31_04b`, a snap gun was tried, and that works.

The lock is the game's own. Its doors get the marks that the game gives the shut doors of its own houses, so the game shows "Break open" at the door and lets
the player run it down. You have nothing to make for that. To see that somebody broke in, ask `ViInteriorLocked` now and then: it goes from 1 to 0, within
about a second. The whole building is open then, by all of its doors, until the game stops or you lock it again. `ViPlayerInterior` tells when the player is
inside, and `ViInteriorPeople` who is at home.

A snap gun opens these doors too, with the game's own way of doing that. With kind 2 of `ViInteriorLockAs` it is the only way in: running at the door does
nothing, and the game offers only the snap gun, to a player who has one. Kind 2 needs Api 3, so look at `ViInteriorsApi()` before you count on it.

A door is locked when it is in the world, so from some tens of metres away; `ViInteriorLock` can be called at any time before that.
In an extension the doors come along by themselves: `extension.py` writes them as `doors` in `int_NAME.people.json`. Name an ordinary home `home_...`, and
the mod counts it among the homes that can be locked.

### Nobody at home

`ViInteriorPeopleAway(index, 1)` empties an interior, for as long as the game runs. It holds from the next time that the player comes near, within about 60 metres:
who is there already stays until the player is 90 metres away, and after `ViInteriorPeopleAway(index, 0)` nobody comes in while the player is near. So nobody
goes or comes before the player's eyes, and you can call it for every home whenever you like, for one as every hour of the game. It needs Api 4.

### What the people do

The game does not know our rooms, so what it lets somebody do in one goes in a straight line, through no wall but against it. This mod has ways of its own through
every building. Who flees runs over those to the nearest outer door, and is the game's again outside. Who fell goes on with the day after a while. Who fights
you is the game's, or your mod's, for good.

`ViInteriorPeopleYours(index, 1)` gives the people of a building to your mod: from then on this one gives them nothing to do. They still come and go with the player.
Call it before you give them something to do yourself, for as long as that takes. Who was doing something keeps doing it, and who was walking goes as far as the next
turn and stands there. After `ViInteriorPeopleYours(index, 0)` they go on with the day when the player is more than 30 metres away. It needs Api 5.

### Which buildings there are

[`catalogue/interiors.json`](catalogue/interiors.json) lists every building of this version, with the extensions; you may put it in your own mod. [`interiors.csv`](catalogue/interiors.csv) is the
same for a spreadsheet, and [`INTERIORS.md`](catalogue/INTERIORS.md) is there to read.

| Field | What it is |
|---|---|
| `name` | the name that `ViInteriorName` gives |
| `download` | `mod`, or the extension that it comes with: `homes` or `shops`. A player need not have those, so ask the running mod which interiors there are |
| `group`, `kind` | `home`, `business` or `other`; and what it is: `house`, `trailer`, `stilt house`, `floating home`, `mansion`, `pawn shop`, `hotel` ... |
| `middle` | the middle of its floor |
| `doors` | every door that one can walk in through: `position` at its foot, `heading_out` for somebody who walks out (0 is north, counterclockwise, as in the game), and `width` in metres |
| `storeys`, `area_m2`, `rooms` | how large it is, and for our homes how many there are of each room |
| `people` | how many live or work there. They are only in the world while the player is near: `ViInteriorPeople` says who is there now |
| `value_estimate` | dollars, for homes: a guess of ours by size, kind and place, for the balance of a game. It is not something of the game |
| `can_be_locked_at_start` | whether it is one of the homes that the mod may lock; which ones are depends on the player's settings, so ask `ViInteriorLocked` |

A home can have a part that sticks out, such as a porch with the front door in it. In its file that is a second box in `rooms`, with an opening whose `to` is the
number of that box: one walks from one into the other. A box without such an opening is a garage or a workshop with a door of its own. A door of the
building that we could not open is a shut door inside too. That is only something to look at, so it is not in `doors`.

Names stay. Doors, rooms and people of a home can change with a version, so take the list of the version that you test with. It is made by `windows/catalogue.py`.

### Good to know

Except for `Lock`, `LockAs`, `Unlock`, `PeopleAway`, `PeopleYours` and `Markers`, the functions only tell and change nothing. Any thread may call them. Ask for them when you need them and not while your mod is loaded, as the order in
which mods load is not certain. Do not delete our people: the mod does that itself when the player is far away. When you give one of them something else to
do, the mod may give them their own thing to do again after a while.

Is something missing that your mod needs? [Ask for it](https://github.com/CrumbleCode/vi-interiors-win/issues).
