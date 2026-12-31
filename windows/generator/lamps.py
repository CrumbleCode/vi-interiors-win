"""The lamps of a home: a fan with a light where one sits and sleeps, one that hangs over the table, one over the mirror, and against the ceiling elsewhere. A home
has one or two kinds of each, that go with its look. Their own zero is where they touch the ceiling or the wall."""
import math
import os
import random
import re

from . import raised

L = 'prop_am_light_'
BULB = 'mint_light_hangingbulb_01a'
CEILING = re.compile(L + r'(flush|fan|pendant|chandelier)|mint_light_hangingbulb')
# By look: against the ceiling; fans; over a table; in a high room; over a mirror.
# Measured in the game, one of each in a shut white room at night (how red against blue, and how uneven on the walls): these are soft and light the whole room.
# Not flush_bowl_04a, flush_bowl_01a, flush_bowl_03b, flush_drum_01a and flush_round: hard arches or only the ceiling, and dark below; nor vanity_01a, 04a, 05a
# and 06a, a white spot on the wall in a dark room; nor pendant_barn_01b, that makes all red, and pendant_drum_07a, with hard shadows.
WET = 'flush_box_01a', 'panel_fluoro_01b'               # of a bathroom: white light, or its tiles look brown
KINDS = {
    'havana': ('flush_bowl_02b flush_box_01a', 'fan_06a fan_01a', 'pendant_shade_08a pendant_shade_12a pendant_shade_20a', 'chandelier_semiflush_13a', 'vanity_02a vanity_07a'),
    'modern': ('flush_circle_01a flush_box_01a', 'fan_08a fan_07a', 'pendant_orb_02b chandelier_semiflush_14a chandelier_semiflush_11a', 'chandelier_semiflush_11a', 'vanity_07a vanity_03a'),
    'patio': ('flush_circle_01a flush_bowl_02a', 'fan_04a fan_10a', 'pendant_shade_03a pendant_bowl_01a pendant_shade_13a', 'chandelier_01a', 'vanity_07a vanity_02a'),
    'family': ('flush_bowl_02a flush_box_01a', 'fan_10a fan_06a', 'pendant_bowl_01a pendant_shade_20a chandelier_semiflush_10a', 'chandelier_01a', 'vanity_02a vanity_07a'),
    'lodge': ('flush_bowl_02b flush_box_01a', 'fan_04a fan_01a', 'chandelier_06a pendant_shade_03a', 'chandelier_semiflush_01a', 'vanity_07a vanity_02a'),
    'cottage': ('flush_bowl_02b flush_box_01a', 'fan_06a fan_01a', 'pendant_shade_10a pendant_shade_12a pendant_shade_03a', 'chandelier_semiflush_13a', 'vanity_07a'),
    'grandma': ('flush_bowl_02b flush_circle_01a', 'fan_01a fan_10a', 'pendant_shade_10a pendant_shade_12a chandelier_semiflush_10a', 'chandelier_semiflush_13a', 'vanity_02a'),
    'panelled': ('flush_bowl_02a flush_bowl_02b', 'fan_09a fan_07a', 'pendant_shade_08a pendant_shade_03a', 'pendant_bowl_01a', 'vanity_02a'),
    'faded': ('flush_bowl_02a flush_circle_01a', 'fan_01a fan_09a', 'pendant_shade_10a pendant_shade_13a', 'pendant_bowl_01a', 'vanity_02a vanity_03a'),
    'riviera': ('flush_circle_01a', 'fan_08a fan_10a', 'chandelier_semiflush_02a chandelier_semiflush_05a', 'chandelier_01a chandelier_semiflush_02a', 'vanity_07a vanity_03a'),
    'gallery': ('flush_circle_01a', 'fan_08a fan_07a', 'chandelier_semiflush_06a pendant_orb_02b', 'chandelier_semiflush_06a chandelier_semiflush_05a', 'vanity_07a vanity_03a'),
    'worn': ('flush_bowl_02a flush_bowl_02b', 'fan_09a fan_01a', 'pendant_shade_08a pendant_shade_20a', 'pendant_bowl_01a', 'vanity_02a'),
}
GLOOMY = 'flush_bowl_01a', 'flush_bowl_03b'            # these light the walls near the ceiling: a small room without a window stays black under them
NARROW = 1.9                                             # metres
LOW_FANS = 'fan_09a', 'fan_07a', 'fan_08a'              # right under the ceiling, for rooms that are not high
WITH_FAN = {'living', 'great', 'studio', 'bed', 'bed2', 'bed3', 'den'}
UNDER_LAMP, UNDER_FAN, OVER_TABLE = 2.0, 2.02, 1.5       # metres that have to be free under it
BY_WALL, HIGH_ROOM = 0.35, 3.1                           # metres from a fan's blades to a wall, which not every room has; from here a ceiling is high
ROOMY = 24.0                                             # square metres of a room in a villa that has fewer lamps for its size
DARK = 14.0                                              # square metres of a room in a villa that the lamp of a fan alone leaves dark
AREA, WITHOUT_WINDOW = 12.0, 5.0                         # square metres for each lamp in a room of the usual height, and where no daylight comes


def kind(space, style, which):
    """The lamps of one use for this home, always in the same order."""
    names = [L + name for name in KINDS.get(style.get('called'), KINDS['family'])[which].split()]
    random.Random(f'lamps {which} {os.path.basename(space.home.path)}').shuffle(names)
    return names


def under(home, model, ceiling=None):
    return (ceiling or home.ceiling) + home.box_of(model)[0][2]


def clears_slope(home, model, x, y, ceiling):
    """Whether the blades of a fan stay under a ceiling that comes down to its sides."""
    reach = radius(home, model) + 0.05
    return all(raised.top(home, x + a * reach, y + b * reach) > ceiling + home.box_of(model)[0][2] + 0.25 for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def hang(space, style, name, state=0):
    """The lamps on the ceiling of a room."""
    room, home = space.room, space.home
    if state == 3:
        if space.rng.random() < 0.9:                     # most still burn; the bulb on its wire gives no light
            home.put(L + 'flush_bowl_02a' if space.rng.random() < 0.8 or not room.windows else BULB, (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2, raised.highest(home, room) - 0.005)
        return
    if name == 'garage':
        first = len(home.items)
        space.lights()
        drop = home.ceiling - raised.highest(home, room)
        for lamp in home.items[first:] if drop > 0.01 else ():      # under a roof of its own, not above the ceiling there
            lamp['position'][2] -= drop
        return
    each = (AREA if room.windows else WITHOUT_WINDOW) * min(1.0, 2.7 / home.ceiling)
    if style.get('villa') and room.area > ROOMY:         # not like the ceiling of a shop
        each *= 2
    count = max(1, round(room.area / each))
    if min(room.wide, room.deep) < NARROW:               # a hall: the game shows only so many lights at a time
        count = max(1, round(max(room.wide, room.deep) / 3.2))
    across = max(1, min(count, round(math.sqrt(count * room.wide / room.deep))))
    along = max(1, round(count / across))
    flat = kind(space, style, 0)[0] if name not in ('bath', 'bath2') else L + WET[0]
    if not room.windows and flat.endswith(GLOOMY):
        flat = L + 'flush_bowl_02a'
    middle, at, over = flat, ((room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2), raised.highest(home, room)
    if name in WITH_FAN:
        fan = next((m for m in [*kind(space, style, 1), *(L + low for low in LOW_FANS)] if under(home, m, over) >= UNDER_FAN and clears_slope(home, m, *at, over) and radius(home, m) + BY_WALL < min(room.wide, room.deep) / 2), None)
        middle = fan or middle
        if over >= HIGH_ROOM and name in ('living', 'great') and (over == home.ceiling or not fan):
            middle = next((m for m in kind(space, style, 3) if under(home, m, over) >= UNDER_LAMP), middle)
    if middle != flat:                                   # one in the middle, and in a large room others round it
        home.put(middle, *at, over - 0.005)
        if count > 2 or style.get('villa') and room.area > DARK:
            for x in (0.17, 0.83):
                for y in (0.17, 0.83) if min(room.wide, room.deep) > 4 else (0.5,):
                    x, y = (x, y) if room.wide >= room.deep or y != 0.5 else (y, x)
                    spot = room.x0 + room.wide * x, room.y0 + room.deep * y
                    if level(home, flat, *spot):
                        home.put(flat, *spot, raised.top(home, *spot) - 0.005)
        return
    for i in range(across):
        for k in range(along):
            x, y = room.x0 + room.wide * (i + 0.5) / across, room.y0 + room.deep * (k + 0.5) / along
            if level(home, flat, x, y) or (i, k) == (across // 2, along // 2):
                home.put(flat, x, y, raised.top(home, x, y) - 0.005)


def level(home, model, x, y):
    """Whether the ceiling over a lamp is flat, all round it."""
    reach = radius(home, model)
    return len({round(raised.top(home, x + a * reach, y + b * reach), 3) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))}) == 1


def radius(home, model):
    low, high = home.box_of(model)
    return max(-low[0], -low[1], high[0], high[1])


def over_table(space, style, x, y):
    """A lamp over the middle of a table; those on the ceiling right beside it go."""
    home = space.home
    over = raised.top(home, x, y)
    model = next((m for m in kind(space, style, 2) if OVER_TABLE <= under(home, m, over)), None)
    if model is None:
        return
    here = home.place(x, y, home.base)
    home.items[:] = [item for item in home.items if not (CEILING.match(item['model']) and 'fan' not in item['model'] and math.dist(item['position'][:2], here[:2]) < 1.3
                                                         and 0 < item['position'][2] - here[2] < over + 0.1)]
    fan = any('light_fan' in item['model'] and math.dist(item['position'][:2], here[:2]) < 1.4 and 0 < item['position'][2] - here[2] < over + 0.1 for item in home.items)
    if not fan:
        home.put(model, x, y, over - 0.005)


def over_mirror(space, style, side, middle):
    model = kind(space, style, 4)[0]
    low, high = space.room.along(side)
    middle = max(low + 0.55, min(high - 0.55, middle))
    if space.home.ceiling > 2.2 and not space.windows(side, middle - 0.35, middle + 0.35):
        space.home.hang(side, space.room.wall(side), middle, model, 2.08)
