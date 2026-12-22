# Furnishing in the game (optional)

Players do not need this, and neither do agents. It adds three things to the Spooner of
[Kerosene](https://github.com/ACDevkit/Kerosene), the trainer that PengVIn comes with:

- **Save as Interior** writes everything you placed to a file, with its exact place and turn;
- **Edit Interior** puts it back to go on working, and hides the furniture that is built in meanwhile;
- **Finish Editing** takes it away again.

The object list also shows only what can be spawned where you are.

## Install

For PengVIn's copy of Kerosene, 0.12.0-alpha. It does not fit Kerosene's own newer versions.
In a checkout of PengVIn's source, with `PATCH` the folder this file is in:

```sh
git apply --directory=mods/kerosene/upstream PATCH/save-as-interior.patch
cp PATCH/objects.txt mods/kerosene/upstream/data/objects.txt       # optional: 21673 more objects, from the release
pengvin install --source .                                         # with the game closed
```

To undo it: `git checkout mods/kerosene/upstream` and install again.

Kerosene is under the MIT licence, copyright (c) 2026 ACDevkit and the Kerosene contributors, and so is this patch.
