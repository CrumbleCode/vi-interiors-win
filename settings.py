"""The settings that setup.sh wrote, for the scripts here. Run by itself, it tells whether this computer is set up."""
import os
import shlex

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'settings.sh')
NEEDED = ('OPENVI', 'RPF9_GAME', 'RPF9_EXE', 'RPF9_KEYBANK', 'RPF9_CRYPT_CFG', 'VI_MAPDUMP')
NOT_SET_UP = """This computer is not set up for making interiors yet. That is for the person whose copy of the game it is. Ask them to run, once:

    ./setup.sh GAME_FOLDER

It prepares their own copy of the game for these tools: it gets the keys to the game's archives out of it, and downloads the
lists of buildings and objects. It takes about a minute and changes nothing in the game. Go on when they say it is done."""


def load():
    """Take over what is not set already; stop when something is missing."""
    if os.path.exists(FILE):
        with open(FILE) as lines:
            words = [word for line in lines for word in shlex.split(line, comments=True)]
        for name, equals, value in (word.partition('=') for word in words):
            if equals:
                os.environ.setdefault(name, value)
    if any(not os.path.exists(os.environ.get(name, '')) for name in NEEDED):
        raise SystemExit(NOT_SET_UP)


if __name__ == '__main__':
    load()
    print('set up')
