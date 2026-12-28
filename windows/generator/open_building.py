#!/usr/bin/env python3
"""Writes what the mod needs to open a building for an interior, from copies of the game's files: as upstream's loader_data.py, that reads the archives.

usage, from the repo's folder: python -m windows.generator.open_building COPIES TABLES RELEASE LISTS ID LAYOUT.json OUT.json
When copies are missing it writes which, for `build.py --copies`, to OUT.missing.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

from windows.generator import generate                   # puts the tools on the path
import build_room_pack as room_pack
from windows.generator import compiled_here  # noqa: F401  its programs
import loader_data
from windows.generator import doors
from pres_decode import ParsedResource

MAP_STORE = 0x49


def files_with_occluders(game, missing):
    def found(_, low, high):
        out = []
        with open(loader_data.OCCLUDER_FILES) as lines:
            for line in lines:
                _, table_at, name, _, _, *box = line.split('\t')
                box = np.array(box, dtype=float).reshape(2, 3)
                if (box[0] > high + loader_data.LIST_STEP).any() or (box[1] < low - loader_data.LIST_STEP).any():
                    continue
                if int(table_at, 16) == loader_data.GROUND_TABLE:
                    continue                             # the ground's have other names in the game; a home's floor is above it
                key = bytes.fromhex(name), '73'
                if key not in game.files:
                    missing.append((MAP_STORE, name))
                    continue
                content = game.content(*key)
                out.append((name, content, ParsedResource(content, system_size=game.sizes[key]).blocks, False))
        return out
    return found


BEYOND_GLASS = 0.05                                      # metres


def to_the_glass(layout):
    """The layout with its rooms as wide as to the building's own doors and windows. What hides things can lie between those and our walls, all round the
    rooms and without touching one: then who is inside sees all, and who looks in from outside sees through the house."""
    rooms = [{**room, 'low': list(room['low']), 'high': list(room['high'])} for room in layout['rooms']]
    for opening in layout['openings']:
        room = rooms[opening.get('room', 0)]
        axis, end, way = {'west': (0, 'low', -1), 'east': (0, 'high', 1), 'south': (1, 'low', -1), 'north': (1, 'high', 1)}[opening['side']]
        if 'to' not in opening:
            room[end][axis] = way * max(way * room[end][axis], way * opening['low'][axis] + BEYOND_GLASS)
    return {**layout, 'rooms': rooms}


SHAPES, BOXES = loader_data.occluder_shapes, loader_data.occluder_boxes
loader_data.occluder_shapes = lambda layout, *file: SHAPES(to_the_glass(layout), *file)
loader_data.occluder_boxes = lambda layout, *file: BOXES(to_the_glass(layout), *file)



class Open(list):
    """Of a doorway with nothing solid in it: no panels to move, and that is no mistake."""

    def __bool__(self):
        return True


PANELS = loader_data.collision_panels


def panels_if_any(*about):
    found = PANELS(*about)
    if not found:
        print('NOTHING SOLID in the doorways: walk in to be sure')
    return found or Open()


loader_data.collision_panels = panels_if_any


def main(copies, tables, release, lists, name, layout_path, out):
    game, missing = generate.game_of(copies, tables, release, lists), []
    collisions = generate.Collisions(game)
    everything = {}

    def collision_files(_, layout, archive):
        boxes = [*layout['doorways'], *room_pack.spaces(layout)]
        whole = {'low': np.min([box['low'] for box in boxes], axis=0), 'high': np.max([box['high'] for box in boxes], axis=0)}
        for key, resource in collisions.reaching(*loader_data.world_box(layout, whole)):
            everything[key.hex()] = resource
            yield key.hex(), resource

    doors.doorway_panels.out_of_rooms = doors.out_of_rooms
    loader_data.collision_files, loader_data.files_with_occluders = collision_files, files_with_occluders(game, missing)
    layout = room_pack.read_room_layout(layout_path)
    data = loader_data.loader_data(None, 'int_' + name, layout, game.members_path)
    if missing:
        Path(out).with_suffix('.missing').write_text(''.join('%02x 00000000 %016x m%s\n' % (store, struct.unpack('<Q', bytes.fromhex(key))[0], key) for store, key in dict.fromkeys(missing)),
                                                     newline='\n')
        return '%d map files with occluders to copy first' % len(set(missing))
    def reaching(_, box):
        return [(key.hex(), resource) for key, resource in collisions.reaching(*loader_data.world_box(layout, box))]

    again = []
    shut, outside = doors.clear(layout, data, reaching, again), doors.outside(layout, reaching)
    solid = [(box['low'], box['high']) for room in layout['rooms'] for box in room.get('floors', ())]
    if lost := [box for box in again if not any(np.allclose((box['low'], box['high']), one, atol=0.02) for one in solid)]:
        raise ValueError('%d pieces of wall go away and are not in the layout again: make it once more' % len(lost))
    high = [(number, z) for number, z in enumerate(outside) if z is not None and z < -doors.DROP]
    if high:
        raise ValueError('too high above what is outside: %s' % ', '.join('door %d (%.2f m)' % (number, -z) for number, z in high))
    if shut:
        raise ValueError('something stays in the way in door %s' % ', '.join('%d (%d pieces)' % one for one in shut))
    Path(out).write_text(json.dumps(data, separators=(',', ':')))
    made = data['building']
    bare = [str(number) for number, z in enumerate(outside) if z is None]
    return '%d collision files, %d corners moved, %d occluders, %d occluder boxes%s' % (
        len({p['file'] for p in made['panels']}), sum(len(p['corners']) for p in made['panels']), len(made['occluders']), len(made['occluder_boxes']),
        ', MEASURE THE GROUND at door ' + ' '.join(bare) if bare else '')


if __name__ == '__main__':
    if len(sys.argv) != 8:
        sys.exit(__doc__)
    print(main(*sys.argv[1:]))
