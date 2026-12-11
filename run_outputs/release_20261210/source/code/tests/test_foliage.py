import unittest
import numpy as np
from cg_tree.foliage import leaf_mesh


class FoliageTests(unittest.TestCase):
    def setUp(self):
        self.nodes = np.array(((0.,0.,0.),(0.,0.,1.),(0.,0.,1.2),(.1,0.,1.4),(-.1,0.,1.4)))
        self.edges = np.array(((0,1),(1,2),(2,3),(2,4)))

    def test_mesh_attachment_topology_and_source_preservation(self):
        before = self.nodes.copy()
        leaves = leaf_mesh(self.nodes,self.edges,2)
        self.assertEqual(leaves.count,15)
        self.assertTrue(np.isfinite(leaves.vertices).all())
        self.assertTrue(((leaves.faces >= 0) & (leaves.faces < len(leaves.vertices))).all())
        triangles = leaves.vertices[leaves.faces]
        areas = np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1)
        self.assertTrue((areas > 1e-6).all())
        for stem, child in zip(leaves.stems,leaves.attachments):
            parent = self.edges[self.edges[:,1] == child,0][0]
            direction = self.nodes[child]-self.nodes[parent]
            t = np.dot(stem[0]-self.nodes[parent],direction)/np.dot(direction,direction)
            self.assertTrue(0 <= t <= 1)
            np.testing.assert_allclose(stem[0],self.nodes[parent]+t*direction,atol=1e-15)
        np.testing.assert_array_equal(self.nodes,before)
        self.assertEqual(leaf_mesh(self.nodes[:2],self.edges[:1],2).count,0)

    def test_replay_density_and_geometric_identity(self):
        natural = leaf_mesh(self.nodes,self.edges,2)
        sparse = leaf_mesh(self.nodes,self.edges,2,density=3)
        lush = leaf_mesh(self.nodes,self.edges,2,density=7)
        np.testing.assert_array_equal(sparse.vertices.reshape(3,3,11,3),lush.vertices.reshape(3,7,11,3)[:,:3])
        np.testing.assert_array_equal(natural.vertices,leaf_mesh(self.nodes,self.edges,2).vertices)
        # A node reordering that preserves the same directed geometry changes no decoration.
        order = np.array((0,1,2,4,3))
        remapped = leaf_mesh(self.nodes[order],order[self.edges],2)
        np.testing.assert_array_equal(natural.vertices,remapped.vertices)
        # The same visible prefix receives exactly the same leaves after a later frame.
        prefix = leaf_mesh(self.nodes[:3],self.edges[:2],2)
        leaf_mesh(self.nodes,self.edges,2)
        np.testing.assert_array_equal(prefix.vertices,leaf_mesh(self.nodes[:3],self.edges[:2],2).vertices)

    def test_leaf_bounds_and_petioles_clear_walls(self):
        boxes = np.array((((.02,-1.,0.),(.4,1.,2.)),))
        leaves = leaf_mesh(self.nodes,self.edges,2,boxes)
        self.assertGreater(leaves.count,0)
        self.assertLess(leaves.count,leaf_mesh(self.nodes,self.edges,2).count)
        for blade, stem in zip(leaves.vertices.reshape(-1,11,3),leaves.stems):
            low = np.minimum(blade.min(axis=0),stem.min(axis=0))
            high = np.maximum(blade.max(axis=0),stem.max(axis=0))
            self.assertFalse(np.all(high >= boxes[0,0]) and np.all(low <= boxes[0,1]))


if __name__ == '__main__':
    unittest.main()
