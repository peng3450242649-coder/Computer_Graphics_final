"""Verify width-baseline equivalence and untimed decision replay on every main pair."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from cg_tree.decisions import capture_decisions, verify_decisions
from cg_tree.saved_results import ResultSet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--widths', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    results = ResultSet(args.baseline)
    arrays = 0
    for seed in results.seeds('narrow'):
        with np.load(args.baseline/'skeletons'/f'narrow_seed{seed}.npz') as before, \
             np.load(args.widths/'skeletons'/f'corridor-0.84_seed{seed}.npz') as after:
            for key in before.files:
                np.testing.assert_array_equal(before[key], after[key])
                arrays += 1
    outcomes = Counter()
    pairs = 0
    for scene, seed in results.saved:
        result, events, obstacles = capture_decisions(args.baseline, scene, seed)
        verify_decisions(result, events, obstacles, results.protocol['growth_parameters']['step_length'])
        outcomes.update(e.outcome for e in events)
        pairs += 1
    report = dict(width_baseline_pairs=len(results.seeds('narrow')), exact_baseline_arrays=arrays,
                  exact_decision_replay_pairs=pairs, scalar_verified_decisions=sum(outcomes.values()),
                  decision_outcomes=dict(outcomes), decisions_in_formal_timing=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
