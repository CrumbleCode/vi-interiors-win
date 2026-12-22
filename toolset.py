"""Puts the archive tools of rpf9-toolset-private on the import path. RPF9_TOOLSET: that repo, if it is not beside this one."""
import os
import sys

BESIDE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rpf9-toolset-private')
TOOLS = os.path.join(os.environ.get('RPF9_TOOLSET', BESIDE), 'rpf9')
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'psolib')]
