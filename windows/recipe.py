"""Makes recipes of built packs: what a pack has of its own, and which bytes of the game's own files go in between.

A built pack holds copies of the game's models: the building without its fake doors, and the walls at other sizes. None of that belongs in a
download. A recipe names those files instead. The mod has the game load them on the player's computer, and makes the packs there (recipe.rs).

usage: recipe.py ZIP GAME_FILES [OWN]       ZIP: a release of upstream's; GAME_FILES: the folder of copies that a mod built with --copies made;
                                            OWN: a folder that copied_game.py built packs in, that come in place of upstream's or beside them
Writes windows/recipes/, with the checksum of the release in release.txt.
Or: recipe.py --homes GAME_FILES OWN OUT   only of the packs in OWN, into the folder OUT: homes to give out by themselves (upstream.py homes)
Needs OpenVI's rpf9_toc.py: set OPENVI. The packs are not encrypted, so no keys are needed.

A recipe is MAGIC, the size unpacked (4 bytes) and a zlib stream of:
  sources  count (2); each: name (1 + text), store (1), short name (4), name (8), size (4), CRC-32 (4)
  files    count (2); each: path in the pack (1 + text), kind (1):
    PLAIN    size (4), bytes
    ARCHIVE  table size (4), table, members (2); each: where in the table its place (4) and its list of chunks (4) are, size of the
             first part (4), of both (4), CRC-32 (4), commands
  commands end with 0. Each is a number: length * 2 for so many bytes that follow, or length * 2 + 1 for bytes of a source: then the source's
  number, and how much further it is than the last copy of that source ended (signed). All numbers of commands are LEB128.
"""
import hashlib
import io
import os
import struct
import sys
import tempfile
import types
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

MAGIC = b'VIR1'
PLAIN, ARCHIVE = 0, 1
CHUNK, BLOCK = 0x10000, 16
LOCATION, COMPRESSION, MODEL_SHADERS = 0xBA180AFB232D1B4B, 0xE0C12D7A5D4884C5, 0x97C27D974803FFEC
SHADER_LIST = 4                                          # the kind of that part of a table
PLACE_FORMATS = {1: '<B', 2: '<H'}                       # how a model names a shader, by the size in the list's flags
KEY = 16                                                 # a copy starts with so many bytes that are the same
STEP = 4
WORTH, DEFINITIONS_WORTH = 2048, 256                     # a file that gives less than this is not worth asking the game for
DEFINITIONS = 0x4A                                       # the store of the files of definitions: these are small
LEAST = 8                                                # shorter copies cost more than the bytes
ID_NAMES, IDS, SECTION_HEAD = b'LSNS', b'LGID', 16
LIFTS_AT, LIFT_BYTES, LIFTS_END = 0x3090, 128, 0x11D10
STOPS_AT, STOP_BYTES, STOPS_END = 0x12460, 112, 0x47590
LIFT_COUNT_AT, STOP_COUNT_AT = 0x47C18, 0x70


def toolset():
    """OpenVI's readers. Its decryption is not needed, nor what that needs."""
    root = Path(os.environ['OPENVI']) / 'openvi'
    sys.path[:0] = [str(root), str(root / 'psolib')]
    for name in ('rpf9_filecrypt', 'rpf9_decrypt'):
        stub = types.ModuleType(name)
        stub.__getattr__ = lambda wanted: object
        sys.modules.setdefault(name, stub)
    import rpf9_extract
    import rpf9_toc
    import rpf9_write
    return rpf9_toc.Table, rpf9_extract.decode_payload, rpf9_write._value_slot


def read_source(path):
    """(name, store, short name, name's hash, bytes) of a file that the mod copied."""
    data = path.read_bytes()
    store, short, name = struct.unpack_from('<IIQ', data)
    return path.stem, store, short, name, data[24:]


def number(value):
    out = bytearray()
    while value > 0x7F:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    return bytes((*out, value))


def signed(value):
    return number(value << 1 if value >= 0 else (-value << 1) - 1)


class Copier:
    """Finds what a file has in common with the sources."""

    def __init__(self, sources, keys=(KEY,)):
        """keys: how many bytes a copy starts with that are the same, the longest first."""
        self.keys, self.least = keys, min(LEAST, *keys)
        self.sources = [data for *_, data in sources]
        self.arrays = [np.frombuffer(data, np.uint8) for data in self.sources]
        self.places = {}
        for index, data in enumerate(self.sources):
            for size in keys:
                for at in range(0, len(data) - size + 1, STEP):
                    key = data[at:at + size]
                    if key.count(key[0]) != size:
                        self.places.setdefault(key, (index, at))
        self.used = {}

    def common(self, content, at, index, start):
        length, done, step, source = min(len(content) - at, len(self.arrays[index]) - start), 0, 64, self.arrays[index]
        while done < length:                                # in pieces that grow: most of what is the same is short, and the files are large
            end = min(done + step, length)
            other = content[at + done:at + end] != source[start + done:start + end]
            if other.any():
                return done + int(other.argmax())
            done, step = end, step * 8
        return length

    def commands(self, data):
        """The commands that make data."""
        content = np.frombuffer(data, np.uint8)
        same = next((i for i, source in enumerate(self.sources) if len(source) == len(data)), None)
        out, own, at, ends = bytearray(), bytearray(), 0, {}

        def flush():
            if own:
                out.extend(number(len(own) * 2) + own)
                own.clear()

        while at < len(data):
            index, start = same, at
            length = 0 if same is None or data[at:at + LEAST] != self.sources[same][at:at + LEAST] else self.common(content, at, same, at)
            for size in self.keys:
                if length < self.least and data[at:at + size] in self.places:
                    index, start = self.places[data[at:at + size]]
                    length = self.common(content, at, index, start)
            if length < self.least:
                own.append(data[at])
                at += 1
                continue
            flush()
            out += number(length * 2 + 1) + number(index) + signed(start - ends.get(index, 0))
            ends[index] = start + length
            self.used[index] = self.used.get(index, 0) + length
            at += length
        flush()
        return bytes(out) + b'\0'


def run(commands, sources):
    """What the commands make: the check that a recipe is right."""
    out, at, ends = bytearray(), 0, {}

    def take():
        nonlocal at
        value = shift = 0
        while True:
            byte = commands[at]
            at += 1
            value |= (byte & 0x7F) << shift
            shift += 7
            if byte < 0x80:
                return value

    while command := take():
        length = command >> 1
        if command & 1:
            index, moved = take(), take()
            start = ends.get(index, 0) + (moved >> 1 if not moved & 1 else -(moved + 1 >> 1))
            out += sources[index][start:start + length]
            ends[index] = start + length
        else:
            out += commands[at:at + length]
            at += length
    return bytes(out)


def without_stock_shaders(data, table, slot):
    """The table without the shaders of the stock archive that its models do not use: that list is most of its size.
    The list has a count (4 bytes), a version (4) and 8 bytes for each shader, in order of the second half. Models name theirs by place."""
    header, out = table.header, bytearray(data[:table.header.toc_end])
    align = 16 if header.align16 else 8
    start = (64 + 8 * header.section1_count + 8 * header.align16 + 7) & -align
    at = next((start + where for kind, _, where in struct.iter_unpack('<HHI', data[64:64 + 8 * header.section1_count]) if kind == SHADER_LIST), None)
    if at is None:
        return out
    count = struct.unpack_from('<I', out, at)[0]
    column = next((i for i, c in enumerate(table.columns) if c.name_hash == MODEL_SHADERS), None)
    places = {}
    if column is not None:
        for row in range(header.rows):
            if table.value(row, column) is not None:
                value = slot(table, row, column)[1]
                offset, length, flags = struct.unpack_from('<IHH', out, value)
                size = flags >> 13
                if size not in PLACE_FORMATS:
                    raise ValueError('a list of shaders of an unknown form: %#x' % flags)
                places.update(dict.fromkeys(range(value + offset, value + offset + size * length, size), PLACE_FORMATS[size]))
    used = sorted({struct.unpack_from(form, out, place)[0] for place, form in places.items()})
    if used and used[-1] >= count:
        raise ValueError('a model uses shader %d of %d' % (used[-1], count))
    for place, form in places.items():
        struct.pack_into(form, out, place, used.index(struct.unpack_from(form, out, place)[0]))
    first = at + 8
    kept = b''.join(data[first + 8 * index:first + 8 * index + 8] for index in used)
    out[first:first + 8 * count] = kept + bytes(8 * count - len(kept))
    struct.pack_into('<I', out, at, len(used))
    return out


def without_stock_lifts(data):
    """The lift file without the lifts of the game that are still in it, though its list no longer has them, and the names."""
    out = bytearray(data)
    lifts = struct.unpack_from('<H', out, LIFT_COUNT_AT)[0]
    stops = sum(struct.unpack_from('<H', out, LIFTS_AT + LIFT_BYTES * i + STOP_COUNT_AT)[0] for i in range(lifts))
    for start, end in ((LIFTS_AT + LIFT_BYTES * lifts, LIFTS_END), (STOPS_AT + STOP_BYTES * stops, STOPS_END)):
        out[start:end] = bytes(end - start)
    at = struct.unpack_from('>I', out, 4)[0]
    while at < len(out):
        size = struct.unpack_from('>I', out, at + 4)[0]
        if out[at:at + 4] in (ID_NAMES, IDS):
            out[at + SECTION_HEAD:at + size] = bytes(size - SECTION_HEAD)
        at += size
    return bytes(out)


def text(value):
    return bytes((len(value.encode()),)) + value.encode()


def archive(data, copier, tools):
    table_of, decode, slot = tools
    table = table_of(data)
    columns = {column.name_hash: i for i, column in enumerate(table.columns)}
    out = without_stock_shaders(data, table, slot)
    members = []
    for row in range(table.header.rows):
        place = table.location(row)
        stored = data[place.offset:place.offset + place.stored_size]
        second = place.decoded_size - place.system_size
        content = decode(stored, place.decoded_size, [place.system_size, second] if place.system_size and second else None)
        record = slot(table, row, columns[LOCATION])[1]
        chunks_slot = slot(table, row, columns[COMPRESSION])[1]
        chunks, count = struct.unpack_from('<IH', data, chunks_slot)
        expected = -(-place.system_size // CHUNK) + -(-second // CHUNK)
        if count != expected or struct.unpack_from('<2I', data, record + 8) != (place.stored_size // BLOCK, place.offset // BLOCK):
            raise ValueError('row %d is not stored as expected: %d chunks, not %d' % (row, count, expected))
        out[record + 8:record + 16] = bytes(8)
        out[chunks_slot + chunks:chunks_slot + chunks + 8 * count] = bytes(8 * count)
        commands = copier.commands(content)
        if run(commands, copier.sources) != content:
            raise ValueError('row %d: the recipe makes something else' % row)
        members.append(struct.pack('<5I', record, chunks_slot + chunks, place.system_size, place.decoded_size, zlib.crc32(content)) + commands)
    return struct.pack('<I', len(out)) + bytes(out) + struct.pack('<H', len(members)) + b''.join(members)


def recipe(pack, interior, sources, tools, keys=(KEY,)):
    """(the recipe's bytes, the names of the sources it uses). keys: as for a Copier; with others than the usual, no source is too small to ask for."""
    copier = Copier(sources, keys)
    files = [text('interior.json') + bytes((PLAIN,)) + struct.pack('<I', len(interior)) + interior] if interior else []      # none: the pack of the map
    for path in sorted(p for p in pack.rglob('*') if p.is_file()):
        data, name = path.read_bytes(), path.relative_to(pack).as_posix()
        if path.suffix == '.rpf':
            files.append(text(name) + bytes((ARCHIVE,)) + archive(data, copier, tools))
        else:
            if path.name.startswith('elevators'):
                data = without_stock_lifts(data)
            files.append(text(name) + bytes((PLAIN,)) + struct.pack('<I', len(data)) + data)
    if keys == (KEY,) and (few := {index for index, length in copier.used.items() if length < (DEFINITIONS_WORTH if sources[index][1] == DEFINITIONS else WORTH)}):
        kept = [source for index, source in enumerate(sources) if index in copier.used and index not in few]
        return recipe(pack, interior, kept, tools)
    # A source that is not used keeps its number, with a size of 0: the mod then does not ask for it.
    listed = [text(name) + struct.pack('<BIQII', store, short, full, *((len(data), zlib.crc32(data)) if i in copier.used else (0, 0)))
              for i, (name, store, short, full, data) in enumerate(sources)]
    body = struct.pack('<H', len(sources)) + b''.join(listed) + struct.pack('<H', len(files)) + b''.join(files)
    return MAGIC + struct.pack('<I', len(body)) + zlib.compress(body, 9), [sources[i][0] for i in sorted(copier.used)]


def own_packs(own, usual, interiors=None):
    """{name: what one() needs} of the packs that copied_game.py built. interiors: of upstream's, for a pack without its own."""
    packs = {}
    for pack in (Path(own) / 'pack').iterdir():
        data_file = Path(own) / (pack.name + '.json')
        packs[pack.name] = (pack, data_file if data_file.is_file() else interiors[pack.name][1],
                            list(dict.fromkeys(usual + (Path(own) / (pack.name + '.sources')).read_text().split())))
    return packs


def write(packs, game_files, out):
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob('*.recipe'):
        if old.stem != 'vi_map':                         # map_pack.py makes that one
            old.unlink()
    with ProcessPoolExecutor(max_workers=int(os.environ.get('WORKERS', 4))) as pool:
        for job in [pool.submit(one, *packs[name], game_files) for name in sorted(packs)]:
            name, made, size, used = job.result()
            (out / (name + '.recipe')).write_bytes(made)
            print('%s: %d bytes for %d; from %s' % (name, len(made), size, ', '.join(used)))


def usual_sources():
    return [line.split()[-1] for line in Path(__file__).with_name('copies.txt').read_text().splitlines()]


def main(release_zip, game_files, own=None):
    data, out = Path(release_zip).read_bytes(), Path(__file__).resolve().parent / 'recipes'
    usual = usual_sources()
    with tempfile.TemporaryDirectory() as folder:
        zipfile.ZipFile(io.BytesIO(data)).extractall(folder)
        release = next(Path(folder).iterdir())
        packs = {pack.name: (pack, release / 'mods/addon-packs/interiors' / (pack.name + '.json'), usual)
                 for pack in (release / 'game/pack').iterdir() if (pack / 'setup2.xml').is_file()}
        if own:
            packs.update(own_packs(own, usual, packs))
        write(packs, game_files, out)
    (out / 'release.txt').write_text(hashlib.sha256(data).hexdigest() + '\n', newline='\n')


def one(pack, interior, names, game_files):
    sources = [read_source(Path(game_files) / (name + '.bin')) for name in names]
    made, used = recipe(pack, interior.read_bytes(), sources, toolset())
    return pack.name, made, sum(p.stat().st_size for p in pack.rglob('*') if p.is_file()), used


if __name__ == '__main__':
    if sys.argv[1:2] == ['--homes'] and len(sys.argv) == 5:
        write(own_packs(sys.argv[3], usual_sources()), sys.argv[2], Path(sys.argv[4]))
    elif len(sys.argv) in (3, 4):
        main(*sys.argv[1:])
    else:
        sys.exit(__doc__)
