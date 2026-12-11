from types import SimpleNamespace
import unittest
import numpy as np
from cg_tree.growth_animation import GrowthTransition, ease
from cg_tree.foliage import leaf_mesh


class GrowthAnimationTests(unittest.TestCase):
    def setUp(self):
        self.tree = SimpleNamespace(nodes=np.array([(0.,0.,float(i)*.22) for i in range(7)]),
            edges=np.column_stack((np.arange(6),np.arange(1,7))),batches=np.ones(5,dtype=int))
        self.saved = SimpleNamespace(seed_node_count=2,obstacles=np.empty((0,2,3)))

    def test_exact_endpoints_growth_and_no_source_mutation(self):
        original = self.tree.nodes.copy()
        for round_ in range(5):
            transition=GrowthTransition(self.saved,self.tree,round_)
            n=2+round_
            np.testing.assert_array_equal(transition.at(0).nodes,self.tree.nodes[:n])
            np.testing.assert_array_equal(transition.at(1).nodes,self.tree.nodes[:n+1])
            for phase in (.1,.4,.9):
                frame=transition.at(phase)
                np.testing.assert_array_equal(frame.nodes[:n],self.tree.nodes[:n])
                np.testing.assert_allclose(frame.nodes[n],self.tree.nodes[n-1]+ease(phase)*(self.tree.nodes[n]-self.tree.nodes[n-1]))
                self.assertTrue(np.isfinite(frame.leaves.vertices).all())
                triangles=frame.leaves.vertices[frame.leaves.faces]
                areas=np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1)
                self.assertTrue((areas>0).all())
        np.testing.assert_array_equal(self.tree.nodes,original)

    def test_leaf_birth_retirement_and_finished_tree(self):
        first=GrowthTransition(self.saved,self.tree,0)
        self.assertEqual(first.at(.1).leaves.count,0)
        self.assertGreater(first.at(.5).leaves.count,0)
        transition=GrowthTransition(self.saved,self.tree,3)
        self.assertEqual(len(transition.retiring),5)
        final=transition.at(1).leaves
        expected=leaf_mesh(self.tree.nodes[:6],self.tree.edges[:5],2)
        np.testing.assert_array_equal(final.vertices,expected.vertices)
        np.testing.assert_array_equal(final.colors,expected.colors)
        finished=GrowthTransition(self.saved,self.tree,5)
        np.testing.assert_array_equal(finished.at(.5).nodes,self.tree.nodes)
        np.testing.assert_array_equal(finished.at(.5).leaves.vertices,finished.at(1).leaves.vertices)


if __name__ == '__main__':
    unittest.main()
