import unittest

import numpy as np

from cg_tree.collision import AABB
from cg_tree.metrics import covered_point_count, evaluation_points, intersecting_edges
from cg_tree.sca import METHODS, GrowthParameters, grow
from cg_tree.scenes import make_scene


class EvaluationTests(unittest.TestCase):
    def test_coverage_uses_finite_segments_and_includes_the_threshold(self):
        nodes = np.array([[0., 0., 0.], [2., 0., 0.]])
        edges = np.array([[0, 1]])
        points = np.array([[1., .25, 0.], [-.3, 0., 0.], [2.2, 0., 0.], [1., .26, 0.]])
        self.assertEqual(covered_point_count(points, nodes, edges, .25), 2)
        self.assertEqual(covered_point_count(points, nodes, edges[:0], .25), 0)
        self.assertEqual(covered_point_count(points, nodes, np.array([[0, 0]]), .25), 0)

    def test_intersection_counts_an_edge_once_when_two_boxes_hit(self):
        nodes = np.array([[-2., 0., 0.], [2., 0., 0.]])
        edges = np.array([[0, 1]])
        boxes = (AABB((-.5, 0., -1.), (0., 1., 1.)), AABB((.5, -1., -1.), (1., 1., 1.)))
        np.testing.assert_array_equal(intersecting_edges(nodes, edges, boxes), edges)

    def test_evaluation_sample_excludes_obstacles_and_uses_a_reproducible_separate_stream(self):
        scene = make_scene("narrow")
        points = evaluation_points(scene, 1000)
        np.testing.assert_array_equal(points, evaluation_points(scene, 1000))
        self.assertFalse(np.array_equal(points[:100], scene.attraction_points[:100]))
        self.assertEqual(points.shape, (1000, 3))
        coordinates = (points - scene.crown_center) / scene.crown_radii
        self.assertTrue(np.all(np.linalg.norm(coordinates, axis=1) <= 1))
        for box in scene.obstacles:
            self.assertFalse(np.any(np.all((points >= box.lower) & (points <= box.upper), axis=1)))


class DuplicateGrowthTests(unittest.TestCase):
    def test_repeat_from_the_same_parent_ends_the_round_without_appending(self):
        for method in METHODS:
            with self.subTest(method=method):
                result = grow(
                    np.array([[.105, 0., 0.]]), np.zeros((1, 3)), np.array([-1]),
                    GrowthParameters(removal_distance=.01), method=method,
                )
                np.testing.assert_array_equal(result.batches, [1, 0])
                np.testing.assert_array_equal(result.remaining_point_indices, [0])
                self.assertEqual(result.duplicate_proposals, 1)
                self.assertEqual(result.termination, "no_segments_added")

    def test_narrow_seed_42_reaches_an_empty_round(self):
        scene = make_scene("narrow")
        for method in ("M1", "M2"):
            with self.subTest(method=method):
                result = grow(
                    scene.attraction_points, scene.seed_nodes, scene.seed_parents,
                    method=method, obstacles=scene.obstacles,
                )
                self.assertGreater(result.duplicate_proposals, 0)
                self.assertEqual(result.termination, "no_segments_added")
                self.assertEqual(len(intersecting_edges(result.nodes, result.edges, scene.obstacles)), 0)


if __name__ == "__main__":
    unittest.main()
