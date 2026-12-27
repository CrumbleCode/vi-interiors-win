"""Lays the pattern of a floor anew on a copy that was made to the size of a room, so that its tiles and planks keep the size and the shape that they have
in the game, and run on from one piece to the next: they are measured from the interior's own origin, as the paper on the walls (wall_paper.py)."""
import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import rpf9_model
from rpf9_model import FORMATS_AT, TEXCOORD0_SLOT, TEXCOORD_ONE, VERTEX_COUNT_AT, VERTEX_COUNT_SHIFT
from wall_paper import GEOMETRIES_AT, VERTEX_DATA_AT, VERTEX_FORMAT_AT

SLOTS = 4                                                # a vertex has up to so many pairs of texture coordinates
SHORT, FLOAT = 0x26, 0x10                                # two 16-bit numbers; two floats
MOST_OFF = 0.06                                          # of a tile that a corner can be off the pattern
LAYER = 0.0005                                           # metres that something lies above the floor itself
LARGEST = 11.0                                           # metres of a piece: the numbers reach 8 tiles of 1.5 metres


def pattern_of(places, coordinates):
    """The 2 x 2 matrix from metres to tiles of a flat piece, or None when it is no regular pattern: a mask that is stretched with it."""
    points = np.c_[places[:, :2], np.ones(len(places))]
    found = np.linalg.lstsq(points, coordinates, rcond=None)[0]
    is_flat = np.abs(found[:2]).max() < 1e-3
    return None if is_flat or np.abs(points @ found - coordinates).max() > MOST_OFF else found[:2]


def bare(data, system_size):
    """The floor without what lies on it as a layer of its own, a millimetre higher: vents and spots of paint, that would be pressed flat along with it."""
    import building_cut                                  # which needs wall_paper.py, that needs this one's package
    tops = [np.asarray(mesh.positions)[:, 2].max() for lod, _, _, mesh in rpf9_model.drawable_meshes(rpf9_model.Resource(data, system_size)) if lod == 0]
    return building_cut.without_box(data, system_size, lambda points: points[:, 2] > min(tops) + LAYER)[0] if max(tops) > min(tops) + LAYER else data


def lay(stock, copy, system_size, position, turn):
    """The copy's bytes with the pattern of the stock model at its own size. position: where the copy's origin is in the interior; turn: 3 x 3, its rows
    where the model's axes point there."""
    out, resource, made = bytearray(copy), rpf9_model.Resource(stock, system_size), rpf9_model.Resource(copy, system_size)
    from_origin = np.asarray(position) @ np.asarray(turn).T
    laid = 0
    for _, model in rpf9_model.lod_models(resource):
        for geometry in resource.array(model + GEOMETRIES_AT):
            mesh, places = rpf9_model.geometry_mesh(resource, geometry), np.asarray(rpf9_model.geometry_mesh(made, geometry).positions)[:, :3]
            buffer = resource.deref(geometry + 8)
            form = resource.deref(buffer + VERTEX_FORMAT_AT)
            count = resource.u32(form + VERTEX_COUNT_AT) >> VERTEX_COUNT_SHIFT
            first = None
            for number in range(SLOTS):
                kind = stock[form + FORMATS_AT + TEXCOORD0_SLOT + number]
                if kind not in (SHORT, FLOAT):
                    continue
                own = np.asarray(mesh.streams['texcoord%d' % number])[:, :2]
                pattern = pattern_of(np.asarray(mesh.positions)[:, :3], own)
                if first is None:
                    first = pattern
                if pattern is None or not np.allclose(pattern, first, atol=0.02):
                    continue                             # a mask over the whole piece: that is stretched with it
                tiles = (places + from_origin)[:, :2] @ pattern
                tiles -= np.round((tiles.min(axis=0) + tiles.max(axis=0)) / 2)
                if kind == SHORT and np.abs(tiles).max() * TEXCOORD_ONE > 32767:
                    raise ValueError('a floor of %.1f metres is too long for its pattern: %.0f is the most' % (np.ptp(places[:, :2], axis=0).max(), LARGEST))
                packed = np.round(tiles * TEXCOORD_ONE).astype('<i2').tobytes() if kind == SHORT else tiles.astype('<f4').tobytes()
                at = resource.deref(buffer + VERTEX_DATA_AT) + resource.u32(form + 4 * (TEXCOORD0_SLOT + number))
                if len(packed) != count * (4 if kind == SHORT else 8):
                    raise ValueError('the floor has its texture coordinates in another form')
                out[at:at + len(packed)] = packed
                laid += 1
    if not laid:
        raise ValueError('the model has no regular pattern')
    return bytes(out)
