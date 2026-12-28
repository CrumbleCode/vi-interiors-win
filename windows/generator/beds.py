"""Beds of the game that are a frame with a blanket only: the mattress and the pillows are models of their own, which it puts there too."""
import math
import re

# From where the bed is, as the game has them: [model, x, y, z].
BEDDING = {'prop_am_furnset02_bed_queen_01a': [['prop_am_mattress_queen_megarig_01a', 0, -0.1, 0], ['prop_am_pillow_queen_megarig_01a', -0.4, -0.4, 0.59], ['prop_am_pillow_queen_megarig_01a', 0.4, -0.4, 0.59]]}
PILLOW, NEAR = re.compile(r'pillow_|mattress_queen'), 1.3


def made(items):
    """The things with every such bed made. What there was of its bedding already is taken away first, so that this can be done twice."""
    beds = [item for item in items if item['model'] in BEDDING]
    out = [item for item in items if not (PILLOW.search(item['model']) and any(math.dist(item['position'], bed['position']) < NEAR for bed in beds))]
    for bed in beds:
        _, _, a, b = bed['rotation']
        turn = 2 * math.atan2(a, b)
        for model, x, y, z in BEDDING[bed['model']]:
            at = bed['position'][0] + x * math.cos(turn) - y * math.sin(turn), bed['position'][1] + x * math.sin(turn) + y * math.cos(turn), bed['position'][2] + z
            out.append({'model': model, 'position': [round(v, 4) for v in at], 'rotation': list(bed['rotation'])})
    return out
