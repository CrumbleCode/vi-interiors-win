"""Take pictures of an interior without the game: a plan of each storey from above, and views from where a person can stand. Colours tell
things apart; they are not the game's.

usage: blender -b -P pictures.py -- MESH_DIR OUT_DIR       MESH_DIR: from scene_meshes.py and fit_check.py
"""
import json
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_scene

PLAN_SIZE, VIEW_SIZE = 1400, (1280, 720)                 # pixels
BELOW_CEILING, PLAN_EDGE, FLOOR_THICK = 0.3, 0.6, 0.25   # metres
LENS, DOWN = 16, -0.2                                    # millimetres; how far a view looks down


def camera(scene):
    made = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    scene.collection.objects.link(made)
    scene.camera = made
    return made


def take(scene, path, size):
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def room_of(mesh_dir):
    with open(os.path.join(mesh_dir, 'scene.json')) as f:
        rooms = json.load(f)['rooms']
    low, high = ([pick(room[end][k] for room in rooms) for k in range(3)] for end, pick in (('low', min), ('high', max)))
    high[2] = min(room['high'][2] for room in rooms)     # the plan is taken from under the lowest ceiling
    return Vector(low), Vector(high)


def main(mesh_dir, out_dir):
    make_scene.fill(mesh_dir, [])
    scene, eye = bpy.context.scene, camera(bpy.context.scene)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.color_type, scene.display.shading.show_cavity = 'RANDOM', True
    for guide in ('Rooms', 'Openings', 'Space (guide)'):
        bpy.data.collections[guide].hide_render = True
    low, high = room_of(mesh_dir)

    building = bpy.data.collections['Building (guide)']
    building.hide_render = True
    eye.data.type, eye.data.ortho_scale = 'ORTHO', max(high.x - low.x, high.y - low.y) + 2 * PLAN_EDGE
    eye.data.clip_start = 0.001
    with open(os.path.join(mesh_dir, 'spots.json')) as f:
        found = json.load(f)
    for number, level in enumerate(found['levels']):
        under = found['levels'][number + 1] - FLOOR_THICK if number + 1 < len(found['levels']) else high.z
        eye.location = ((low.x + high.x) / 2, (low.y + high.y) / 2, under - BELOW_CEILING)
        eye.data.clip_end = under - BELOW_CEILING - level + FLOOR_THICK
        take(scene, os.path.join(out_dir, 'plan%s.png' % (number or '')), (PLAN_SIZE, PLAN_SIZE))

    building.hide_render = False
    eye.data.type, eye.data.lens, eye.data.clip_start, eye.data.clip_end = 'PERSP', LENS, 0.05, 200
    for number, (where, way) in enumerate(found['spots'], 1):
        eye.location, eye.rotation_euler = where, Vector((*way, DOWN)).to_track_quat('-Z', 'Y').to_euler()
        take(scene, os.path.join(out_dir, 'view%d.png' % number), VIEW_SIZE)


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:])
