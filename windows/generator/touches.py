"""What one sees outside a house that somebody chose to put there comes back indoors: whom they vote for, their flag, the ornaments they are fond of, their dog."""
import re

P = 'prop_am_'
STANDS = re.compile(r'^prop_am_(orn_(?!bowl|plate)|gnome_)')
HANGS = re.compile(r'orn_\w*(?:fish|gecko|lizard|turtle|sun)_')      # flat, of a wall or a fence: these do not stand on a floor
SIGNS = re.compile(r'^prop_am_sign_election_')
FLAGS = re.compile(r'^prop_am_flag_\w+_(fix_\d|02a)')
DOG = [P + 'dog_bed_01a', P + 'dog_bowl_01a']
LIVING, BY_DOOR = ('living', 'great', 'studio', 'den'), ('hall', 'living', 'great')
MOST = 2                                                 # of a kind of ornament; and of election signs that wait to be put out


def bring_in(spaces, yard, signs, rng):
    """Gives the models. yard: the names of all that is round the house, one for each time that it is there."""
    out = []
    kinds = {}
    for name in sorted(yard):
        kinds.setdefault('ornament' if STANDS.search(name) else 'sign' if SIGNS.search(name) else 'flag' if FLAGS.search(name) else None, {}).setdefault(name, []).append(name)

    def put(models, rooms, front):
        for room in rooms:
            if room in spaces and spaces[room].add(models, front, lambda side, middle, wide: rng.random()):
                out.append(models[0])
                return True
        return False

    for name, there in rng.sample(list(kinds.get('ornament', {}).items()), min(3, len(kinds.get('ornament', {})))):
        for _ in range(min(MOST, len(there))):
            if HANGS.search(name):
                room = next((spaces[one] for one in rng.sample(LIVING + BY_DOOR[:1], len(LIVING) + 1) if one in spaces), None)
                if room:
                    room.bare_wall([name], 1.7, least=1.1)
                    out += [name] * bool(room.home.items and room.home.items[-1]['model'] == name)
                continue
            put([name], LIVING if rng.random() < 0.7 else BY_DOOR, 0.2)
    for name in list(kinds.get('sign', {}))[:MOST]:
        put([name], BY_DOOR, 0.2)
    for name in list(kinds.get('flag', {}))[:1]:
        room = next((spaces[room] for room in (*LIVING, 'bed') if room in spaces), None)
        if room:
            room.bare_wall([name], 1.75, least=1.9)
            out += [name] * (room.home.items[-1]['model'] == name if room.home.items else False)
    if signs.get('dog'):
        put(DOG[:1], LIVING, 0.3)
        put(DOG[1:], ('kitchen', *LIVING), 0.3)
    return out
