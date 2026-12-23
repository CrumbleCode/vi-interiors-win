"""The checks in tools/*.c that the scripts need, compiled when they are first used or have changed."""
import os
import subprocess

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools')
MADE = os.path.join(TOOLS, 'local')                      # not in the repo


def program(name):
    """The path of a compiled tool."""
    source, made = os.path.join(TOOLS, name + '.c'), os.path.join(MADE, name)
    if not os.path.exists(made) or os.path.getmtime(made) < os.path.getmtime(source):
        os.makedirs(MADE, exist_ok=True)
        own = '%s.%d' % (made, os.getpid())              # several may compile it at once
        subprocess.run(['gcc', '-O2', '-o', own, source, '-lm'], check=True)
        os.replace(own, made)
    return made
