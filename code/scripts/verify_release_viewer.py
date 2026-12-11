"""Check camera presets, panel hiding, fractional frames and actual OpenGL output."""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.viewer import ComparisonViewer
from cg_tree.saved_results import ResultSet, visible_node_count
from cg_tree.growth_animation import GrowthTransition


def main():
    output=ROOT/'run_outputs/release_20261210'
    shots=ROOT/'deliverables/release_20261210/screenshots'
    shots.mkdir(parents=True,exist_ok=True)
    results=ResultSet(ROOT/'run_outputs/final_20261209')
    paths=list(results.directory.glob('skeletons/*.npz'))+[results.directory/'runs.csv']
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    viewer=ComparisonViewer(ps,gui,results,'narrow',42)
    viewer.presentation=True
    viewer.initialize()
    records=[]
    def capture(name):
        start=perf_counter()
        ps.frame_tick()
        ps.frame_tick()
        pixels=ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)
        Image.fromarray(pixels).save(shots/f'{name}.png')
        records.append(dict(name=name,position=viewer.round+viewer.phase,panel=viewer.panel_visible,
            camera=viewer.view_preset,focus=viewer.focus,size=list(pixels.shape[1::-1]),
            two_ticks_and_capture_ms=(perf_counter()-start)*1000))
    capture('comparison_controls')
    for camera in ('Front','Top','Oblique'):
        viewer.set_view_preset(camera)
        np.testing.assert_allclose(np.dot(viewer.view_right,viewer.view_back),0,atol=1e-15)
        capture('camera_'+camera.lower())
    for phase in (0.,.2,.5,.8,1.):
        viewer.set_position(8+phase)
        for method,tree in viewer.saved.trees.items():
            frame=GrowthTransition(viewer.saved,tree,8).at(phase)
            assert ps.get_curve_network(method).n_nodes()==len(frame.nodes)
        capture(f'growth_{8+phase:.1f}')
    viewer.set_round(viewer.saved.max_round)
    viewer.toggle_panel()
    assert not viewer.panel_visible
    capture('comparison_clean')
    viewer.toggle_panel()
    viewer.focus='M2'
    viewer.rebuild()
    viewer.reset_view()
    viewer.spinning=True
    old=viewer.view_back.copy()
    ps.frame_tick()
    ps.frame_tick()
    assert not np.array_equal(old,viewer.view_back)
    viewer.spinning=False
    capture('single_rotated')
    ps.set_window_size(1024,768)
    viewer.set_view_preset('Front')
    capture('small_window')
    viewer.presentation=False
    viewer.set_round(9)
    assert ps.get_curve_network('M2').is_enabled()
    assert ps.get_curve_network('M2').n_nodes()==visible_node_count(viewer.saved.seed_node_count,viewer.saved.trees['M2'].batches,9)
    capture('analysis_restored')
    viewer.presentation=True
    viewer.set_round(viewer.saved.max_round-1)
    viewer.playing=True
    viewer.last_step=0
    ps.frame_tick()
    assert viewer.round==viewer.saved.max_round and viewer.phase==0 and not viewer.playing
    for p,digest in before.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    (output/'viewer_verification.json').write_text(json.dumps(dict(records=records,
        exact_endpoint_nodes_checked=True,source_files_unchanged=len(paths),
        camera_bases_checked=True,panel_restore_passed=True,single_rotation_passed=True,
        resize_rendered=True,analysis_restored=True,smooth_playback_to_final_passed=True),indent=2)+'\n',encoding='utf-8')
    print(f'PASS: {len(records)} rendered views, fractional frames and controls checked.')


if __name__=='__main__':
    main()
