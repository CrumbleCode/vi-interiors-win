"""A door of the building that cannot be opened, because something of the building is in its way, is there from inside too: shut, in a frame, with the floor
before it free. Without this it was a bare wall inside, or a window with a desk before it. The doors of the game all swing, so its leaf is made of boards."""
import random

from . import finish, plans

PRIVATE = ('bath', 'bath2', 'bath3', 'bath4', 'closet', 'closet2', 'gents', 'ladies')
BESIDE = 0.12                                            # metres of wall that stay beside it
THICK, RAIL, RAIL_THICK = 0.03, 0.12, 0.012              # metres: the leaf, the boards on it, and how far those come out
MIDDLE_RAIL, HANDLE = 0.95, 1.02                         # metres above the floor
TWO_LEAVES = 1.5


def mark(plan, shut):
    """Gives each of these doors to the room that it is in. One that a wall between rooms comes against, or in a bathroom, is left out."""
    for door in shut:
        for room in plan.rooms.values():
            low, high = room.along(door.side)
            if room.name in PRIVATE or not low + BESIDE <= door.start < door.end <= high - BESIDE or abs(room.wall(door.side) - door.at) > 0.05:
                continue
            if not any(other.side == door.side and other.start - BESIDE < door.end and other.end + BESIDE > door.start for other in (*room.doors, *room.gates, *room.shut)):
                room.shut.append(door)
                room.windows[:] = [w for w in room.windows if w.side != door.side or w.end < door.start - 0.05 or w.start > door.end + 0.05]


def panelled_leaf(home, side, first, last, high, hinge, paint):
    """hinge: at which end, -1 or 1; the handle is at the other."""
    middle, wide = (first + last) / 2, last - first
    finish.board(home, *side.place(middle, THICK / 2), 0.012, finish.UP, side.facing, high - 0.012, wide, THICK, paint)
    off = THICK + RAIL_THICK / 2
    for on in (first + RAIL / 2, last - RAIL / 2):
        finish.board(home, *side.place(on, off), 0.012, finish.UP, side.facing, high - 0.012, RAIL, RAIL_THICK, paint)
    for z in (0.012 + RAIL / 2, MIDDLE_RAIL, high - RAIL / 2):
        finish.board(home, *side.place(first + RAIL, off), z, side.way, side.facing, wide - 2 * RAIL, RAIL, RAIL_THICK, paint)
    lock = middle - hinge * (wide / 2 - RAIL / 2)
    turned = finish.walls.turn_of(finish.walls.cross(side.facing, side.way), side.facing, side.way)
    for on, z, size in ((lock + hinge * 0.03, HANDLE, (0.022, 0.05, 0.12)), (lock, HANDLE + 0.14, (0.05, 0.02, 0.05))):          # the handle, and the lock over it
        x, y = side.place(on, THICK + RAIL_THICK + size[1] / 2)
        way = side.way
        home.add(finish.PAINTED, x - way[0] * size[2] / 2, y - way[1] * size[2] / 2, z, turned, size)
        home.items[-1]['tint'] = 2


def steel_leaf(home, side, first, last, high, hinge, paint):
    """The way out at the back of a shop: a flat leaf with a plate at its foot and a bar to push. A panelled one is of a home."""
    middle, wide = (first + last) / 2, last - first
    finish.board(home, *side.place(middle, THICK / 2), 0.012, finish.UP, side.facing, high - 0.012, wide, THICK, paint)
    finish.board(home, *side.place(first + 0.04, THICK + PLATE / 2), 0.14, side.way, side.facing, wide - 0.08, 0.22, PLATE, STEEL)
    finish.board(home, *side.place(first + 0.1, THICK + 0.035), PUSH_AT, side.way, side.facing, wide - 0.2, 0.045, 0.03, STEEL)
    for on in (first + 0.1, last - 0.16):
        finish.board(home, *side.place(on, THICK + 0.02), PUSH_AT, side.way, side.facing, 0.06, 0.09, 0.04, STEEL)


PLATE, PUSH_AT, STEEL = 0.004, 1.0, 2                    # metres thick; metres above the floor; the grey of metal
SHOP_PAINTS = (12, 14)


def hang(home, plan, name, shop=False):
    """After finish.finish, which makes their frames."""
    leaf = steel_leaf if shop else panelled_leaf
    paint = random.Random('shut doors ' + name).choice(SHOP_PAINTS if shop else (0, 14, 12, 23))
    count = 0
    for room in plan.rooms.values():
        for side in finish.sides_of(room):
            for first, last, _ in finish.shut_holes(plan, side):
                if side.into != (1 if abs(side.at - (room.x0 if side.along == 'y' else room.y0)) < 0.01 else -1):
                    continue
                first, last, high = first + finish.BESIDE_HOLE, last - finish.BESIDE_HOLE, finish.walls.DOOR_HIGH - finish.BESIDE_HOLE
                if last - first > TWO_LEAVES:
                    middle = (first + last) / 2
                    leaf(home, side, first, middle - 0.004, high, -1, paint)
                    leaf(home, side, middle + 0.004, last, high, 1, paint)
                else:
                    leaf(home, side, first, last, high, -1, paint)
                count += 1
    return count
