"""The lift file of an interior: which doors the lifts of the game's own kind stop at.

The game reads every such file that a pack names, beside its own. For each lift it says the kind of its cab and, for each stop,
the place, the label and the id of the landing door, which has the call button. The game makes the cab when somebody calls it.
The file is the stock one (data file type ELEVATOR_FILE) with its list of lifts cut down to ours.
"""
import struct

import toolset  # noqa: F401  puts the toolset on the path
from rpf9_rename import joaat

STOCK_FILE = 'levels/levels/americas/elevators/elevators'
# The game's changeset names a file without its ending, and which one it looks for depends on the platform.
FILE_NAMES = ('elevators', 'elevators.meta', 'elevators.ymt', 'elevators.zmt')

# Where things are in the stock file of build 1.0.2.1.
LIST_AT, LIFTS_AT, STOPS_AT = 0x47C10, 0x3090, 0x12460
LIFT_BYTES, STOP_BYTES = 128, 112
STOCK_LIST = (4, 473, 473)                               # the list of lifts: where it starts, how many it has and can have
OFFSET_SHIFT = 20                                        # a reference is a block's number, and from this bit on the bytes into it
TEMPLATE, TEMPLATE_ID = 297, 0xF09B6C0A                  # a plain one: a modern cab, a lobby and the floors above it
LIFT_INTERIOR_AT, LIFT_INTERIOR_BYTES = 4, 20            # its short name, and a list of more; a cab made at a stop needs neither
LIFT_STOPS_AT = 0x68
STOP_PLACE_AT, STOP_TURN_AT, STOP_DOOR_AT = 0x00, 0x10, 0x40       # the door's id twice: it has the button too
STOP_LABEL_AT = 0x28                                     # joaat of a text of the game's
LABELS = ('ele_lobby', *('ele_%d' % floor for floor in range(2, 13)), 'ele_14')      # those that stock lifts have: no 13, as in many hotels
LEAST_STOPS, MOST_STOPS = 2, len(LABELS)

MASK = (1 << 64) - 1


def _turned_left(value, bits):
    return (value << bits | value >> (64 - bits)) & MASK


def _mixed(value):
    value = (value ^ value >> 33) * 0xFF51AFD7ED558CCD & MASK
    value = (value ^ value >> 33) * 0xC4CEB9FE1A85EC53 & MASK
    return value ^ value >> 33


def object_id(entity, instance):
    """The id by which the game's lists name a thing in an interior: MurmurHash3 (x64, 128 bits, its first half) of the entity's own
    id and, in the last four of the 16 bytes, the low half of that of the interior's instance. Both are given as 8 bytes."""
    first, second = 0x87C37B91114253D5, 0x4CF5AD432745937F
    low = int.from_bytes(entity, 'little')
    high = int.from_bytes(instance[:4], 'little') << 32
    a = _turned_left(low * first & MASK, 31) * second & MASK
    a = (_turned_left(a, 27) * 5 + 0x52DCE729) & MASK
    b = _turned_left(high * second & MASK, 33) * first & MASK
    b = ((_turned_left(b, 31) + a) * 5 + 0x38495AB5) & MASK
    a, b = a ^ 16, b ^ 16
    a = (a + b) & MASK
    b = (b + a) & MASK
    return (_mixed(a) + _mixed(b)) & MASK


def lift_file(browser, new, lifts):
    """The file's bytes. lifts: for each its stops from the lowest up, [(world position, degrees turned, id of the door)]."""
    node = browser.resolve(STOCK_FILE)
    stock = node.archive.read(node.entry)
    template_at = LIFTS_AT + LIFT_BYTES * TEMPLATE
    template = stock[template_at:template_at + LIFT_BYTES]
    if struct.unpack_from('<QHH', stock, LIST_AT) != STOCK_LIST or struct.unpack_from('<I', template)[0] != TEMPLATE_ID:
        raise ValueError('the stock lift file is not that of game build 1.0.2.1')
    reference = struct.unpack_from('<Q', template, LIFT_STOPS_AT)[0]
    block, stop_at = reference & (1 << OFFSET_SHIFT) - 1, STOPS_AT + (reference >> OFFSET_SHIFT)
    template_stop = stock[stop_at:stop_at + STOP_BYTES]

    out, written = bytearray(stock), 0
    struct.pack_into('<QHH', out, LIST_AT, STOCK_LIST[0], len(lifts), len(lifts))
    for number, stops in enumerate(lifts):
        if not LEAST_STOPS <= len(stops) <= MOST_STOPS:
            raise ValueError('a lift can have %d to %d stops, not %d' % (LEAST_STOPS, MOST_STOPS, len(stops)))
        lift = bytearray(template)
        struct.pack_into('<I', lift, 0, joaat('%s_lift%d' % (new, number)))
        struct.pack_into('%dx' % LIFT_INTERIOR_BYTES, lift, LIFT_INTERIOR_AT)
        struct.pack_into('<QHH', lift, LIFT_STOPS_AT, block | written * STOP_BYTES << OFFSET_SHIFT, len(stops), len(stops))
        struct.pack_into('%ds' % LIFT_BYTES, out, LIFTS_AT + LIFT_BYTES * number, bytes(lift))
        for (place, turn, door), label in zip(stops, LABELS):
            stop = bytearray(template_stop)
            struct.pack_into('<I', stop, STOP_LABEL_AT, joaat(label))
            struct.pack_into('<4f', stop, STOP_PLACE_AT, *place, place[0])
            struct.pack_into('<4f', stop, STOP_TURN_AT, 0, 0, turn, 0)
            struct.pack_into('<2Q', stop, STOP_DOOR_AT, door, door)
            struct.pack_into('%ds' % STOP_BYTES, out, STOPS_AT + STOP_BYTES * written, bytes(stop))
            written += 1
    return bytes(out)
