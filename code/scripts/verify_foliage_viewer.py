"""Exercise the real OpenGL viewer and save reproducible foliage screenshots."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.foliage import leaf_mesh
from cg_tree.saved_results import ResultSet, visible_node_count
from cg_tree.viewer import ComparisonViewer


def main():
    output = ROOT/'run_outputs/foliage_20261210'
    output.mkdir(parents=True,exist_ok=True)
    media = ROOT/'deliverables/foliage'
    media.mkdir(parents=True,exist_ok=True)
    results = ResultSet(ROOT/'run_outputs/final_20261209')
    width = ResultSet(ROOT/'run_outputs/width_study_20261209')
    source_paths = [p for r in (results,width) for p in r.directory.glob('skeletons/*.npz')]
    source_paths += [r.directory/'runs.csv' for r in (results,width)]
    hashes = {p:hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}
    viewer = ComparisonViewer(ps,gui,results,'narrow',42)
    viewer.presentation = True
    viewer.initialize()
    records = []

    def render(name, ui=True):
        ps.frame_tick()
        viewer.reset_view(reserve_ui=ui)
        ps.frame_tick()
        pixels = ps.screenshot_to_buffer(transparent_bg=False,include_UI=ui)
        Image.fromarray(pixels).save(media/f'{name}.png')
        np.testing.assert_array_equal(pixels[:,:,3],255)
        assert np.std(pixels[:,:,:3]) > 10
        for method in ('M0','M1','M2'):
            if viewer.focus == 'All' or viewer.focus == method:
                assert ps.get_curve_network(method).is_enabled() == (not viewer.presentation)
        for method, count in viewer.leaf_counts.items():
            if count:
                assert ps.get_surface_mesh(f'{method} leaves').n_faces() == 12*count
        records.append(dict(image=f'deliverables/foliage/{name}.png',scene=viewer.scene,seed=viewer.seed,
            round=viewer.round,focus=viewer.focus,garden=viewer.presentation,foliage=viewer.foliage,
            density=viewer.leaf_density,leaves=viewer.leaf_counts.copy(),resolution=list(pixels.shape[1::-1])))

    ps.set_window_size(1600,1000)
    viewer.reset_view()
    render('narrow_comparison')
    viewer.set_round(0)
    assert all(n == 0 for n in viewer.leaf_counts.values())
    render('narrow_round0')
    viewer.set_round(viewer.saved.max_round//2)
    render('narrow_midgrowth')
    viewer.set_round(viewer.saved.max_round)
    viewer.foliage = False
    viewer.rebuild()
    render('narrow_wood_only')
    viewer.presentation = False
    viewer.rebuild()
    render('narrow_analysis')
    viewer.presentation = viewer.foliage = True
    viewer.focus = 'M2'
    ps.set_window_size(1200,1200)
    viewer.reset_view()
    viewer.rebuild()
    render('narrow_M2',False)
    viewer.select('open',42)
    for density,name in ((3,'sparse'),(5,'natural'),(7,'lush')):
        viewer.leaf_density = density
        viewer.rebuild()
        render(f'open_M2_{name}',False)
    viewer.leaf_density = 5
    viewer.focus = 'All'
    ps.set_window_size(1600,1000)
    viewer.select('one-wall',1)
    viewer.reset_view()
    render('one_wall_comparison')
    viewer.results = width
    viewer.select('corridor-0.60',12)
    viewer.reset_view()
    render('corridor060_comparison')
    # Recover the same decoration after switching datasets, rounds and densities.
    viewer.results = results
    viewer.select('narrow',42)
    viewer.reset_view()
    assert viewer.leaf_counts == records[0]['leaves']
    viewer.playing = True
    viewer.set_round(viewer.saved.max_round-1)
    viewer.last_step = 0
    ps.frame_tick()
    assert viewer.round == viewer.saved.max_round and not viewer.playing
    for path,digest in hashes.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    # Compare actual open-space decoration, not just the skeleton identity.
    opened = results.saved['open',42]
    meshes = [leaf_mesh(t.nodes,t.edges,opened.seed_node_count,opened.obstacles) for t in opened.trees.values()]
    for mesh in meshes[1:]:
        np.testing.assert_array_equal(mesh.vertices,meshes[0].vertices)
        np.testing.assert_array_equal(mesh.colors,meshes[0].colors)
    report = dict(rendered_views=records,source_files_unchanged=len(hashes),
        open_geometry_and_leaf_colors_equal=True,playback_to_final_passed=True,
        navigation_reproducible=True,initial_seed_has_no_leaves=True)
    report['analysis_skeleton_restored_after_garden_toggle'] = True
    (output/'render_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f'PASS: {len(records)} rendered views; {len(hashes)} source files unchanged; open foliage identical.')


if __name__ == '__main__':
    main()
