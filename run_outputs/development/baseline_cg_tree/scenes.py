"""Shared, reproducible inputs for the paired growth policies."""

from dataclasses import dataclass

import numpy as np

from .collision import AABB
from .sca import Indices, Points

DEFAULT_SEED = 42
DEFAULT_POINT_COUNT = 600
CROWN_CENTER = (0.0, 0.0, 3.65)
CROWN_RADII = (1.65, 1.30, 1.70)
SCENE_OBSTACLES = {
    "open": (),
    "one-wall": (AABB((0.42, -0.95, 0.0), (0.57, 0.95, 4.0)),),
    "narrow": (
        AABB((0.42, -1.55, 0.0), (0.57, 1.55, 4.5)),
        AABB((-0.57, -1.55, 0.0), (-0.42, 1.55, 4.5)),
    ),
}


@dataclass(frozen=True)
class Scene:
    name: str
    random_seed: int
    crown_center: tuple[float, float, float]
    crown_radii: tuple[float, float, float]
    attraction_points: Points
    seed_nodes: Points
    seed_parents: Indices
    obstacles: tuple[AABB, ...]


def make_scene(
    name: str = "open",
    seed: int = DEFAULT_SEED,
    point_count: int = DEFAULT_POINT_COUNT,
) -> Scene:
    if name not in SCENE_OBSTACLES:
        raise ValueError(f"Unknown scene: {name}")
    rng = np.random.Generator(np.random.PCG64(seed))
    points = sample_crown(rng, point_count, CROWN_CENTER, CROWN_RADII)

    # The seed tip starts within reach of the lower part of the crown.
    trunk = np.zeros((9, 3))
    trunk[:, 2] = 0.22 * np.arange(len(trunk))
    parents = np.arange(-1, len(trunk) - 1, dtype=np.int64)
    for array in (points, trunk, parents):
        array.setflags(write=False)
    return Scene(name, seed, CROWN_CENTER, CROWN_RADII, points, trunk, parents, SCENE_OBSTACLES[name])


def sample_crown(
    rng: np.random.Generator,
    size: int,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    excluded_boxes: tuple[AABB, ...] = (),
) -> Points:
    """Sample uniformly in an ellipsoid with optional closed boxes removed."""
    if size < 0:
        raise ValueError("The sample size cannot be negative.")
    points = np.empty((size, 3))
    center_array, radii_array = np.asarray(center), np.asarray(radii)
    filled = 0
    # Bound rejection sampling if an edited scene has no available volume.
    for _ in range(1000):
        if filled == size:
            return points
        candidates = rng.uniform(-1.0, 1.0, size=(max(32, size - filled), 3))
        in_ball = np.einsum("ij,ij->i", candidates, candidates) <= 1.0
        valid = center_array + candidates[in_ball] * radii_array
        for box in excluded_boxes:
            inside = np.all((valid >= box.lower) & (valid <= box.upper), axis=1)
            valid = valid[~inside]
        count = min(len(valid), size - filled)
        points[filled:filled + count] = valid[:count]
        filled += count
    if filled == size:
        return points
    raise ValueError("Could not sample enough uncovered crown volume.")
