"""Build an add-on pack that places one more copy of a stock interior. No stock file is changed.

Every placed interior is a map file of its own: the interior and, beside it, its outside doors. This copies
one such file under a new name, with new entity ids, moved so that the interior stands at X Y Z.

A furnished interior's shell, walls and floors are LOD children of a low-detail stand-in in another map file, which
stays at the donor's place. The copy is unlinked from it.

The archive has a plain table. The game skips decryption when header byte +46 is 0 (sub_140A348A0) and
section1 has no table key entry (sub_141FB2300), so only its signature check has to be patched.

Map rows carry reference columns, each an offset from the value to a list (sub_143E5BA20 reads them):
  MAP_NAMES    {u32 offset, u32 count}              u32 names
  MAP_RECORDS  {u32 offset, u32 count}              {u32 kind, u32 offset from the value, u32 size}, records
  INTERIOR     ... u32 offset at +84, u32 count     u64 ids of the interior's outer doors, also after its packed record
  MAP_TYPES    {u32, u32 offset, u32 count}         u32 names of the archetype files the map file needs; with
                                                    none found, the game makes no proxy and crashes on streaming in

usage: build_interior_pack.py NEW DONOR X Y Z OUT      writes OUT/pack/NEW
       DONOR: the stock map file, as rpf9_fs names it (levels/.../nm2_metadata/#541370ab9d87481d)
"""
from collections import namedtuple
import functools
import json
import os
import struct
import sys

import toolset  # noqa: F401  puts the toolset on the path
import rpf9_fs   # puts psolib on the path
from pres_decode import ParsedResource
from build_addon_pack import CONTENT, SETUP2, write
from rpf9_clone import chunked, MODE_LARGE_CHUNKS, _relocated
from rpf9_extract import decode_payload
from rpf9_fixchains import true_plain
from rpf9_namehash import name_hash
from rpf9_rename import joaat
from rpf9_toc import LOCATION_RESOURCE, Table
from rpf9_write import COMPRESSION_RECORD, JOAAT_COLUMN, NAME_COLUMN, _value_slot, serialize_table

MAP_NAMES, MAP_RECORDS, MAP_TYPES = 0x2B551F38BCA38F34, 0x5A9C2ED48D5E0959, 0xEA2E64902A50E4B8
MAP_BOX, INTERIOR = 0x658E1EF6E7B629CA, 0x938FA71DA04CF30D
MODEL_TEXTURES, MODEL_SHADERS = 0xD07A10F04686160D, 0x97C27D974803FFEC
SHELL_COLLISION = 0x14BB5EE5D9F29CA6          # of an interior's shell: the 64-bit names of its collision files
ListFormat = namedtuple('ListFormat', 'offset_at count_at count_format item_size')      # of a reference value
LISTS = {MAP_NAMES: ListFormat(0, 4, '<I', 4), MAP_RECORDS: ListFormat(0, 4, '<I', None),
         MAP_TYPES: ListFormat(4, 8, '<I', 4), INTERIOR: ListFormat(84, 88, '<I', 8),
         MODEL_TEXTURES: ListFormat(0, 4, '<I', 4), MODEL_SHADERS: ListFormat(0, 4, '<H', 2),
         SHELL_COLLISION: ListFormat(0, 4, '<I', 8)}
Member = namedtuple('Member', 'values lists record_shift payload descriptors size system_size content')
RECORD_ENTRY = 12
SYSTEM_FLAGS = 0xF                            # low bits of a location record's system size
REACH = 30.0                                  # metres from the interior's origin its parts can lie

ENCRYPTED_BYTE, KEY_ENTRY, UNUSED_ENTRY = 46, 1, 0x7FFF
HEADER, ROWS_AT, TOC_END_AT, BLOCK = 0x40, 36, 4, 16
PAGE = 0x10000                                # bytes of a file that the game loads in one piece

# fields of the map file's decoded tree
ENTITIES, INSTANCE_TYPE = '0xccab9307', '0x9cc28be'
# the interior's link to its low-detail stand-in: entity PARENT_ENTITY of the map file's dependency PARENT_MAP
PARENT_MAP, PARENT_ENTITY, LOD_LEVEL, LOD_CHILDREN = 0x84799847, 0xD89231BD, 0x6C8F1715, 0xEE70DDD8
LOD_ORPHAN, NO_PARENT = 5, -1
LOD_CHILDREN_SIZE = 64                        # four empty arrays when zero
BOXES = ('0xdd22821f', '0xa22ea335', '0x1c75bcf1', '0x6d074437')   # stream min, max; entity min, max

# The group the level loader runs just before the map loads (sub_142279830). The map store and the reader of the
# table's map columns are ready by then. At GROUP_EARLY_ON the map set-up task (sub_141DC7650) may not have run: it crashed.
EARLY_GROUP = 'GROUP_EARLY_ON'      # what the add-on vehicle's setup2.xml names
GROUP = 'INIT_LEVEL_WITH_MAP_UNLOADED'

# Default flags, as in the add-on vehicle's change set, which the game is known to mount.
CHANGESET = '''<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<CDataFileMgr__ContentChangeSetDef>
  <id>{new}_vehicle</id>
  <registrationGroup></registrationGroup>
  <associatedMap></associatedMap>
  <fileList>
{items}  </fileList>
  <flags>Default</flags>
  <mapAddAtPhase value="0" />
  <mapRemoveAtPhase value="0" />
</CDataFileMgr__ContentChangeSetDef>
'''


LIFT_FILE_TYPE = 'ELEVATOR_FILE'
CHANGESET_ITEM = '''    <Item>
      <filename>$(root)/levels/{name}</filename>
{kind}      <flags>Persistent</flags>
    </Item>
'''


FILE_KIND = '      <fileType>{kind}</fileType>\n'


def map_archive_name(new):
    return new + '_metadata.rpf'


def align(value):
    return (value + BLOCK - 1) & -BLOCK


def instance_of(tree):
    return next(e for e in tree[ENTITIES] if e['_type'] == INSTANCE_TYPE)


def split_donor(donor):
    """(archive path, 8-byte table name) of a donor given as ARCHIVE/#hash."""
    archive, _, name = donor.rpartition('/#')
    return archive, bytes.fromhex(name)


def replacements(content, tree, donor_name, new, place):
    """[(old bytes, new bytes)] that turn the donor's file and table values into the new ones."""
    pairs = {donor_name: name_hash(new), struct.pack('<I', int(tree['name'], 16)): struct.pack('<I', joaat(new))}
    for i, entity in enumerate(tree[ENTITIES]):
        pairs[struct.pack('<q', entity['id'])] = name_hash('%s/entity%d' % (new, i))
    home = instance_of(tree)['position']
    move = [to - at for to, at in zip(place, home)]
    for vector in [tree[box] for box in BOXES] + [e['position'] for e in tree[ENTITIES]]:
        at = find_vector(content, vector)
        for axis in range(3):
            old = content[at + 4 * axis:at + 4 * axis + 4]
            moved = struct.pack('<f', struct.unpack('<f', old)[0] + move[axis])
            if pairs.setdefault(old, moved) != moved:
                raise ValueError('the value %r is on two axes: pick another donor' % (struct.unpack('<f', old),))
    return list(pairs.items())


def near(vector, home):
    return all(abs(v - h) < REACH for v, h in zip(vector, home))


def positions_in(content, home):
    """Offsets of the x, y and z of every world position near home: plain vectors, and the last column of the 3x4
    matrices that place the clutter scattered round an interior. Nothing else in a map file has such values."""
    floats = struct.unpack_from('<%df' % (len(content) // 4), content)
    for i in range(len(floats) - 2):
        if near(floats[i:i + 3], home):
            yield 4 * i, 4 * i + 4, 4 * i + 8
    for i in range(len(floats) - 11):
        if near(floats[i + 3:i + 12:4], home):
            yield 4 * i + 12, 4 * i + 28, 4 * i + 44


def moved_content(content, pairs, home, place):
    """The new map file: names, ids and streaming boxes swapped by value, every position moved where it lies."""
    out = bytearray(replaced(content, pairs))
    for offsets in positions_in(content, home):
        for at, start, end in zip(offsets, home, place):
            struct.pack_into('<f', out, at, struct.unpack_from('<f', content, at)[0] + end - start)
    return bytes(out)


def without_lod_parent(content, system_size):
    """content with its interior standing alone, as in the stock interiors that have no stand-in."""
    out = bytearray(content)
    resource = ParsedResource(content, system_size=system_size)
    instance_type = int(INSTANCE_TYPE, 16)
    base = next(b['pos'] for b in resource.blocks if b['type'] == instance_type)
    offsets = dict(struct.unpack_from('<II', member) for member in resource.structs[instance_type]['members'])
    struct.pack_into('<b', out, base + offsets[PARENT_MAP], NO_PARENT)
    struct.pack_into('<h', out, base + offsets[PARENT_ENTITY], NO_PARENT)
    struct.pack_into('<B', out, base + offsets[LOD_LEVEL], LOD_ORPHAN)
    struct.pack_into('%dx' % LOD_CHILDREN_SIZE, out, base + offsets[LOD_CHILDREN])
    return bytes(out)


def find_vector(content, vector):
    """Offset of the xyz vector in content; the decoder rounds, so it is compared to a millimetre."""
    for at in range(0, len(content) - 11, 4):
        if all(abs(a - b) < 1e-3 for a, b in zip(struct.unpack_from('<3f', content, at), vector)):
            return at
    raise ValueError('vector %r not in the file' % (vector,))


def replaced(data, pairs):
    """data with every 4-aligned occurrence of an old value swapped, each place at most once."""
    out = bytearray(data)
    for at in range(0, len(data), 4):
        for old, new in pairs:
            if data[at:at + len(old)] == old:
                out[at:at + len(old)] = new
    return bytes(out)


def sections(table):
    """Table offsets of section1 and section2."""
    wide = table.header.align16
    return HEADER, (HEADER + 8 * table.header.section1_count + 8 * wide + 7) & -(16 if wide else 8)


def column_index(table, name):
    return next(i for i, c in enumerate(table.columns) if c.name_hash == name)


def target(table, row, column):
    """Table offset of the list a reference value points at, or None."""
    if table.value(row, column) is None:
        return None
    slot = _value_slot(table, row, column)[1]
    return slot + struct.unpack_from('<I', table.buf, slot + LISTS[table.columns[column].name_hash].offset_at)[0]


def list_bytes(table, row, column):
    """The list with everything stored after it up to the next row's list."""
    start = target(table, row, column)
    others = [target(table, r, column) for r in range(table.header.rows)]
    end = min((t for t in others if t is not None and t > start), default=table.header.toc_end)
    name = table.columns[column].name_hash
    if name != MAP_RECORDS:
        form = LISTS[name]
        end = start + form.item_size * struct.unpack_from(form.count_format, bytes(table.value(row, column)), form.count_at)[0]
    return bytes(table.buf[start:end])


def in_trailing_part(table, column):
    return column >= len(table.columns) - table.header.trailing_columns


def attach_lists(table_bytes, row, lists, record_shift):
    """Add the lists of a row to the table and point its values at them. The game can read the table in two pieces, the second from
    the trailing columns on, into memory that is not side by side: a list must be in the same piece as its value."""
    out = bytearray(table_bytes)
    table = Table(bytes(out))
    columns = {name: column_index(table, name) for name in lists}
    cut, added = table.header.trailing_start, b''
    for name, column in columns.items():
        if in_trailing_part(table, column):
            continue
        slot = _value_slot(table, row, column)[1]
        struct.pack_into('<I', out, slot + LISTS[name].offset_at, cut + len(added) - slot)
        added += lists[name] + bytes(align(len(lists[name])) - len(lists[name]))
    out[cut:cut] = added
    struct.pack_into('<II', out, TOC_END_AT, table.header.toc_end + len(added), cut + len(added))

    table = Table(bytes(out))
    for name, data in lists.items():
        column = columns[name]
        if not in_trailing_part(table, column):
            continue
        out += bytes(align(len(out)) - len(out))
        list_at = len(out)
        out += data
        slot = _value_slot(table, row, column)[1]
        struct.pack_into('<I', out, slot + LISTS[name].offset_at, list_at - slot)
        if name != MAP_RECORDS:
            continue
        for i in range(struct.unpack_from('<I', out, slot + 4)[0]):
            entry = list_at + RECORD_ENTRY * i + 4
            in_list = struct.unpack_from('<I', out, entry)[0] - record_shift
            struct.pack_into('<I', out, entry, list_at + in_list - slot)
    out += bytes(align(len(out)) - len(out))
    struct.pack_into('<I', out, TOC_END_AT, len(out))
    return bytes(out)


def without_key(section1):
    """section1 with its table key entry renamed, so the game finds no key and decrypts nothing."""
    out = bytearray(section1)
    for at in range(0, len(out), 8):
        if struct.unpack_from('<H', out, at)[0] == KEY_ENTRY:
            struct.pack_into('<H', out, at, UNUSED_ENTRY)
    return bytes(out)


@functools.lru_cache(maxsize=None)
def stock_table(browser, archive_path):
    """A stock archive's table."""
    node = browser.resolve(archive_path)
    return table_at(browser, node.archive.name, node.entry.offset)


@functools.lru_cache(maxsize=None)
def table_at(browser, archive, at):
    """The table at a place in an archive; kept, since decrypting one takes seconds."""
    with open(browser.paths[archive], 'rb') as stock:
        return Table(true_plain(stock, at))


def stock_row(browser, archive_path, name, holds=MAP_BOX):
    """(table, row) of a stock file; holds: a column it has, since a map file and its models can share a name."""
    table = stock_table(browser, archive_path)
    names, held = column_index(table, NAME_COLUMN), column_index(table, holds)
    return table, next(r for r in range(table.header.rows)
                       if bytes(table.value(r, names)) == name and table.value(r, held) is not None)


def member(table, row, new, content, system_size, pairs, types=None):
    """One file for archive(): its table row made from a stock one by swapping the pairs, its lists and its content.
    types: names of the archetype files a map file needs, if not the stock row's."""
    values = [None if table.value(row, c) is None else replaced(bytes(table.value(row, c)), pairs)
              for c in range(len(table.columns))]
    present = [c.name_hash for i, c in enumerate(table.columns) if c.name_hash in LISTS and values[i] is not None]
    lists = {name: replaced(list_bytes(table, row, column_index(table, name)), pairs) for name in present}
    if types is not None:
        lists[MAP_TYPES] = struct.pack('<%dI' % len(types), *types)
        column = column_index(table, MAP_TYPES)
        values[column] = values[column][:8] + struct.pack('<I', len(types))
    record_shift = None
    if MAP_RECORDS in lists:
        column = column_index(table, MAP_RECORDS)
        record_shift = target(table, row, column) - _value_slot(table, row, column)[1]
    if short_name(values, table) is not None:
        values[column_index(table, JOAAT_COLUMN)] = struct.pack('<I', joaat(new))
    payload, descriptors = chunked(content, system_size)
    return Member(values, lists, record_shift, payload, descriptors, len(content), system_size, content)


def with_content(made, content):
    """The member with other content of the same size."""
    payload, descriptors = chunked(content, made.system_size)
    return made._replace(payload=payload, descriptors=descriptors, content=content)


def short_name(values, table):
    """The 32-bit name among a row's values, or None: a row can lack it, and an archive the column."""
    return next((value for value, c in zip(values, table.columns) if c.name_hash == JOAAT_COLUMN), None)


def row_order(member, table):
    """The game's order: rows without a 32-bit name first, by the 64-bit one, then the others by the 32-bit one."""
    short = short_name(member.values, table)
    if short is None:
        return 0, struct.unpack('<Q', member.values[column_index(table, NAME_COLUMN)])[0]
    return 1, struct.unpack('<I', short)[0]


def archive(table, members):
    """An archive holding the members; the table is the stock one their rows came from."""
    members = sorted(members, key=lambda m: row_order(m, table))
    location, compression = column_index(table, LOCATION_RESOURCE), column_index(table, COMPRESSION_RECORD)
    plain, s1, s2 = table.buf, table.header.section1_count, table.header.section2_size
    s1_at, s2_at = sections(table)
    header = bytearray(plain[:HEADER])
    header[ENCRYPTED_BYTE] = 0
    struct.pack_into('<I', header, ROWS_AT, len(members))
    trailing_from = len(table.columns) - table.header.trailing_columns
    columns = [(c.name_hash, c.element_size, i >= trailing_from) for i, c in enumerate(table.columns)]

    def rows_from(offset):
        for number, m in enumerate(members):
            values = list(m.values)
            for name in m.lists:     # equal values share one slot: the row number keeps those that will differ apart
                column = column_index(table, name)
                value = bytearray(values[column])
                struct.pack_into('<I', value, LISTS[name].offset_at, number)
                values[column] = bytes(value)
            tail = struct.unpack('<IHBB', values[compression])[2]
            values[compression] = struct.pack('<IHBB', number, len(m.descriptors) // 8, tail, MODE_LARGE_CHUNKS)
            flags = struct.unpack_from('<I', values[location])[0] & SYSTEM_FLAGS
            stock_location = struct.pack('<I', m.system_size | flags) + values[location][4:]
            values[location] = _relocated(LOCATION_RESOURCE, stock_location, offset, len(m.payload), m.size, False, True)
            offset += len(m.payload)
            yield values

    def table_at(offset):
        made = serialize_table(bytes(header), without_key(plain[s1_at:s1_at + 8 * s1]), bytes(plain[s2_at:s2_at + s2]),
                               columns, list(rows_from(offset)), table.header.index_width, table.header.align16,
                               {number: m.descriptors for number, m in enumerate(members)})
        for number, m in enumerate(members):
            made = attach_lists(made, number, m.lists, m.record_shift)
        return made

    return table_at(len(table_at(0))) + b''.join(m.payload for m in members)


def row_content(browser, archive_path, table, row):
    """The decoded bytes of a stock file, for one that shares its name with others and so has no path of its own."""
    node = browser.resolve(archive_path)
    return content_at(browser, node.archive.name, node.entry.offset, table, row)


def content_at(browser, archive, table_at, table, row):
    """The same for a table known by its place in the archive."""
    location = table.location(row)
    with open(browser.paths[archive], 'rb') as stock:
        stock.seek(table_at + location.offset)
        parts = [location.system_size, location.decoded_size - location.system_size]
        return decode_payload(stock.read(location.stored_size), location.decoded_size, parts)


def read_content(browser, path):
    """(content, system size) of a stock file."""
    node = browser.resolve(path)
    return node.archive.read(node.entry), node.entry.system_size


def read_map(browser, path):
    """(content, decoded tree, system size) of a stock map file."""
    content, system_size = read_content(browser, path)
    with open(rpf9_fs.PSO_NAMES) as names_file:
        return content, rpf9_fs.decode_json(content, json.load(names_file), system_size), system_size


def build_archive(browser, new, donor, place):
    donor_archive, donor_name = split_donor(donor)
    content, tree, system_size = read_map(browser, donor)
    pairs = replacements(content, tree, donor_name, new, place)
    moved = moved_content(content, pairs, instance_of(tree)['position'], place)
    table, row = stock_row(browser, donor_archive, donor_name)
    return archive(table, [member(table, row, new, without_lod_parent(moved, system_size), system_size, pairs)])


def write_pack(new, archives, out):
    """archives: {file name in the pack's levels folder: bytes}, mounted in this order. A lift file has all its names as one key."""
    pack = os.path.join(out, 'pack', new)
    os.makedirs(os.path.join(pack, 'levels'), exist_ok=True)
    for names, data in archives.items():
        for name in [names] if isinstance(names, str) else names:
            with open(os.path.join(pack, 'levels', name), 'wb') as f:
                f.write(data)
            print('%s: %d bytes' % (name, len(data)))
    write(os.path.join(pack, 'setup2.xml'), SETUP2.replace(EARLY_GROUP, GROUP).format(new=new))
    write(os.path.join(pack, 'content.xml'), CONTENT.format(new=new))
    items = ''.join(CHANGESET_ITEM.format(name=names, kind='') if isinstance(names, str)
                    else CHANGESET_ITEM.format(name=names[0], kind=FILE_KIND.format(kind=LIFT_FILE_TYPE)) for names in archives)
    write(os.path.join(pack, 'changesets', 'ccs_%s_vehicle.meta' % new), CHANGESET.format(new=new, items=items))


def main(new, donor, place, out):
    write_pack(new, {map_archive_name(new): build_archive(rpf9_fs.Browser(), new, donor, place)}, out)


if __name__ == '__main__':
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3:6]], sys.argv[6])
