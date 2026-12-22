"""Build the Blender file of a building to furnish, from what scene_meshes.py wrote.

usage: blender -b -P make_scene.py -- MESH_DIR SPACE.json OUT.blend
       SPACE.json: [{"name", "low", "high"}], boxes known to be empty inside the building

Collections: Building and Space are guides and never exported. Rooms, Openings and Items are read by export_layout.py.
An item is any object in Items with a "model" property; give it another place, turn or size, or duplicate it.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion

ITEM_COLOURS = {'wall': (0.85, 0.82, 0.75, 1), 'concretewall': (0.55, 0.55, 0.55, 1), 'door': (0.45, 0.28, 0.15, 1)}
OTHER_COLOUR = (0.35, 0.55, 0.75, 1)
BUILDING_COLOUR, SPACE_COLOUR = (0.8, 0.72, 0.6, 1), (0.2, 0.8, 0.3, 0.15)
ROOM_COLOUR, OPENING_COLOUR = (0.2, 0.5, 1, 1), (1, 0.4, 0.1, 1)


def collection(name):
    made = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(made)
    return made


def mesh(name, points, triangles):
    made = bpy.data.meshes.new(name)
    made.from_pydata(points.tolist(), [], triangles.tolist())
    made.update()
    return made


def add(where, name, data, colour):
    made = bpy.data.objects.new(name, data)
    made.color = colour
    where.objects.link(made)
    return made


def box(where, name, low, high, colour):
    """A cube of size 1 stretched to the box, so that its place and size read off as such."""
    corners = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    data = bpy.data.meshes.new(name)
    data.from_pydata(corners.tolist(), [], faces)
    made = add(where, name, data, colour)
    made.location = (np.array(low) + high) / 2
    made.scale = np.array(high) - low
    made.display_type = 'WIRE'
    return made


def fill(mesh_dir, spaces):
    """Put the interior and the building round it into an empty file."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, arrays = json.load(open(os.path.join(mesh_dir, 'scene.json'))), np.load(os.path.join(mesh_dir, 'meshes.npz'))
    settings = bpy.context.scene
    settings.unit_settings.system, settings.unit_settings.scale_length = 'METRIC', 1.0
    settings['interior'] = scene['new']

    guide = collection('Building (guide)')
    if scene['building']:
        shape = mesh(scene['building'], arrays['building_points'], arrays['building_triangles'])
        add(guide, scene['building'], shape, BUILDING_COLOUR).hide_select = True
    space = collection('Space (guide)')
    for part in spaces:
        box(space, part['name'], part['low'], part['high'], SPACE_COLOUR).hide_select = True
    rooms, openings, items = collection('Rooms'), collection('Openings'), collection('Items')
    for i, room in enumerate(scene['rooms']):
        box(rooms, 'room%d' % (i + 1), room['low'], room['high'], ROOM_COLOUR)
    for i, opening in enumerate(scene['openings']):
        box(openings, 'opening%d' % (i + 1), opening['low'], opening['high'], OPENING_COLOUR)

    meshes = {}
    for item in scene['items']:
        model = item['model']
        if model not in meshes:
            meshes[model] = mesh(model, arrays[model + '_points'], arrays[model + '_triangles'])
        colour = next((c for word, c in ITEM_COLOURS.items() if word in model), OTHER_COLOUR)
        made = add(items, model, meshes[model], colour)
        x, y, z, w = item['rotation']
        made.rotation_mode = 'QUATERNION'
        made.location, made.rotation_quaternion, made.scale = item['position'], Quaternion((w, x, y, z)), item['size']
        made['model'], made['door'] = model, item['door']


def main(mesh_dir, space_path, out):
    fill(mesh_dir, json.load(open(space_path)))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces[0].shading.color_type = 'OBJECT'
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


if __name__ == '__main__':
    main(*sys.argv[sys.argv.index('--') + 1:])
