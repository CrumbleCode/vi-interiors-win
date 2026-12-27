"""Give a copy of a plaster wall the look of a wall in one of the game's own rooms.

Many of the game's walls are made of the same material and differ only in its textures and settings. A texture is named by a
hash, one for each of the material's uses; the file's table row lists the texture files they are in. So both are taken over
from a model that has the look, the donor. The shape stays the wall's own.

The texture is laid on anew: at the size it has in the game's rooms, upright, and measured from the interior's own origin, so
that it runs on from one piece of wall to the next. The wall's dirt, which is in its corners' colour, goes down to the donor's.
"""
import struct
from collections import namedtuple

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import rpf9_model
from rpf9_model import FORMATS_AT, NORMAL_SLOT, TEXCOORD0_SLOT, TEXCOORD_ONE, VERTEX_COUNT_AT, VERTEX_COUNT_SHIFT
from pres_decode import VIRTUAL_BASE

SHADERS_AT, SHADER_LIST_AT, SHADER_OF_AT, GEOMETRIES_AT = 0x10, 0x10, 0x20, 0x08    # in a drawable, its shaders, a model
SETTINGS_AT, TEXTURES_AT = 0x08, 0x10                    # in a shader, whose first word is the kind of material
NAME_AT, HASH_AT = 0x30, 0x08                            # in a texture reference: its name, which starts with a pointer
PLASTER = 0x512937B5                                     # the kind of material of the plaster and of the walls like it
UNUSED = 4                                               # the plaster has no place for this one
USES = 7                                                 # what the plaster has textures for: colour, normals, tint, dirt ...
SETTINGS = slice(0x10, 0x130)                            # bytes of its numbers; pointers are round them

TILE = 1.5                                               # metres a texture covers in the game's rooms before it repeats
FLAT_TILE = 2 * TILE                                     # on a ceiling, whose pieces are longer than the numbers reach otherwise
TEXCOORD_SLOTS, COLOUR_SLOT = (TEXCOORD0_SLOT, TEXCOORD0_SLOT + 1), 24
TEXCOORD_FORMAT, COLOUR_FORMAT, NORMAL_FORMAT = 0x26, 0x1C, 0x29      # two 16-bit numbers; four bytes; packed with a turn
VERTEX_DATA_AT, VERTEX_FORMAT_AT = 0x18, 0x40          # in a vertex buffer
DIRT, NO_BLUE = 3, 2                                     # which bytes of the colour: how dirty; one that the donors have at 0
TURN_AT, HALF_TURN = 20, 512       # bits of a normal: which way the texture's u goes round it
MOST_TILES = 32767 / TEXCOORD_ONE * 2                    # the numbers reach this far, from one side of 0 to the other
LEAST_EDGE = 0.1                                         # metres; the size cannot be told well from a shorter one
BEFORE = 0.0005                                          # metres that a painted hole is before the plaster, at least
THICKNESS = 1                                            # the axis a wall is thin along
UP = np.array([0.0, 0.0, 1.0])

Material = namedtuple('Material', 'settings textures')   # offsets: of its settings; of each texture's hash, or None


def pointer(data, at, system_size):
    """The offset a pointer leads to in the file, or None."""
    offset = struct.unpack_from('<Q', data, at)[0] - VIRTUAL_BASE
    return offset if 0 < offset < system_size else None


def plaster_of(data, system_size):
    """The plaster-like material that covers most of a model."""
    resource, best = rpf9_model.Resource(data, system_size), (0, None)
    shaders = resource.array(resource.deref(SHADERS_AT) + SHADER_LIST_AT)
    _, model = next(iter(rpf9_model.lod_models(resource)))
    kinds = resource.deref(model + SHADER_OF_AT)
    for number, geometry in enumerate(resource.array(model + GEOMETRIES_AT)):
        shader = shaders[struct.unpack_from('<H', data, kinds + 2 * number)[0]]
        if struct.unpack_from('<I', data, shader)[0] != PLASTER:
            continue
        mesh = rpf9_model.geometry_mesh(resource, geometry)
        corners = np.asarray(mesh.positions)[:, :3][np.asarray(mesh.triangles)]
        area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1).sum()
        best = max(best, (area, shader))
    if best[1] is None:
        raise ValueError('the model has no material like plaster')
    settings, uses = (pointer(data, best[1] + field, system_size) for field in (SETTINGS_AT, TEXTURES_AT))
    textures = []
    for use in range(USES):
        reference = pointer(data, uses + 8 * use, system_size)
        name = pointer(data, reference + NAME_AT, system_size) if reference else None
        textures.append(name + HASH_AT if name else None)
    return Material(settings, textures), uses


def whole(data, system_size):
    """The wall without the holes that are painted on it: loose pieces that lie just before its plaster."""
    import building_cut                                  # which needs this file itself
    faces = np.concatenate([np.abs(np.asarray(rpf9_model.geometry_mesh(resource, geometry).positions)[:, THICKNESS]) for resource, geometry in plaster_geometries(data, system_size)])
    return building_cut.without_box(data, system_size, lambda points: np.abs(points[:, THICKNESS]) > faces.max() + BEFORE)[0]


def plaster_geometries(data, system_size):
    """The parts of a model, of every level of detail, that are made of the plaster."""
    resource = rpf9_model.Resource(data, system_size)
    shaders = resource.array(resource.deref(SHADERS_AT) + SHADER_LIST_AT)
    for _, model in rpf9_model.lod_models(resource):
        kinds = resource.deref(model + SHADER_OF_AT)
        for number, geometry in enumerate(resource.array(model + GEOMETRIES_AT)):
            shader = shaders[struct.unpack_from('<H', data, kinds + 2 * number)[0]]
            if struct.unpack_from('<I', data, shader)[0] == PLASTER:
                yield resource, geometry


def stream_of(resource, geometry, slot, wanted, kind):
    """(place in the file, how many) of one stream of a part's vertices, each four bytes."""
    buffer = resource.deref(geometry + 8)
    form = resource.deref(buffer + VERTEX_FORMAT_AT)
    if resource.data[form + FORMATS_AT + slot] != wanted:
        raise ValueError('the plaster has its %s in another form' % kind)
    return resource.deref(buffer + VERTEX_DATA_AT) + resource.u32(form + 4 * slot), resource.u32(form + VERTEX_COUNT_AT) >> VERTEX_COUNT_SHIFT


def laid(places, normals, turn):
    """(texture coordinates in tiles, which vertices are upside down) of the corners of a wall.
    places: in the interior; normals: the model's own; turn: 3 x 3, its rows where the model's axes point in the interior."""
    out, upside_down = np.zeros((len(places), 2)), np.zeros(len(places), dtype=bool)
    sides = np.abs(normals).argmax(axis=1) * 2 + (normals[range(len(normals)), np.abs(normals).argmax(axis=1)] < 0)
    tile = FLAT_TILE if abs(turn[THICKNESS][2]) > 0.5 else TILE
    for side in np.unique(sides):
        here, axis = sides == side, side // 2
        facing = np.eye(3)[axis] * (-1 if side % 2 else 1)
        right, down = (np.cross(UP, facing), -UP) if axis < 2 else (np.eye(3)[0], np.eye(3)[1])
        right, down = right @ turn, down @ turn
        if axis < 2 and down[2] > 0.5:                   # it hangs from its foot
            right, down, upside_down[here] = -right, -down, True
        tiles = places[here] @ np.array([right, down]).T / tile
        if np.ptp(tiles, axis=0).max() > MOST_TILES - 1:
            raise ValueError('a wall can have a paper up to %.0f metres long' % ((MOST_TILES - 1) * tile))
        out[here] = tiles - np.round((tiles.min(axis=0) + tiles.max(axis=0)) / 2)
    return out, upside_down


def lay(out, system_size, position, turn, dirt):
    """Lays the texture on the plaster of a wall that stands somewhere, and makes it as dirty as said, 0 to 1."""
    for resource, geometry in list(plaster_geometries(bytes(out), system_size)):
        mesh = rpf9_model.geometry_mesh(resource, geometry)
        normals = np.asarray(mesh.streams['normal'])[:, :3]
        coordinates, upside_down = laid(np.asarray(mesh.positions)[:, :3] @ turn + position, normals, turn)
        packed = np.round(coordinates * TEXCOORD_ONE).astype('<i2').tobytes()
        for slot in TEXCOORD_SLOTS:
            at, count = stream_of(resource, geometry, slot, TEXCOORD_FORMAT, 'texture coordinates')
            out[at:at + 4 * count] = packed
        at, count = stream_of(resource, geometry, NORMAL_SLOT, NORMAL_FORMAT, 'normals')
        words = np.frombuffer(bytes(out[at:at + 4 * count]), '<u4').copy()
        words[upside_down] ^= HALF_TURN << TURN_AT
        out[at:at + 4 * count] = words.tobytes()
        at, count = stream_of(resource, geometry, COLOUR_SLOT, COLOUR_FORMAT, 'colour')
        for i in range(at, at + 4 * count, 4):
            out[i + NO_BLUE], out[i + DIRT] = 0, round(255 * dirt)


def dirt_of(data, system_size):
    """How dirty most of a model's plaster is."""
    return float(np.median(np.concatenate([rpf9_model.geometry_mesh(resource, geometry).streams['colour0'][:, DIRT]
                                           for resource, geometry in plaster_geometries(data, system_size)])))


def papered(data, system_size, donor, donor_size, position, turn):
    """The wall's bytes with the donor's look. position and turn: where it stands in the interior, as in laid."""
    out = bytearray(data)
    lay(out, system_size, np.array(position), np.array(turn), dirt_of(donor, donor_size))
    (settings, textures), uses = plaster_of(data, system_size)
    (donor_settings, donor_textures), _ = plaster_of(donor, donor_size)
    first, last = SETTINGS.start, SETTINGS.stop
    out[settings + first:settings + last] = donor[donor_settings + first:donor_settings + last]
    for use, (own, other) in enumerate(zip(textures, donor_textures)):
        if own is None:
            continue
        if other is None:
            out[uses + 8 * use:uses + 8 * use + 8] = bytes(8)
            continue
        out[own:own + 8] = donor[other:other + 8]
    return bytes(out)


def look_of(data, system_size):
    """The textures a plaster-like wall shows, for the uses that the plaster can have."""
    (_, textures), _ = plaster_of(data, system_size)
    return [bytes(data[at:at + 8]).hex() if at and use != UNUSED else None for use, at in enumerate(textures)]


def tile_sizes(data, system_size):
    """Metres that a tile covers, along the longest edge of each of the plaster's large enough triangles."""
    sizes = []
    for resource, geometry in plaster_geometries(data, system_size):
        mesh = rpf9_model.geometry_mesh(resource, geometry)
        places, paper = (np.asarray(points)[np.asarray(mesh.triangles)] for points in (np.asarray(mesh.positions)[:, :3], mesh.streams['texcoord0']))
        edges = [np.linalg.norm(corners - np.roll(corners, 1, axis=1), axis=2) for corners in (places, paper)]
        longest = edges[0].argmax(axis=1)
        metres, tiles = (lengths[range(len(longest)), longest] for lengths in edges)
        sizes += (metres / tiles)[metres > LEAST_EDGE].tolist()
    return sizes
