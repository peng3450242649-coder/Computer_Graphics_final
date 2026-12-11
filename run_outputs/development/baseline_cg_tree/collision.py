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


def redirected_endpoint(
    start: Vector, heading: Vector, step_length: float, obstacles: tuple[AABB, ...]
) -> Vector | None:
    """Try increasing cone angles around the original unit heading."""
    axis = np.eye(3)[np.argmin(np.abs(heading))]
    tangent = np.cross(heading, axis)
    tangent /= np.linalg.norm(tangent)
    bitangent = np.cross(heading, tangent)

    for forward, lateral in _CONE:
        for azimuth_cos, azimuth_sin in _AZIMUTHS:
            radial = azimuth_cos * tangent + azimuth_sin * bitangent
            candidate = start + step_length * (forward * heading + lateral * radial)
            if not intersects_obstacles(start, candidate, obstacles):
                return candidate
    return None
