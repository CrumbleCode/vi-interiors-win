"""Homes with a room of the game itself between ours and the garden, with a door of the game in it that never opens: who came from the garden stood before a
door that does not work. That one is taken away, so that one walks into the sun room, and our own door behind it is the one that opens."""

# By the model of the building: the leaves of the game, and where it has them.
DOORS = {'ky_29b_bd_shell': [('prop_am_door_ky29_01a_l', (-1903.425, -5393.461, 3.916)), ('prop_am_door_ky29_01a_r', (-1902.423, -5391.725, 3.916))]}


def through(layout):
    """Changes the layout. Gives how many leaves went; doing it twice changes nothing."""
    cutout = layout.get('cutout') or {}
    known = DOORS.get(cutout.get('model'), ()) if isinstance(cutout, dict) else ()
    gone = {(one['model'], tuple(one['position'])) for one in layout.get('hidden', ())}
    new = [{'model': model, 'position': list(at)} for model, at in known if (model, at) not in gone]
    if new:
        layout['hidden'] = [*layout.get('hidden', []), *new]
    return len(new)
