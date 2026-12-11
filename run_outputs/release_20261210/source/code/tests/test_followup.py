import unittest
import numpy as np

from cg_tree.collision import AABB, intersects_obstacles
from cg_tree.paired_statistics import paired_mean_interval
from cg_tree.sca import GrowthParameters, GrowthTrace, grow
from cg_tree.scenes import make_scene
from cg_tree.width_study import corridor_scene


class FollowupTests(unittest.TestCase):
    def test_first_feasible_can_be_rejected_as_duplicate(self):
        trace = GrowthTrace(capture_decisions=True)
        result = grow(np.array([[.105, 0., 0.]]), np.zeros((1, 3)), np.array([-1]),
                      GrowthParameters(removal_distance=.01), method='M2',
                      obstacles=(AABB((.15, -1., -1.), (.18, 1., 1.)),), trace=trace)
        self.assertEqual([e.outcome for e in trace.decisions], ['accepted', 'duplicate_rejected'])
        self.assertEqual(trace.decisions[0].selected, trace.decisions[1].selected)
        self.assertIsNone(trace.decisions[1].child)
        np.testing.assert_array_equal(result.batches, [1, 0])

    def test_bootstrap_resamples_paired_differences_and_matches_reference(self):
        # Perfectly paired effects must retain zero variance despite large subject variance.
        a = np.array([1., 100., -20., 50.])
        b = a + 2
        self.assertEqual(paired_mean_interval(b - a), (2., 2., 2.))
        values = np.array([-4., 1., 2., 6.])
        rng = np.random.Generator(np.random.PCG64(7))
        means = [values[rng.integers(4, size=4)].mean() for _ in range(500)]
        expected = (values.mean(), *np.quantile(means, (.025, .975)))
        np.testing.assert_array_equal(paired_mean_interval(values, seed=7, resamples=500), expected)

    def test_width_baseline_is_original_narrow_and_inputs_shared(self):
        original = make_scene('narrow', 42)
        baseline = corridor_scene(.84, 42)
        self.assertEqual(baseline.obstacles, original.obstacles)
        for width in (.60, .84, 1.20):
            scene = corridor_scene(width, 42)
            np.testing.assert_array_equal(scene.attraction_points, original.attraction_points)
            np.testing.assert_array_equal(scene.seed_nodes, original.seed_nodes)
            self.assertAlmostEqual(scene.obstacles[0].lower[0] - scene.obstacles[1].upper[0], width)

    def test_decisions_match_scalar_collision_and_final_acceptance(self):
        scene = make_scene('narrow', 42)
        inputs = (scene.attraction_points, scene.seed_nodes, scene.seed_parents)
        plain = grow(*inputs, method='M2', obstacles=scene.obstacles)
        trace = GrowthTrace(capture_decisions=True)
        actual = grow(*inputs, method='M2', obstacles=scene.obstacles, trace=trace)
        np.testing.assert_array_equal(plain.nodes, actual.nodes)
        np.testing.assert_array_equal(plain.parents, actual.parents)
        self.assertEqual(len(trace.decisions), actual.blocked_proposals)
        self.assertEqual(sum(e.outcome == 'accepted' for e in trace.decisions), actual.redirected_proposals)
        self.assertTrue(any(e.outcome == 'all_blocked' for e in trace.decisions))
        for event in trace.decisions:
            self.assertTrue(intersects_obstacles(event.start, event.original_endpoint, scene.obstacles))
            expected = [intersects_obstacles(event.start, end, scene.obstacles) for end in event.candidates]
            np.testing.assert_array_equal(event.blocked, expected)
            np.testing.assert_allclose(np.linalg.norm(event.candidates - event.start, axis=1), .22)
            feasible = np.flatnonzero(~event.blocked)
            self.assertEqual(event.selected, int(feasible[0]) if len(feasible) else None)
            if event.outcome == 'accepted':
                np.testing.assert_array_equal(actual.nodes[event.child], event.candidates[event.selected])
                self.assertEqual(actual.parents[event.child], event.parent)
            elif event.outcome == 'duplicate_rejected':
                children = np.flatnonzero(actual.parents == event.parent)
                self.assertTrue(np.any(np.linalg.norm(actual.nodes[children] - event.candidates[event.selected], axis=1) <= .22e-9))
            else:
                self.assertIsNone(event.selected)


if __name__ == '__main__':
    unittest.main()
