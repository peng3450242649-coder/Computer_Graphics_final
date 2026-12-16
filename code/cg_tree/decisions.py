"""Replay M2 decisions from saved inputs and check the resulting skeleton."""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

import numpy as np

from .collision import intersects_obstacles, restore_boxes
from .output_paths import new_output
from .sca import GrowthParameters, GrowthTrace, grow


def capture_decisions(directory, scene, seed, *, for_display=False):
    """Keep audit/export replay exact. Allow only round-off in displayed coordinates."""
    directory = Path(directory)
    protocol = json.loads((directory / 'protocol.json').read_text(encoding='utf-8'))
    with np.load(directory / 'skeletons' / f'{scene}_seed{seed}.npz') as data:
        obstacles = restore_boxes(data['obstacles'], data.get('obstacle_angles_deg'))
        trace = GrowthTrace(capture_decisions=True)
        result = grow(data['attraction_points'], data['seed_nodes'], data['seed_parents'],
                      GrowthParameters(**protocol['growth_parameters']), method='M2',
                      obstacles=obstacles, trace=trace)
        for field in ('nodes', 'parents', 'batches', 'remaining_point_indices'):
            actual, saved = getattr(result, field), data[f'M2_{field}']
            if for_display and field == 'nodes':
                # Absolute tolerance in scene units, far below the endpoint filter.
                matches = (actual.shape == saved.shape and np.isfinite(actual).all()
                           and np.allclose(actual, saved, rtol=0, atol=1e-12))
            else:
                matches = np.array_equal(actual, saved)
            if not matches:
                raise ValueError(f'Decision replay differs from saved M2 {field}; use matching source and inputs.')
    return result, trace.decisions, obstacles


def verify_decisions(result, events, obstacles, step_length):
    """Check recorded classifications against scalar collision and actual output."""
    assert len(events) == result.blocked_proposals
    assert sum(e.outcome == 'accepted' for e in events) == result.redirected_proposals
    for event in events:
        assert intersects_obstacles(event.start, event.original_endpoint, obstacles)
        np.testing.assert_array_equal(event.blocked,
            [intersects_obstacles(event.start, end, obstacles) for end in event.candidates])
        np.testing.assert_allclose(np.linalg.norm(event.candidates - event.start, axis=1), step_length)
        feasible = np.flatnonzero(~event.blocked)
        assert event.selected == (int(feasible[0]) if len(feasible) else None)
        if event.outcome == 'accepted':
            np.testing.assert_array_equal(result.nodes[event.child], event.candidates[event.selected])
            assert result.parents[event.child] == event.parent
        elif event.outcome == 'duplicate_rejected':
            siblings = result.nodes[result.parents == event.parent]
            assert np.any(np.linalg.norm(siblings - event.candidates[event.selected], axis=1) <= step_length * 1e-9)
        else:
            assert event.outcome == 'all_blocked' and event.selected is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--scene', default='narrow')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result, events, obstacles = capture_decisions(args.results, args.scene, args.seed)
    protocol = json.loads((args.results / 'protocol.json').read_text(encoding='utf-8'))
    verify_decisions(result, events, obstacles, protocol['growth_parameters']['step_length'])
    records = []
    for event in events:
        records.append({key: value.tolist() if isinstance(value, np.ndarray) else value
                        for key, value in asdict(event).items()})
    args.output = new_output(parser, args.output, 'decisions')
    stem = f'{args.scene}_seed{args.seed}'
    (args.output / f'{stem}_events.json').write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    summary = dict(scene=args.scene, seed=args.seed, events=len(events),
                   outcomes=dict(Counter(e.outcome for e in events)),
                   selected_examples={outcome: next((i for i, e in enumerate(events) if e.outcome == outcome), None)
                                      for outcome in ('accepted', 'all_blocked', 'duplicate_rejected')},
                   exact_saved_geometry=True, scalar_collision_verification=True,
                   timed=False, source_sha256={name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                               for name in ('sca.py', 'collision.py', 'decisions.py')})
    (args.output / f'{stem}_verification.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
