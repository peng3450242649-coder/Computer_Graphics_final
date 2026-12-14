import argparse
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from cg_tree import sca
from cg_tree.benchmark_cache import check_equal
from cg_tree.collision import AABB, segment_intersects_aabb, segments_intersect_aabb
from cg_tree.decisions import capture_decisions
from cg_tree.metrics import coverage_masks
from cg_tree.output_paths import new_output, require_unused, save_verification
from cg_tree.scenes import make_scene


class OcclusionTests(unittest.TestCase):
    def test_blocked_nearest_edge_does_not_hide_other_visible_edge(self):
        wall = AABB((.1, -1., -1.), (.2, 1., 1.))
        points = np.array([[0., 0., 0.], [0., 2., 0.]])
        nodes = np.array([[.25, -1., 0.], [.25, 1., 0.], [-.3, 0., 0.]])
        first = np.array([[0, 1]])
        raw, visible = coverage_masks(points, nodes, first, .3, (wall,))
        np.testing.assert_array_equal(raw, [True, False])
        np.testing.assert_array_equal(visible, [False, False])
        # A second, farther edge is visible, exactly on the coverage boundary.
        edges = np.array([[0, 1], [2, 2]])
        raw, visible = coverage_masks(points, nodes, edges, .3, (wall,))
        np.testing.assert_array_equal(visible, [True, False])
        np.testing.assert_array_equal(raw, visible)

    def test_empty_edges_and_open_scene(self):
        points = np.zeros((131, 3))
        for edges, expected in ((np.empty((0, 2), int), False), (np.array([[0, 0]]), True)):
            raw, visible = coverage_masks(points, points, edges, 0., ())
            self.assertEqual(raw.shape, (131,))
            self.assertTrue(np.all(raw == expected))
            np.testing.assert_array_equal(visible, raw)

    def test_paired_slabs_include_contact_and_parallel_segments(self):
        box = AABB((0., 0., 0.), (1., 1., 1.))
        rng = np.random.default_rng(83)
        a, b = rng.uniform(-2, 2, (2, 250, 3))
        a[:3] = [[-1., 0., .5], [-1., 2., .5], [-1., 1., 0.]]
        b[:3] = [[2., 0., .5], [2., 2., .5], [1., -1., 0.]]
        actual = segments_intersect_aabb(a, b, box)
        np.testing.assert_array_equal(actual[:3], [True, False, True])
        np.testing.assert_array_equal(actual, [segment_intersects_aabb(x, y, box) for x, y in zip(a, b)])


class CacheTests(unittest.TestCase):
    def test_fewer_searches_with_identical_results_and_no_cross_run_state(self):
        s = make_scene("narrow", 42)
        inputs = s.attraction_points, s.seed_nodes, s.seed_parents
        with patch.object(sca, "redirected_endpoint", wraps=sca.redirected_endpoint) as search:
            for enabled in (False, True, True):
                search.reset_mock()
                result = sca.grow(*inputs, method="M2", obstacles=s.obstacles, cache_m2=enabled)
                if not enabled:
                    reference = result
                    self.assertEqual(search.call_count, result.blocked_proposals)
                else:
                    self.assertGreater(search.call_count, 0)
                    self.assertLess(search.call_count, result.blocked_proposals)
                    check_equal(reference, result)

    def test_cache_bypassed_for_scoring_and_full_traces(self):
        s = make_scene("one-wall", 1)
        inputs = s.attraction_points, s.seed_nodes, s.seed_parents
        for method, capture in (("M2+", False), ("M2", True)):
            trace = sca.GrowthTrace(capture_decisions=capture)
            with patch.object(sca, "redirection_search", wraps=sca.redirection_search) as search:
                result = sca.grow(*inputs, method=method, obstacles=s.obstacles, trace=trace)
                self.assertGreater(result.blocked_proposals, 0)
                self.assertEqual(search.call_count, result.blocked_proposals)
                if capture:
                    self.assertEqual(len(trace.decisions), result.blocked_proposals)


class OutputTests(unittest.TestCase):
    def test_defaults_are_distinct_and_archives_preserved(self):
        parser = argparse.ArgumentParser()
        with TemporaryDirectory() as temp, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            root = Path(temp)
            with patch("cg_tree.output_paths.Path", return_value=root):
                first = new_output(parser, None, "run")
                second = new_output(parser, None, "run")
            self.assertNotEqual(first, second)
            existing = first / "verification.json"
            existing.write_bytes(b"old")
            save_verification(existing, {"new": 1})
            with self.assertRaises(SystemExit):
                new_output(parser, first, "run")
            with self.assertRaises(SystemExit):
                require_unused(parser, existing)
            self.assertEqual(existing.read_bytes(), b"old")


class ReplayTests(unittest.TestCase):
    def test_display_tolerance_never_applies_to_topology_or_strict_export(self):
        base = Path(__file__).resolve().parents[2] / "run_outputs/final_20261209"
        args = (base, "narrow", 42)
        result, events, _ = capture_decisions(*args, for_display=True)
        self.assertTrue({"accepted", "all_blocked"} <= {e.outcome for e in events})
        with np.load(base / "skeletons/narrow_seed42.npz") as data:
            nodes = data["M2_nodes"].copy()
        nodes[0, 0] += 1e-14
        with patch("cg_tree.decisions.grow", return_value=replace(result, nodes=nodes)):
            capture_decisions(*args, for_display=True)
            with self.assertRaisesRegex(ValueError, "nodes"):
                capture_decisions(*args)
        for field in ("nodes", "parents", "batches", "remaining_point_indices"):
            array = getattr(result, field).copy()
            array.flat[0] += 1
            with patch("cg_tree.decisions.grow", return_value=replace(result, **{field: array})):
                with self.assertRaisesRegex(ValueError, field):
                    capture_decisions(*args, for_display=True)


if __name__ == "__main__":
    unittest.main()
