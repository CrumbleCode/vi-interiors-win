# VI Interiors for Windows

Makes buildings of Leonida enterable in the Windows builds of GTA VI (Xbox build 1.0.2.1): a hotel with a working
lift, a motel, a church, an asylum and 32 houses, with people in them. You walk in through a real door; there is no loading screen. No file of the game is changed.

The mod and eight of the interiors are by [PhialsBasement](https://github.com/PhialsBasement/vi-interiors), who makes them for Linux. This is
the same mod, made to run on Windows. The other 28 homes and the people are only in the Windows version.

**Want more buildings?** Extensions add them to this mod. With both there are 229 buildings; step 3 below puts them in.

- [161 more homes](https://github.com/CrumbleCode/vi-interiors-win/releases/download/homes/vi-interiors-homes.zip): sixteen large villas and mansions, and some forty homes with an upper floor and stairs
- [Shops](https://github.com/CrumbleCode/vi-interiors-win/releases/download/shops/vi-interiors-shops.zip): 32 buildings with shops, bars, restaurants, a guest house, a gym, clinics and offices

## What you need

- One of the Windows builds: LarpMoreBetter, VODKA, Vodka Continued, VIctory Bogdy, Suspect Native, Darner or cnf 2.0.
- [VISE](https://github.com/letilav0/VISE) or [ViceHook](https://github.com/0x000NULL/vicehook) in it. Many builds have one already.

## Install

**The easiest way is [aVIary](https://aviary.at/open/?mod=vi-interiors)**, a free mod manager for GTA VI: click Install, pick the extensions you want, and
everything goes in the right folder. Then start the game **twice**: see "The first start" below.

### By hand

1. Close the game and unpack this zip.
2. Double-click `install.cmd` in that folder, and give the folder of your build: the one with `larp.exe`, `vodka.exe` or `victory-amd.exe`. The window
   says how many interiors were put in.
3. **Extensions, if you want more interiors:** unpack the zip of the extension, and put its folder `addon-packs` in `mods` of your build, over the
   one that is there. They are all on the [releases page](https://github.com/CrumbleCode/vi-interiors-win/releases). You can add one now or
   later; the mod need not be installed again.
4. Start the game **twice**: see below.

Run `install.cmd` again for a newer version, your extensions stay. To take everything away, run
`powershell -ExecutionPolicy Bypass -File install.ps1 "D:\Games\LarpMoreBetter" -Remove`.

By hand: put the folder `addon-packs` in `mods` of your build. Put `addon-packs.asi` in `plugins` if you have VISE, else in `mods` beside
`ViceHook.dll`, together with `addon-packs-early.dll`: that one has your build load the mod in time.

With cnf: put both in `bin\mods`, also if you have VISE and not in `plugins`, with [cnf-loader](https://github.com/scarlettdoppler/cnf-loader) 0.3.7 or newer. It loads the mod before the game makes its room for
models. ViceHook and VISE do that too late there: then the mod says so and stays off.

## The first start

There is nothing of the game in this download. At the first start the mod makes the interiors itself, out of the files of your own game:
load your save, and in about a minute it says that it is done. **Restart the game then: close it and start it again**, and you can walk in. If it asks you to drive a few blocks first, do that: the game is still using the last
files where you are. This happens once, and
again after an update of the mod or a new extension. The interiors take about 90 MB, and 560 MB with all extensions.

If you have Home Invasions 0.3.0 too, it may say at that first start that it did not find VI Interiors: there are no buildings yet. Nothing is wrong, and it is gone after the restart.

## In the game

Every interior has a door on the map, and its building has the darker colour that the game gives buildings you can enter. Walk up to the building's own door and push it open.

**About 80 of every hundred ordinary homes are locked.** The game says "Break open" at such a door: hold Shift and W, as if you run through it, and you are in. A snap gun opens it too. The people who live
there are at home. Most homes show what their people care about: a corner with fishing rods, a drum kit, an easel, a sewing table. Shops, the church, the hotel and the like are open, and so are the other homes. Want every home open? Put `locked_homes = 0` in
`mods\addon-packs\settings.ini`; it is how many of every hundred are locked, and may have to be added to a file of an older version.

People live in the homes. They cook, eat, watch television, sweep the floor and sleep at night, and a shot or a weapon
aimed at them frightens them. The hotel and the motel have guests and somebody at the desk, and the church has a congregation. The shops have staff and customers, but you cannot buy anything there. Only the asylum
is empty.

`mods\addon-packs\settings.ini` turns the doors on the map off with `map_markers = 0`, and the people with `people = 0`. The file is made
at the first start.

Rather see only the doors near you? Add the line `map_markers_within = 250`: you then see those of the interiors within 250 metres. Restart
the game after a change.

The darker colour stays when you turn the doors off, so `map_markers = 0` leaves you a clean map that still shows where you can go in. `map_buildings = 0`
gives the buildings their usual colour back.

## Remove one interior

Delete `recipes\int_NAME.recipe` in `mods\addon-packs`. From the next start on the building is as it was. Without `int_NAME.people.json`
beside it, nobody lives there.

## If something is wrong

Look in `mods\addon-packs\addon-packs.log`: it says what the mod did at the last start, and what is wrong. The start before that is in
`addon-packs.previous.log`; after a crash and a new start, that is the one to look at.

Can you make it go wrong again? Put `log = full` in `settings.ini` first: the log then has more detail. It holds the folder of your build
and the names of your other mods. A report with that file belongs [here](https://github.com/CrumbleCode/vi-interiors-win/issues), not with the author of the interiors.
