"""Homes with a room of the game itself between ours and the street, with a door of the game in it that never opens: there our front door was hung at the
inside of that room, and who came from the garden stood before a door that does not work. The game's leaves are hidden, and the same ones hung as ours."""
import math

# By the model of the building: where the leaves are, from the origin of the layout along its axes, their model and turn; and how far in the door is that goes.
DOORS = {'ky_29b_bd_shell': {'leaves': [('prop_am_door_ky29_01a_l', 6.53, -0.2, 90), ('prop_am_door_ky29_01a_r', 6.53, 1.8, 90)], 'world': [(-1903.425, -5393.461, 3.916), (-1902.423, -5391.725, 3.916)], 'gone': (3.0, 0.0)}}
REACH = 1.2                                              # metres round the middle of the doorway that loses its leaves; its frame stays


def through(layout):
    """Changes the layout. Gives how many leaves were hung; doing it twice changes nothing."""
    cutout = layout.get('cutout') or {}
    known = DOORS.get(cutout.get('model')) if isinstance(cutout, dict) else None
    if not known or any(item['model'] == known['leaves'][0][0] for item in layout['items']):
        return 0
    x, y, z = layout['origin']
    turn = math.radians(layout['heading'])
    a, b = known['gone']
    layout['items'][:] = [item for item in layout['items'] if not (item.get('door') and math.hypot(item['position'][0] - x - a, item['position'][1] - y - b) < REACH)]
    for (model, _, _, angle), at in zip(known['leaves'], known['world']):
        dx, dy = at[0] - x, at[1] - y
        own = [round(x + dx * math.cos(turn) + dy * math.sin(turn), 4), round(y + dy * math.cos(turn) - dx * math.sin(turn), 4), at[2]]
        layout['items'].append({'model': model, 'position': own, 'rotation': [0.0, 0.0, round(math.sin(math.radians(angle) / 2), 6), round(math.cos(math.radians(angle) / 2), 6)], 'outside': True, 'door': True})
        layout.setdefault('hidden', []).append({'model': model, 'position': list(at)})
    return len(known['leaves'])
