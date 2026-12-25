"""Closes the doorways of upstream's own buildings, which are as open as ours were (generator/reveals.py). It changes nothing else in them, and works from
upstream's files, so it can be run again after every merge.

usage, from the repo's folder: python -m windows.homes.closed NAME...
"""
import json
import math
import sys

from windows.homes.home import HERE, Home
from windows.generator import reveals  # noqa: E402, after home, which says where things are

NAMES = ('sn17_house', 'church', 'motel')


class Building(Home):
    """Upstream's building with all that is in it."""

    def __init__(self, name):
        super().__init__(name)
        whole = json.loads((HERE.parent / 'interiors' / (name + '.json')).read_text(encoding='utf-8'))
        self.interior.update(whole)
        self.items = self.interior['items']
        self.base = 0

    def space_of(self, opening):
        """The faces of the walls round the room that the opening is in."""
        room, origin = self.interior['rooms'][opening['room']], self.interior['origin']
        return room['low'][0] - origin[0], room['high'][0] - origin[0], room['low'][1] - origin[1], room['high'][1] - origin[1]

    def paper_at(self, x, y):
        """The paper of the nearest wall that has one."""
        walls = [item for item in self.items if item.get('paper')]
        near = self.place(x, y, 0)
        paper = min(walls, key=lambda item: math.dist(item['position'][:2], near[:2]))['paper'] if walls else reveals.PLASTER
        return next((name for name, model in reveals.walls.WALLPAPERS.items() if model == paper), 'plain')


if __name__ == '__main__':
    for called in sys.argv[1:] or NAMES:
        building = Building(called)
        before = len(building.items)
        print(called, reveals.close(building), 'doorways,', len(building.items) - before, 'things more')
        building.save()
