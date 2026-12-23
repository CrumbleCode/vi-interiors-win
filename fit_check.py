"""Tell whether an interior fits its building and can be walked, from its meshes. The game is not needed.

usage: fit_check.py MESH_DIR CHECKER        MESH_DIR: what blender/scene_meshes.py wrote. CHECKER: tools/fitcheck.c, compiled: it
does the work, and writes MESH_DIR/spots.json, where pictures are taken

Each storey is walked on its own; stairs or a lift lead from one to the next. Rooms that are not joined are walked each from its own door.
Something is wrong when: the way in is blocked; stairs cannot be used; a part of the floor cannot be reached; the building sticks into the rooms;
furniture stands in a wall; a wall comes through the floor above; an outer door cannot be reached; a window is walled up or furniture stands before most of it.
Things standing in each other are only listed: a cup on a table is right. Look at the pictures for those.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

SWINGS, WALL, SHELL, STAIRS, UPRIGHT, LIFT, LIFT_NUMBER_SHIFT = 1, 2, 4, 8, 16, 32, 8    # what an item is, as tools/fitcheck.c has it
KINDS = ((SWINGS, re.compile(r'(prop|mint)_(?!.*frame).*door_')),                    # an inner door is not in the way: it opens
         (WALL, re.compile(r'wall_partition|concretewall')),
         (SHELL, re.compile(r'wall|floor|ceiling|frame|rug|carpet|door|painting')),
         (STAIRS, re.compile(r'prefab_am_int_stairs_')))                              # climb along their x; origin: middle of the top step
LEANING = 0.1                                            # of a wall's thickness that is upwards: more, and it is a pointed ceiling
SIDES = ('south', 'north', 'west', 'east')
NAME_BYTES = 64

BOX = [('low', '<f8', 3), ('high', '<f8', 3)]
OPENING = np.dtype([('side', '<i4'), ('window', '<i4'), ('between', '<i4'), ('room', '<i4'), ('to', '<i4'), ('unused', '<i4'), *BOX])
ITEM = np.dtype([('model', '<i4'), ('kind', '<i4'), ('name', 'S%d' % NAME_BYTES), ('position', '<f8', 3), ('turn', '<f8', 4), ('size', '<f8', 3)])


def kind_of(item):
    kind = sum(flag for flag, pattern in KINDS if pattern.search(item['model']))
    if 'lift' in item:
        kind |= LIFT | item['lift'] << LIFT_NUMBER_SHIFT
    x, y, z, w = item['rotation']
    return kind | UPRIGHT * (abs(2 * (y * z + w * x)) < LEANING)       # how far up its own y, a wall's thickness, points


def write_input(path, scene, arrays):
    names = sorted({item['model'] for item in scene['items']})
    openings = np.array([(SIDES.index(o['side']), o.get('window', False), o.get('between', False), o.get('room', 0), o.get('to', 0), 0, o['low'], o['high'])
                         for o in scene['openings']], OPENING)
    items = np.array([(names.index(i['model']), kind_of(i), i['model'].encode()[:NAME_BYTES - 1], i['position'], i['rotation'], i['size'])
                      for i in scene['items']], ITEM)
    building = arrays['building_points'][arrays['building_triangles']] if scene['building'] else np.zeros((0, 3, 3))
    with open(path, 'wb') as out:
        grounds = np.array([[*ground['low'], *ground['high']] for ground in scene.get('grounds', [])], '<f8')
        np.array([len(scene['rooms']), len(openings), len(building), len(names), len(items), len(grounds)], '<i4').tofile(out)
        np.array([[*room['low'], *room['high']] for room in scene['rooms']], '<f8').tofile(out)
        openings.tofile(out)
        building.astype('<f4').tofile(out)
        for name in names:
            triangles = arrays[name + '_points'][arrays[name + '_triangles']]
            np.array([len(triangles)], '<i4').tofile(out)
            triangles.astype('<f4').tofile(out)
        items.tofile(out)
        grounds.tofile(out)


def main(folder, checker):
    with open(os.path.join(folder, 'scene.json')) as f:
        scene = json.load(f)
    path = os.path.join(folder, 'fitcheck.input')
    write_input(path, scene, np.load(os.path.join(folder, 'meshes.npz')))
    sys.stdout.flush()
    status = subprocess.run([checker, path, os.path.join(folder, 'spots.json')]).returncode
    os.remove(path)
    return status


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
