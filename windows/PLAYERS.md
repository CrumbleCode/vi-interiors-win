# VI Interiors for Windows

Makes buildings of Leonida enterable in the Windows builds of GTA VI (Xbox build 1.0.2.1): houses, a motel, a church, and a hotel
with a working lift. You walk in through a real door; there is no loading screen. No file of the game is changed.

The interiors and the mod are by [PhialsBasement](https://github.com/PhialsBasement/vi-interiors), who makes them for Linux. This is
the same mod, made to run on Windows.

## What you need

- One of the Windows builds: LarpMoreBetter, VODKA or VIctory Bogdy.
- [VISE](https://github.com/letilav0/VISE) or [ViceHook](https://github.com/0x000NULL/vicehook) in it. Many builds have one already.

## Install

1. Close the game and unpack this zip.
2. In that folder, open PowerShell and give the folder of your build, the one with `larp.exe`, `vodka.exe` or `victory-amd.exe`:

       powershell -ExecutionPolicy Bypass -File install.ps1 "D:\Games\LarpMoreBetter\bin"

It fetches the interiors from their author's release and checks them. Run it again for a newer version; with `-Remove` after the
folder it takes everything away.

By hand: from the author's release (its address is in `interiors.txt`), put `game\pack` and `mods\addon-packs\interiors` into
`mods\addon-packs` of your build. Put `addon-packs.asi` in `plugins` if you have VISE, else in `mods` beside `ViceHook.dll`.

## In the game

Every interior has a door on the map. Walk up to the building's own door and push it open.

`mods\addon-packs\settings.ini` turns the doors on the map off: `map_markers = 0`. The file is made at the first start.

## Remove one interior

Delete `interiors\int_NAME.json` and `pack\int_NAME` in `mods\addon-packs`. The building is as it was.

## If something is wrong

Look in `mods\addon-packs\addon-packs.log`: it says what the mod did at the last start, and what is wrong. The start before that is in
`addon-packs.previous.log`; after a crash and a new start, that is the one to look at.

Can you make it go wrong again? Put `log = full` in `settings.ini` first: the log then has more detail. It holds the folder of your build
and the names of your other mods. A report with that file belongs [here](https://github.com/CrumbleCode/vi-interiors/issues), not with the author of the interiors.
