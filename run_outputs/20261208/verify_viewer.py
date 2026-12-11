"""Render each scene with the actual viewer and validate Unicode-path exports."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))

import polyscope as ps
import polyscope.imgui as gui
from PIL import Image
from cg_tree.viewer import export_png, load_scene, show_comparison
from cg_tree.scenes import SCENE_OBSTACLES

OUTPUT = Path(__file__).resolve().parent
scenes = {
    name: load_scene(OUTPUT / "experiment" / "skeletons" / f"{name}_seed42.npz", name)
    for name in SCENE_OBSTACLES
}
original_show = ps.show
results = []

for scene in scenes:
    def finite_show():
        original_show(forFrames=5)
        path = export_png(ps, OUTPUT / "viewer_screenshots", scene, 42)
        with Image.open(path) as screenshot:
            screenshot.load()
            assert screenshot.size == tuple(ps.get_buffer_size())
            assert screenshot.getextrema()[3] == (255, 255)
            assert any(low != high for low, high in screenshot.getextrema()[:3])
            results.append({"scene": scene, "path": str(path), "size": screenshot.size})
        print(f"PASS: {scene}: {path}", flush=True)
    ps.show = finite_show
    show_comparison(ps, gui, scene, 42, scenes)
    ps.remove_all_structures()

(OUTPUT / "viewer_verification.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
