import unittest
import numpy as np
from cg_tree.presentation_geometry import branch_mesh, branch_radii


class PresentationGeometryTests(unittest.TestCase):
    def test_taper_and_tubes_preserve_the_skeleton(self):
        nodes = np.array([[0.,0.,0.],[0.,0.,1.],[-.5,0.,2.],[.5,0.,2.]])
        edges = np.array([[0,1],[1,2],[1,3]])
        before = nodes.copy()
        radii = branch_radii(len(nodes), edges)
        self.assertGreater(radii[0], radii[2])
        self.assertEqual(radii[0], radii[1])
        vertices, faces, owners = branch_mesh(nodes, edges)
        self.assertEqual(faces.shape, (len(edges)*32,3))
        self.assertTrue(np.all(np.isfinite(vertices)))
        self.assertTrue(np.all((faces>=0)&(faces<len(vertices))))
        np.testing.assert_array_equal(np.bincount(owners), np.full(len(edges),32))
        for i,(parent,child) in enumerate(edges):
            block = vertices[18*i:18*(i+1)]
            np.testing.assert_allclose(block[:8].mean(axis=0),nodes[parent],atol=1e-15)
            np.testing.assert_allclose(block[8:16].mean(axis=0),nodes[child],atol=1e-15)
            np.testing.assert_allclose(np.linalg.norm(block[:8]-nodes[parent],axis=1),radii[parent])
        np.testing.assert_array_equal(nodes,before)


if __name__ == '__main__':
    unittest.main()
