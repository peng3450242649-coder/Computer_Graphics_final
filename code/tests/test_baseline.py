import unittest
from dataclasses import replace

import numpy as np

from cg_tree.sca import GrowthParameters, grow
from cg_tree.scenes import make_scene


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = make_scene()
        cls.parameters = GrowthParameters()
        cls.inputs = (cls.scene.attraction_points, cls.scene.seed_nodes, cls.scene.seed_parents)
        cls.run_a = grow(*cls.inputs, cls.parameters)
        cls.run_b = grow(*cls.inputs, cls.parameters)

    def test_fixed_seed_reproduces_tree_and_exhausts_active_points(self):
        result = self.run_a
        np.testing.assert_array_equal(self.scene.attraction_points, make_scene().attraction_points)
        for field in ("nodes", "parents", "batches", "remaining_point_indices"):
            np.testing.assert_array_equal(getattr(result, field), getattr(self.run_b, field))
        crown_coordinates = (
            self.scene.attraction_points - self.scene.crown_center
        ) / self.scene.crown_radii
        self.assertTrue(np.all(np.linalg.norm(crown_coordinates, axis=1) <= 1))
        self.assertEqual(result.termination, "no_segments_added")
        self.assertEqual(result.batches[-1], 0)
        self.assertEqual(len(result.remaining_point_indices), 0)

    def test_skeleton_is_a_branching_tree_with_fixed_length_steps(self):
        result = self.run_a
        seed_count = len(self.scene.seed_nodes)
        np.testing.assert_array_equal(result.nodes[:seed_count], self.scene.seed_nodes)
        np.testing.assert_array_equal(result.parents[:seed_count], self.scene.seed_parents)
        self.assertEqual(len(result.edges), len(result.nodes) - 1)
        self.assertTrue(np.all(result.edges[:, 0] < result.edges[:, 1]))
        self.assertTrue(np.any(np.bincount(result.edges[:, 0]) > 1))
        new_edges = result.edges[seed_count - 1:]
        lengths = np.linalg.norm(result.nodes[new_edges[:, 1]] - result.nodes[new_edges[:, 0]], axis=1)
        np.testing.assert_allclose(lengths, self.parameters.step_length)
        self.assertEqual(result.batches.sum(), len(result.nodes) - seed_count)
        cursor = seed_count
        for count in result.batches:
            self.assertTrue(np.all(result.parents[cursor:cursor + count] < cursor))
            cursor += count

    def test_iteration_limit_with_active_points(self):
        result = grow(*self.inputs, replace(self.parameters, max_iterations=2))
        self.assertEqual(result.termination, "iteration_limit")
        self.assertEqual(result.rounds, 2)
        self.assertTrue(np.all(result.batches > 0))
        self.assertGreater(len(result.remaining_point_indices), 0)

    def test_out_of_range_point_stays_active_in_empty_round(self):
        result = grow(np.array([[0., 0., 8.]]), np.zeros((1, 3)), np.array([-1]))
        self.assertEqual(result.termination, "no_segments_added")
        np.testing.assert_array_equal(result.batches, [0])
        np.testing.assert_array_equal(result.remaining_point_indices, [0])

    def test_seed_retires_coincident_and_removal_boundary_points(self):
        points = np.array([[0., 0., 0.], [self.parameters.removal_distance, 0., 0.]])
        result = grow(points, np.zeros((1, 3)), np.array([-1]), self.parameters)
        np.testing.assert_array_equal(result.batches, [0])
        self.assertEqual(len(result.remaining_point_indices), 0)


if __name__ == "__main__":
    unittest.main()
