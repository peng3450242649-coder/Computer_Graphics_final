"""Recompute extension metrics and audit M2+ choices against scalar references."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cg_tree.output_paths import save_verification
from cg_tree.collision import AABB, intersects_obstacles
from cg_tree.metrics import covered_point_count, intersecting_edges
from cg_tree.plot_results import read_csv
from cg_tree.sca import GrowthParameters, GrowthTrace, grow


def replay(saved, method, parameters, obstacles, capture=False):
    trace = GrowthTrace(capture_decisions=capture)
    result = grow(saved['attraction_points'],saved['seed_nodes'],saved['seed_parents'],
                  parameters,method=method,obstacles=obstacles,trace=trace)
    for field in ('nodes','parents','edges','batches','remaining_point_indices'):
        np.testing.assert_array_equal(getattr(result,field),saved[f'{method}_{field}'])
    for field in ('retired_round','redirected_nodes','blocked_per_round'):
        np.testing.assert_array_equal(getattr(trace,field),saved[f'{method}_{field}'])
    return result,trace


def check_choices(saved,result,trace,obstacles,parameters):
    outcomes = Counter()
    assignments = {}
    differences_from_first = 0
    max_score_error = 0.
    point_count = len(saved['attraction_points'])
    for event in trace.decisions:
        round_ = event.round
        if round_ not in assignments:
            n = len(saved['seed_nodes']) + int(result.batches[:round_-1].sum())
            offsets = saved['attraction_points'][:,None,:] - result.nodes[None,:n,:]
            squares = np.sum(offsets*offsets,axis=2)
            nearest = squares.argmin(axis=1)
            influenced = squares[np.arange(point_count),nearest] <= parameters.influence_radius**2
            active = (trace.retired_round<0)|(trace.retired_round>=round_)
            assignments[round_] = nearest, influenced & active
        nearest, eligible = assignments[round_]
        targets = np.flatnonzero(eligible & (nearest==event.parent))
        np.testing.assert_array_equal(targets,event.assigned_point_indices)
        assert len(targets)>0
        assert intersects_obstacles(event.start,event.original_endpoint,obstacles)
        np.testing.assert_array_equal(event.blocked,[intersects_obstacles(event.start,c,obstacles) for c in event.candidates])
        np.testing.assert_allclose(np.linalg.norm(event.candidates-event.start,axis=1),parameters.step_length,rtol=1e-12,atol=1e-12)
        feasible = np.flatnonzero(~event.blocked)
        if len(feasible):
            scores = [sum(math.dist(point,event.candidates[index]) for point in saved['attraction_points'][targets])/len(targets) for index in feasible]
            assert event.selected in feasible
            selected_score=scores[list(feasible).index(event.selected)]
            # Independent scalar summation can differ by roundoff. Exact tie
            # order is covered separately by the symmetric candidate unit test.
            error=selected_score-min(scores)
            assert error<=1e-12, (event.round,event.parent,error)
            max_score_error=max(max_score_error,error)
            differences_from_first += event.selected != int(feasible[0])
            if event.outcome=='accepted':
                np.testing.assert_array_equal(result.nodes[event.child],event.candidates[event.selected])
                assert result.parents[event.child]==event.parent
            else:
                assert event.outcome=='duplicate_rejected'
                siblings=result.nodes[result.parents==event.parent]
                assert np.any(np.linalg.norm(siblings-event.candidates[event.selected],axis=1)<=parameters.step_length*1e-9)
        else:
            assert event.selected is None and event.outcome=='all_blocked'
        outcomes[event.outcome]+=1
    assert sum(outcomes.values())==result.blocked_proposals
    assert outcomes['accepted']==result.redirected_proposals
    return outcomes,int(differences_from_first),max_score_error


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    args=parser.parse_args()
    protocol=json.loads((args.results/'protocol.json').read_text(encoding='utf-8'))
    parameters=GrowthParameters(**protocol['growth_parameters'])
    rows=read_csv(args.results/'runs.csv')
    assert len(rows)==240
    assert sorted({int(r['seed']) for r in rows})==list(range(100,130))
    lookup={(r['scene'],int(r['seed']),r['method']):r for r in rows}
    checked=0; outcome_counts=Counter(); changed=0; max_error=0.; open_pairs=0
    for scene in protocol['scenes']:
        for seed in protocol['growth_seeds']:
            with np.load(args.results/'skeletons'/f'{scene}_seed{seed}.npz') as saved:
                obstacles=tuple(AABB(tuple(lo),tuple(hi)) for lo,hi in saved['obstacles'])
                for method in protocol['methods']:
                    row=lookup[scene,seed,method]
                    result,trace=replay(saved,method,parameters,obstacles,capture=method=='M2+')
                    assert len(result.nodes)==len(saved['seed_nodes'])+int(result.batches.sum())
                    assert np.all(result.parents[1:]<np.arange(1,len(result.parents)))
                    assert np.all(result.parents[1:]>=0)
                    edges=result.edges[len(saved['seed_nodes'])-1:]
                    assert len(edges)==int(row['new_edges'])
                    np.testing.assert_allclose(np.linalg.norm(result.nodes[edges[:,1]]-result.nodes[edges[:,0]],axis=1),parameters.step_length,rtol=1e-12,atol=1e-12)
                    assert len(intersecting_edges(result.nodes,edges,obstacles))==int(row['intersecting_new_edges'])==0
                    assert covered_point_count(saved['evaluation_points'],result.nodes,result.edges,.3)==int(row['covered_points'])
                    assert result.termination==row['termination']
                    np.testing.assert_array_equal(np.flatnonzero(trace.retired_round<0),result.remaining_point_indices)
                    assert int(row['rounds'])==len(result.batches)
                    if method=='M2+':
                        counts,difference,error=check_choices(saved,result,trace,obstacles,parameters)
                        outcome_counts.update(counts); changed+=difference; max_error=max(max_error,error)
                    checked+=1
                if scene=='open':
                    for field in ('nodes','parents','edges','batches','remaining_point_indices'):
                        np.testing.assert_array_equal(saved[f'M2_{field}'],saved[f'M2+_{field}'])
                    open_pairs+=1
        print(f'Verified metrics and decisions: {scene}',flush=True)
    baseline_pairs=0
    for file in sorted((args.baseline/'skeletons').glob('*.npz')):
        with np.load(file) as saved:
            obstacles=tuple(AABB(tuple(lo),tuple(hi)) for lo,hi in saved['obstacles'])
            replay(saved,'M2',parameters,obstacles)
            baseline_pairs+=1
    assert baseline_pairs==90
    for name,digest in protocol['source_sha256'].items():
        assert hashlib.sha256((args.results/'source_snapshot'/name).read_bytes()).hexdigest()==digest
    assert hashlib.sha256((args.results/'PREDECLARED_PROTOCOL.md').read_bytes()).hexdigest()==protocol['predeclared_sha256']
    report=dict(verified_runs=checked,open_exact_pairs=open_pairs,old_M2_exact_pairs=baseline_pairs,
        replayed_arrays_per_method=8,M2plus_decision_events=sum(outcome_counts.values()),outcomes=dict(outcome_counts),
        feasible_choices_different_from_first=changed,max_scalar_score_excess=max_error,
        parent_assignment_reconstructed=True,scalar_collision_checked=True,source_snapshot_hashes_passed=True,
        evaluation_points_not_passed_to_generator=True)
    save_verification(args.results/'verification.json', report)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
