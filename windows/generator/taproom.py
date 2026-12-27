"""A bar as people know it: a long counter with its bottles that one sees from the door, benches along the walls under neon, high tables, a corner where a band plays,
and the pool table in a part of its own (areas.py). The light is low, and comes from lamps over the counter and on the walls instead of from an even grid."""
from . import plans
from .corner import outer
from .special import P, along, piece

BAND = [[P + 'drum_kit_01a', 1.75, 0.62, 0, 180], [P + 'guitar_amp_01a', 0.55, 0.32, 0, 180], [P + 'speaker_stage_01c', 3.3, 0.42, 0, 165], [P + 'microphone_stand_01a', 1.7, 1.75, 0, 180], [P + 'guitar_stand_01a', 0.65, 1.0, 0, 200]]
OVER_BAR, SCONCE, HIGH_SCONCE = P + 'light_pendant_shade_04a', P + 'light_sconce_shade_04b', 1.85
OVER_ROOM = P + 'light_pendant_bowl_01a'
APART = 2.9                                              # metres between lamps on a wall


def under_ceiling(home, model, x, y):
    home.put(model, x, y, home.ceiling - home.box_of(model)[1][2] - 0.005, 0)


def over_counter(hall, side, start, end, deep):
    """Small lamps in a row over the edge of the counter."""
    count = max(2, round((end - start) / 1.3))
    for k in range(count):
        x, y = plans.spot(hall.room, side, start + (end - start) * (k + 0.5) / count)
        into = {'south': (0, 1), 'north': (0, -1), 'west': (1, 0), 'east': (-1, 0)}[side]
        under_ceiling(hall.home, OVER_BAR, x + into[0] * deep, y + into[1] * deep)


def sconces(space):
    """Lamps on what is bare of the walls."""
    count = 0
    for side in plans.OPPOSITE:
        low, high = space.room.along(side)
        for k in range(max(1, int((high - low) / APART))):
            at = low + (high - low) * (k + 0.5) / max(1, int((high - low) / APART))
            if any(d.side == side and d.start - 0.3 < at < d.end + 0.3 for d in (*space.room.doors, *space.room.windows)):
                continue
            count += bool(space.hang([SCONCE], side, at, HIGH_SCONCE))
    return count


def taproom(shops, home, spaces, rng, ceiling):
    hall = spaces['shop']
    room, door = hall.room, outer(hall.room)
    longest = max(room.wide, room.deep)
    before, behind = len(hall.on_wall), []
    for most in (6, 5, 4, 3):                            # as long as there is a wall for
        if most * 1.2 + 0.75 < 0.75 * longest and shops.counter(hall, [(home.main, shops.bar(rng, most, ceiling))], rng, home.main, ceiling):
            over_counter(hall, *hall.on_wall[before], 1.85)
            behind = hall.taken[-1:]                     # has those lamps already
            break
    else:
        hall.lacks['counter'] = 25
    if room.area > 62:
        along(shops, hall, [piece(BAND, 3.75, 2.15, 1.5)], rng)
    if 'games' not in spaces:
        along(shops, hall, [piece([[P + 'dartboard_01a', 0.6, 0.02, 1.73, 180]], 1.2, 0.3, 2.0)], rng)
    nooks = shops.nooks(rng, 9)
    benches, rest = [one for one in nooks if 'bench' in one.source], [one for one in nooks if 'bench' not in one.source and not ('games' in one.source and 'games' in spaces)]
    along(shops, hall, benches[:max(2, int(room.area / 16))], rng)
    x, y = plans.spot(room, door.side, door.middle)
    along(shops, hall, rest[:3], rng, door=(x, y))
    along(shops, hall, [high_table(rng) for _ in range(int(room.area / 26))], rng)
    tables = [(home.main, shops.table(rng)) for _ in range(max(2, int(room.area / 11)))]
    if shops.fill_middle(hall, tables, rng, home.main, ceiling, len(home.items) + 190) < 2:
        hall.lacks['tables'] = 12
    shops.fill_middle(hall, [(home.main, shops.table(rng)) for _ in range(int(room.area / 18))], rng, home.main, ceiling, len(home.items) + 90, aisle=0.62)       # a bar is close
    lamps = [(room.x0 + room.wide * (i + 0.5) / max(1, round(room.wide / 3.6)), room.y0 + room.deep * (k + 0.5) / max(1, round(room.deep / 3.6)))
             for i in range(max(1, round(room.wide / 3.6))) for k in range(max(1, round(room.deep / 3.6)))]
    for x, y in lamps:
        if not any(a - 0.4 < x < b + 0.4 and c - 0.4 < y < d + 0.4 for a, b, c, d in behind):
            under_ceiling(home, OVER_ROOM, x, y)
    sconces(hall)


def high_table(rng):
    """To stand or sit at along a wall or under a window."""
    return piece([[P + 'table_16a', 0.95, 0.56, 0, rng.uniform(-9, 9)], [P + 'chair_stool_16a', 0.22, 0.56, 0, 90 + rng.uniform(-15, 15)], [P + 'chair_stool_16a', 1.68, 0.56, 0, 270 + rng.uniform(-15, 15)],
                  [P + 'chair_stool_16a', 0.95, 1.32, 0, rng.uniform(-15, 15)], [P + rng.choice(('beer_patriot_bottle_01a_open', 'beer_logger_can_01a_open', 'beer_stronzo_bottle_01a_open')), 0.76, 0.5, 1.052, 0],
                  [P + 'napkin_disp_03a', 0.95, 0.35, 1.052, 0], [P + 'ashtray_01a', 1.15, 0.62, 1.052, 40]], 1.9, 1.6, 1.25)


KINDS = {'bar': {'name': 'bar', 'from': ('bar',), 'floors': ('wood', 'cherry', 'walnut'), 'paints': (11, 13, 22, 46, 42, 50, 10), 'back': ('lqr', 'cnv'), 'made': taproom, 'lamp': None}}
