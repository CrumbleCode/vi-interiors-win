"""Write the layout of a furnished building from its Blender file, for build_room_pack.py.

usage: blender -b FILE.blend -P export_layout.py -- BASE.json OUT.json
       BASE.json: the layout the file was made from; the place, heading, cutout and doorway come from it
"""
import json
import sys

import bpy
from mathutils import Vector

PLACES, UNIT = 4, 1e-4                     # decimals of a metre; what counts as a size of 1


def world(origin, point):
    return [round(o + v, PLACES) for o, v in zip(origin, point)]


def box_of(origin, made):
    corners = [made.matrix_world @ Vector(corner) for corner in made.bound_box]
    return {end: world(origin, [pick(c[k] for c in corners) for k in range(3)]) for end, pick in (('low', min), ('high', max))}


def item_of(origin, made):
    place, turn, size = made.matrix_world.decompose()
    item = {'model': made['model'], 'position': world(origin, place), 'rotation': [round(v, 8) for v in (turn.x, turn.y, turn.z, turn.w)]}
    if max(abs(v - 1) for v in size) > UNIT:
        item['stretch'] = [round(v, 5) for v in size]
    if made.get('door'):
        item.update(outside=True, door=True)
    return item


def main(base_path, out_path):
    with open(base_path) as base:
        layout = json.load(base)
    origin, held = layout['origin'], bpy.data.collections
    unnamed = [made.name for made in held['Items'].objects if 'model' not in made]
    if unnamed:
        raise ValueError('no "model" property on: %s' % ', '.join(unnamed))
    layout['rooms'] = [box_of(origin, made) for made in held['Rooms'].objects]
    if len(held['Openings'].objects) != len(layout['openings']):
        raise ValueError('the file needs the %d opening(s) of its layout' % len(layout['openings']))
    layout['openings'] = [{**old, **box_of(origin, made)} for old, made in zip(layout['openings'], held['Openings'].objects)]
    layout['items'] = [item_of(origin, made) for made in held['Items'].objects]
    with open(out_path, 'w') as out:
        json.dump(layout, out, indent=1)
    print('%d rooms, %d items' % (len(layout['rooms']), len(layout['items'])))


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:])
