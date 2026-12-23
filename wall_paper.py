"""Give a copy of a plaster wall the look of a wall in one of the game's own rooms.

Many of the game's walls are made of the same material and differ only in its textures and settings. A texture is named by a
hash, one for each of the material's uses; the file's table row lists the texture files they are in. So both are taken over
from a model that has the look, the donor. The shape and the way the texture lies on it stay the wall's own.
"""
import struct
from collections import namedtuple

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import rpf9_model
from pres_decode import VIRTUAL_BASE

SHADERS_AT, SHADER_LIST_AT, SHADER_OF_AT, GEOMETRIES_AT = 0x10, 0x10, 0x20, 0x08    # in a drawable, its shaders, a model
SETTINGS_AT, TEXTURES_AT = 0x08, 0x10                    # in a shader, whose first word is the kind of material
NAME_AT, HASH_AT = 0x30, 0x08                            # in a texture reference: its name, which starts with a pointer
PLASTER = 0x512937B5                                     # the kind of material of the plaster and of the walls like it
UNUSED = 4                                               # the plaster has no place for this one
USES = 7                                                 # what the plaster has textures for: colour, normals, tint, dirt ...
SETTINGS = slice(0x10, 0x130)                            # bytes of its numbers; pointers are round them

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


def papered(data, system_size, donor, donor_size):
    """The wall's bytes with the donor's look."""
    out = bytearray(data)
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
