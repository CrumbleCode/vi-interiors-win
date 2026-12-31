"""Lets upstream's tools build interiors from copies of the game's files, without the game's archives and without its keys.

The tools want two things of the game: files, which a mod built with --copies makes (README.md, "New recipes"), and rows of the tables of its
archives. The rows of all that upstream has used are in its own releases, each under the name of the copy that was made from it.

usage: copied_game.py COPIES TABLES RELEASE LISTS ID LAYOUT.json OUT [--as-upstream]       writes OUT/pack/int_ID
       COPIES: the folder of copies; TABLES: a folder of tables of the game's archives, *.toc; RELEASE: a release of upstream's, unpacked; LISTS: the folder of its lists
"""
import functools
import hashlib
import math
import os
import pickle
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for name in ('RPF9_GAME', 'RPF9_EXE', 'RPF9_KEYBANK', 'RPF9_CRYPT_CFG', 'VI_MAPDUMP'):
    os.environ.setdefault(name, str(HERE))               # the tools want them set; nothing here uses them
sys.path[:0] = [str(HERE), str(ROOT)]
import recipe  # noqa: E402

recipe.toolset()
import build_interior_pack as pack  # noqa: E402
import build_layout_pack as layout_pack  # noqa: E402
import build_room_pack as room_pack  # noqa: E402
import pso_decode  # noqa: E402
from pres_decode import ParsedResource  # noqa: E402
import room_collision  # noqa: E402
import fewer  # noqa: E402
import rooms  # noqa: E402
import rpf9_bounds  # noqa: E402
import solid_copy  # noqa: E402
import panel  # noqa: E402
import whole_floor  # noqa: E402
from rpf9_namehash import name_hash  # noqa: E402
from rpf9_rename import joaat  # noqa: E402
from rpf9_toc import Table  # noqa: E402

VERSION_OF_STORE = {0x02: '2', 0x04: '4', 0x06: '6', 0x0B: '11', 0x49: '73', 0x4A: '74'}
HEAD = 24                                                # bytes before the file in a copy
SIMPLEST = 'asylum'                                      # an interior with one door and no building
PAPER_ONLY = 'paper'                                     # held by a row that is only good for its textures


class Renamed:
    """A table of which some rows have the names, and the lists, that they have in the game."""

    def __init__(self, table):
        self.table, self.values, self.lists = table, {}, {}

    def __getattr__(self, name):
        return getattr(self.table, name)

    def value(self, row, column):
        return self.values.get((row, column), self.table.value(row, column))


class CannotCarry(ValueError):
    pass


class Definition(bytes):
    """A model's record from a file of definitions, that takes along what it points to: its lamps, its seats and so on."""
    source = None                                        # the parsed file it is from

    def carried(self, writer):
        """The record for the file that writer makes, with all that written there."""
        at = layout_pack.field_offsets(self.source.structs[layout_pack.MODEL_TYPE])[layout_pack.EXTENSIONS]
        out = bytearray(self)
        reference, count = struct.unpack_from('<QH', self, at)
        if count:
            pointers = [carry_pointer(self.source, writer, struct.unpack_from('<Q', self.source.data, self.source.ref_position(reference) + 8 * i)[0]) for i in range(count)]
            struct.pack_into('<QHH', out, at, writer.add_pointers(writer.block_of(room_pack.POINTERS), pointers), count, count)
        return bytes(out)


def carry_pointer(source, writer, reference):
    if not reference:
        return 0
    kind = source.blocks[(reference & 0xFFFFF) - 1]['type']
    at = source.ref_position(reference)
    return writer.add(block_for(writer, kind), carry(source, writer, kind, at))


def block_for(writer, kind):
    try:
        return writer.block_of(kind)
    except StopIteration:
        raise CannotCarry('no block of %#x' % kind) from None


def carry(source, writer, kind, at):
    """A record of another file, with what it points to written into this one."""
    form = source.structs[kind]
    if writer.resource.structs.get(kind, {}).get('members') != form['members']:
        raise CannotCarry('%#x is another thing there' % kind)
    out = bytearray(source.data[at:at + form['size']])
    for member in form['members']:
        name, place, code, index, of = struct.unpack('<IIHHI', member)
        code = pso_decode.base_type(code)
        if name == pso_decode.ARRAY_MARKER:
            continue
        if code == pso_decode.T_STRUCT:
            if of not in source.structs:
                raise CannotCarry('%#x of an unknown kind' % name)
            out[place:place + source.structs[of]['size']] = carry(source, writer, of, at + place)
        elif code == pso_decode.T_POINTER:
            struct.pack_into('<Q', out, place, carry_pointer(source, writer, struct.unpack_from('<Q', out, place)[0]))
        elif code in (pso_decode.T_ARRAY16, pso_decode.T_ARRAY):
            count, reference = struct.unpack_from('<I4xQ', out, place) if code == pso_decode.T_ARRAY else struct.unpack_from('<QH', out, place)[::-1]
            if count:
                _, _, item, _, item_of = struct.unpack('<IIHHI', form['members'][index])
                first, block = source.ref_position(reference), source.blocks[(reference & 0xFFFFF) - 1]['type']
                if pso_decode.base_type(item) == pso_decode.T_STRUCT:
                    size = source.structs[item_of]['size']
                    data = b''.join(carry(source, writer, item_of, first + size * i) for i in range(count))
                else:
                    size = pso_decode.primitive_size(pso_decode.base_type(item))
                    if size is None or pso_decode.base_type(item) in (pso_decode.T_POINTER, pso_decode.T_CSTRING, pso_decode.T_STRING, *pso_decode.CONTAINER_SIZES):
                        raise CannotCarry('a list of %#x' % item)
                    data = source.data[first:first + size * count]
                struct.pack_into('<Q', out, place + (8 if code == pso_decode.T_ARRAY else 0), writer.add(block_for(writer, block), data))
        elif code == pso_decode.T_STRING:
            if not out[place + 15] & pso_decode.INLINE_STRING_BIT and struct.unpack_from('<H', out, place + 8)[0]:
                raise CannotCarry('a long text')
        elif code == pso_decode.T_FIXED_ARRAY:           # in the record itself, so many as `of` says
            _, _, item, _, item_of = struct.unpack('<IIHHI', form['members'][index])
            if pso_decode.base_type(item) == pso_decode.T_STRUCT:
                size = source.structs[item_of]['size']
                for i in range(of):
                    out[place + size * i:place + size * (i + 1)] = carry(source, writer, item_of, at + place + size * i)
            elif pso_decode.base_type(item) not in pso_decode.PRIMITIVES and item & 0xFF not in (pso_decode.NAMESPACED_HASH_LOW, pso_decode.NAMESPACED_HASH64_LOW) \
                    and pso_decode.base_type(item) not in pso_decode.ENUM_SIZES:
                raise CannotCarry('a row of %#x' % item)
        elif code == pso_decode.T_CSTRING or code in pso_decode.CONTAINER_SIZES or code == pso_decode.T_COUNTED_ARRAY:
            if any(out[place:place + 8]):
                raise CannotCarry('%#x of kind %#x' % (name, code))
    return bytes(out)


COLOUR = 0x3C852527                                      # of a placed model: which row of its colour table it is shown in


def entity_record(template, offsets, new, index, item, real=layout_pack.entity_record):
    """As upstream's, but an item can have a "tint", the number of its colour. Most furniture, doors and papers have several; 0 is the plain one."""
    out = bytearray(real(template, offsets, new, index, item))
    if item.get('tint'):
        struct.pack_into('<I', out, offsets[COLOUR], item['tint'])
    return bytes(out)


layout_pack.entity_record = entity_record
CORE, SKIN = 0.9, 0.003                                  # how thick the solid wall in a coloured one is; metres that the colour is before the plaster
PLASTER_THICK = 0.21                                     # of rooms.WALL


def with_colours(items):
    """Walls that have a "tint" as well as a paper, as two things: a solid wall, a little thinner, and round it a panel that can have a colour."""
    out = []
    for item in items:
        if item['model'] != rooms.WALL or 'tint' not in item or item.get('paper') not in panel.HOSTS:
            out.append(item)
            continue
        along, thick, high = item['stretch']
        out.append({k: v for k, v in item.items() if k not in ('paper', 'paper_at', 'tint')} | {'stretch': [along, round(thick * CORE, 5), high], 'core': True})
        out.append({'model': item['paper'], 'position': item['position'], 'rotation': item['rotation'], 'scale': [1, 1], 'tint': item['tint'],
                    'stretch': [round(rooms.WALL_LONG * along, 4), round(PLASTER_THICK * thick + 2 * SKIN, 4), round(rooms.WALL_HIGH * rooms.PLASTERED * high, 4)]})
    return out


def read_models(path, wanted, real=layout_pack.read_models):
    """As upstream's; a host of panels has the box of one of a metre, as the "stretch" is its size."""
    return {name: model._replace(low=panel.UNIT[0], high=panel.UNIT[1]) if name in panel.HOSTS else model for name, model in real(path, wanted).items()}


def copied_model(browser, folder, model, name, change, real=layout_pack.copied_model):
    if model not in panel.HOSTS:
        return real(browser, folder, model, name, change)
    size = change.__defaults__[0].stretch                # the copy that it is made for
    return real(browser, folder, model, name, lambda data, system_size: panel.panel(data, system_size, size, panel.HOSTS[model]))


@functools.lru_cache(maxsize=64)
def definitions_in(content, system_size):
    """{number of a model: where its definition starts}, field offsets and the size of one, for a stock file of definitions."""
    resource = layout_pack.ParsedResource(content, system_size=system_size)
    definition = resource.structs[layout_pack.MODEL_TYPE]
    offsets, size = layout_pack.field_offsets(definition), definition['size']
    at_name, starts = offsets[layout_pack.MODEL_NAME], {}
    for block in resource.blocks:
        if block['type'] == layout_pack.MODEL_TYPE:
            for at in range(block['pos'], block['pos'] + block['size'], size):
                starts.setdefault(bytes(content[at + at_name:at + at_name + 8]), at)
    return starts, offsets, size


def stock_definition(browser, path, model):
    """As upstream's, which goes through the whole file for each model; a shop has some 300 kinds of things from a few files."""
    content, system_size = pack.read_content(browser, path)
    content = bytes(content)
    starts, offsets, size = definitions_in(content, system_size)
    start = starts[layout_pack.name_hash(model)]
    record = content[start:start + size]
    return record, offsets, struct.unpack_from('<QH', record, offsets[layout_pack.EXTENSIONS])[1] > 0


def definition_record(browser, path, model, stretch, name, drop_extensions=False, real=layout_pack.definition_record):
    out = real(browser, path, model, stretch, name, drop_extensions)
    if model not in panel.HOSTS:
        return out
    out, offsets = bytearray(out), layout_pack.stock_definition(browser, path, model)[1]
    low, high = panel.roomy(*([v * f for v, f in zip(corner, stretch)] for corner in panel.UNIT))
    for field, values in ((layout_pack.BOX_MIN, low), (layout_pack.BOX_MAX, high), (layout_pack.CENTRE, [(a + b) / 2 for a, b in zip(low, high)])):
        struct.pack_into('<3f', out, offsets[field], *values)
    struct.pack_into('<f', out, offsets[layout_pack.RADIUS], math.dist(low, high) / 2)
    return bytes(out)


def placed_items(items, copies, real=layout_pack.placed_items):
    """As upstream's; what has "at_door" goes with the outer doors, on the open map: while a door is shut the game shows nothing of what is in an
    interior from outside, so one looked past the door through the building. Its models are in the interior's own file, which the map file loads too."""
    return [{**item, 'outside': True, 'made_of': old['model']} if item.get('at_door') else item for old, item in zip(items, real(items, copies))]


def corners(item, models, real=layout_pack.corners):
    return real({**item, 'model': item.get('made_of', item['model'])}, models)


def sized(data, system_size, copy, real=layout_pack.sized):
    """As upstream's, but a floor that is laid in a room is one whole rectangle, without the notches and the ends that it has in the game."""
    part = whole_floor.rectangle_of(copy.model) if copy.place and not copy.paper else None
    if part is None:
        return real(data, system_size, copy)
    made = solid_copy.stretched(whole_floor.whole(data, system_size, *part), system_size, copy.stretch)
    return layout_pack.floor_pattern.lay(layout_pack.floor_pattern.bare(data, system_size), made, system_size, copy.place, [layout_pack.rotated(copy.rotation, axis) for axis in layout_pack.AXES])


layout_pack.sized = sized
layout_pack.read_models, layout_pack.copied_model, layout_pack.definition_record, layout_pack.placed_items = read_models, copied_model, definition_record, placed_items
layout_pack.corners = corners
layout_pack.stock_definition = stock_definition


PANELS = ' 3'                                            # which make of panel.py's: count on when it makes them otherwise


def same_names(new, items, real=layout_pack.copies_of):
    """As upstream's, but a copy has one name in all buildings: {Copy: name}. The game takes the first that it finds of a name, so a panel has another
    name since panel.py makes it otherwise: beside a building of an older release it was that one's panel."""
    return {copy: 'vi_solid_' + hashlib.sha256((repr(tuple(copy)) + PANELS * (copy.model in panel.HOSTS)).encode()).hexdigest()[:20] for copy in real(new, items)}


upstream_names = layout_pack.copies_of                   # those in its releases
layout_pack.copies_of = same_names


def cut_boxes(layout, real=room_pack.cut_boxes):
    """As upstream's, but of glass that goes on under the floor all is cut out, not only what is above it. A window that went with the box behind it
    (facade.without_pockets) has no glass left to cut."""
    gone = lambda o: o.get('window') and any(all(a - 0.005 <= u and v <= b + 0.005 for a, b, u, v in zip(box['low'], box['high'], o['low'], o['high'])) for box in layout['cutout']['boxes'])
    return real({**layout, 'openings': [{**o, 'low': [*o['low'][:2], min(o['pane'], o['low'][2])]} if 'pane' in o else o for o in layout['openings'] if not gone(o)]})


room_pack.cut_boxes = cut_boxes


BESIDE = 100                                             # how much worse it is that an opening lies beside a wall than that it lies before it


def box_at(boxes, opening):
    """As upstream's, but the wall that an opening lies before goes first: with a deep reveal the end of the next room's wall can be nearer, and then
    the hole was made there and one walked into the wall."""
    axis, top, low, high = opening
    middle, across = (low + high) / 2, [k for k in range(3) if k != axis]

    def distance(box):
        out = middle - np.clip(middle, *box)
        return math.hypot(*(BESIDE * out[across]), middle[axis] - box[1 if top else 0][axis])
    return min(range(len(boxes)), key=lambda i: distance(boxes[i]))


room_pack.box_at = box_at


def collision_file(donor, rooms, real=room_collision.collision_file, plates=room_collision.plates):
    """As upstream's, but the ceiling of a room under another storey lies under the floor of that storey, not on it: where the storey is set back,
    before the doors of a balcony, one stood 20 cm above the floor and could not come in."""
    highest = max(high[2] for parts, _ in rooms for _, high, _ in parts)

    def lower(low, high, openings, corners=room_collision.THICKNESS):
        down = np.array([0, 0, room_collision.THICKNESS]) if high[2] < highest - 1 else 0
        return [(a - down, b - down, surface) if a[2] == high[2] else (a, b, surface) for a, b, surface in plates(low, high, openings, corners)]
    room_collision.plates = lower
    try:
        return real(donor, rooms)
    finally:
        room_collision.plates = plates


room_collision.collision_file = collision_file


def stretch_collision(edit, real=solid_copy.stretch_collision):
    """As upstream's, but also of a model whose collision is of points, as that of the stairs: those are whole steps of a size, from a place. Round parts, as
    its banisters, keep how thick they are."""
    resource, data = edit.resource, edit.resource.data
    root = resource.deref(solid_copy.COLLISION_AT)
    children = resource.deref(root + solid_copy.CHILDREN_AT) if root is not None and data[root + solid_copy.TYPE_AT] == solid_copy.COMPOSITE else None
    count = struct.unpack_from('<H', data, root + solid_copy.CHILD_COUNT_AT)[0] if children is not None else 0
    parts = [resource.deref(children + 8 * i) for i in range(count)]
    if not any(data[part + solid_copy.TYPE_AT] == rpf9_bounds.GEOMETRY for part in parts):
        return real(edit)
    if any(data[part + solid_copy.TYPE_AT] != rpf9_bounds.GEOMETRY for part in parts) or resource.deref(root + solid_copy.TREE_AT) is not None:
        raise ValueError('a collision of points and of other things together is not supported')
    for i, part in enumerate(parts):
        edit.scale(part + rpf9_bounds.SCALE_AT)
        edit.scale(part + rpf9_bounds.OFFSET_AT)
        edit.scale(resource.deref(root + solid_copy.TRANSFORMS_AT) + solid_copy.TRANSFORM * i + 48)
    for at in (root, *parts):
        low, high = edit.vector(at + solid_copy.BOX_MIN_AT), edit.vector(at + solid_copy.BOX_MAX_AT)
        for field in (solid_copy.BOX_MIN_AT, solid_copy.BOX_MAX_AT, solid_copy.CENTRE_AT, solid_copy.MASS_CENTRE_AT):
            edit.scale(at + field)
        edit.put(at + solid_copy.RADIUS_AT, [float(np.linalg.norm((high - low) * edit.factors)) / 2])


solid_copy.stretch_collision = stretch_collision


class Writer(layout_pack.BlockWriter):
    def add(self, number, data):
        return super().add(number, data.carried(self) if isinstance(data, Definition) else data)

    def overwrite(self, number, index, record):
        return super().overwrite(number, index, record.carried(self) if isinstance(record, Definition) else record)


def key_of(name):
    return bytes.fromhex(name[1:]) if name.startswith('#') else name_hash(name)


def heads(copies):
    """[(path, what is before the file in it)] of all copies. There are thousands, so what was read is kept beside them."""
    kept = Path(copies) / 'heads.index'
    known = pickle.loads(kept.read_bytes()) if kept.exists() else {}
    found, new = {}, 0
    with os.scandir(copies) as there:
        for one in there:
            if one.name.endswith('.bin'):
                stat = one.stat()
                key = one.name, stat.st_size, stat.st_mtime_ns
                if key not in known:
                    with open(one.path, 'rb') as file:
                        known[key] = struct.unpack('<II8sQ', file.read(HEAD))
                    new += 1
                found[key] = known[key]
    if new:
        part = kept.with_suffix('.%d' % os.getpid())
        part.write_bytes(pickle.dumps(found))
        try:
            part.replace(kept)
        except OSError:                                  # another one that runs beside this has it open, and writes the same
            part.unlink(missing_ok=True)
    return [(Path(copies) / name, head) for (name, _, _), head in found.items()]


def unit_turn(item):
    """The item with a rotation of length 1. Those that the game writes down can be a hair longer; what is loose is then not there at all, for the
    game takes the arc cosine of the last number, and there is none of 1.000005."""
    turn = item.get('rotation')
    if turn is None:
        return item
    length = math.sqrt(sum(v * v for v in turn))
    return {**item, 'rotation': [max(-1.0, min(1.0, v / length)) for v in turn]}


class Game:
    """Stands in for the tools' Browser."""

    def __init__(self, copies, tables, release, lists):
        self.tables = [path.read_bytes() for path in sorted(Path(tables).glob('*.toc'))]
        self.files, self.sizes, self.rows, self.missing = {}, {}, {}, set()
        for path, (store, _, name, system_size) in heads(copies):
            self.files[name, VERSION_OF_STORE[store]] = path
            self.sizes[name, VERSION_OF_STORE[store]] = system_size
        self.models_path, self.members_path = str(Path(lists) / 'levels.models.tsv'), str(Path(lists) / 'members.tsv')
        for folder in sorted((Path(release) / 'game/pack').iterdir()):
            self.take_rows(folder)
        pack.read_content, pack.stock_row, pack.row_content = self.read_content, self.stock_row, self.row_content
        self.parsed, self.left, self.used = {}, {}, set()
        stock_lists = pack.list_bytes
        pack.list_bytes = lambda table, row, column: getattr(table, 'lists', {}).get((row, column)) or stock_lists(table, row, column)
        self.undo_map(Path(release))

    def take_rows(self, folder):
        """Finds the rows of the game's files among those of a pack of upstream's."""
        new, layout = folder.name, room_pack.read_room_layout(ROOT / 'interiors' / (folder.name[4:] + '.json'))
        copies = {name_hash(name): (name, copy) for copy, name in upstream_names(new, layout['items']).items()}
        if 'cutout' in layout:
            for number, part in enumerate(room_pack.cutouts(layout)):
                name = room_pack.cutout_name(new, number)
                copies[name_hash(name)] = name, layout_pack.Copy(part['model'], None)
        others = {name_hash(new): pack.split_donor(room_pack.SIMPLE_MAP)[1], name_hash(room_pack.definition_name(new)): pack.split_donor(layout_pack.TYPES_TEMPLATE)[1],
                  name_hash(room_pack.interior_name(new)): room_collision.DONOR}
        for path in sorted((folder / 'levels').glob('*.rpf')):
            table = Renamed(Table(path.read_bytes()))
            names = pack.column_index(table, pack.NAME_COLUMN)
            for row in range(table.header.rows):
                name = bytes(table.value(row, names))
                paper = None
                if name in copies:
                    own, copy = copies[name]
                    stock, paper = name_hash(copy.model), copy.paper
                elif name in others:
                    own, stock = None, others[name]
                else:
                    continue
                table.values[row, names] = stock
                held = frozenset(c.name_hash for i, c in enumerate(table.columns) if table.value(row, i) is not None)
                if paper:
                    # Its textures are those of the wall and of the paper. For who wants the paper's, the wall's do no harm: it adds them to the wall's.
                    self.rows.setdefault((key_of(paper), frozenset({pack.MODEL_SHADERS, PAPER_ONLY})), (table, row))
                else:
                    self.rows.setdefault((stock, held), (table, row))

    def undo_map(self, release):
        """Gives the row of the simplest interior's map file its own values again: a map file's row has much of what is in the file."""
        new = 'int_' + SIMPLEST
        layout = room_pack.read_room_layout(ROOT / 'interiors' / (SIMPLEST + '.json'))
        table, row = self.stock_row(None, None, pack.split_donor(room_pack.SIMPLE_MAP)[1])
        made, items = [], [item for item in layout['items'] if item.get('outside')]
        models = layout_pack.read_models(self.models_path, {item['model'] for item in items})
        outside = sorted((room_pack.turned_item(layout, item) for item in items), key=lambda item: not item.get('door'))

        class Enough(Exception):
            pass

        def member(table, row, new, content, system_size, pairs, types=None):
            made.extend(pairs)
            raise Enough

        real, pack.member = pack.member, member
        try:
            room_pack.map_archive(self, new, layout, outside, models, [])
        except Enough:
            pass
        finally:
            pack.member = real
        back = [(new, stock) for stock, new in made]
        for column, kind in enumerate(table.columns):
            value = table.value(row, column)
            if value is None:
                continue
            if kind.name_hash in pack.LISTS:
                data = pack.list_bytes(table, row, column)
                if kind.name_hash == pack.MAP_RECORDS:   # the lists of the other columns come after it here
                    door = layout_pack.entity_id(new, 0)
                    data = data[:data.index(door) + len(door)]
                table.lists[row, column] = pack.replaced(data, back)
            if column != pack.column_index(table, pack.NAME_COLUMN):
                table.values[row, column] = pack.replaced(bytes(value), back)

    def content(self, name, version):
        path = self.files.get((name, version))
        if path is None:
            self.missing.add((name.hex(), version))
            raise FileNotFoundError('no copy of %s, a file of version %s' % (name.hex(), version))
        self.used.add(path.stem)
        return path.read_bytes()[HEAD:]

    def read_content(self, _, path):
        """(content, system size). A name can be that of a model and of a file of definitions, but not both in one folder."""
        folder, _, name = path.rpartition('/')
        versions = ('74', '73', '11') if folder.endswith('_metadata') else ('2', '74')
        version = next((v for v in versions if (key_of(name), v) in self.files), versions[0])
        return self.content(key_of(name), version), self.sizes[key_of(name), version]

    def resolve(self, path):
        content, system_size = self.read_content(None, path)
        return SimpleNamespace(entry=SimpleNamespace(system_size=system_size), archive=SimpleNamespace(read=lambda _: content))

    @functools.lru_cache(maxsize=None)
    def stock_row(self, _, folder, name, holds=pack.MAP_BOX):
        found = [(PAPER_ONLY in held, at) for (own, held), at in self.rows.items() if own == name and holds in held]
        if found:
            return min(found, key=lambda one: one[0])[1]
        for data in self.tables:
            if name in data:
                table = Table(data)
                names, held = (next((i for i, c in enumerate(table.columns) if c.name_hash == wanted), None) for wanted in (pack.NAME_COLUMN, holds))
                if None not in (names, held):
                    for row in range(table.header.rows):
                        if table.value(row, names) == name and table.value(row, held) is not None:
                            return table, row
        raise KeyError('no row of %s with %#x' % (bytes(name).hex(), holds))

    def row_content(self, _, folder, table, row):
        return self.content(room_collision.DONOR, '6')

    def definitions(self, _, stock_parts, models, paths):
        """As build_room_pack.own_definitions, but also of models that have more than their record. A map file can use no more than 31 of the
        game's files of definitions; without these an interior would run out of them after some twenty kinds of small things."""
        own = {}
        host = Writer(*self.read_content(None, room_pack.DEFINITION_HOST))
        for model in sorted(stock_parts):
            path = paths[models[model].source, layout_pack.TYPES_VERSION]
            if path not in self.parsed:
                content, system_size = self.read_content(None, path)
                self.parsed[path] = ParsedResource(content, system_size=system_size)
            record = Definition(layout_pack.stock_definition(self, path, model)[0])
            record.source = self.parsed[path]
            try:
                record.carried(host)
                own[model] = record
            except CannotCarry as problem:
                self.left[model] = str(problem)
        return own

    def build_whole(self, new, layout_path, out):
        """As build, with all definitions of the furniture in the interior's own file."""
        layout_pack.BlockWriter, room_pack.own_definitions = Writer, self.definitions
        read = layout_pack.read_models
        layout_pack.read_models = lambda path, wanted: {name: model._replace(definition=model.definition or model.source) for name, model in read(path, wanted).items()}
        self.build(new, layout_path, out)
        with open(os.path.join(out, new + '.sources'), 'w', newline='\n') as names:
            names.write(''.join(name + '\n' for name in sorted(self.used)))
        for model, problem in self.left.items():
            print('%s: its definition stays with the game: %s' % (model, problem))

    def build(self, new, layout_path, out):
        layout = room_pack.read_room_layout(layout_path)
        layout['items'] = fewer.shared(with_colours([unit_turn(item) for item in layout['items']]))
        wanted = {item['model'] for item in layout['items']} | {part['model'] for part in room_pack.cutouts(layout)}
        models = layout_pack.read_models(self.models_path, wanted)
        pack.write_pack(new, room_pack.build(self, new, layout, models, self.members_path), out)


if __name__ == '__main__':
    if len(sys.argv) not in (8, 9):
        sys.exit(__doc__)
    game = Game(*sys.argv[1:5])
    (game.build if sys.argv[8:] == ['--as-upstream'] else game.build_whole)('int_' + sys.argv[5], sys.argv[6], sys.argv[7])
