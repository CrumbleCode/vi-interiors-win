"""On which side of a fake door its room is. The survey takes the side with more walls round it, and under a house on stilts that is the open space
between the posts: there the room came out in the carport, behind a door that looked the wrong way. A wall is drawn on its outside, so that says it."""
import numpy as np

import build_room_pack as room_pack
import survey_building as survey

BESIDE, HIGH, NEAR = (0.75, 0.95, 1.15), (-0.4, 0.1, 0.6), 0.6      # metres from the door's middle along the wall and up, and through the wall
SURE = 0.6


def faces(triangles, at, through):
    """From -1 to 1: which way along an axis the wall beside a door faces. triangles, at: in the building's axes."""
    along, spots = 1 - through, [np.array([at[1 - through] + side * off, at[2] + up]) for side in (-1, 1) for off in BESIDE for up in HIGH]
    near = triangles[(np.abs(triangles[:, :, through] - at[through]).min(axis=1) < 3) & (triangles[:, :, along].min(axis=1) < at[along] + 2)
                     & (triangles[:, :, along].max(axis=1) > at[along] - 2)]
    a, b, c = (near[:, i][:, [along, 2]] for i in range(3))
    out = np.cross(near[:, 1] - near[:, 0], near[:, 2] - near[:, 0])[:, through]

    def cross(u, v):
        return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
    whole = cross(b - a, c - a)
    flat = np.abs(whole) < 1e-9
    size, votes = np.where(flat, 1, whole), []
    for spot in spots:
        one, two = np.where(flat, -1, cross(spot - a, c - a) / size), np.where(flat, -1, cross(b - a, spot - a) / size)
        hit = np.nonzero((one >= 0) & (two >= 0) & (one + two <= 1))[0]
        depth = np.abs(near[hit, 0, through] * (1 - one[hit] - two[hit]) + near[hit, 1, through] * one[hit] + near[hit, 2, through] * two[hit] - at[through])
        if len(hit) and depth.min() < NEAR:
            votes.append(np.sign(out[hit[depth.argmin()]]))
    return float(np.mean(votes)) if len(votes) > 5 else 0.0


def room_side(building, at, through, real=survey.room_side):
    """As the survey's, but the wall itself comes first where it is clear."""
    if not hasattr(building, 'own_triangles'):
        building.own_triangles = room_pack.in_layout(building.layout, building.triangles.reshape(-1, 3)).reshape(-1, 3, 3)
        building.known_sides = {}                        # a building with 36 doors was asked about each of them for every start: 20 minutes
    key = (*np.round(np.asarray(at, float), 4), through)
    if key not in building.known_sides:
        way = faces(building.own_triangles, np.asarray(at, float), through)
        building.known_sides[key] = real(building, at, through) if abs(way) < SURE else -1 if way > 0 else 1
    return building.known_sides[key]


survey.room_side = room_side
