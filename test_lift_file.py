"""Checks of lift_file.py against a stock lift. usage: test_lift_file.py"""
import struct

import lift_file
from test_interior_pack import check

# The stock lift at -2169, -843: its lowest landing door in int_tst_1_bespoke, that interior's instance there, and
# what the stock lift file calls the door.
STOCK_DOOR_ENTITY, STOCK_INSTANCE, STOCK_DOOR_ID = 5386257895815286531, -2863932818867992094, 12142460577735856396


def main():
    door, instance = (struct.pack('<q', value) for value in (STOCK_DOOR_ENTITY, STOCK_INSTANCE))
    ok = check('a door gets the id that the stock lift file has for it', lift_file.object_id(door, instance) == STOCK_DOOR_ID)
    print('ALL OK' if ok else 'FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
