"""Saved experiment data and pure playback helpers."""
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import numpy as np
from .collision import restore_boxes
from .sca import METHODS

@dataclass
class SavedTree:
    nodes: np.ndarray
    edges: np.ndarray
    hits: np.ndarray
    batches: np.ndarray
    remaining: np.ndarray
    retired_round: np.ndarray | None
    redirected_nodes: np.ndarray | None
    stats: dict[str, str]

@dataclass
class SavedScene:
    trees: dict[str, SavedTree]
    obstacles: np.ndarray
    attraction_points: np.ndarray
    evaluation_points: np.ndarray
    crown_center: np.ndarray
    crown_radii: np.ndarray
    seed_node_count: int
    angles: np.ndarray | None = None

    @property
    def boxes(self):
        return restore_boxes(self.obstacles, self.angles)

    @property
    def max_round(self):
        return max(len(t.batches) for t in self.trees.values())


def visible_node_count(seed_count, batches, round_):
    """Round zero is the common seed tree; completed methods hold their final frame."""
    return seed_count + int(batches[:max(0, round_)].sum())


def remaining_at_round(saved, tree, round_, removal_distance):
    if tree.retired_round is not None:
        return np.flatnonzero((tree.retired_round < 0) | (tree.retired_round > round_))
    # Older archives can reconstruct retirement from proximity to accepted nodes.
    n = visible_node_count(saved.seed_node_count, tree.batches, round_)
    offsets = saved.attraction_points[:, None, :] - tree.nodes[None, :n, :]
    distances = np.einsum('ijk,ijk->ij', offsets, offsets)
    return np.flatnonzero(np.min(distances, axis=1) > removal_distance ** 2)


def load_scene(path, stats):
    with np.load(path, allow_pickle=False) as data:
        trees = {}
        for m in METHODS:
            trees[m] = SavedTree(
                *(data[f'{m}_{f}'] for f in ('nodes', 'edges', 'intersecting_new_edges', 'batches', 'remaining_point_indices')),
                data[f'{m}_retired_round'] if f'{m}_retired_round' in data else None,
                data[f'{m}_redirected_nodes'] if f'{m}_redirected_nodes' in data else None,
                stats[m])
        return SavedScene(trees, data['obstacles'], data['attraction_points'], data['evaluation_points'],
                          data['crown_center'], data['crown_radii'], len(data['seed_nodes']),
                          data.get('obstacle_angles_deg'))


class ResultSet:
    """One directory supplies both geometry and reported metrics."""
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.protocol = json.loads((self.directory / 'protocol.json').read_text(encoding='utf-8'))
        with (self.directory / 'runs.csv').open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        stats = {(r['scene'], int(r['seed']), r['method']): r for r in rows}
        pairs = dict.fromkeys((r['scene'], int(r['seed'])) for r in rows)
        self.saved = {(scene, seed): load_scene(
            self.directory / 'skeletons' / f'{scene}_seed{seed}.npz',
            {m: stats[scene, seed, m] for m in METHODS}) for scene, seed in pairs}
        self.scenes = tuple(dict.fromkeys(scene for scene, seed in pairs))
        self.coverage_distance = float(self.protocol['coverage_distance'])
        self.removal_distance = float(self.protocol['growth_parameters']['removal_distance'])

    def seeds(self, scene):
        return tuple(seed for name, seed in self.saved if name == scene)
