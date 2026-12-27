#!/usr/bin/env python3
"""Takes away what stands on nothing. Pieces come with what is on them from the rooms of the game, where a counter or a desk can be part of the room
itself; that does not come along. blocks.rests goes by boxes, and a shelf on the wall has the box of a whole cabinet: here the real triangles count.

    python3 -m windows.generator.settle gamefiles tables release lists [--look] NAME..."""
import json
import re
import sys
from pathlib import Path

import numpy as np

from . import blocks

# Of the room, not in it; and what hangs besides blocks.HANGS.
SKIP = re.compile(r'mint_win_|mint_shower_|mint_sink_|graffiti|padlock|bath_cabinet|wall_partition|concretewall|_floor|^int_(?!.*display)|doorframe|prefab_|light_(?!table|floor)|recessed|ceil|_door_|lod|rub_|'
                  r'fishing_net|bracket_|shelving_single|key_holder|diplomas|display_phone|clutter_keys|_hang_|hanger|punching_bag|boxing_speedball|gloves_boxing|nautical_map|chart_diving|_oar_|propeller_')
LIES = re.compile(r'cable')                              # on the wall when it is upright, on a desk when it is flat
# Of what only the box is known: these have boards or trays inside it, so a thing can stand somewhere in the box. On another one it stands on top, or not at all.
BOARDS = re.compile(r'shelf|shelving|shelves|rack|cooler|fridge|freezer|cabinet|counter|bookcase|display|stand|cart|trolley|desk|table|locker|unit|cupboard|kitchen|crate|basket|'
                    r'cooker|stove|oven|chiller|shlf|_dsp|bin_|sink|bar_|bench|workbench|vending|machine|drawers|gondola|tray|_box|box_|sofa|chair|(?<!homeless_)bed_|dresser|wardrobe|console|stock|pallet|tub|tank|terrarium|cage')
BENCH, BOARD = re.compile(r'workbench'), (0.65, 1.12)      # metres: its box goes up to the pegboard behind it, but things stand on the bench or under it
ON_WALL, TO_WALL = re.compile(r'shelving_single|shelf_loose|shelf_wall|shelf_single'), 0.13         # a board without legs, and how far from the wall it can be
WALL = re.compile(r'wall_partition|concretewall|_wall_\d')
LOW, GAP = 0.12, 0.16                                    # metres: lower things are on the floor; as far can a thing be over what it stands on


def level(triangles):
    """Those that something can stand on."""
    across = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return triangles[np.abs(across[:, 2]) > 0.6 * np.linalg.norm(across, axis=1)]


def floating(items, origin, shapes):
    """[(item, height, gap)] of what has nothing under it. In a cabinet of which only the box is known, things count as standing. A board
    that hangs beside no wall has nothing under it either."""
    shapes.ready({item['model'] for item in items})
    placed = [(item, triangles) for item in items if (triangles := shapes.placed(item, origin)) is not None]
    lows, highs = (np.array([getattr(t, end)(axis=(0, 1)) for _, t in placed]) for end in ('min', 'max'))
    levels, boxed = [level(t) for _, t in placed], np.array([item['model'] in shapes.boxed for item, _ in placed])
    out, gone = [], np.zeros(len(placed), bool)
    walls = np.array([bool(WALL.search(item['model'])) and 'picture' not in item['model'] for item, _ in placed])
    boards = np.array([bool(BOARDS.search(item['model'])) for item, _ in placed])
    benches = np.array([bool(BENCH.search(item['model'])) for item, _ in placed])
    while True:                                          # what stood on what goes, goes too
        found = []
        for k, (item, _) in enumerate(placed):
            if not gone[k] and walls.any() and ON_WALL.search(item['model']) and lows[k][2] >= LOW:
                beside = walls & (lows[:, 0] < highs[k][0] + TO_WALL) & (highs[:, 0] > lows[k][0] - TO_WALL) & (lows[:, 1] < highs[k][1] + TO_WALL) & (highs[:, 1] > lows[k][1] - TO_WALL)
                # Or it is one of the boards of a rack, which holds it from the floor up.
                racks = boards & (lows[:, 2] < LOW) & (lows[:, 0] < highs[k][0]) & (highs[:, 0] > lows[k][0]) & (lows[:, 1] < highs[k][1]) & (highs[:, 1] > lows[k][1])
                if not ((beside | racks) & ~gone & (lows[:, 2] < lows[k][2]) & (highs[:, 2] > highs[k][2])).any():
                    found.append((item, float(lows[k][2]), 9.0))
                    gone[k] = True
                continue
            if gone[k] or lows[k][2] < LOW or SKIP.search(item['model']) or blocks.HANGS.search(item['model']) and not (LIES.search(item['model']) and highs[k][2] - lows[k][2] < 0.1):
                continue
            low, high = lows[k].copy(), highs[k].copy()
            edge = (high - low)[:2] * 0.2
            low[:2] += edge
            high[:2] -= edge
            middle, best = (low + high) / 2, np.inf
            under = ~gone & (lows[:, 0] < high[0]) & (highs[:, 0] > low[0]) & (lows[:, 1] < high[1]) & (highs[:, 1] > low[1]) & (lows[:, 2] < low[2] - 0.004) & (highs[:, 2] > low[2] - GAP)
            under[k] = False
            on_bench = ~benches | (low[2] - lows[:, 2] > BOARD[0]) & (low[2] - lows[:, 2] < BOARD[1]) | (low[2] - lows[:, 2] < 0.5)
            if (under & boxed & boards & on_bench & (highs[:, 2] > low[2] + 0.02) & (lows[:, 2] < low[2] - 0.03) & (lows[:, :2] < middle[:2]).all(axis=1) & (highs[:, :2] > middle[:2]).all(axis=1)).any():
                continue
            for other in np.where(under)[0]:
                if boxed[other] and not boards[other]:   # the lid of a case, not somewhere halfway up it
                    best = min(best, max(0.0, abs(low[2] - highs[other][2]) - 0.04 + GAP) if abs(low[2] - highs[other][2]) > 0.04 else 0.0)
                    continue
                a, b = levels[other].min(axis=1), levels[other].max(axis=1)
                here = (a[:, 0] < high[0]) & (b[:, 0] > low[0]) & (a[:, 1] < high[1]) & (b[:, 1] > low[1]) & (a[:, 2] < low[2] + 0.05)
                if here.any():
                    best = min(best, low[2] - np.minimum(b[here, 2], low[2] + 0.05).max())
            if best > GAP:
                found.append((item, float(low[2]), float(best)))
                gone[k] = True
        if not found:
            return out
        out += found


def settle(interior, shapes):
    """The interior without them. How many went."""
    found = {id(item) for item, *_ in floating(interior['items'], np.array(interior['origin'], dtype=float), shapes)}
    interior['items'] = [item for item in interior['items'] if id(item) not in found]
    return len(found)


def main(copies, tables, release, lists, *names):
    import interior_files

    from . import generate
    look = '--look' in names
    shapes = generate.check.Shapes(generate.game_of(copies, tables, release, lists))
    for name in names:
        if name.startswith('--'):
            continue
        path = Path(__file__).resolve().parents[1] / 'interiors' / (name + '.json')
        interior = json.loads(path.read_text(encoding='utf-8'))
        for item, high, gap in floating(interior['items'], np.array(interior['origin'], dtype=float), shapes):
            at = np.subtract(item['position'], interior['origin'])
            print(f"{name} {item['model']} at {at[0]:.1f} {at[1]:.1f}, {high:.2f} high, {gap:.2f} over the next thing")
        if not look and settle(interior, shapes):
            path.write_text(interior_files.text_of(interior), encoding='utf-8', newline='\n')
    print('looked at', len([name for name in names if not name.startswith('--')]))


if __name__ == '__main__':
    main(*sys.argv[1:])
