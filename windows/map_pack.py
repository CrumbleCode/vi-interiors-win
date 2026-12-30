"""Makes the pack that has our buildings darker on the game's map, and its recipe.

The ordinary buildings of the map are one drawing per square of 1024 m. This finds the pieces of it that stand on the rooms of each of our interiors
and gives each building a drawing of its own with the same corners (map_shapes.py), which the mod adds to those that the game draws darker. The
corners are the game's: the recipe names the squares, and the mod copies them from the player's own game.

usage: map_pack.py SQUARES TABLE OUT LAYOUT.json...
       SQUARES: a folder with the drawings of the squares, NAME.zdd, as `vicerpf extract levels.rpf/e35bbde809a4d16a.rpf -p *.zdd` writes them;
       TABLE: that archive's table (`vicerpf toc`); OUT: gets pack/vi_map, sources/ and vi_map.recipe
Needs OpenVI: set OPENVI.
"""
import collections
import json
import math
import os
import shutil
import struct
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for name in ('RPF9_GAME', 'RPF9_EXE', 'RPF9_KEYBANK', 'RPF9_CRYPT_CFG', 'VI_MAPDUMP'):
    os.environ.setdefault(name, str(HERE))               # the tools want them set; nothing here uses them
sys.path[:0] = [str(HERE), str(HERE.parent)]
import map_shapes  # noqa: E402
import recipe  # noqa: E402

recipe.toolset()
import build_interior_pack as pack  # noqa: E402
import rpf9_model  # noqa: E402
from rpf9_namehash import name_hash  # noqa: E402
from rpf9_toc import Table  # noqa: E402

NAME, STORE = 'vi_map', 4                                # drawable dictionaries
BUILDINGS, DARK = np.array([0, 5, 0, 0]) / 255, np.array([20, 5, 0, 20]) / 255      # the second colour of the buildings; roads, ground and water have others
WELD = 0.02                                              # metres: corners this near are one
SPACING = 0.5                                            # metres between the points that are looked at under a building
STANDS_ON, IS_UNDER, PART_OF = 0.45, 0.45, 0.1           # a piece is the building's when so much of it is over the rooms, or so much of the rooms under it
KEYS = (16, 8, 4)                                       # the recipe copies single corners (8 bytes) and normals (4) too, so that these stay the game's
GROUND = 2500                                            # square metres: a piece this large and far larger than the rooms is no building
SYSTEM_START, SYSTEM_BASE = 0x40000, 0x50000000

Building = collections.namedtuple('Building', 'name points low high')
Piece = collections.namedtuple('Piece', 'building square drawing geometry triangles area over')


def resource(path):
    """The file as OpenVI reads it. The size of its first part is not in it: that is a little past the last thing that something points to."""
    data = path.read_bytes()
    words = np.frombuffer(data[:min(len(data), SYSTEM_START) & ~7], '<u8')
    last = int((words[(words >= SYSTEM_BASE) & (words < SYSTEM_BASE + min(len(data), 0x200000))] - np.uint64(SYSTEM_BASE)).max())
    for size in range(last + 15 & ~15, last + 0x3000, 0x10):
        out = rpf9_model.Resource(data, size)
        try:
            drawings = rpf9_model.resource_drawables(out, STORE)
            for _, at in drawings[:2]:
                rpf9_model.drawable_meshes(out, at)
            return out, dict(drawings)
        except (ValueError, struct.error, IndexError, KeyError):
            continue
    raise ValueError('%s is not understood' % path.name)


def building(path):
    layout = json.loads(Path(path).read_text(encoding='utf-8'))
    boxes = [box for room in layout['rooms'] for box in (room.get('boxes') or [room])]
    origin, angle = np.array(layout['origin'][:2]), math.radians(layout.get('heading', 0))
    turn = np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])
    flat = np.array([[*box['low'][:2], *box['high'][:2]] for box in boxes])
    low, high = flat[:, :2].min(0), flat[:, 2:].max(0)
    x, y = np.meshgrid(np.arange(low[0] + SPACING / 2, high[0], SPACING), np.arange(low[1] + SPACING / 2, high[1], SPACING))
    points = np.c_[x.ravel(), y.ravel()]
    points = points[np.any([(points >= box[:2]).all(1) & (points <= box[2:]).all(1) for box in flat], axis=0)]
    world = (points - origin) @ turn + origin
    return Building(Path(path).stem, world, world.min(0), world.max(0))


def joined(count, triangles):
    """For each corner the lowest one that it hangs together with."""
    label = np.arange(count)
    while True:
        least, new = label[triangles].min(1), label.copy()
        for corner in range(3):
            np.minimum.at(new, triangles[:, corner], least)
        while (new[new] != new).any():
            new = new[new]
        if (new == label).all():
            return label
        label = new


def covered(points, triangles):
    """Which points lie under the triangles, seen from above."""
    out = np.zeros(len(points), bool)
    for a, b, c in triangles:
        twice = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(twice) < 1e-4:
            continue
        p, q = points[:, 0] - a[0], points[:, 1] - a[1]
        u, v = (p * (c[1] - a[1]) - q * (c[0] - a[0])) / twice, ((b[0] - a[0]) * q - (b[1] - a[1]) * p) / twice
        out |= (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    return out


def of_colour(mesh, colour):
    """Its triangles whose corners all have this second colour."""
    triangles, found = np.asarray(mesh.triangles), mesh.streams.get('colour1')
    if found is None:
        return triangles[:0]
    return triangles[np.isclose(np.asarray(found), colour, atol=0.003).all(1)[triangles].all(1)]


def pieces(job):
    """What of one square is over the rooms of which building; and the names of those that are dark in the game already."""
    path, buildings = job
    try:
        square, drawings = resource(path)
    except ValueError:
        return []
    out = []
    for drawing, at in drawings.items():
        for _, _, number, mesh in rpf9_model.drawable_meshes(square, at):
            corners, triangles, dark = np.asarray(mesh.positions), of_colour(mesh, BUILDINGS), of_colour(mesh, DARK)
            if not len(triangles) and not len(dark):
                continue
            low, high = corners[:, :2].min(0), corners[:, :2].max(0)
            near = [one for one in buildings if (one.low < high).all() and (one.high > low).all()]
            if not near:
                continue
            out += [one.name for one in near if covered(one.points, corners[dark][:, :, :2]).mean() > IS_UNDER]
            if not len(triangles):
                continue
            welded = np.unique(np.round(corners / WELD).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
            piece = joined(welded.max() + 1, welded[triangles])[welded[triangles[:, 0]]]
            flat = corners[triangles][:, :, :2]
            a, b = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
            area = np.maximum(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], 0) / 2                          # of what faces up
            for one in near:
                touches = (flat.min(1) < one.high).all(1) & (flat.max(1) > one.low).all(1)
                for which in np.unique(piece[touches]):
                    mine = piece == which
                    over = covered(one.points, flat[mine & touches])
                    if over.any():
                        out.append(Piece(one.name, path.stem, drawing, number, triangles[mine], float(area[mine].sum()), over))
    return out


def chosen(found):
    """{building: its pieces}"""
    out = {}
    for name, all_of_it in found.items():
        rooms = len(all_of_it[0].over) * SPACING ** 2
        real = [one for one in all_of_it if not (one.area > GROUND and one.area > 6 * rooms)]
        over = {id(one): one.over.sum() * SPACING ** 2 for one in real}
        main = [one for one in real if over[id(one)] > STANDS_ON * one.area or over[id(one)] > IS_UNDER * rooms]
        if main:
            largest = max(one.area for one in main)
            taken = {id(one) for one in main}
            out[name] = main + [one for one in real if id(one) not in taken and over[id(one)] > PART_OF * one.area and one.area < 0.6 * largest]
    return out


def shapes(name, parts, squares):
    """{name: Shape}, with _2 and so on after it for pieces of other drawings."""
    groups, out = {}, {}
    for part in parts:
        groups.setdefault((part.square, part.drawing, part.geometry), []).append(part.triangles)
    for number, ((square, drawing, geometry), triangles) in enumerate(groups.items(), 1):
        file, drawings = squares(square)
        model = next(model for _, model, at, _ in rpf9_model.drawable_meshes(file, drawings[drawing]) if at == geometry)
        vertices = file.deref(file.array(model + 8)[geometry] + 8)
        form, data = file.deref(vertices + 0x40), file.deref(vertices + 0x18)
        places, normals = (data + file.u32(form + 4 * slot) for slot in (rpf9_model.POSITION_SLOT, rpf9_model.NORMAL_SLOT))
        used, local = np.unique(np.concatenate(triangles), return_inverse=True)
        origin, step = struct.unpack_from('<3f', file.data, data + 0x60), struct.unpack_from('<3f', file.data, data + 0x70)
        out[name + ('_%d' % number if number > 1 else '')] = map_shapes.Shape(
            b''.join(file.data[places + 8 * i:places + 8 * i + 8] for i in used), b''.join(file.data[normals + 4 * i:normals + 4 * i + 4] for i in used),
            local.reshape(-1, 3), origin, step, file.u32(data + 0x6C))
    return out


def write_pack(table_path, data, system_size, out):
    table = Table(Path(table_path).read_bytes())
    column = pack.column_index(table, pack.NAME_COLUMN)
    row = next(row for row in range(table.header.rows) if table.value(row, column) is not None and pack.list_bytes(table, row, 3) == bytes(16))
    made = pack.member(table, row, NAME, data, system_size, [(bytes(table.value(row, column)), name_hash(NAME))])
    values, place = list(made.values), pack.column_index(table, pack.LOCATION_RESOURCE)
    second = len(data) - system_size | struct.unpack_from('<I', values[place], 4)[0] & 0xF
    values[place] = values[place][:4] + struct.pack('<I', second) + values[place][8:]
    pack.write_pack(NAME, {NAME + '.rpf': pack.archive(table, [made._replace(values=values)])}, str(out))


def main(squares, table, out, layouts):
    squares, out = Path(squares), Path(out)
    shutil.rmtree(out / 'pack', ignore_errors=True)
    buildings, found, dark = [building(path) for path in layouts], {}, set()
    with ProcessPoolExecutor(5) as pool:
        for some in pool.map(pieces, [(path, buildings) for path in sorted(squares.glob('*.zdd'))], chunksize=8):
            for one in some:
                if isinstance(one, str):
                    dark.add(one)
                    continue
                found.setdefault(one.building, []).append(one)
    parts, files, made = chosen(found), {}, {}

    def read(square):
        return files.setdefault(square, None) or files.__setitem__(square, resource(squares / (square + '.zdd'))) or files[square]

    absent = []
    for path in sorted(layouts, key=lambda path: Path(path).stem):
        name = Path(path).stem
        if name in dark:
            continue
        if name in parts:
            made.update(shapes(name, parts[name], read))
        else:                                            # the game's map does not have it
            absent.append(name)
            made[name] = map_shapes.shape(json.loads(Path(path).read_text(encoding='utf-8')))
    data, system_size = map_shapes.dictionary(made)
    write_pack(table, data, system_size, out)
    sources = [(square, STORE, 0, int(square, 16), files[square][0].data) for square in sorted(files)]
    text, used = recipe.recipe(out / 'pack' / NAME, None, sources, recipe.toolset(), KEYS)
    (out / (NAME + '.recipe')).write_bytes(text)
    print('%d of %d buildings on the map, from %d squares; %d bytes, the recipe %d (%08x)' % (len(parts.keys() - dark), len(buildings), len(used), len(data), len(text), zlib.crc32(text)))
    print('dark in the game already: ' + ', '.join(sorted(dark)))
    print('not on the map, so with a shape of their own: ' + ', '.join(absent))


if __name__ == '__main__':
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:4], sys.argv[4:])
