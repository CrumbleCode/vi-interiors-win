"""Build an add-on pack with an interior of our own: rooms, openings and stock models, loaded as the game loads its own.

LAYOUT.json, all in world coordinates (metres):
  {"origin": [x, y, z],
   "heading":  degrees the finished interior is turned by, counterclockwise about its origin; 0 when left out,
   "rooms":    [{"low": [x, y, z], "high": [x, y, z], "boxes": [{"low", "high"}] for one that is no single box: what it is made of,
                each side by side with another; low and high are round them all, and "floors": [{"low", "high"}] for what one stands on in it
                above its lowest floor, as in a stairwell: without these the game does not know which room one is in}],
   "openings": [{"room": index, "side": "north" | "south" | "east" | "west", "low": [x, y, z], "high": [x, y, z],
                 "window": true when it is no doorway, "glass": true with it when the building has clear glass there, "way": a box
                 for the part of it where one can go out, which is cleared of the building, "to": index of the room it leads to, for one between two rooms}],
   "items":    [as in build_layout_pack.py, and "outside": true for what belongs to the open map, "door": true with it
                for each outer door, "lift": number for each landing door of a lift, which hangs in an opening "to" its shaft],
   "cutout":   {"model": name, "position": [x, y, z], "boxes": [{"low": [x, y, z], "high": [x, y, z]}], and when the
                building is placed so "rotation": [x, y, z, w], "scale": [across, up]} and
   "hidden":   [{"model": name, "position": [x, y, z]}] for props of the stock map that stand in the rooms, such as a fake lobby, and
   "doorways": [{"low": [x, y, z], "high": [x, y, z], "aside": [x, y, z]}], for one in a stock building}
All but the origin, the cutout's place and the hidden props' are written as if the heading were 0.
A room is a box, from wall to wall and from floor to ceiling. An opening is where a room can be entered or seen into from outside; its box is flat, and side is the
way out through it; one between two rooms lies in the middle of the wall between them. An outer door belongs to the doorway it hangs in; a window is only seen through, and stays solid.
A cutout is a copy of the building's model, NEW_cutout, without the triangles in the boxes: the fake doors and thresholds.
"also" in it, a list of {"model", "position", "boxes"}, is for the other parts that the building is in, as they can hold what was on the old doors.
The painted glass in its windows is left out too. A doorway is where the building's collision is cleared, and how far aside its pieces go (doorway_panels.py). The pack only
defines it. The loader mod has the game show it in place of the building, and opens the building's collision.
The game draws an interior's own parts from inside, and from outside only through its openings. What shows from outside,
the outer walls and the roof, belongs to the open map, and is not drawn from inside. So a building needs both.

It gets the files every furnished stock interior has under its own name: a shell (room_shell.py) and collision
(room_collision.py). The definition is added to a stock definition file that has every type it needs. The map file is that of the simplest
stock interior: one instance, one outer door.

usage: build_room_pack.py NEW LAYOUT.json MODELS.tsv MEMBERS.tsv OUT      writes OUT/pack/NEW
"""
import itertools
import json
import math
import struct
import sys

import numpy as np

import build_interior_pack as pack
import build_layout_pack as layout_pack
from build_layout_pack import ENTITY_TYPE, field_offsets
import rpf9_fs
from pres_decode import ParsedResource
from rpf9_namehash import name_hash
from rpf9_rename import joaat
import building_cut
import lift_file
import room_collision
import room_shell

PORT = 'levels/levels/americas/map/environment/island_01/city/port/po_metadata/#'
SIMPLE_MAP, SIMPLE_DEFINITION = PORT + '19f45357d0fa831c', PORT + '439bcd0e31a9634d'
DEFINITION_HOST = 'levels/levels/americas/interiors/instanced/int_brm_interiors_metadata/int_brm_2'

INTERIOR_TYPE, ROOM_TYPE, PORTAL_TYPE, INSTANCE_TYPE = 0x10506455, 0x0B1811F1, 0x995072CA, 0x09CC28BE
POINTERS, NUMBERS, VECTORS = 0x07, 0x15, 0x33                      # block types of plain values

PARTS, ROOMS, PORTALS = 0xCCAB9307, 0xCD20D7A8, 0x89F7E992         # lists of an interior
LOW, HIGH, LOD_DISTANCE = 0xD9EF8236, 0xE78AA618, 0xBF74DFA7
MODEL_SHORT_NAME = 0x66D9CB52
LOD_RADII = 4                                                      # stock: 3 to 4 times the interior's radius
ROOM_NAME, ROOM_LIGHT, ROOM_LIGHT_2 = 0xE6E17F14, 0xA261E0A9, 0xC208509C
ROOM_OPENINGS, ROOM_PARTS = 0x41E225B3, 0x8E05312C
INDOOR_LIGHT, INDOOR_LIGHT_2 = 0xB94808FA, 0xEFC59B0E              # as in int_trl_5's room
OPENING_ID, OPENING_FROM, OPENING_TO, CORNERS = 0x1B60404D, 0xF470D2FD, 0x9B649621, 0x4F42AEB3
INSTANCE_OPENINGS = 0x1F837FB7
INSTANCE_DOORS, DOOR_VALUES_AT = 0x4578D050, 32                    # for each outer door: its opening's id; and a number, 0
IDS, FLOATS = 0x08, 0x14                                           # block types of plain values
SEEN_FROM = 110.0                                                  # metres one with windows is drawn from: further than its building's copy
WINDOW_ROUND, WINDOW_DEEP = 0.03, 0.06                             # metres round a window in which painted glass is cut out
BEHIND_GLASS = 0.5                                                  # metres behind a plain pane in which its curtain or board is cut out
WAY_OUT = {'north': (1, True), 'south': (1, False), 'east': (0, True), 'west': (0, False)}
DOOR_REACH = 0.5                                                   # metres an outer door's hinge can be from its opening
WALL_ROOM = 0.3                                                    # metres outside a room for its walls
MAP_LAYER, MAP_GROUP = 0xFFEC781A, 0x7850BF1A                      # tags of a placement: on every one of the open map;
INDOORS, NO_GROUP = 0, -1                                          # a part tagged as outdoors vanishes from inside
OUTSIDE = 0                                                        # every interior's room 0
MOST_DEFINITION_FILES = 31                                         # the game keeps their count in five bits
FLAGS, BETWEEN_ROOMS = joaat('flags'), 64                          # of an opening; those of a stock one between two rooms
DOOR_OPENING = 2                                                   # which of the simple interior's three is its door's

TABLE_OPENINGS_AT, RECORD_OPENINGS_AT = 16, 52                     # byte offsets of the opening count
TABLE_DOORS_AT, RECORD_DOORS_AT = 88, 72                           # and of the door count
TABLE_ROTATION_AT = 68                                             # as in the map file: not inverted, unlike a placement's
RECORD_TURN_AT = 56                                                # its z and w only; the collision is placed by this one
TABLE_EMPTY_AT, RECORD_EMPTY_AT, FURNISHED = 92, 0, 0              # 1 on exactly the interiors without collision
# Seen from inside, an opening's corners start at its top right and go down first. The right-hand end by side:
RIGHT_END = {'north': (0, 'high'), 'south': (0, 'low'), 'east': (1, 'low'), 'west': (1, 'high')}


def read_room_layout(path):
    with open(path) as f:
        layout = json.load(f)
    layout['items'] = layout_pack.checked_items(layout['items'])
    if not math.isfinite(layout.setdefault('heading', 0)):
        raise ValueError('bad heading %r' % layout['heading'])
    boxes = layout['rooms'] + layout['openings'] + [*layout.get('cutout', {}).get('boxes', []), *layout.get('doorways', [])]
    if not layout['rooms'] or not layout['openings']:
        raise ValueError('a layout needs a room and an opening')
    boxes += [box for room in layout['rooms'] for key in ('boxes', 'floors') for box in room.get(key, ())]
    for box in boxes:
        if not all(math.isfinite(v) for v in box['low'] + box['high']) or any(a > b for a, b in zip(box['low'], box['high'])):
            raise ValueError('bad box %r' % box)
    for opening in layout['openings']:
        if opening['side'] not in RIGHT_END or not 0 <= opening['room'] < len(layout['rooms']):
            raise ValueError('bad opening %r' % opening)
        if 'to' in opening and (opening['to'] == opening['room'] or not 0 <= opening['to'] < len(layout['rooms'])):
            raise ValueError('an opening leads to no other room: %r' % opening)
    return layout


def ways_out(layout):
    """The boxes in which one goes out through a window: to a balcony."""
    return [opening['way'] for opening in layout['openings'] if 'way' in opening]


def boxes_of(room):
    """The boxes that a room is made of."""
    return room.get('boxes', [room])


def spaces(layout):
    """The boxes of all rooms."""
    return [box for room in layout['rooms'] for box in boxes_of(room)]


def instance_id(new):
    return name_hash(new + '/instance')


def interior_name(new):
    return new + '_interior'


def definition_name(new):
    return new + '_definition'


def local(point, origin):
    return [a - b for a, b in zip(point, origin)]


def opening_corners(opening, origin):
    axis, right = RIGHT_END[opening['side']]
    low, high = local(opening['low'], origin), local(opening['high'], origin)
    ends = {'low': low[axis], 'high': high[axis]}
    left = 'low' if right == 'high' else 'high'
    corners = []
    for end, z in ((right, high[2]), (right, low[2]), (left, low[2]), (left, high[2])):
        corner = [(a + b) / 2 for a, b in zip(low, high)]
        corner[axis], corner[2] = ends[end], z
        corners.append(corner + [0.0])
    return corners


def rotation_of(layout):
    half = math.radians(layout['heading']) / 2
    return [0.0, 0.0, math.sin(half), math.cos(half)]


def turned(layout, point):
    """Where a point of the layout is in the world."""
    return [o + v for o, v in zip(layout['origin'], layout_pack.rotated(rotation_of(layout), local(point, layout['origin'])))]


def in_layout(layout, points):
    """World points in the layout's own coordinates."""
    turn = np.array([turned({**layout, 'origin': [0, 0, 0]}, axis) for axis in np.eye(3)])
    return (points - layout['origin']) @ turn.T + layout['origin']


def turned_item(layout, item):
    (ax, ay, az, aw), (bx, by, bz, bw) = rotation_of(layout), item['rotation']
    rotation = [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]
    return {**item, 'position': turned(layout, item['position']), 'rotation': rotation}


def room_of(item, rooms):
    """1-based room that holds the item's origin; the nearest when none does, as for a wall between two."""
    def distance(room):
        return min(math.dist(item['position'], [min(max(v, a), b) for v, a, b in zip(item['position'], box['low'], box['high'])]) for box in boxes_of(room))
    return 1 + min(range(len(rooms)), key=lambda i: distance(rooms[i]))


class Record:
    """A copy of a stock record, with fields set by their hashes."""

    def __init__(self, resource, content, record_type, index=0):
        definition = resource.structs[record_type]
        block = next(b for b in resource.blocks if b['type'] == record_type)
        start = block['pos'] + index * definition['size']
        self.data, self.offsets = bytearray(content[start:start + definition['size']]), field_offsets(definition)

    def put(self, field, layout, *values):
        struct.pack_into(layout, self.data, self.offsets[field], *values)

    def put_list(self, field, reference, count):
        self.put(field, '<QHH', reference, count, count)


def outer_box(layout):
    """Round every room and its walls."""
    return [[pick(room[end][k] for room in layout['rooms']) + margin for k in range(3)]
            for end, pick, margin in (('low', min, -WALL_ROOM), ('high', max, WALL_ROOM))]


def opening_of(layout, door):
    """Number of the doorway that an outer door hangs in."""
    def distance(opening):
        return math.dist(door['position'], [min(max(v, a), b) for v, a, b in zip(door['position'], opening['low'], opening['high'])])
    doorways = [i for i, opening in enumerate(layout['openings']) if not opening.get('window') and 'to' not in opening]
    nearest = min(doorways, key=lambda i: distance(layout['openings'][i]), default=None)
    if nearest is None or distance(layout['openings'][nearest]) > DOOR_REACH:
        raise ValueError('the outer door at %s hangs in no opening' % door['position'])
    return nearest


def shaft_opening_of(layout, item):
    """Number of the opening that a lift's landing door hangs in, or None for any other item."""
    if 'lift' not in item:
        return None
    between = [i for i, opening in enumerate(layout['openings']) if 'to' in opening]
    distances = {i: math.dist(item['position'], [min(max(v, a), b) for v, a, b in zip(
        item['position'], layout['openings'][i]['low'], layout['openings'][i]['high'])]) for i in between}
    nearest = min(distances, key=distances.get, default=None)
    if nearest is None or distances[nearest] > DOOR_REACH:
        raise ValueError("a lift's door at %s hangs in no opening to a shaft" % item['position'])
    return nearest


def openings_of(layout, room_index, doorways_only=False):
    """[(axis, whether towards its high end, low, high)] of a room's openings, in the interior's own coordinates."""
    origin = layout['origin']
    found = []
    for opening in layout['openings']:
        if room_index not in (opening['room'], opening.get('to')) or doorways_only and opening.get('window') and 'way' not in opening:
            continue
        axis, towards_high = WAY_OUT[opening['side']]
        if opening['room'] != room_index:                # from the other side it leads the other way
            towards_high = not towards_high
        low, high = np.array(local(opening['low'], origin)), np.array(local(opening['high'], origin))
        if doorways_only and 'way' in opening:
            way_low, way_high = (np.array(local(opening['way'][end], origin)) for end in ('low', 'high'))
            low[1 - axis], high[1 - axis] = max(low[1 - axis], way_low[1 - axis]), min(high[1 - axis], way_high[1 - axis])
        found.append((axis, towards_high, low, high))
    return found


def own_boxes(layout, room_index):
    """[(low, high)] of a room, in the interior's own coordinates."""
    return [tuple(np.array(local(box[end], layout['origin'])) for end in ('low', 'high')) for box in boxes_of(layout['rooms'][room_index])]


def box_at(boxes, opening):
    """Number of the box whose side an opening is in: the nearest of those that it faces."""
    axis, top, low, high = opening
    middle = (low + high) / 2
    def distance(box):
        nearest = np.clip(middle, *box)
        nearest[axis] = box[1][axis] if top else box[0][axis]
        return math.dist(middle, nearest)
    return min(range(len(boxes)), key=lambda i: distance(boxes[i]))


def room_boxes(layout, room_index):
    """The boxes that make up the inside of a room: itself, and each doorway as far as its opening."""
    boxes = own_boxes(layout, room_index)
    for axis, top, opening_low, opening_high in openings_of(layout, room_index):
        low, high = boxes[box_at(boxes[:len(boxes_of(layout['rooms'][room_index]))], (axis, top, opening_low, opening_high))]
        doorway_low, doorway_high = opening_low.copy(), opening_high.copy()
        doorway_low[axis], doorway_high[axis] = ((high[axis], opening_high[axis]) if top else
                                                 (opening_low[axis], low[axis]))
        boxes.append((doorway_low, doorway_high))
    return boxes


def room_bounds(layout, room_index):
    """The box of a room and its doorways."""
    boxes = room_boxes(layout, room_index)
    return np.min([low for low, _ in boxes], axis=0), np.max([high for _, high in boxes], axis=0)


def definition_file(browser, new, layout, parts, definitions):
    """The definition file: a stock one that now defines only our interior and, as stock ones do, the models in it.
    definitions: their records."""
    simple, _, simple_size = pack.read_map(browser, SIMPLE_DEFINITION)
    source = ParsedResource(simple, system_size=simple_size)
    host, _, host_size = pack.read_map(browser, DEFINITION_HOST)
    writer = layout_pack.BlockWriter(host, host_size)
    for record_type in (INTERIOR_TYPE, ROOM_TYPE, PORTAL_TYPE):
        if writer.resource.structs[record_type]['members'] != source.structs[record_type]['members']:
            raise ValueError('the two stock files lay out %#x differently' % record_type)
    pointer_block, number_block = writer.block_of(POINTERS), writer.block_of(NUMBERS)
    origin = layout['origin']

    entity_type = writer.resource.structs[ENTITY_TYPE]
    entity = plain_entity(browser)
    entity.put(MAP_LAYER, '<i', INDOORS)
    entity.put(MAP_GROUP, '<i', NO_GROUP)
    entity = bytes(entity.data)
    local_parts = [{**part, 'position': local(part['position'], origin)} for part in parts]
    part_references = writer.put_all(writer.block_of(ENTITY_TYPE), [layout_pack.entity_record(
        entity, field_offsets(entity_type), interior_name(new), i, part) for i, part in enumerate(local_parts)])

    # As in stock ones, a lift's landing door belongs to its opening and to no room.
    openings_held = [shaft_opening_of(layout, part) for part in parts]
    rooms = [Record(source, simple, ROOM_TYPE, OUTSIDE)]
    for number, box in enumerate(layout['rooms'], 1):
        room = Record(source, simple, ROOM_TYPE, 1)
        held = [i for i, part in enumerate(parts) if openings_held[i] is None and room_of(part, layout['rooms']) == number]
        low, high = room_bounds(layout, number - 1)
        room.put(ROOM_NAME, '<I', joaat('%s_room%d' % (new, number)))
        room.put(LOW, '<4f', *low, low[0])
        room.put(HIGH, '<4f', *high, high[0])
        room.put(ROOM_LIGHT, '<I', INDOOR_LIGHT)
        room.put(ROOM_LIGHT_2, '<I', INDOOR_LIGHT_2)
        room.put(ROOM_OPENINGS, '<I', len(openings_of(layout, number - 1)))
        room.put_list(ROOM_PARTS, writer.add(number_block, struct.pack('<%dI' % len(held), *held)), len(held))
        rooms.append(room)
    # The box of the room called outside is where the interior is: all its rooms together, in every furnished stock one.
    # With an empty box the game never takes the camera to be inside.
    bounds = [room_bounds(layout, i) for i in range(len(layout['rooms']))]
    low, high = np.min([b[0] for b in bounds], axis=0), np.max([b[1] for b in bounds], axis=0)
    rooms[OUTSIDE].put(LOW, '<4f', *low, low[0])
    rooms[OUTSIDE].put(HIGH, '<4f', *high, high[0])
    rooms[OUTSIDE].put(ROOM_OPENINGS, '<I', sum('to' not in o for o in layout['openings']))

    portals = []
    for i, opening in enumerate(layout['openings']):
        portal = Record(source, simple, PORTAL_TYPE, DOOR_OPENING)
        corners = opening_corners(opening, origin)
        portal.put(OPENING_ID, '8s', opening_id(new, i))
        portal.put(OPENING_FROM, '<I', opening['room'] + 1)
        portal.put(OPENING_TO, '<I', OUTSIDE)
        if 'to' in opening:
            portal.put(OPENING_TO, '<I', opening['to'] + 1)
            portal.put(FLAGS, '<I', BETWEEN_ROOMS)
        held = [part for part, opening_held in enumerate(openings_held) if opening_held == i]
        if held:
            portal.put_list(ROOM_PARTS, writer.add(number_block, struct.pack('<%dI' % len(held), *held)), len(held))
        portal.put_list(CORNERS, writer.add(writer.block_of(VECTORS), b''.join(struct.pack('<4f', *c) for c in corners)), 4)
        portals.append(portal)

    interior = Record(source, simple, INTERIOR_TYPE)
    interior.data[:] = pack.replaced(interior.data, interior_names(interior, new))
    low, high = (local(point, origin) for point in outer_box(layout))
    interior.put(LOW, '<3f', *low)
    interior.put(HIGH, '<3f', *high)
    distance = LOD_RADII * math.dist(low, high) / 2
    if any(opening.get('window') for opening in layout['openings']):
        distance = max(distance, SEEN_FROM)              # else one looks right through the hollow building
    interior.put(LOD_DISTANCE, '<f', distance)
    for field in layout_pack.UNIQUE_IDS:
        interior.put(field, '8s', name_hash(interior_name(new) + '/definition'))
    interior.put_list(PARTS, writer.add_pointers(pointer_block, part_references), len(part_references))
    interior.put_list(ROOMS, writer.add(writer.block_of(ROOM_TYPE), b''.join(room.data for room in rooms)), len(rooms))
    openings = writer.put_all(writer.block_of(PORTAL_TYPE), [bytes(portal.data) for portal in portals])
    interior.put_list(PORTALS, openings[0], len(openings))
    references = writer.put_all(writer.block_of(layout_pack.MODEL_TYPE), definitions)
    references.append(writer.overwrite(writer.block_of(INTERIOR_TYPE), 0, bytes(interior.data)))
    return writer.finish({layout_pack.TYPES_LIST: (writer.add_pointers(pointer_block, references), len(references))})


def opening_id(new, index):
    return name_hash('%s/opening%d' % (interior_name(new), index))


def interior_names(interior, new):
    """[(stock name bytes, ours)] of the simple interior, 64 and 32 bits."""
    old_name = bytes(interior.data[interior.offsets[layout_pack.MODEL_NAME]:][:8])
    old_short = bytes(interior.data[interior.offsets[MODEL_SHORT_NAME]:][:4])
    return [(old_name, name_hash(interior_name(new))), (old_short, struct.pack('<I', joaat(interior_name(new))))]



def plain_entity(browser):
    """A stock placement with nothing special about it."""
    content, _, system_size = pack.read_map(browser, layout_pack.TEMPLATE)
    return Record(ParsedResource(content, system_size=system_size), content, ENTITY_TYPE)


def lifts_of(new, layout, parts):
    """The stops of each lift, from the lowest up, as lift_file.lift_file takes them."""
    lifts = {}
    for i, part in enumerate(parts):
        if 'lift' not in part:
            continue
        door = lift_file.object_id(layout_pack.entity_id(interior_name(new), i), instance_id(new))
        x, y, z, w = part['rotation']
        turn = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
        lifts.setdefault(part['lift'], []).append((turned(layout, part['position']), layout['heading'] + turn, door))
    return [sorted(lifts[number], key=lambda stop: stop[0][2]) for number in sorted(lifts)]


def definition_archive(browser, new, layout, parts, definitions):
    made = definition_file(browser, new, layout, parts, definitions)
    folder, name = pack.split_donor(layout_pack.TYPES_TEMPLATE)
    table, row = pack.stock_row(browser, folder, name, pack.JOAAT_COLUMN)
    return pack.archive(table, [pack.member(table, row, definition_name(new), made, len(made),
                                            [(name, name_hash(definition_name(new)))])])


def room_files_archive(browser, new, layout):
    """The archive of the interior's collision and shell, both under the interior's own name. The shell's table row names
    the collision; without that the game never loads it."""
    table, row, donor = room_collision.donor_file(browser)
    pairs = [(room_collision.DONOR, name_hash(interior_name(new)))]
    rooms = []
    for i in range(len(layout['rooms'])):
        boxes, openings = own_boxes(layout, i), openings_of(layout, i, doorways_only=True)
        floors = [tuple(np.array(local(box[end], layout['origin'])) for end in ('low', 'high')) for box in layout['rooms'][i].get('floors', ())]
        rooms.append(([(low, high, [o for o in openings if box_at(boxes, o) == number]) for number, (low, high) in enumerate(boxes)], floors))
    made, low, high = room_collision.collision_file(donor, rooms)
    collision = pack.member(table, row, interior_name(new), made, len(made), pairs)
    collision.values[pack.column_index(table, room_collision.BOX_COLUMN)] = struct.pack('<6fI', *low, *high, 0)
    shell = room_shell.shell_file(browser, [room_boxes(layout, i) for i in range(len(layout['rooms']))])
    _, shell_row = pack.stock_row(browser, room_collision.DONOR_FOLDER, room_collision.DONOR, pack.SHELL_COLLISION)
    return pack.archive(table, [collision, pack.member(table, shell_row, interior_name(new), shell, len(shell), pairs)])


def map_archive(browser, new, layout, outside, models, needs):
    """The archive of the map file: the instance, its outer doors and the outside of the building.
    outside: the placed items, the doors first."""
    folder, stock_name = pack.split_donor(SIMPLE_MAP)
    content, tree, system_size = pack.read_map(browser, SIMPLE_MAP)
    simple, _, simple_size = pack.read_map(browser, SIMPLE_DEFINITION)
    simple_resource = ParsedResource(simple, system_size=simple_size)
    stock_instance = pack.instance_of(tree)
    stock_door, = (e for e in tree[pack.ENTITIES] if e is not stock_instance)
    stock_opening = Record(simple_resource, simple, PORTAL_TYPE, DOOR_OPENING)

    door_openings = [opening_id(new, opening_of(layout, item)) for item in layout['items'] if item.get('door')]
    points = [*(turned(layout, corner) for corner in itertools.product(*zip(*outer_box(layout)))), *(c for item in outside for c in layout_pack.corners(item, models))]
    low, high = np.min(points, axis=0).tolist(), np.max(points, axis=0).tolist()
    boxes = ([v - layout_pack.STREAM_MARGIN for v in low], [v + layout_pack.STREAM_MARGIN for v in high], low, high)
    pairs = [(stock_name, name_hash(new)), (struct.pack('<I', int(tree['name'], 16)), struct.pack('<I', joaat(new))),
             (struct.pack('<q', stock_instance['id']), instance_id(new)),
             (struct.pack('<q', stock_door['id']), layout_pack.entity_id(new, 0)),
             (bytes(stock_opening.data[stock_opening.offsets[OPENING_ID]:][:8]), door_openings[0])]
    pairs += interior_names(Record(simple_resource, simple, INTERIOR_TYPE), new)
    moves = [(stock_instance['position'], layout['origin'])] + [(tree[f][:3], box) for f, box in zip(pack.BOXES, boxes)]
    for old, target in moves:
        at = pack.find_vector(content, old)
        pairs += [(content[at + 4 * k:at + 4 * k + 4], struct.pack('<f', target[k])) for k in range(3)]
    if len({old for old, _ in pairs}) != len(pairs):
        raise ValueError('the stock interior has one value in two places')

    changed = pack.replaced(content, pairs)
    writer = layout_pack.BlockWriter(changed, system_size)
    instance = Record(writer.resource, changed, INSTANCE_TYPE)
    instance.put(INSTANCE_OPENINGS, '<I', len(layout['openings']))
    instance.put(layout_pack.ROTATION, '<4f', *rotation_of(layout))
    # The stock list is right for one door.
    for block, at, values in () if len(door_openings) == 1 else ((IDS, 0, door_openings), (FLOATS, DOOR_VALUES_AT, [struct.pack('<f', 0)] * len(door_openings))):
        writer.clear(writer.block_of(block))
        struct.pack_into('<QHH', instance.data, instance.offsets[INSTANCE_DOORS] + at,
                         writer.add(writer.block_of(block), b''.join(values)), len(values), len(values))
    offsets = field_offsets(writer.resource.structs[ENTITY_TYPE])
    entity = bytes(plain_entity(browser).data)
    for number in (writer.block_of(INSTANCE_TYPE), writer.block_of(ENTITY_TYPE)):
        writer.clear(number)
    references = [writer.add(writer.block_of(INSTANCE_TYPE), bytes(instance.data))]
    references += [writer.add(writer.block_of(ENTITY_TYPE), layout_pack.entity_record(entity, offsets, new, i, item))
                   for i, item in enumerate(outside)]
    pointers = writer.add_pointers(writer.block_of(POINTERS), references)
    made = writer.finish({pack.ENTITIES: (pointers, len(references))})

    table, row = pack.stock_row(browser, folder, stock_name)
    member = pack.member(table, row, new, made, len(made), pairs, needs)
    doors = [layout_pack.entity_id(new, i) for i in range(len(door_openings))]
    set_table_record(member, table, len(layout['openings']), rotation_of(layout), doors)
    return pack.archive(table, [member])


def set_table_record(member, table, count, rotation, doors):
    """What the table says of the interior, in its interior value and in the first packed record: its turn, how many
    openings it has, the ids of its outer doors, and that it is a furnished one, with collision of its own."""
    column = pack.column_index(table, pack.INTERIOR)
    value = bytearray(member.values[column])
    struct.pack_into('<I', value, TABLE_OPENINGS_AT, count)
    struct.pack_into('<I', value, TABLE_EMPTY_AT, FURNISHED)
    struct.pack_into('<4f', value, TABLE_ROTATION_AT, *rotation)
    struct.pack_into('<I', value, TABLE_DOORS_AT, len(doors))
    member.values[column] = bytes(value)
    member.lists[pack.INTERIOR] = b''.join(doors)
    records = bytearray(member.lists[pack.MAP_RECORDS])
    first_record = struct.unpack_from('<I', records, 4)[0] - member.record_shift
    struct.pack_into('<I', records, first_record + RECORD_OPENINGS_AT, count)
    struct.pack_into('<I', records, first_record + RECORD_EMPTY_AT, FURNISHED)
    struct.pack_into('<2f', records, first_record + RECORD_TURN_AT, *rotation[2:])
    struct.pack_into('<I', records, first_record + RECORD_DOORS_AT, len(doors))
    if not records.endswith(doors[0]):
        raise ValueError('the stock record does not end with its door')
    member.lists[pack.MAP_RECORDS] = bytes(records) + b''.join(doors[1:])


def own_definitions(browser, stock_parts, models, paths):
    """{model: its stock definition}, for the interior's file to define as stock ones do. Models with extensions, such as
    lamps, are left to the stock files: their definitions lead on to other records."""
    own = {}
    for model in sorted(stock_parts):
        path = paths[models[model].source, layout_pack.TYPES_VERSION]
        record, _, extended = layout_pack.stock_definition(browser, path, model)
        if not extended:
            own[model] = record
    return own


def cutout_name(new, number=0):
    return new + '_cutout' + (f'_{number + 1}' if number else '')


def cutouts(layout):
    """Every part of the building that is cut: that of its walls first."""
    return [layout['cutout'], *layout['cutout'].get('also', ())] if 'cutout' in layout else []


def whatever_is_there(mesh):
    """For a box in which there may be nothing."""
    return True


def cut_boxes(layout):
    """[(low, high, which meshes)] to cut out of the building: the fake doors, and the painted glass of the windows."""
    boxes = [(box['low'], box['high'], lambda mesh: True) for box in layout['cutout']['boxes'] + ways_out(layout)]
    for opening in layout['openings']:
        if not opening.get('window') or opening.get('glass'):
            continue
        grown = np.full(3, WINDOW_ROUND)
        grown[WAY_OUT[opening['side']][0]] = WINDOW_DEEP
        if not opening.get('plain'):
            boxes.append((np.subtract(opening['low'], grown), np.add(opening['high'], grown), building_cut.is_painted_window))
            continue
        boxes.append((np.subtract(opening['low'], grown), np.add(opening['high'], grown), lambda mesh: building_cut.is_painted_window(mesh) or building_cut.is_plain_glass(mesh)))
        axis, outwards = WAY_OUT[opening['side']]        # and the curtain or the board that is behind it
        low, high = np.subtract(opening['low'], WINDOW_ROUND), np.add(opening['high'], WINDOW_ROUND)
        low[axis], high[axis] = (opening['low'][axis] - BEHIND_GLASS, opening['low'][axis] - 0.02) if outwards else (opening['low'][axis] + 0.02, opening['low'][axis] + BEHIND_GLASS)
        boxes.append((low, high, whatever_is_there))
    return boxes


def cutout(browser, new, layout, models, members_path, number=0):
    """(archive, definition) of the copy of a part of the building without its fake doors and painted windows."""
    cut, name = cutouts(layout)[number], cutout_name(new, number)
    model = cut['model']

    def in_box(points, low, high):
        places = in_layout(layout, building_cut.placed(cut, points))
        return ((places >= low) & (places <= high)).all(axis=1)

    def change(data, system_size):
        boxes = [(box['low'], box['high'], lambda mesh: True) for box in cut['boxes']] if number else cut_boxes(layout)
        for low, high, wanted in boxes:
            data, removed = building_cut.without_box(data, system_size, lambda points: in_box(points, low, high), wanted)
            if not removed and wanted is not whatever_is_there:
                raise ValueError('nothing of %s to cut out from %s to %s' % (model, low, high))
        return data

    paths = layout_pack.copy_paths({layout_pack.Copy(model, None): name}, models, members_path)
    folder, _, _ = paths[model, layout_pack.MODEL_VERSION].rpartition('/')
    table, member = layout_pack.copied_model(browser, folder, model, name, change)
    path = paths[models[model].source, layout_pack.TYPES_VERSION]
    return pack.archive(table, [member]), layout_pack.definition_record(browser, path, model, layout_pack.NO_STRETCH, name, True)


def build(browser, new, layout, models, members_path):
    """{file name: archive}; what a file needs is mounted before it."""
    items = layout['items']
    copies = layout_pack.copies_of(new, items)
    if any(item.get('outside') and item['stretch'] != layout_pack.NO_STRETCH for item in items):
        raise ValueError('a stretched model cannot be outside yet: its definition is the interior\'s own')
    placed = layout_pack.placed_items(items, copies)
    parts = [p for p in placed if not p.get('outside')]
    outside = sorted((turned_item(layout, p) for p in placed if p.get('outside')), key=lambda p: not p.get('door'))
    if not any(p.get('door') for p in outside):
        raise ValueError('an interior needs an outer door')
    outer_doors = {opening_of(layout, item) for item in items if item.get('door')}
    if any(i not in outer_doors and not opening.get('window') and 'to' not in opening for i, opening in enumerate(layout['openings'])):
        raise ValueError('an opening has neither a door nor "window"')
    stock_parts = {item['model'] for item in items if not item.get('outside') and not layout_pack.is_copied(item)
                   and models[item['model']].definition}          # one only in a master list is left to that file
    paths = layout_pack.copy_paths(copies, models, members_path, stock_parts)
    own = own_definitions(browser, stock_parts, models, paths)
    needs = layout_pack.stock_types([item for item in items if item['model'] not in own], models) + [joaat(definition_name(new))]
    if len(needs) > MOST_DEFINITION_FILES:
        raise ValueError('the models need %d definition files; a map file can load %d' % (len(needs), MOST_DEFINITION_FILES))
    records = [*own.values(), *layout_pack.copy_definitions(browser, copies, models, paths)]
    archives = layout_pack.copy_archives(browser, new, copies, paths)
    for number in range(len(cutouts(layout))):
        archives[cutout_name(new, number) + '.rpf'], record = cutout(browser, new, layout, models, members_path, number)
        records.append(record)
    lifts = lifts_of(new, layout, parts)
    if lifts:
        archives[lift_file.FILE_NAMES] = lift_file.lift_file(browser, new, lifts)
    archives[interior_name(new) + '.rpf'] = room_files_archive(browser, new, layout)
    archives[interior_name(new) + '_metadata.rpf'] = definition_archive(browser, new, layout, parts, records)
    archives[pack.map_archive_name(new)] = map_archive(browser, new, layout, outside, models, needs)
    return archives


def main(new, layout_path, models_path, members_path, out):
    layout = read_room_layout(layout_path)
    wanted = {item['model'] for item in layout['items']} | {cut['model'] for cut in cutouts(layout)}
    models = layout_pack.read_models(models_path, wanted)
    pack.write_pack(new, build(rpf9_fs.Browser(), new, layout, models, members_path), out)


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    main(*sys.argv[1:6])
