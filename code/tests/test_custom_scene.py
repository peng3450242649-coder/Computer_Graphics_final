from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from cg_tree import experiment
from cg_tree.collision import AABB, segment_intersects_aabb
from cg_tree.custom_scene import Layout, Wall, generate, walls_from_preset
from cg_tree.custom_viewer import WallEditor
from cg_tree.sca import METHODS
from cg_tree.scenes import SCENE_OBSTACLES, make_scene


class WallTests(unittest.TestCase):
    def test_preview_and_collision_use_the_same_full_extents(self):
        wall = Wall((1., -.5, 2.), (.15, 1.1, 3.))
        self.assertEqual(wall.box, AABB((.925, -1.05, .5), (1.075, .05, 3.5)))
        corners = wall.corners()
        self.assertEqual(len(np.unique(corners, axis=0)), 8)
        np.testing.assert_array_equal(corners.min(axis=0), wall.box.lower)
        np.testing.assert_array_equal(corners.max(axis=0), wall.box.upper)
        for name, expected in SCENE_OBSTACLES.items():
            self.assertEqual(Layout(walls_from_preset(name)).scene().obstacles, expected)
        for size in (0., -1.):
            with self.assertRaises(ValueError):
                Layout((replace(wall, size=(size, 1., 2.)),)).scene()

    def test_touching_or_crossing_the_trunk_is_rejected_without_moving_it(self):
        valid = walls_from_preset("one-wall")
        touching = Wall((.075, 0., 1.), (.15, .5, 2.))
        thin = Wall((0., 0., .11), (.5, .5, .02))
        layout = Layout((*valid, touching, thin))
        self.assertEqual(layout.conflicts(make_scene()), (2, 3))
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "2, 3"):
                generate(layout, tmp)
            self.assertFalse(list(Path(tmp).iterdir()))
        self.assertEqual(layout.walls[1].center, (.075, 0., 1.))
        self.assertEqual(Layout((replace(thin, center=(0., 0., 1.77)),)).conflicts(make_scene()), (1,))

    def test_invalid_seed_or_fully_blocked_crown(self):
        with self.assertRaisesRegex(ValueError, "Seed"):
            Layout((), -1).scene()
        with self.assertRaisesRegex(ValueError, "entire crown"):
            Layout((Wall((0., 0., 3.8), (5., 5., 4.)),)).scene()

    def test_multibox_run_shares_inputs_and_preserves_past_runs(self):
        walls = walls_from_preset("narrow") + (Wall((0., .8, 2.6), (2., .1, 2.)),)
        layout = Layout(walls, 31)
        with TemporaryDirectory() as tmp:
            with patch.object(experiment, "grow", wraps=experiment.grow) as grow:
                first = generate(layout, tmp)
            calls = grow.call_args_list
            self.assertEqual({c.kwargs["method"] for c in calls}, set(METHODS))
            for call in calls:
                for i in range(4):
                    self.assertIs(call.args[i], calls[0].args[i])
                self.assertIs(call.kwargs["obstacles"], calls[0].kwargs["obstacles"])
                self.assertEqual(call.kwargs["obstacles"], tuple(w.box for w in walls))

            saved = first.saved["custom", 31]
            np.testing.assert_array_equal(saved.attraction_points, make_scene(seed=31).attraction_points)
            np.testing.assert_array_equal(saved.obstacles, [(w.box.lower, w.box.upper) for w in walls])
            self.assertGreater(len(saved.trees["M0"].hits), 0)
            for wall in walls:
                box = wall.box
                inside = ((saved.evaluation_points >= box.lower) & (saved.evaluation_points <= box.upper)).all(axis=1)
                self.assertFalse(inside.any())
                for method in ("M1", "M2"):
                    tree = saved.trees[method]
                    self.assertFalse(any(segment_intersects_aabb(tree.nodes[a], tree.nodes[b], box)
                                         for a, b in tree.edges[saved.seed_node_count-1:]))
            before = {p: p.read_bytes() for p in first.directory.rglob("*") if p.is_file()}
            moved = tuple(replace(w, center=(5.+i, 0., 2.)) for i, w in enumerate(walls))
            second = generate(Layout(moved, 31), tmp)
            self.assertNotEqual(first.directory, second.directory)
            self.assertTrue(all(p.read_bytes() == content for p, content in before.items()))
            updated = second.saved["custom", 31]
            np.testing.assert_array_equal(updated.obstacles, [(w.box.lower, w.box.upper) for w in moved])
            np.testing.assert_array_equal(updated.trees["M0"].nodes, saved.trees["M0"].nodes)
            for method in ("M1", "M2"):
                np.testing.assert_array_equal(updated.trees[method].nodes, updated.trees["M0"].nodes)
                self.assertFalse(np.array_equal(updated.trees[method].nodes, saved.trees[method].nodes))

    def test_stale_result_cannot_be_shown_after_wall_or_seed_edits(self):
        editor = WallEditor(None, None)
        editor.generated = editor.layout
        for draft in (replace(editor.generated, seed=9), Layout(())):
            editor.layout = draft
            with self.assertRaisesRegex(ValueError, "Generate"):
                editor.compare()


if __name__ == "__main__":
    unittest.main()
