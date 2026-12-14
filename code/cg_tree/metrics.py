"""Canopy coverage and obstacle intersection for generated skeletons."""

import numpy as np
from numpy.typing import NDArray

from .collision import AABB, intersects_obstacles, segments_intersect_aabb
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
    """Original proposal metric, independent of occlusion."""
    return coverage_masks(points, nodes, edges, distance, ())[0]


def coverage_masks(
    points: Points, nodes: Points, edges: Indices, distance: float, boxes: tuple[AABB, ...]
) -> tuple[NDArray[np.bool_], NDArray[np.bool_]]:
    """Return original and unobstructed closest-point coverage, in input order.

    Any qualifying edge may contribute. Each edge uses its own clamped projection,
    not a search for other visible points on that edge. Wall contact blocks sight.
    """
    if distance < 0 or not np.isfinite(distance):
        raise ValueError("Coverage distance must be finite and nonnegative.")
    covered = np.zeros(len(points), dtype=bool)
    visible = np.zeros_like(covered)
    if not len(edges):
        return covered, visible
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
        near = d_squared <= limit_squared
        covered[start:start + 128] = np.any(near, axis=1)
        if boxes:
            i, j = np.nonzero(near)
            if not len(i):
                continue
            feet = starts[j] + fraction[i, j, None] * directions[j]
            samples = points[start + i]
            blocked = np.zeros(len(i), dtype=bool)
            for box in boxes:
                blocked |= segments_intersect_aabb(samples, feet, box)
            visible[start + i[~blocked]] = True
    return covered, visible if boxes else covered.copy()


def covered_point_count(points: Points, nodes: Points, edges: Indices, distance: float) -> int:
    return int(np.count_nonzero(covered_point_mask(points, nodes, edges, distance)))
