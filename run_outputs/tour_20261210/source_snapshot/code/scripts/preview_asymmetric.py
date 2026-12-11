"""Render the three predeclared seed-200 examples with the ordinary viewer."""
import json
from pathlib import Path
import sys
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer


def main():
    out=ROOT/'run_outputs/asymmetric_20261210/screenshots'
    out.mkdir(exist_ok=True)
    results=ResultSet(out.parent)
    viewer=ComparisonViewer(ps,gui,results,'offset-walls',200)
    viewer.presentation=True
    viewer.initialize()
    ps.set_frame_tick_limit_fps_mode('ignore_limits')
    rendered=[]
    for name in results.scenes[1:]:
        viewer.select(name,200)
        viewer.reset_view()
        ps.frame_tick()
        ps.frame_tick()
        assert viewer.saved.obstacles.shape[0]==(1 if name=='partial-screen' else 2)
        Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/f'{name}_seed200.png')
        rendered.append(dict(scene=name,seed=200,methods=list(viewer.saved.trees),obstacles=len(viewer.saved.obstacles)))
    (out.parent/'viewer_verification.json').write_text(json.dumps(dict(actual_opengl_views=rendered),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(rendered))


if __name__=='__main__': main()
