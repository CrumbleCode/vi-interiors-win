"""Puts OpenVI's archive tools on the import path, with the settings they need."""
import os
import sys

import settings

settings.load()
TOOLS = os.path.join(os.environ['OPENVI'], 'openvi')
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'psolib')]
