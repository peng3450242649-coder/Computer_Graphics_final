from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from cg_tree.collision import AABB, OBB, segment_intersects_aabb, segments_intersect_aabb
from cg_tree.custom_scene import Layout, Wall, generate, walls_from_preset
from cg_tree.decisions import capture_decisions, verify_decisions
from cg_tree.metrics import coverage_masks
from cg_tree.sca import GrowthParameters
from cg_tree.scenes import make_scene
from cg_tree.wall_transforms import (angles_from_matrix, corridor, pivot, rotated,
                                      rotation_matrix, set_gap, translated)


class TransformTests(unittest.TestCase):
    def setUp(self):
        self.walls = walls_from_preset("narrow")
        self.pair = (0, 1)

    def test_selection_and_symmetric_motion(self):
        walls = self.walls + (Wall((0., 1., 2.), (2., .15, 4.)),)
        delta = (.3, .5, -.2)
        moved = translated(walls, self.pair, delta)
        self.assertIs(moved[2], walls[2])
        for i in self.pair:
            np.testing.assert_allclose(np.subtract(moved[i].center, walls[i].center), delta)
        mirrored = translated(walls, (1, 0), delta, symmetric=True)
        self.assertEqual(mirrored[1], moved[1])
        np.testing.assert_allclose(pivot(mirrored, self.pair), pivot(walls, self.pair))

    def test_group_rotation_and_width_preserve_center(self):
        matrix = rotation_matrix((21., -12., 73.))
        center = pivot(self.walls, self.pair)
        walls = rotated(self.walls, self.pair, matrix)
        for original, turned in zip(self.walls, walls):
            np.testing.assert_allclose(turned.corners(), (original.corners()-center) @ matrix.T + center)
        self.assertAlmostEqual(corridor(walls, self.pair)[1], .84)
        for width in (0., .60, .84, 1.20):
            pair = set_gap(walls, self.pair, width)
            self.assertAlmostEqual(corridor(pair, self.pair)[1], width)
            np.testing.assert_allclose(pivot(pair, self.pair), center, atol=1e-12)

    def test_single_wall_turn_disables_width(self):
        walls = rotated(self.walls, (0,), rotation_matrix((0., 0., 25.)))
        self.assertIs(walls[1], self.walls[1])
        self.assertEqual(walls[0].center, self.walls[0].center)
        self.assertIsNone(corridor(walls, self.pair))
        with self.assertRaises(ValueError):
            set_gap(walls, self.pair, .6)

    def test_gizmo_orientation_at_poles(self):
        for pitch in (-90., -15., 90., 123.):
            r = rotation_matrix((27., pitch, -42.))
            angles = angles_from_matrix(r.astype(np.float32))
            np.testing.assert_allclose(rotation_matrix(angles), r, atol=1e-7)


class OrientedWallTests(unittest.TestCase):
    def test_closed_faces_and_scalar_batch_agree(self):
        wall = Wall((0., 0., 0.), (2., .2, 2.), (15., 23., 45.))
        box = wall.box
        self.assertTrue(box.contains(wall.corners()).all())
        start = box.world(np.array([0., -1., 0.]))
        ends = box.world(np.array([[0., -.1, 0.], [0., -.10001, 0.], [0., 2., 0.]]))
        expected = [True, False, True]
        self.assertEqual([segment_intersects_aabb(start, q, box) for q in ends], expected)
        np.testing.assert_array_equal(segments_intersect_aabb(start, ends, box), expected)
        np.testing.assert_array_equal(segments_intersect_aabb(ends, np.tile(start, (3, 1)), box), expected)

    def test_rotation_can_block_or_clear_trunk(self):
        a = Wall((.5, 0., 1.), (.1, 2., 2.), (0., 0., 90.))
        b = replace(a, size=(2., .1, 2.))
        touch = replace(a, center=(1., 0., 1.))
        self.assertEqual(Layout((a, b, touch)).conflicts(make_scene()), (1, 3))
        np.testing.assert_allclose(a.corners().min(axis=0), (-.5, -.05, 0.), atol=1e-14)

    def test_rotated_wall_changes_occlusion(self):
        wall = Wall((0., 0., 0.), (2., .1, 2.))
        points = np.array([[.5, -.2, 0.]])
        nodes = np.array([[.5, .2, 0.], [.5, .2, 1.]])
        for angle, visible in ((0., False), (90., True)):
            box = replace(wall, angles=(0., 0., angle)).box
            near, clear = coverage_masks(points, nodes, np.array([[0, 1]]), .5, (box,))
            self.assertTrue(near[0])
            self.assertEqual(clear[0], visible)

    def test_mixed_scene_generation_and_exact_replay(self):
        a, b = walls_from_preset("narrow")
        walls = (replace(a, angles=(3., 4., 27.)), b)
        with TemporaryDirectory() as tmp:
            results = generate(Layout(walls, 31), tmp)
            saved = results.saved["custom", 31]
            self.assertIsInstance(saved.boxes[0], OBB)
            self.assertIs(type(saved.boxes[1]), AABB)
            self.assertEqual(saved.boxes, tuple(w.box for w in walls))
            self.assertGreater(len(saved.trees["M0"].hits), 0)
            for box in saved.boxes:
                self.assertFalse(box.contains(saved.evaluation_points).any())
                for method in ("M1", "M2"):
                    tree = saved.trees[method]
                    self.assertFalse(any(segment_intersects_aabb(tree.nodes[i], tree.nodes[j], box)
                                         for i, j in tree.edges[saved.seed_node_count-1:]))
            result, events, boxes = capture_decisions(results.directory, "custom", 31)
            self.assertGreater(len(events), 0)
            verify_decisions(result, events, boxes, GrowthParameters().step_length)
