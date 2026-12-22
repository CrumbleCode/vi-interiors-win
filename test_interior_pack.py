"""Checks of a pack built by build_interior_pack.py. usage: test_interior_pack.py NEW DONOR X Y Z ARCHETYPE_FILE PACK_DIR
(ARCHETYPE_FILE: the name of the file that defines the donor's interior, e.g. int_brm_2)

The archive goes through the game's own table loader, emulated: it must accept the table and change nothing.
Then the placement is read back and compared with the stock interior it was copied from.
"""
import json
import os
import struct
import sys

from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

import build_interior_pack as pack
import rpf9_fs
from rpf9_clone import chunk_descriptors
from rpf9_decrypt import Rpf9Cipher, SENTINEL, WORK
from rpf9_extract import decode_payload
from rpf9_namehash import name_hash
from rpf9_rename import joaat
from rpf9_toc import LOCATION_RESOURCE, Table
from rpf9_write import COMPRESSION_RECORD, NAME_COLUMN

DECRYPT_TABLE, SIGNATURE_CHECK = 0x1408EC210, 0x1428CE530
RETURN_ONE = bytes.fromhex('b801000000c3')     # the mod's patch of the signature check
WHOLE_TABLE, VERIFY = 1, 1                     # table mode with the trailing part; signature check asked for
MILLIMETRE = 1e-3


def call(emulator, function, *arguments):
    uc = emulator.uc
    uc.mem_write(emulator.stack_top - 8, struct.pack('<Q', SENTINEL))
    uc.reg_write(UC_X86_REG_RSP, emulator.stack_top - 8)
    for register, value in zip((UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9), arguments):
        uc.reg_write(register, value)
    uc.emu_start(function, SENTINEL, count=1_000_000)
    return uc.reg_read(UC_X86_REG_RAX)


def loaded_by_game(table_bytes):
    """(accepted, table bytes afterwards) of the game's loader on this table."""
    emulator = Rpf9Cipher()
    emulator.uc.mem_write(SIGNATURE_CHECK, RETURN_ONE)
    split = struct.unpack_from('<I', table_bytes, 8)[0]
    view, table_at, trailing_at = WORK + 0x1000, WORK + 0x40000, WORK + 0x80000
    emulator.uc.mem_write(table_at, table_bytes[:split])
    emulator.uc.mem_write(trailing_at, table_bytes[split:])
    # the view sub_141FB2780 makes (it uses AVX, which the emulator lacks): mode, header, sections, trailing part
    offsets = Table(table_bytes).offsets['descriptors']
    section2_size = struct.unpack_from('<I', table_bytes, 28)[0]
    sections = pack.sections(Table(table_bytes))
    assert sections[1] + section2_size <= offsets
    emulator.uc.mem_write(view, struct.pack('<IIQQQ', WHOLE_TABLE, 0, table_at, *(table_at + s for s in sections)))
    emulator.uc.mem_write(view + 56, struct.pack('<Q', trailing_at))
    accepted = call(emulator, DECRYPT_TABLE, view, VERIFY) & 0xFF
    after = emulator.uc.mem_read(table_at, split) + emulator.uc.mem_read(trailing_at, len(table_bytes) - split)
    return accepted == 1, bytes(after)


def lists_of(table, row):
    return {name: pack.list_bytes(table, row, pack.column_index(table, name)) for name in pack.LISTS
            if name in {c.name_hash for c in table.columns} and table.value(row, pack.column_index(table, name)) is not None}


def check(name, passed, detail=''):
    print('%s  %s %s' % ('PASS' if passed else 'FAIL', name, detail))
    return passed


def main(new, donor_path, place, archetype_file, folder):
    donor_name = pack.split_donor(donor_path)[1]
    archive = open(os.path.join(folder, 'levels', new + '_metadata.rpf'), 'rb').read()
    table_bytes = archive[:struct.unpack_from('<I', archive, 4)[0]]
    accepted, after = loaded_by_game(table_bytes)
    ok = check("the game's loader accepts the table", accepted)
    ok &= check('and leaves every byte as written', after == table_bytes)

    table = Table(table_bytes)
    ok &= check('one member, under the new name',
                table.header.rows == 1 and bytes(table.value(0, pack.column_index(table, NAME_COLUMN))) == name_hash(new))

    names = json.load(open(rpf9_fs.PSO_NAMES))
    browser = rpf9_fs.Browser()
    donor = browser.resolve(donor_path)
    stock_bytes = donor.archive.read(donor.entry)
    location = table.location(0)
    new_bytes = decode_payload(archive[location.offset:location.offset + location.stored_size], location.decoded_size)
    stock = rpf9_fs.decode_json(stock_bytes, names, donor.entry.system_size)
    placed = rpf9_fs.decode_json(new_bytes, names, location.system_size)
    old, copy = pack.instance_of(stock), pack.instance_of(placed)
    ok &= check('same interior archetype', old['0xc8a7b90a'] == copy['0xc8a7b90a'], copy['0xc8a7b90a'])
    stock_things, new_things = stock[pack.ENTITIES], placed[pack.ENTITIES]
    ok &= check('everything beside the interior came along (its doors)',
                [e['0xc8a7b90a'] for e in stock_things] == [e['0xc8a7b90a'] for e in new_things], '%d entities' % len(new_things))
    ok &= check('every entity has an id of its own', not {e['id'] for e in stock_things} & {e['id'] for e in new_things}
                and len({e['id'] for e in new_things}) == len(new_things))
    ok &= check('the interior stands where asked',
                all(abs(a - b) < MILLIMETRE for a, b in zip(copy['position'], place)), copy['position'])
    move = [b - a for a, b in zip(old['position'], copy['position'])]
    pairs = [(stock[k], placed[k]) for k in pack.BOXES] + [(a['position'], b['position']) for a, b in zip(stock_things, new_things)]
    ok &= check('boxes and doors moved with it',
                all(abs(b - a - m) < 2 * MILLIMETRE for old_at, new_at in pairs for a, b, m in zip(old_at, new_at, move)))
    left_behind = [offsets[0] for offsets in pack.positions_in(new_bytes, old['position'])]
    arrived = len(list(pack.positions_in(new_bytes, place)))
    ok &= check('as many positions round the new place as round the old one',
                arrived == len(list(pack.positions_in(stock_bytes, old['position']))), arrived)
    ok &= check("no position is left at the donor's place", not left_behind, left_behind)

    parent = {'0x84799847': -1, '0xd89231bd': -1, '0x6c8f1715': '0x7d934f41'}      # as in stock interiors with no stand-in
    ok &= check('the interior is not tied to the stand-in at the donor\'s place',
                all(copy[field] == value for field, value in parent.items()) and copy['0xee70ddd8']['id'] == [])
    linked_fields = {*parent, '0xee70ddd8', 'id', 'position'}
    changed = {field for field in old if old[field] != copy[field]}
    ok &= check('nothing else about the interior changed', changed <= linked_fields, sorted(changed))

    descriptors = chunk_descriptors(table_bytes, table, 0, pack.column_index(table, COMPRESSION_RECORD))
    chunk_sizes = [16 * (d & 0xFFFFFF) for d, in struct.iter_unpack('<Q', descriptors)]      # decoded bytes
    chunk_ends = [sum(chunk_sizes[:i + 1]) for i in range(len(chunk_sizes))]
    ok &= check('the system and graphics parts are stored in separate chunks',
                location.system_size in chunk_ends and chunk_ends[-1] == location.decoded_size, chunk_sizes)
    ok &= check('and nothing but the copied file is stored', len(archive) == location.offset + location.stored_size)

    interior = table.value(0, pack.column_index(table, pack.INTERIOR))
    ok &= check("the table's interior record has the new height",
                abs(struct.unpack_from('<f', interior, 40)[0] - copy['position'][2]) < MILLIMETRE)
    kinds = lists_of(table, 0)[pack.MAP_RECORDS]
    linked = [d for d, in struct.iter_unpack('<q', lists_of(table, 0)[pack.INTERIOR])]
    ok &= check('the table links the interior to outer doors that are there', set(linked) <= {e['id'] for e in new_things}, len(linked))
    ok &= check('no list still names the donor', donor_name not in table_bytes and donor_name not in kinds)
    types_slot = pack._value_slot(table, 0, pack.column_index(table, pack.MAP_TYPES))[1]
    _, types_offset, types_count = struct.unpack_from('<III', table_bytes, types_slot)     # as sub_1423D14C0 reads it
    types = struct.unpack_from('<%dI' % types_count, table_bytes, types_slot + types_offset)
    ok &= check('it names the archetype file its interior is defined in', joaat(archetype_file) in types,
                [hex(t) for t in types])
    slot = pack._value_slot(table, 0, pack.column_index(table, pack.MAP_RECORDS))[1]
    count = struct.unpack_from('<I', table_bytes, slot + 4)[0]
    start = pack.target(table, 0, pack.column_index(table, pack.MAP_RECORDS))
    entries = [struct.unpack_from('<III', table_bytes, start + 12 * i) for i in range(count)]
    ok &= check('both packed records lie inside the table',
                count == 2 and all(start < slot + at and slot + at + size <= len(table_bytes) for _, at, size in entries))
    setup = open(os.path.join(folder, 'setup2.xml'), encoding='utf-8-sig').read()
    ok &= check('the pack mounts at level load, not at start-up',
                '<NameHash>%s</NameHash>' % pack.GROUP in setup and pack.EARLY_GROUP not in setup, pack.GROUP)
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    if len(sys.argv) != 8:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3:6]], *sys.argv[6:8]))
