import tempfile
from pathlib import Path
import unittest
import numpy as np
from cg_tree.collision import AABB, segment_intersects_aabb, segments_intersect_aabb
from cg_tree.experiment import evaluate_pair, summarize
from cg_tree.metrics import covered_point_mask, covered_point_count
from cg_tree.sca import GrowthTrace, grow, GrowthParameters
from cg_tree.scenes import make_scene
from cg_tree.saved_results import SavedScene, SavedTree, visible_node_count, remaining_at_round


class DevelopmentTests(unittest.TestCase):
    def test_batched_slab_matches_scalar_on_parallel_boundary_and_random_segments(self):
        box = AABB((0.,0.,0.), (1.,1.,1.))
        rng = np.random.default_rng(123)
        for start in (np.zeros(3), np.ones(3), np.array([-1.,.5,.5]), rng.uniform(-2,2,3)):
            ends = rng.uniform(-2,2,(200,3))
            ends[:10,0] = start[0]
            ends[10:20,1] = start[1]
            ends[20:30,2] = start[2]
            ends[30] = start
            expected = [segment_intersects_aabb(start,end,box) for end in ends]
            np.testing.assert_array_equal(segments_intersect_aabb(start,ends,box),expected)

    def test_coverage_mask_preserves_order_threshold_and_set_difference(self):
        points = np.array([[.5,0,0],[1.5,0,0],[0,.25,0],[3,0,0]])
        edges = np.array([[0,1]])
        a = np.array([[0.,0,0],[1.,0,0]])
        b = np.array([[1.,0,0],[2.,0,0]])
        m1 = covered_point_mask(points,a,edges,.25)
        m2 = covered_point_mask(points,b,edges,.25)
        np.testing.assert_array_equal(m1,[True,False,True,False])
        np.testing.assert_array_equal(m2,[False,True,False,False])
        self.assertEqual(int((m2 & ~m1).sum())-int((m1 & ~m2).sum()),
                         covered_point_count(points,b,edges,.25)-covered_point_count(points,a,edges,.25))

    def test_trace_and_playback_match_each_growth_prefix(self):
        s = make_scene('narrow',42)
        trace = GrowthTrace()
        inputs = (s.attraction_points,s.seed_nodes,s.seed_parents)
        plain = grow(*inputs,method='M2',obstacles=s.obstacles)
        traced = grow(*inputs,method='M2',obstacles=s.obstacles,trace=trace)
        for field in ('nodes','parents','batches','remaining_point_indices'):
            np.testing.assert_array_equal(getattr(plain,field),getattr(traced,field))
        self.assertEqual(len(trace.redirected_nodes),traced.redirected_proposals)
        self.assertEqual(sum(trace.blocked_per_round),traced.blocked_proposals)
        np.testing.assert_array_equal(np.flatnonzero(trace.retired_round < 0),traced.remaining_point_indices)
        tree = SavedTree(traced.nodes,traced.edges,np.empty((0,2),int),traced.batches,
                         traced.remaining_point_indices,trace.retired_round,None,{})
        saved = SavedScene({'M2':tree},np.empty((0,2,3)),s.attraction_points,np.empty((0,3)),
                           np.array(s.crown_center),np.array(s.crown_radii),len(s.seed_nodes))
        for round_ in range(traced.rounds+2):
            n = visible_node_count(len(s.seed_nodes),traced.batches,round_)
            offsets = s.attraction_points[:,None,:]-traced.nodes[None,:n,:]
            expected = np.flatnonzero(np.min(np.sum(offsets**2,axis=2),axis=1)>GrowthParameters().removal_distance**2)
            np.testing.assert_array_equal(remaining_at_round(saved,tree,round_,.38),expected)
        self.assertEqual(visible_node_count(len(s.seed_nodes),traced.batches,traced.rounds),len(traced.nodes))

    def test_summary_uses_actual_seed_and_scene(self):
        with tempfile.TemporaryDirectory() as directory:
            rows = evaluate_pair(make_scene('open',19),Path(directory))
        summary,paired,aggregate = summarize(rows)
        self.assertEqual(len(summary),3)
        self.assertEqual(paired[0]['seed'],19)
        self.assertEqual(aggregate[0]['seeds'],1)
        self.assertEqual(aggregate[0]['mean_coverage_delta_pp'],0)
        self.assertTrue(all(r['sd_coverage_pct']==0 for r in summary))
