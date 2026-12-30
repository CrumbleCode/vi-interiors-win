"""The darker buildings on the map: what is written can be read back, and a recipe holds no corner of the game's."""
import unittest

import numpy as np

from windows import map_shapes, recipe

ROOMS = {'origin': [100.0, 200.0, 5.0], 'heading': 30, 'rooms': [{'low': [100.0, 200.0, 5.0], 'high': [108.0, 206.0, 8.0]}, {'low': [100.0, 206.0, 5.0], 'high': [104.0, 211.0, 8.0]}]}


class MapShapes(unittest.TestCase):
    def test_a_building_reads_back_as_it_was(self):
        recipe.toolset()
        import rpf9_model
        made = {'one': map_shapes.shape(ROOMS), 'two': map_shapes.shape({**ROOMS, 'origin': [130.0, 200.0, 5.0]})}
        data, system_size = map_shapes.dictionary(made)
        file = rpf9_model.Resource(data, system_size)
        drawings = dict(rpf9_model.resource_drawables(file, 4))
        self.assertEqual(set(drawings), {map_shapes.joaat(name) for name in made})
        for name, shape in made.items():
            (*_, mesh), = rpf9_model.drawable_meshes(file, drawings[map_shapes.joaat(name)])
            np.testing.assert_allclose(mesh.positions, shape.corners, atol=0.01)
            np.testing.assert_array_equal(mesh.triangles, shape.triangles)

    def test_no_group_is_too_large_and_no_triangle_is_lost(self):
        triangles = np.arange(3 * 400).reshape(-1, 3)
        groups = map_shapes.groups_of(triangles)
        self.assertTrue(all(len(held) <= map_shapes.MOST_CORNERS and len(group) <= map_shapes.MOST_TRIANGLES for held, group in groups))
        self.assertEqual([[held[i] for i in triangle] for held, group in groups for triangle in group], triangles.tolist())

    def test_a_single_corner_is_copied_too(self):
        source = np.random.default_rng(1).bytes(4096)
        wanted = b''.join(source[at:at + 8] for at in range(0, 4000, 40))
        few, all_of_it = recipe.Copier([('game', source)]), recipe.Copier([('game', source)], (16, 8, 4))
        self.assertEqual([recipe.run(one.commands(wanted), [source]) for one in (few, all_of_it)], [wanted, wanted])
        self.assertEqual((few.used, all_of_it.used), ({}, {0: len(wanted)}))
