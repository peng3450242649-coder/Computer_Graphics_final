"""Exercise real OpenGL rendering, saved-data switching and playback without manual clicks."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
import numpy as np
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui
from cg_tree.saved_results import ResultSet, visible_node_count
from cg_tree.viewer import ComparisonViewer, export_png

results = ResultSet(Path(sys.argv[1]))
output = Path(sys.argv[2])
viewer = ComparisonViewer(ps,gui,results,'narrow',42)
viewer.initialize()
records = []
for scene,seed in [('narrow',42),('open',42),('one-wall',5),('narrow',2)]:
    viewer.select(scene,seed)
    for layer in viewer.layers:
        viewer.layers[layer] = layer in ('Walls','Target crown','Remaining points','Redirected branches')
    for round_ in (0,10,viewer.saved.max_round):
        viewer.set_round(round_)
        ps.show(forFrames=3)
        for method,tree in viewer.saved.trees.items():
            n = visible_node_count(viewer.saved.seed_node_count,tree.batches,round_)
            assert ps.get_curve_network(method).n_nodes()==n
        path = export_png(ps,output,scene,seed,label=f'_round{round_}')
        with Image.open(path) as image:
            image.load()
            assert image.size==tuple(ps.get_buffer_size())
            assert image.getextrema()[3]==(255,255)
        records.append(str(path))
    viewer.layers['Coverage difference'] = True
    viewer.rebuild()
    ps.show(forFrames=3)
    path = export_png(ps,output,scene,seed,label='_coverage')
    records.append(str(path))
viewer.playing = True
viewer.set_round(viewer.saved.max_round-1)
viewer.last_step = 0
ps.show(forFrames=3)
assert viewer.round==viewer.saved.max_round and not viewer.playing
(output/'render_checks.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print(f'PASS: {len(records)} rendered views; playback reached final frame')
