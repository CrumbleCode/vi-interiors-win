"""List the buildings of the map that an interior can go in, as far as their files tell.

usage: find_buildings.py > buildings.tsv        needs VI_MAPDUMP; looks at some thousands of buildings, on every processor

A building is listed when it has a fake door with room behind it. Its doors are numbered as survey_building.py numbers them.
"""
import collections
import multiprocessing
import os
import re
import sys

import numpy as np

import toolset  # noqa: F401  puts the toolset on the path
import build_layout_pack as layout_pack
import rpf9_fs
import survey_building as survey

BUILDING = re.compile(r'.*_(house|home|bld|bldg|building|shop|store|motel|hotel|cabin|bar|diner|garage|apt|office|church|trailer|warehouse)s?(_|\d|$)')
PART_OF_ONE = re.compile(r'^(int|prop|prefab|mint|veg)_|_(s?lod\d*|dtl|det|detail\w*|decals?|signs?|roof\w*|fence\w*|glass\w*|props?|railings?|stairs|lights?|floor\w*|occl\w*)(_|\d|$)')
SIZE = (5.0, 60.0)                                       # metres each way over the ground
DOOR_WIDTH = survey.HUNG_DOOR
ROOM_BEHIND = {'in': 3.0, 'to one side': 1.0, 'to the other': 1.0, 'up': 1.2}    # metres; up from eye height
LOW_WINDOW = 3.2                                         # metres above a door's foot that a window of its floor ends
TASK, TASKS_EACH = 8, 12                                 # buildings at a time, and how many times
COLUMNS = ('model', 'x', 'y', 'turned', 'doors', 'windows', 'size')


def candidates(lists):
    """[(model, place, path)]"""
    boxes, found = {}, []
    with open(lists + '/levels.models.tsv') as lines:
        for line in lines:
            name = line.split('\t', 1)[0]
            if name in boxes or not BUILDING.match(name) or PART_OF_ONE.search(name):
                continue
            low_x, low_y, _, high_x, high_y, _ = (float(v) for v in line.split('\t', 11)[5:11])
            boxes[name] = all(SIZE[0] <= side <= SIZE[1] for side in (high_x - low_x, high_y - low_y))
    names = {name for name, fits in boxes.items() if fits}
    paths = {}
    with open(lists + '/members.tsv') as lines:
        for line in lines:
            name, version, path = line.rstrip('\n').split('\t')
            if name in names and version == layout_pack.MODEL_VERSION:
                paths.setdefault(name, path)
    with open(lists + '/levels.placements.tsv') as lines:
        for line in lines:
            name = line.split('\t', 1)[0]
            if name in paths:
                found.append((name, [float(v) for v in line.split('\t')[2:11]], paths[name]))
    return found


def start(own_doors):
    global browser, hung
    browser, hung = rpf9_fs.Browser(), own_doors


def look_at(candidate):
    """(outcome, the building's line or None)"""
    model, place, path = candidate
    try:
        building = survey.Building(browser, survey.cutout_at(model, place), path)
        found = survey.doors_of(browser, building.archive, building.layout, building.low, building.high)
        doors = {number: survey.Door(building, *door) for number, door in enumerate(found, 1)}
        good = {}
        for number, door in doors.items():
            clear = door.clear()
            if max(found[number - 1][1][:2]) >= DOOR_WIDTH and not door.beside(hung).any() and all(clear[way] >= least for way, least in ROOM_BEHIND.items()):
                good[number] = door
        if not good:
            return ('no fake door' if not doors else 'no room behind a door'), None
        floor = min(door.opening['low'][2] for door in good.values())
        windows = [w for w in survey.windows_of(building, building.layout) if floor < w['low'][2] and w['high'][2] < floor + LOW_WINDOW]
    except (ValueError, LookupError, AssertionError) as error:
        return 'cannot be read: %s' % str(error)[:60], None
    turned = 'yes' if 'rotation' in building.cutout or 'scale' in building.cutout else 'no'
    return 'listed', (model, '%.0f' % place[0], '%.0f' % place[1], turned, ','.join(map(str, good)), str(len(windows)),
                      '%.0fx%.0f' % tuple(building.high[:2] - building.low[:2]))


def main():
    lists = os.environ['VI_MAPDUMP']
    outcomes, rows = collections.Counter(), []
    # Those of one archive together, and new processes now and then: each keeps the tables it has read.
    wanted = sorted(candidates(lists), key=lambda candidate: candidate[2])
    with multiprocessing.Pool(initializer=start, initargs=(survey.own_doors(lists)[1],), maxtasksperchild=TASKS_EACH) as pool:
        for outcome, row in pool.imap_unordered(look_at, wanted, chunksize=TASK):
            outcomes[outcome] += 1
            if row:
                rows.append(row)
    print('\t'.join(COLUMNS))
    for row in sorted(rows):
        print('\t'.join(row))
    for outcome, count in outcomes.most_common():
        print('%6d %s' % (count, outcome), file=sys.stderr)


if __name__ == '__main__':
    if len(sys.argv) != 1:
        raise SystemExit(__doc__)
    np.seterr(all='ignore')
    main()
