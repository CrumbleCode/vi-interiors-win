"""Make a copy of a building's model (resource version 2) without the triangles that lie in a box, such as a fake door.

The triangles stay in the file with no area, so nothing in it moves. A triangle that only crosses the box is kept: the
piece to remove must be separate from the wall round it, as the doors of stock buildings are.
"""
import struct

import toolset  # noqa: F401  puts the toolset on the path
import numpy as np
import rpf9_model

MODEL_GEOMETRIES_AT, GEOMETRY_INDICES_AT, BUFFER_DATA_AT = 0x08, 0x40, 0x18
INDEX_HEADER, TRIANGLE_BYTES = 12, 4                  # a packed index buffer: header, meshlets, then its triangles
NO_AREA = bytes(TRIANGLE_BYTES)                       # one corner three times


def triangles_at(resource, geometry):
    """File offset of the triangles of a geometry."""
    buffer = resource.deref(resource.deref(geometry + GEOMETRY_INDICES_AT))
    data = resource.deref(buffer + BUFFER_DATA_AT)
    head = struct.unpack_from('<I', resource.data, data)[0]
    return data + INDEX_HEADER + rpf9_model.MESHLET_BYTES * (head & rpf9_model.MESHLET_COUNT_MASK)


def without_box(data, system_size, is_inside):
    """(the model's bytes, how many triangles were removed). is_inside: for (n, 3) points of the model, n answers."""
    resource, out, removed = rpf9_model.Resource(data, system_size), bytearray(data), 0
    for _, model, number, mesh in rpf9_model.drawable_meshes(resource):
        geometry = resource.array(model + MODEL_GEOMETRIES_AT)[number]
        first = triangles_at(resource, geometry)
        gone = is_inside(np.asarray(mesh.positions)[:, :3])[np.asarray(mesh.triangles)].all(axis=1)
        for triangle in np.nonzero(gone)[0]:
            at = first + TRIANGLE_BYTES * int(triangle)
            out[at:at + TRIANGLE_BYTES] = NO_AREA
        removed += int(gone.sum())
    return bytes(out), removed
