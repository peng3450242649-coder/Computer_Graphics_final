"""Immutable wall layouts and isolated, viewer-compatible paired runs."""

from dataclasses import asdict, dataclass, replace
from datetime import datetime
from itertools import product
import json
from pathlib import Path

import numpy as np

from .collision import AABB, segment_intersects_aabb
from .experiment import evaluate_pair, experiment_protocol, write_csv
from .saved_results import ResultSet
from .scenes import DEFAULT_SEED, SCENE_OBSTACLES, make_scene

OUTPUT_ROOT = Path(__file__).resolve().parents[1] / "runs" / "custom_walls"
XYZ = tuple[float, float, float]


@dataclass(frozen=True)
class Wall:
    center: XYZ
    size: XYZ

    @property
    def box(self) -> AABB:
        if not all(d >= .001 for d in self.size):
            raise ValueError("Each wall size must be at least 0.001.")
        half = np.asarray(self.size) / 2
        # The editor uses three decimal places. Keep exact half-steps at faces.
        lo = tuple(map(float, np.round(self.center - half, 4)))
        hi = tuple(map(float, np.round(self.center + half, 4)))
        return AABB(lo, hi)

    def corners(self):
        box = self.box
        return np.array(list(product(*zip(box.lower, box.upper))))


def walls_from_preset(name):
    walls = []
    for box in SCENE_OBSTACLES[name]:
        lo, hi = np.array(box.lower), np.array(box.upper)
        walls.append(Wall(tuple(np.round((lo + hi) / 2, 3).tolist()), tuple(np.round(hi - lo, 3).tolist())))
    return tuple(walls)


@dataclass(frozen=True)
class Layout:
    walls: tuple[Wall, ...]
    seed: int = DEFAULT_SEED

    def conflicts(self, trunk):
        """One-based wall numbers. A grazing face counts as a hit."""
        return tuple(i for i, wall in enumerate(self.walls, 1)
                     if any(segment_intersects_aabb(trunk.seed_nodes[parent],
                                                     trunk.seed_nodes[child], wall.box)
                            for child, parent in enumerate(trunk.seed_parents[1:], 1)))

    def scene(self):
        if self.seed < 0:
            raise ValueError("Seed must be zero or positive.")
        base = make_scene("open", self.seed)
        hits = self.conflicts(base)
        if hits:
            raise ValueError(f"Wall(s) {', '.join(map(str, hits))} touch the seed trunk. Move or resize.")
        boxes = tuple(w.box for w in self.walls)
        center, radii = np.array(base.crown_center), np.array(base.crown_radii)
        if any(np.all(b.lower <= center - radii) and np.all(b.upper >= center + radii) for b in boxes):
            raise ValueError("A wall covers the entire crown. Leave room for evaluation points.")
        return replace(base, name="custom", obstacles=boxes)


def generate(layout: Layout, root=OUTPUT_ROOT) -> ResultSet:
    """Each click creates a new batch. No path to an archived scene is required."""
    scene = layout.scene()
    folder = Path(root) / f"{datetime.now():%Y%m%d_%H%M%S_%f}_s{layout.seed}"
    folder.mkdir(parents=True, exist_ok=False)
    skeletons = folder / "skeletons"
    skeletons.mkdir()
    rows = evaluate_pair(scene, skeletons)
    write_csv(folder / "runs.csv", [asdict(r) for r in rows])
    protocol = experiment_protocol([layout.seed], {scene.name: scene.obstacles})
    protocol["custom_walls"] = [asdict(w) for w in layout.walls]
    (folder / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    print(f"Custom run saved to {folder}", flush=True)
    return ResultSet(folder)
