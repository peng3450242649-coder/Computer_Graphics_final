import unittest
import numpy as np

from cg_tree.candidate_selection import attraction_candidate
from cg_tree.sca import GrowthTrace, grow
from cg_tree.scenes import make_scene


class M2PlusTests(unittest.TestCase):
    def test_attraction_choice_respects_collision_and_original_tie_order(self):
        candidates = np.array([[0.,0.,0.], [1.,1.,0.], [1.,-1.,0.], [2.,0.,0.]])
        points = np.array([[2.,.1,0.], [2.,-.1,0.]])
        # Last candidate wins geometrically even though it occurs later.
        self.assertEqual(attraction_candidate(candidates, np.zeros(4,dtype=bool), points), 3)
        # When that candidate is blocked, the symmetric tie chooses index 1.
        self.assertEqual(attraction_candidate(candidates, np.array([False,False,False,True]), points), 1)
        self.assertIsNone(attraction_candidate(candidates, np.ones(4,dtype=bool), points))

    def test_open_equivalence_and_traced_variant_replay(self):
        scene = make_scene('open', 42)
        inputs = (scene.attraction_points,scene.seed_nodes,scene.seed_parents)
        base = grow(*inputs,method='M2')
        variant = grow(*inputs,method='M2+')
        for field in ['nodes','parents','batches','remaining_point_indices']:
            np.testing.assert_array_equal(getattr(base,field),getattr(variant,field))
        scene = make_scene('narrow', 42)
        inputs = (scene.attraction_points,scene.seed_nodes,scene.seed_parents)
        trace = GrowthTrace(capture_decisions=True)
        variant = grow(*inputs,method='M2+',obstacles=scene.obstacles,trace=trace)
        plain = grow(*inputs,method='M2+',obstacles=scene.obstacles)
        np.testing.assert_array_equal(variant.nodes,plain.nodes)
        np.testing.assert_array_equal(variant.parents,plain.parents)
        self.assertTrue(trace.decisions)
        for event in trace.decisions:
            self.assertGreater(len(event.assigned_point_indices),0)
            feasible = np.flatnonzero(~event.blocked)
            if len(feasible):
                targets = scene.attraction_points[event.assigned_point_indices]
                scores = [sum(float(np.linalg.norm(p-event.candidates[i])) for p in targets)/len(targets) for i in feasible]
                self.assertEqual(event.selected,int(feasible[np.argmin(scores)]))
            else:
                self.assertIsNone(event.selected)


if __name__ == '__main__':
    unittest.main()
