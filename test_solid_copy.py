"""Checks of solid_copy on a stock wall panel, a 6 m wide composite of 14 boxes. usage: test_solid_copy.py"""
import struct

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import rpf9_bounds
import rpf9_fs
import rpf9_model
import solid_copy
from test_interior_pack import check, MILLIMETRE

FRAME, FRAME_STRETCH = 'levels/levels/americas/props/interiors/modular_doorframes/mint_doorframe_2m6_01a', (1.4, 20, 1)          # its dirt is 39 mm off it, seen from afar
PANEL = 'levels/levels/americas/props/building/am_walls/prefab_am_wall_partition_04a'
SAME_SIZE, STRETCH = (1, 1, 1), (1.5, 1, 2)
CEILING_STRETCH = (1.342, 1, 3.854)                                         # of the first ceiling that vanished in the game
FIRST_TRIANGLE_AT = 6                                                       # in a meshlet
STOCK_SPHERE_ERROR = solid_copy.MIDDLE_STEP                                 # metres: the game rounds the middles
ROUNDING = 0.02                                                             # metres: half a step of a stretched vertex
RELATIVE_ERROR = 2e-3          # the stock tools rounded some of the values this recomputes


def mesh_box(data, system_size):
    meshes = [mesh for _, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(data, system_size))]
    points = np.concatenate([mesh.positions for mesh in meshes])
    return np.array([points.min(axis=0), points.max(axis=0)])


def collision_corners(data, system_size):
    """(boxes, 8, 3) corners of the collision boxes, in the model."""
    resource = rpf9_model.Resource(data, system_size)
    corners = []
    for box, transform in rpf9_bounds.read_bound(resource, resource.deref(solid_copy.COLLISION_AT)).children:
        ends = np.array([box.box_min, box.box_max])
        points = np.array([[ends[i, 0], ends[j, 1], ends[k, 2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
        corners.append(points @ transform[:3, :3] + transform[3, :3])
    return np.array(corners)


def farthest_outside(data, system_size):
    """Metres the worst corner of a meshlet is outside that meshlet's sphere."""
    resource, worst = rpf9_model.Resource(data, system_size), -np.inf
    for _, model in rpf9_model.lod_models(resource):
        for geometry in resource.array(model + solid_copy.MODEL_GEOMETRIES_AT):
            mesh, meshlets = rpf9_model.geometry_mesh(resource, geometry), solid_copy.meshlets_of(resource, geometry)
            starts = [struct.unpack_from('<H', data, at + FIRST_TRIANGLE_AT)[0] for at in meshlets] + [len(mesh.triangles)]
            for at, first, last in zip(meshlets, starts, starts[1:]):
                middle, radius = solid_copy.meshlet_sphere(data, at)
                corners = np.asarray(mesh.positions)[np.asarray(mesh.triangles)[first:last]].reshape(-1, 3)
                worst = max(worst, np.linalg.norm(corners - middle, axis=1).max() - radius)
    return worst


def differing_words(a, b):
    """Offsets of the 32-bit words that differ by more than rounding."""
    found = []
    for at in range(0, len(a), 4):
        if a[at:at + 4] == b[at:at + 4]:
            continue
        x, y = struct.unpack_from('<f', a, at)[0], struct.unpack_from('<f', b, at)[0]
        if not abs(x - y) <= max(RELATIVE_ERROR * abs(x), MILLIMETRE):
            found.append((hex(at), x, y))
    return found


def main():
    node = rpf9_fs.Browser().resolve(PANEL)
    stock, system_size = node.archive.read(node.entry), node.entry.system_size
    same = solid_copy.stretched(stock, system_size, SAME_SIZE)
    wrong = differing_words(stock, same)
    ok = check("at its own size, every value comes out as the game's own", not wrong, wrong[:6])

    made = solid_copy.stretched(stock, system_size, STRETCH)
    ok &= check('the file keeps its length', len(made) == len(stock))
    ok &= check('the mesh has the new size', np.allclose(mesh_box(made, system_size), mesh_box(stock, system_size) * STRETCH,
                                                        atol=MILLIMETRE), mesh_box(made, system_size).round(3).tolist())
    ok &= check('every collision box has the new size and place',
                np.allclose(np.sort(collision_corners(made, system_size), axis=1),
                            np.sort(collision_corners(stock, system_size) * STRETCH, axis=1), atol=2 * MILLIMETRE))
    outside = farthest_outside(stock, system_size)
    ok &= check("the game's own meshlet spheres hold their triangles", outside < STOCK_SPHERE_ERROR, '%.3f metres outside' % outside)
    for stretch in (STRETCH, CEILING_STRETCH):
        outside = farthest_outside(solid_copy.stretched(stock, system_size, stretch), system_size)
        ok &= check('and so do ours, stretched %s' % (stretch,), outside <= 0, '%.3f metres outside' % outside)
    node = rpf9_fs.Browser().resolve(FRAME)
    frame, frame_size = node.archive.read(node.entry), node.entry.system_size
    made_frame, listed = solid_copy.stretched(frame, frame_size, FRAME_STRETCH), np.array(struct.unpack_from('<8f', frame, solid_copy.DRAWABLE_BOX_AT)).reshape(2, 4)[:, :3]
    lifted, lifted_made = np.abs(mesh_box(frame, frame_size) - listed), np.abs(mesh_box(made_frame, frame_size) - listed * FRAME_STRETCH)
    ok &= check('what is lifted off a frame stays as far off it', (lifted_made < lifted + ROUNDING).all(), '%.0f mm, now %.0f mm' % (1000 * lifted.max(), 1000 * lifted_made.max()))
    outside = farthest_outside(made_frame, frame_size)
    ok &= check('and its meshlets too are in their spheres', outside <= 0, '%.3f metres outside' % outside)
    boxes = collision_corners(made, system_size)
    resource = rpf9_model.Resource(made, system_size)
    tree = resource.deref(resource.deref(solid_copy.COLLISION_AT) + solid_copy.TREE_AT)
    low, high = (np.array(struct.unpack_from('<3f', made, tree + at)) for at in (solid_copy.TREE_MIN, solid_copy.TREE_MAX))
    steps, step = (np.array(struct.unpack_from('<3f', made, tree + at))
                   for at in (solid_copy.TREE_STEPS_PER_METRE, solid_copy.TREE_STEP))
    ok &= check('the collision search tree covers the boxes', (boxes >= low - 5 * MILLIMETRE).all()
                and (boxes <= high + 5 * MILLIMETRE).all(), [low.round(3).tolist(), high.round(3).tolist()])
    ok &= check('and its two step sizes still agree', np.allclose(steps * step, 1, atol=1e-3))
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
