"""Build an add-on pack that places stock models, each at any position, rotation and size.

LAYOUT.json: [{"model": name, "position": [x, y, z], "rotation": [x, y, z, w], "scale": [width and depth, height]}]
Rotations are world rotations. The game scales a model's x and y together, and its z on its own. A plain model is
scaled only with the flag that every scaled one in the stock maps has, and is then not solid (seen in game).

The map file is a small stock one with its entity list replaced: such a file is three blocks, the map, its entities
and the pointers to them.

usage: build_layout_pack.py NEW LAYOUT.json MODELS.tsv OUT      writes OUT/pack/NEW; MODELS.tsv: from tools/mapdump
"""
import itertools
import json
import math
import struct
import sys

import build_interior_pack as pack
import rpf9_fs
from pres_decode import BLOCK_DEF, BLOCKS_PTR, ParsedResource, VIRTUAL_BASE
from rpf9_namehash import name_hash
from rpf9_rename import joaat

TEMPLATE = 'levels/levels/americas/map/environment/island_01/city/virginia_keys/vk_metadata/#4e67d114f7fe7ad6'
ENTITY_BLOCK, POINTER_BLOCK = 2, 3                    # 1-based, as references number them; the map itself is 1
REFERENCE_OFFSET_SHIFT = 20
ENTITY_TYPE = 0xCE501483
ID, ROTATION, MODEL, POSITION, MODEL_JOAAT = 0x1B60404D, 0x77DD4010, 0xC8A7B90A, 0x01166164, 0xA023A02C
SCALE_XY, SCALE_Z, LIGHT_A, LIGHT_B = 0x9CA32637, 0x10FB7C42, 0x0DC5F270, 0x540CA436
FLAGS, SCALED_FLAG = 0x67D26872, 1 << 2
UNKNOWN_NAME = '?'
FULL_LIGHT = 255                                      # the template's own values are baked for its place
STREAM_MARGIN = 120.0                                 # metres round the entities at which the file loads
UNIT_TOLERANCE = 1e-3
MAX_ENTITIES = 0xFFFF                                 # the list's count is 16 bits


def read_layout(path):
    with open(path) as f:
        layout = json.load(f)
    if not 1 <= len(layout) <= MAX_ENTITIES:
        raise ValueError('%s places %d models' % (path, len(layout)))
    for i, item in enumerate(layout):
        numbers = item['position'] + item['rotation'] + item['scale']
        if [len(item[k]) for k in ('position', 'rotation', 'scale')] != [3, 4, 2] or not all(map(math.isfinite, numbers)):
            raise ValueError('item %d: bad position, rotation or scale' % i)
        if abs(math.hypot(*item['rotation']) - 1) > UNIT_TOLERANCE or min(item['scale']) <= 0:
            raise ValueError('item %d: the rotation is no unit quaternion, or the scale is not positive' % i)
    return layout


def read_models(path, wanted):
    """{model name: (box min, box max, its regional archetype files, its master lists)}

    Stock maps load a regional file (its name is unknown, "?") for each model that has one, and a master list beside
    it; some master lists do not work alone."""
    models = {}
    with open(path) as f:
        for line in f:
            name, _, rest = line.partition('\t')
            if name not in wanted:
                continue
            fields = rest.rstrip('\n').split('\t')
            box = [float(v) for v in fields[4:10]]
            model = models.setdefault(name, (box[:3], box[3:], [], []))
            model[2 if fields[12] == UNKNOWN_NAME else 3].append(int(fields[11], 16))
    if wanted - set(models):
        raise ValueError('unknown models: %s' % ', '.join(sorted(wanted - set(models))))
    return models


def rotated(q, v):
    x, y, z, w = q
    t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2],
            v[2] + w * t[2] + x * t[1] - y * t[0]]


def corners(item, models):
    """The world corners of a placed model's box."""
    low, high = models[item['model']][:2]
    size = (item['scale'][0], item['scale'][0], item['scale'][1])
    for corner in itertools.product(*zip(low, high)):
        turned = rotated(item['rotation'], [c * s for c, s in zip(corner, size)])
        yield [p + t for p, t in zip(item['position'], turned)]


def archetype_files(layout, models):
    """Archetype files that together define every model."""
    chosen = []
    for item in layout:
        for files in models[item['model']][2:]:
            if files and not set(files) & set(chosen):
                chosen.append(files[0])
    return chosen


def entity_record(template, offsets, new, index, item):
    out = bytearray(template)
    x, y, z, w = item['rotation']

    def put(field, layout, *values):
        struct.pack_into(layout, out, offsets[field], *values)

    put(ID, '8s', name_hash('%s/entity%d' % (new, index)))
    put(MODEL, '8s', name_hash(item['model']))
    put(MODEL_JOAAT, '<I', joaat(item['model']))
    put(POSITION, '<3f', *item['position'])
    put(ROTATION, '<4f', -x, -y, -z, w)               # entities store the inverse rotation
    put(SCALE_XY, '<f', item['scale'][0])
    put(SCALE_Z, '<f', item['scale'][1])
    if item['scale'] != [1, 1]:
        put(FLAGS, '<I', struct.unpack_from('<I', template, offsets[FLAGS])[0] | SCALED_FLAG)
    put(LIGHT_A, 'B', FULL_LIGHT)
    put(LIGHT_B, 'B', FULL_LIGHT)
    return bytes(out)


def with_entities(content, system_size, new, layout):
    """content with its entity list replaced; the new blocks go to its end."""
    resource = ParsedResource(content, system_size=system_size)
    definition = resource.structs[ENTITY_TYPE]
    offsets = dict(struct.unpack_from('<II', member) for member in definition['members'])
    first = resource.blocks[ENTITY_BLOCK - 1]
    if len(resource.blocks) != POINTER_BLOCK or first['type'] != ENTITY_TYPE:
        raise ValueError('the template map file is not the expected one')
    size = definition['size']
    template = content[first['pos']:first['pos'] + size]
    entities = b''.join(entity_record(template, offsets, new, i, item) for i, item in enumerate(layout))
    pointers = struct.pack('<%dQ' % len(layout), *(ENTITY_BLOCK | i * size << REFERENCE_OFFSET_SHIFT for i in range(len(layout))))

    out = bytearray(content)
    table = struct.unpack_from('<Q', content, BLOCKS_PTR)[0] - VIRTUAL_BASE
    for number, data in ((ENTITY_BLOCK, entities), (POINTER_BLOCK, pointers)):
        struct.pack_into('<IQ', out, table + (number - 1) * BLOCK_DEF + 4, len(data), VIRTUAL_BASE + len(out))
        out += data + bytes(pack.align(len(data)) - len(data))
    root = resource.root_block()
    members = dict(struct.unpack_from('<II', member) for member in resource.structs[root['type']]['members'])
    struct.pack_into('<QHH', out, root['pos'] + members[int(pack.ENTITIES, 16)], POINTER_BLOCK, len(layout), len(layout))
    return bytes(out)


def build(browser, new, layout, models):
    archive_path, template_name = pack.split_donor(TEMPLATE)
    content, tree, system_size = pack.read_map(browser, TEMPLATE)
    points = [corner for item in layout for corner in corners(item, models)]
    low, high = [min(axis) for axis in zip(*points)], [max(axis) for axis in zip(*points)]
    boxes = ([v - STREAM_MARGIN for v in low], [v + STREAM_MARGIN for v in high], low, high)
    pairs = [(template_name, name_hash(new)), (struct.pack('<I', int(tree['name'], 16)), struct.pack('<I', joaat(new)))]
    for field, box in zip(pack.BOXES, boxes):
        at = pack.find_vector(content, tree[field][:3])
        pairs += [(content[at + 4 * axis:at + 4 * axis + 4], struct.pack('<f', box[axis])) for axis in range(3)]
    made = with_entities(pack.replaced(content, pairs), system_size, new, layout)
    return pack.map_archive(*pack.stock_row(browser, archive_path, template_name), new, made, len(made), pairs,
                            archetype_files(layout, models))


def main(new, layout_path, models_path, out):
    layout = read_layout(layout_path)
    models = read_models(models_path, {item['model'] for item in layout})
    pack.write_pack(new, build(rpf9_fs.Browser(), new, layout, models), out)


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:5])
