"""Verify the studio video schedule against its archived tree and display frames."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet,visible_node_count
from cg_tree.growth_animation import GrowthTransition

path=ROOT/'deliverables/rendering_20261210/open_M2_studio.json'
meta=json.loads(path.read_text(encoding='utf-8'))
results=ResultSet(ROOT/'run_outputs'/meta['source_results'])
saved=results.saved[meta['scene'],meta['seed']]
for source,key in [(results.directory/'runs.csv','runs_csv_sha256'),
                    (results.directory/'skeletons'/f"{meta['scene']}_seed{meta['seed']}.npz",'skeleton_sha256')]:
    assert hashlib.sha256(source.read_bytes()).hexdigest()==meta[key]
assert meta['decode_passed'] and meta['studio_shading'] and meta['shown_methods']==['M2']
assert len(meta['frame_schedule'])==saved.max_round*meta['transition_steps']+1
frames=endpoints=0
round_previous=None
for i,entry in enumerate(meta['frame_schedule']):
    position=i/meta['transition_steps']
    round_=int(position)
    assert entry['display_position']==position and entry['first_frame']==frames
    frames+=entry['frames']
    for method,tree in saved.trees.items():
        assert entry['visible_nodes'][method]==visible_node_count(saved.seed_node_count,tree.batches,round_)
    if round_!=round_previous:
        transition=GrowthTransition(saved,saved.trees['M2'],round_,meta['leaf_density'])
        round_previous=round_
    frame=transition.at(position-round_)
    assert entry['decorative_leaves']['M2']==frame.leaves.count
    if position==round_:
        n=visible_node_count(saved.seed_node_count,saved.trees['M2'].batches,round_)
        np.testing.assert_array_equal(frame.nodes,saved.trees['M2'].nodes[:n])
        endpoints+=1
assert frames==meta['frames'] and frames/meta['fps']==meta['duration_seconds']
report=dict(frames=frames,duration_seconds=meta['duration_seconds'],positions_checked=len(meta['frame_schedule']),
            exact_integer_endpoints=endpoints,source_hashes_passed=True,decode_passed=meta['decode_passed'])
(ROOT/'run_outputs/rendering_20261210/video_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report))
