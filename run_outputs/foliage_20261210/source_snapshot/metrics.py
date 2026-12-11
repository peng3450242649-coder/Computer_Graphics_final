"""Canopy coverage and obstacle intersection for generated skeletons."""

import numpy as np
from numpy.typing import NDArray

from .collision import AABB, intersects_obstacles
from .sca import Indices, Points
from .scenes import Scene, sample_crown


def evaluation_points(scene: Scene, size: int) -> Points:
    """Sample the free crown using a separate stream from the growth points."""
    sequence = np.random.SeedSequence(scene.random_seed, spawn_key=(1,))
    rng = np.random.Generator(np.random.PCG64(sequence))
    points = sample_crown(
        rng, size, scene.crown_center, scene.crown_radii, scene.obstacles
    )
    points.setflags(write=False)
    return points


def intersecting_edges(nodes: Points, edges: Indices, boxes: tuple[AABB, ...]) -> Indices:
    """Return each edge that touches any closed box, at most once."""
    if not boxes:
        return edges[:0]
    hit = np.fromiter(
        (intersects_obstacles(nodes[parent], nodes[child], boxes) for parent, child in edges),
        dtype=bool,
        count=len(edges),
    )
    return edges[hit]


def covered_point_mask(points: Points, nodes: Points, edges: Indices, distance: float) -> NDArray[np.bool_]:
    """Classify each point using the same finite-segment distance as evaluation."""
    if distance < 0 or not np.isfinite(distance):
        raise ValueError("Coverage distance must be finite and nonnegative.")
    covered = np.zeros(len(points), dtype=bool)
    if not len(edges):
        return covered
    starts = nodes[edges[:, 0]]
    directions = nodes[edges[:, 1]] - starts
    lengths_squared = np.einsum("ij,ij->i", directions, directions)
    # A zero-length segment is treated as its single endpoint.
    safe_lengths = np.where(lengths_squared > 0, lengths_squared, 1.0)
    limit_squared = distance * distance
    for start in range(0, len(points), 128):
        offsets = points[start:start + 128, None, :] - starts[None, :, :]
        fraction = np.einsum("ijk,jk->ij", offsets, directions) / safe_lengths
        np.clip(fraction, 0.0, 1.0, out=fraction)
        offsets -= fraction[:, :, None] * directions[None, :, :]
        d_squared = np.einsum("ijk,ijk->ij", offsets, offsets)
        covered[start:start + 128] = np.any(d_squared <= limit_squared, axis=1)
    return covered


def covered_point_count(points: Points, nodes: Points, edges: Indices, distance: float) -> int:
    return int(np.count_nonzero(covered_point_mask(points, nodes, edges, distance)))
