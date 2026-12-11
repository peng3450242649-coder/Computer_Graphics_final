"""Check every exported display position against saved rounds and leaf transitions."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cg_tree.growth_animation import GrowthTransition
from cg_tree.saved_results import ResultSet, visible_node_count

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    results = []
    for metadata_path in sorted((ROOT/'deliverables/release_20261210/media').glob('*.json')):
        metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
        source = ROOT/'run_outputs'/metadata['source_results']
        skeleton = source/'skeletons'/f"{metadata['scene']}_seed{metadata['seed']}.npz"
        assert sha(skeleton) == metadata['skeleton_sha256']
        assert sha(source/'runs.csv') == metadata['runs_csv_sha256']
        assert metadata['decode_passed'] and metadata['smooth_interpolation']
        assert not metadata['geometry_regenerated']
        saved = ResultSet(source).saved[metadata['scene'],metadata['seed']]
        steps = metadata['transition_steps']
        schedule = metadata['frame_schedule']
        assert len(schedule) == saved.max_round*steps+1
        frames = checks = endpoints = 0
        cached_round = None
        for i, entry in enumerate(schedule):
            position = i/steps
            round_ = int(position)
            assert entry['display_position'] == position and entry['round'] == round_
            assert entry['first_frame'] == frames
            frames += entry['frames']
            if round_ != cached_round:
                transitions = {m:GrowthTransition(saved,t,round_,metadata['leaf_density']) for m,t in saved.trees.items()}
                cached_round = round_
            for method,tree in saved.trees.items():
                n = visible_node_count(saved.seed_node_count,tree.batches,round_)
                assert entry['visible_nodes'][method] == n
                frame = transitions[method].at(position-round_)
                assert entry['decorative_leaves'][method] == frame.leaves.count
                assert np.isfinite(frame.nodes).all() and np.isfinite(frame.leaves.vertices).all()
                if position == round_:
                    np.testing.assert_array_equal(frame.nodes,tree.nodes[:n])
                    endpoints += 1
                checks += 1
        assert frames == metadata['frames']
        assert frames/metadata['fps'] == metadata['duration_seconds']
        results.append(dict(file=metadata_path.with_suffix('.mp4').name,frames=frames,
            duration_seconds=frames/metadata['fps'],display_positions=len(schedule),
            method_position_checks=checks,exact_round_endpoint_checks=endpoints,source_hashes_passed=True))
    assert len(results) == 2
    target = ROOT/'run_outputs/release_20261210/media_verification.json'
    target.write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(results))


if __name__ == '__main__':
    main()
