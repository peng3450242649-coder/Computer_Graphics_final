import unittest

import numpy as np

from cg_tree.collision import AABB, intersects_obstacles, segment_intersects_aabb
from cg_tree.sca import METHODS, GrowthParameters, grow
from cg_tree.scenes import make_scene


def run(scene, method):
    return grow(
        scene.attraction_points, scene.seed_nodes, scene.seed_parents,
        method=method, obstacles=scene.obstacles,
    )


def count_hits(result, obstacles):
    return sum(
        intersects_obstacles(result.nodes[parent], result.nodes[child], obstacles)
        for parent, child in result.edges
    )


class CollisionTests(unittest.TestCase):
    def test_closed_segment_box_intersection(self):
        box = AABB((0., 0., 0.), (1., 1., 1.))
        cases = (
            ("crosses with both ends outside", (-1., .5, .5), (2., .5, .5), True),
            ("ends on a face", (-1., .5, .5), (0., .5, .5), True),
            ("touches an edge", (-1., 0., .5), (2., 0., .5), True),
            ("touches only a corner", (-1., 1., 0.), (1., -1., 0.), True),
            ("parallel outside a slab", (-1., -0.001, .5), (2., -0.001, .5), False),
            ("ray hits after the segment ends", (-2., .5, .5), (-1., .5, .5), False),
            ("stationary on boundary", (1., .5, .5), (1., .5, .5), True),
            ("stationary outside", (-1., .5, .5), (-1., .5, .5), False),
        )
        for name, start, end, expected in cases:
            with self.subTest(case=name):
                start, end = np.asarray(start), np.asarray(end)
                self.assertEqual(segment_intersects_aabb(start, end, box), expected)
                self.assertEqual(segment_intersects_aabb(end, start, box), expected)

    def test_rejection_neither_adds_a_node_nor_retires_a_point(self):
        points = np.array([[.45, 0., 0.]])
        wall = AABB((.10, -.50, -.50), (.12, .50, .50))
        inputs = points, np.zeros((1, 3)), np.array([-1])
        baseline = grow(*inputs, method="M0", obstacles=(wall,))
        self.assertEqual(count_hits(baseline, (wall,)), 1)
        self.assertEqual(len(baseline.remaining_point_indices), 0)
        for method in ("M1", "M2"):
            with self.subTest(method=method):
                blocked = grow(*inputs, method=method, obstacles=(wall,))
                np.testing.assert_array_equal(blocked.batches, [0])
                np.testing.assert_array_equal(blocked.remaining_point_indices, [0])
                self.assertEqual(blocked.termination, "no_segments_added")
                self.assertEqual(blocked.blocked_proposals, 1)
                self.assertEqual(blocked.redirected_proposals, 0)

    def test_redirection_uses_smallest_feasible_angle_and_fixed_length(self):
        parameters = GrowthParameters(max_iterations=1)
        wall = AABB((.10, -.035, -.035), (.12, .035, .035))
        result = grow(
            np.array([[.6, 0., 0.]]), np.zeros((1, 3)), np.array([-1]),
            parameters, method="M2", obstacles=(wall,),
        )
        self.assertEqual(result.blocked_proposals, 1)
        self.assertEqual(result.redirected_proposals, 1)
        self.assertEqual(count_hits(result, (wall,)), 0)
        direction = result.nodes[1] - result.nodes[0]
        self.assertAlmostEqual(np.linalg.norm(direction), parameters.step_length)
        self.assertAlmostEqual(np.degrees(np.arccos(direction[0] / parameters.step_length)), 30.)

    def test_constrained_growth_rejects_a_seed_edge_crossing_a_box(self):
        wall = AABB((.10, -.10, -.10), (.12, .10, .10))
        for method in ("M1", "M2"):
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "seed tree"):
                grow(
                    np.empty((0, 3)), np.array([[0., 0., 0.], [.22, 0., 0.]]),
                    np.array([-1, 0]), method=method, obstacles=(wall,),
                )


class PairedSceneTests(unittest.TestCase):
    def test_open_scene_is_identical_across_all_methods(self):
        scene = make_scene()
        baseline = run(scene, "M0")
        for method in ("M1", "M2"):
            with self.subTest(method=method):
                result = run(scene, method)
                for field in ("nodes", "parents", "batches", "remaining_point_indices"):
                    np.testing.assert_array_equal(getattr(result, field), getattr(baseline, field))
                self.assertEqual(result.termination, baseline.termination)

    def test_obstacle_scenes_trigger_policies_with_shared_inputs(self):
        open_scene = make_scene()
        for name in ("one-wall", "narrow"):
            with self.subTest(scene=name):
                scene = make_scene(name)
                np.testing.assert_array_equal(scene.attraction_points, open_scene.attraction_points)
                np.testing.assert_array_equal(scene.seed_nodes, open_scene.seed_nodes)
                np.testing.assert_array_equal(scene.seed_parents, open_scene.seed_parents)
                self.assertEqual(scene.crown_center, open_scene.crown_center)
                self.assertEqual(scene.crown_radii, open_scene.crown_radii)
                self.assertFalse(scene.attraction_points.flags.writeable)

                baseline, rejection, redirection = (run(scene, method) for method in METHODS)
                self.assertGreater(count_hits(baseline, scene.obstacles), 0)
                self.assertEqual(count_hits(rejection, scene.obstacles), 0)
                self.assertEqual(count_hits(redirection, scene.obstacles), 0)
                self.assertGreater(rejection.blocked_proposals, 0)
                self.assertGreater(redirection.redirected_proposals, 0)
                self.assertEqual(rejection.redirected_proposals, 0)
                lengths = np.linalg.norm(
                    redirection.nodes[redirection.edges[:, 1]]
                    - redirection.nodes[redirection.edges[:, 0]], axis=1,
                )
                np.testing.assert_allclose(lengths, GrowthParameters().step_length)


if __name__ == "__main__":
    unittest.main()
