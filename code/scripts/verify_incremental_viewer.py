"""Check actual incremental OpenGL frames against complete rebuilds."""
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer


def pixels():
    ps.frame_tick()
    ps.frame_tick()
    return ps.screenshot_to_buffer(transparent_bg=False,include_UI=False)


def main():
    out=ROOT/'deliverables/rendering_20261210'
    viewer=ComparisonViewer(ps,gui,ResultSet(ROOT/'run_outputs/final_20261209'),'narrow',42)
    viewer.presentation=True
    viewer.panel_visible=False
    viewer.initialize()
    ps.set_user_callback(lambda:None)
    comparisons=[]
    for studio in (False,True):
        viewer.studio=studio
        viewer.rebuild()
        for position in (8.2,8.5,16.8):
            viewer.set_position(position-.05)
            handles=viewer._dynamic_geometry['M2'].copy()
            viewer.set_position(position)
            assert viewer.last_update_kind=='positions'
            assert viewer._dynamic_geometry['M2']['branches'] is handles['branches']
            incremental=pixels()
            counts=viewer.leaf_counts.copy()
            viewer.rebuild()
            full=pixels()
            assert viewer.leaf_counts==counts
            error=np.abs(incremental.astype(float)-full.astype(float))
            assert error.mean()<.25, (studio,position,error.mean())
            name=f"{'studio' if studio else 'standard'}_round{position}"
            Image.fromarray(incremental).save(out/f'{name}.png')
            comparisons.append(dict(studio=studio,position=position,mean_pixel_error=float(error.mean()),
                                    max_pixel_error=float(error.max()),vertices_reused=True))
        for position in (8.,8.1,8.25,8.26,8.9,9.,9.1):
            viewer.set_position(position)
            pixels()
        viewer.foliage=False
        viewer.rebuild()
        viewer.set_position(9.4)
        viewer.set_position(9.5)
        assert viewer.last_update_kind=='positions' and not viewer.leaf_counts
        viewer.foliage=True
        viewer.leaf_density=7
        viewer.focus='M2'
        viewer.rebuild()
        viewer.set_position(9.6)
        pixels()
        viewer.focus='All'
        viewer.leaf_density=5
        viewer.rebuild()
    viewer.presentation=False
    viewer.set_round(8)
    assert ps.get_curve_network('M2').is_enabled()
    viewer.presentation=True
    viewer.studio=True
    viewer.set_round(viewer.saved.max_round)
    viewer.panel_visible=True
    viewer.reset_view()
    ps.set_user_callback(viewer.controls)
    ps.set_window_size(1024,768)
    ps.frame_tick()
    ps.frame_tick()
    Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/'studio_controls_small.png')
    report=dict(comparisons=comparisons,topology_boundaries_rendered=True,
                no_leaves_density_focus_switches_passed=True,analysis_restored=True,small_window_rendered=True)
    (ROOT/'run_outputs/rendering_20261210/incremental_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    main()
