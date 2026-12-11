"""Check new video schedules and leaf counts against their archived skeletons."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.foliage import leaf_mesh


def main():
    records = []
    for path in sorted((ROOT/'deliverables/foliage').glob('*_leaves.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        source = ROOT/'run_outputs'/data['source_results']
        skeleton = source/'skeletons'/f"{data['scene']}_seed{data['seed']}.npz"
        assert hashlib.sha256(skeleton.read_bytes()).hexdigest() == data['skeleton_sha256']
        assert hashlib.sha256((source/'runs.csv').read_bytes()).hexdigest() == data['runs_csv_sha256']
        assert data['decode_passed'] and data['decorative_foliage'] and not data['geometry_regenerated']
        assert data['resolution'] == [1600,900] and data['fps'] == 30
        frames, checked = 0,0
        with np.load(skeleton) as saved:
            assert len(data['frame_schedule']) == max(len(saved[f'{m}_batches']) for m in ('M0','M1','M2'))+1
            for round_,entry in enumerate(data['frame_schedule']):
                assert entry['round'] == round_ and entry['first_frame'] == frames
                for method in ('M0','M1','M2'):
                    n = len(saved['seed_nodes'])+int(saved[f'{method}_batches'][:round_].sum())
                    assert entry['visible_nodes'][method] == n
                    nodes, edges = saved[f'{method}_nodes'][:n], saved[f'{method}_edges']
                    edges = edges[edges[:,1] < n]
                    leaves = leaf_mesh(nodes,edges,len(saved['seed_nodes']),saved['obstacles'],data['leaf_density'])
                    assert leaves.count == entry['decorative_leaves'][method]
                    if round_ == 0:
                        assert leaves.count == 0
                    checked += 1
                frames += entry['frames']
        assert frames == data['frames'] and frames/data['fps'] == data['duration_seconds']
        records.append(dict(video=path.with_suffix('.mp4').name,frames=frames,
                            method_rounds_checked=checked,source_hashes_passed=True,
                            leaf_counts_match_visible_geometry=True,decode_passed=True))
    assert len(records) == 2
    (ROOT/'run_outputs/foliage_20261210/media_verification.json').write_text(
        json.dumps(records,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(records,indent=2))


if __name__ == '__main__':
    main()
