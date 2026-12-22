"""Puts OpenVI's archive tools on the import path. OPENVI: its folder, if it is not beside this one."""
import os
import sys

BESIDE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'OpenVI')
TOOLS = os.path.join(os.environ.get('OPENVI', BESIDE), 'openvi')
if not os.path.isdir(TOOLS):
    raise SystemExit('OpenVI is not at %s: clone https://github.com/PhialsBasement/OpenVI there, or set OPENVI' % os.path.dirname(TOOLS))
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'psolib')]
