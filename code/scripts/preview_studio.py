"""Render actual material/shadow previews for visual review."""
from pathlib import Path
import sys
import polyscope as ps
import polyscope.imgui as gui
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer

viewer=ComparisonViewer(ps,gui,ResultSet(ROOT/'run_outputs/final_20261209'),'open',42)
viewer.presentation=True
viewer.studio=True
viewer.focus='M2'
viewer.panel_visible=False
viewer.initialize()
for scene,focus in [('open','M2'),('narrow','M2'),('narrow','All')]:
    viewer.focus=focus
    viewer.select(scene,42)
    viewer.reset_view()
    ps.frame_tick()
    ps.frame_tick()
    Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=False)).save(ROOT/f'deliverables/rendering_20261210/studio_{scene}_{focus}.png')
print('Rendered three studio previews')
