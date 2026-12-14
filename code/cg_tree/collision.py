"""Closed segment–AABB tests and deterministic local redirection."""

from dataclasses import dataclass
from math import cos, isfinite, radians, sin, tau

import numpy as np
from numpy.typing import NDArray

Vector = NDArray[np.float64]
REDIRECTION_ANGLES_DEGREES = (15, 30, 45, 60)
REDIRECTION_AZIMUTHS = 8
_CONE = tuple((cos(radians(angle)), sin(radians(angle))) for angle in REDIRECTION_ANGLES_DEGREES)
_AZIMUTHS = tuple(
    (cos(tau * index / REDIRECTION_AZIMUTHS), sin(tau * index / REDIRECTION_AZIMUTHS))
    for index in range(REDIRECTION_AZIMUTHS)
)
_FORWARD = np.repeat([c for c, _ in _CONE], REDIRECTION_AZIMUTHS)[:, None]
_LATERAL = np.repeat([s for _, s in _CONE], REDIRECTION_AZIMUTHS)[:, None]
_AZIMUTH_COS = np.tile([c for c, _ in _AZIMUTHS], len(_CONE))[:, None]
_AZIMUTH_SIN = np.tile([s for _, s in _AZIMUTHS], len(_CONE))[:, None]


@dataclass(frozen=True)
class AABB:
    lower: tuple[float, float, float]
    upper: tuple[float, float, float]

    def __post_init__(self) -> None:
        if len(self.lower) != 3 or len(self.upper) != 3 or not all(
            isfinite(low) and isfinite(high) and low <= high
            for low, high in zip(self.lower, self.upper)
        ):
            raise ValueError("AABB bounds must be finite, ordered 3D coordinates.")


def segment_intersects_aabb(start: Vector, end: Vector, box: AABB) -> bool:
    """Clip the segment parameter interval against the three closed box slabs."""
    enter, exit_ = 0.0, 1.0
    for coordinate, target, lower, upper in zip(start, end, box.lower, box.upper):
        delta = float(target) - float(coordinate)
        if delta == 0.0:
            if coordinate < lower or coordinate > upper:
                return False
            continue

        first = (lower - float(coordinate)) / delta
        second = (upper - float(coordinate)) / delta
        enter = max(enter, min(first, second))
        exit_ = min(exit_, max(first, second))
        if enter > exit_:
            return False
    return True


def intersects_obstacles(start: Vector, end: Vector, obstacles: tuple[AABB, ...]) -> bool:
    return any(segment_intersects_aabb(start, end, box) for box in obstacles)


def segments_intersect_aabb(start: Vector, ends: NDArray[np.float64], box: AABB) -> NDArray[np.bool_]:
    """Closed slab test with a common start (3,) or paired starts (N, 3)."""
    enter = np.zeros(len(ends))
    exit_ = np.ones(len(ends))
    hits = np.ones(len(ends), dtype=bool)
    for axis, (lower, upper) in enumerate(zip(box.lower, box.upper)):
        origin = start[..., axis]
        delta = ends[:, axis] - origin
        parallel = delta == 0.0
        hits &= ~(parallel & ((origin < lower) | (origin > upper)))
        divisor = np.where(parallel, 1.0, delta)
        first = (lower - origin) / divisor
        second = (upper - origin) / divisor
        enter = np.maximum(enter, np.where(parallel, -np.inf, np.minimum(first, second)))
        exit_ = np.minimum(exit_, np.where(parallel, np.inf, np.maximum(first, second)))
    return hits & (enter <= exit_)


def redirection_search(
    start: Vector, heading: Vector, step_length: float, obstacles: tuple[AABB, ...]
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    """Return ordered candidates and closed-segment collision classifications."""
    axis = np.eye(3)[np.argmin(np.abs(heading))]
    tangent = np.cross(heading, axis)
    tangent /= np.linalg.norm(tangent)
    bitangent = np.cross(heading, tangent)

    radial = _AZIMUTH_COS * tangent + _AZIMUTH_SIN * bitangent
    candidates = start + step_length * (_FORWARD * heading + _LATERAL * radial)
    blocked = np.zeros(len(candidates), dtype=bool)
    for box in obstacles:
        blocked |= segments_intersect_aabb(start, candidates, box)
    return candidates, blocked


def redirected_endpoint(
    start: Vector, heading: Vector, step_length: float, obstacles: tuple[AABB, ...]
) -> Vector | None:
    """Choose the first feasible candidate in increasing cone-angle order."""
    candidates, blocked = redirection_search(start, heading, step_length, obstacles)
    feasible = np.flatnonzero(~blocked)
    if len(feasible):
        return candidates[feasible[0]]
    return None
