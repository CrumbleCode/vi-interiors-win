"""Copies of the game's models that more buildings have are in one pack that they share, vi_shared_NAME, and not in the pack of each. The game has room for
about 29,000 rows of models beside its own, and counts a model again for every pack that it is in, also under the same name (copied_game.same_names).

A shared pack has models only: the definitions stay with each interior. An extension brings its own, so that one works without the other. What is shared may only grow
from one release to the next: a building that did not change has no model of its own for it."""
import collections
import json

import copied_game                                       # first: it lets upstream's tools work without the game's archives
import build_interior_pack as pack
import build_layout_pack as layout_pack
import build_room_pack as room_pack
import fewer

def items_of(layout):
    """The things of a layout as Game.build places them."""
    return fewer.shared(copied_game.with_colours([copied_game.unit_turn(item) for item in layout['items']]))


def copies_in(path, new):
    """{Copy: name} of a building."""
    return layout_pack.copies_of(new, items_of(room_pack.read_room_layout(str(path))))


def in_more(buildings):
    """{name: Copy} of what two or more buildings have. buildings: {interior: {Copy: name}}"""
    count, copies = collections.Counter(), {}
    for own in buildings.values():
        count.update(set(own.values()))
        copies.update({name: copy for copy, name in own.items()})
    return {name: copies[name] for name in sorted(count) if count[name] > 1}


def leave_out(names, real=layout_pack.copy_archives):
    """From here on a pack is made without the models with these names."""
    layout_pack.copy_archives = lambda browser, new, copies, paths: real(browser, new, {copy: name for copy, name in copies.items() if name not in names}, paths)


def build_shared(game, new, copies, out):
    """Writes OUT/pack/NEW with these copies, {name: Copy}."""
    wanted = {copy.model for copy in copies.values()} | {copy.paper for copy in copies.values() if copy.paper}
    models = layout_pack.read_models(game.models_path, wanted)
    own = {copy: name for name, copy in copies.items()}
    paths = layout_pack.copy_paths(own, models, game.members_path, ())
    pack.write_pack(new, layout_pack.copy_archives(game, new, own, paths), out)


def write_plan(path, shared, extension):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'extension': extension, 'shared': {name: list(copy) for name, copy in shared.items()}}, f, indent=0)


def read_plan(path):
    """(the extension's name, {name: Copy})"""
    with open(path, encoding='utf-8') as f:
        plan = json.load(f)
    tuples = lambda v: tuple(tuples(one) for one in v) if isinstance(v, list) else v
    return plan['extension'], {name: layout_pack.Copy(*tuples(copy)) for name, copy in plan['shared'].items()}
