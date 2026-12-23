"""Write the meshes and places of a layout for blender/make_scene.py: the hollow building, and everything in the layout.

All in the interior's own coordinates: metres from its origin, its floor at 0, not turned by the heading.

usage: scene_meshes.py NEW LAYOUT.json MEMBERS.tsv PACK_DIR OUT_DIR
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np

import build_layout_pack as layout_pack
import build_room_pack as room_pack
import building_cut
import rpf9_fs
import rpf9_model
from rpf9_namehash import name_hash
from test_layout_pack import read_archive

MODEL_VERSIONS = ('2', '3')                 # plain and breakable


def mesh_of(data, system_size, version):
    """(points, triangles) of the most detailed level of a model's first drawable."""
    resource = rpf9_model.Resource(data, system_size)
    _, drawable = next(iter(rpf9_model.resource_drawables(resource, int(version))))
    meshes = rpf9_model.drawable_meshes(resource, drawable)
    best = min(lod for lod, _, _, _ in meshes)
    points, triangles, count = [], [], 0
    for lod, _, _, mesh in meshes:
        if lod != best:
            continue
        points.append(np.asarray(mesh.positions)[:, :3])
        triangles.append(np.asarray(mesh.triangles) + count)
        count += len(mesh.positions)
    triangles = np.concatenate(triangles)
    flat = (triangles[:, 0] == triangles[:, 1]) | (triangles[:, 1] == triangles[:, 2]) | (triangles[:, 0] == triangles[:, 2])
    return np.concatenate(points), triangles[~flat]


def stock_paths(members_path, names):
    """{name: (path, version)}"""
    found = {}
    with open(members_path) as members:
        for line in members:
            name, version, path = line.rstrip('\n').split('\t')
            if name in names and version in MODEL_VERSIONS:
                found.setdefault(name, (path, version))
    if names - set(found):
        raise ValueError('no model file for %s' % ', '.join(sorted(names - set(found))))
    return found


def building_mesh(new, layout, pack_dir):
    """The hollow building the pack has, round the interior."""
    name = room_pack.cutout_name(new)
    content, system_size, _ = read_archive(pack_dir, name + '.rpf')[2][name_hash(name)]
    points, triangles = mesh_of(content, system_size, '2')
    around = room_pack.in_layout(layout, building_cut.placed(layout['cutout'], points)) - layout['origin']
    return {'building_points': around, 'building_triangles': triangles}


def main(new, layout_path, members_path, pack_dir, out_dir):
    layout, browser = room_pack.read_room_layout(layout_path), rpf9_fs.Browser()
    origin = np.array(layout['origin'])
    os.makedirs(out_dir, exist_ok=True)
    arrays = building_mesh(new, layout, pack_dir) if 'cutout' in layout else {}

    for model, (path, version) in stock_paths(members_path, {item['model'] for item in layout['items']}).items():
        node = browser.resolve(path)
        arrays[model + '_points'], arrays[model + '_triangles'] = mesh_of(node.archive.read(node.entry), node.entry.system_size, version)
    np.savez_compressed(os.path.join(out_dir, 'meshes.npz'), **arrays)

    def place(point):
        return (np.array(point) - origin).round(4).tolist()

    scene = {'new': new, 'building': layout['cutout']['model'] if 'cutout' in layout else None,
             'items': [{'model': i['model'], 'position': place(i['position']), 'rotation': i['rotation'], 'door': bool(i.get('door')),
                        **({'lift': i['lift']} if 'lift' in i else {}),
                        'size': i['stretch'] if i['stretch'] != layout_pack.NO_STRETCH else [i['scale'][0], i['scale'][0], i['scale'][1]]}
                       for i in layout['items']],
             # One of several boxes counts as its room by the first of them; the others follow after all rooms.
             'rooms': [{end: place(box[end]) for end in ('low', 'high')} for box in [
                 *(room_pack.boxes_of(room)[0] for room in layout['rooms']), *(box for room in layout['rooms'] for box in room_pack.boxes_of(room)[1:])]],
             'grounds': [{end: place(box[end]) for end in ('low', 'high')} for room in layout['rooms'] for box in room.get('floors', ())],
             'openings': [{'side': o['side'], 'window': o.get('window', False), 'between': 'to' in o, 'room': o['room'], 'to': o.get('to', 0), **{end: place(o[end]) for end in ('low', 'high')}} for o in layout['openings'] if not o.get('glass')]}      # what is clear is seen through
    with open(os.path.join(out_dir, 'scene.json'), 'w') as out:
        json.dump(scene, out, indent=1)


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    main(*sys.argv[1:6])
