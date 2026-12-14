"""Check the new layout protocol, paired inputs and replayed saved geometry."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.output_paths import save_verification
from cg_tree.asymmetric_study import LAYOUTS, SEEDS, asymmetric_scene
from cg_tree.experiment import PARAMETERS
from cg_tree.metrics import evaluation_points, intersecting_edges
from cg_tree.sca import grow


def main():
    output=ROOT/'run_outputs/asymmetric_20261210'
    protocol=json.loads((output/'protocol.json').read_text())
    assert protocol['growth_seeds']==list(SEEDS)
    assert hashlib.sha256((output/'PREDECLARED_PROTOCOL.md').read_bytes()).hexdigest()==protocol['predeclared_sha256']
    for name,sha in protocol['source_sha256'].items():
        assert hashlib.sha256((output/'source_snapshot'/name).read_bytes()).hexdigest()==sha
    checked=0
    for name in LAYOUTS:
        for seed in SEEDS:
            scene=asymmetric_scene(name,seed)
            with np.load(output/'skeletons'/f'{name}_seed{seed}.npz') as data:
                np.testing.assert_array_equal(data['attraction_points'],scene.attraction_points)
                np.testing.assert_array_equal(data['seed_nodes'],scene.seed_nodes)
                np.testing.assert_array_equal(data['seed_parents'],scene.seed_parents)
                np.testing.assert_array_equal(data['evaluation_points'],evaluation_points(scene,5000))
                np.testing.assert_array_equal(data['obstacles'],np.array([(b.lower,b.upper) for b in scene.obstacles]).reshape(-1,2,3))
                seed_edges=np.column_stack((np.arange(8),np.arange(1,9)))
                assert len(intersecting_edges(scene.seed_nodes,seed_edges,scene.obstacles))==0
                for box in scene.obstacles:
                    assert not np.any(np.all((data['evaluation_points']>=box.lower)&(data['evaluation_points']<=box.upper),axis=1))
                for method in ('M0','M1','M2'):
                    result=grow(scene.attraction_points,scene.seed_nodes,scene.seed_parents,PARAMETERS,method=method,obstacles=scene.obstacles)
                    for field in ('nodes','parents','batches','remaining_point_indices'):
                        np.testing.assert_array_equal(getattr(result,field),data[f'{method}_{field}'])
                        if name=='open': np.testing.assert_array_equal(data[f'{method}_{field}'],data[f'M0_{field}'])
                    checked+=1
            if seed==229: print(f'Exact replay and inputs: {name}',flush=True)
    report=dict(exact_replayed_runs=checked,verified_input_sets=120,open_exact_three_method_pairs=30,
        seed_trunks_collision_free=True,evaluation_points_outside_obstacles=True,
        input_sampling_matches_protocol=True,protocol_and_source_snapshot_hashes_verified=True)
    save_verification(output/'input_replay_verification.json', report)
    print(json.dumps(report))


if __name__=='__main__': main()
