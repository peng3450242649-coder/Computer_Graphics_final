"""Check an experiment's geometry, metrics and trace against stored data."""
import argparse
import csv
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cg_tree.output_paths import save_verification
from cg_tree.metrics import covered_point_count, intersecting_edges
from cg_tree.collision import AABB
from cg_tree.saved_results import ResultSet
from cg_tree.sca import METHODS


def read_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--reference',type=Path)
    args=p.parse_args()
    results=ResultSet(args.results)
    checked=0
    for (scene,seed),saved in results.saved.items():
        obstacles=tuple(AABB(tuple(lo),tuple(hi)) for lo,hi in saved.obstacles)
        for method,tree in saved.trees.items():
            assert len(tree.nodes)==saved.seed_node_count+int(tree.batches.sum())
            assert np.all(tree.edges[:,0]<tree.edges[:,1])
            new_edges=tree.edges[saved.seed_node_count-1:]
            hits=intersecting_edges(tree.nodes,new_edges,obstacles)
            np.testing.assert_array_equal(hits,tree.hits)
            assert len(hits)==int(tree.stats['intersecting_new_edges'])
            if method!='M0': assert len(hits)==0
            covered=covered_point_count(saved.evaluation_points,tree.nodes,tree.edges,results.coverage_distance)
            assert covered==int(tree.stats['covered_points'])
            if tree.retired_round is not None:
                np.testing.assert_array_equal(np.flatnonzero(tree.retired_round<0),tree.remaining)
                assert len(tree.redirected_nodes)==int(tree.stats['redirected_proposals'])
                assert len(np.unique(tree.redirected_nodes))==len(tree.redirected_nodes)
            if scene=='open':
                np.testing.assert_array_equal(tree.nodes,saved.trees['M0'].nodes)
                np.testing.assert_array_equal(tree.edges,saved.trees['M0'].edges)
            checked+=1
    comparison={'reference_pairs':0,'exact_arrays':0,'close_arrays':0,'max_coordinate_difference':0.0}
    if args.reference:
        ref_rows=read_rows(args.reference/'runs.csv')
        new_rows={(r['scene'],r['seed'],r['method']):r for r in read_rows(args.results/'runs.csv')}
        for r in ref_rows:
            actual=new_rows[r['scene'],r['seed'],r['method']]
            for k,v in r.items():
                if k not in ('generation_ms','trial_1_ms','trial_2_ms','trial_3_ms'):
                    assert v==actual[k], (r['scene'],r['seed'],r['method'],k,v,actual[k])
        for path in (args.reference/'skeletons').glob('*.npz'):
            with np.load(path) as before,np.load(args.results/'skeletons'/path.name) as after:
                for key in before.files:
                    if np.array_equal(before[key],after[key]):
                        comparison['exact_arrays']+=1
                    else:
                        assert np.issubdtype(before[key].dtype,np.floating), (path.name,key)
                        np.testing.assert_allclose(before[key],after[key],rtol=1e-12,atol=1e-12)
                        comparison['close_arrays']+=1
                        comparison['max_coordinate_difference']=max(comparison['max_coordinate_difference'],float(np.max(np.abs(before[key]-after[key]))))
            comparison['reference_pairs']+=1
    report={'verified_runs':checked,'verified_pairs':len(results.saved),'collision_and_coverage_metrics_recomputed':True,
            'open_scene_pairs_checked':sum(scene=='open' for scene,seed in results.saved),
            'trace_remaining_points_consistent':True,**comparison}
    save_verification(args.results/'verification.json', report)
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
