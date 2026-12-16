"""Rigid transforms for the custom editor. Angles are XYZ degrees, R = Rz Ry Rx."""
from dataclasses import replace

import numpy as np

ZERO = (0., 0., 0.)


def triple(values):
    return tuple(map(float, values))


def rotation_matrix(angles):
    x, y, z = np.radians(angles)
    cx, cy, cz = np.cos((x, y, z))
    sx, sy, sz = np.sin((x, y, z))
    return np.array(((cz*cy, cz*sy*sx - sz*cx, cz*sy*cx + sz*sx),
                     (sz*cy, sz*sy*sx + cz*cx, sz*sy*cx - cz*sx),
                     (-sy, cy*sx, cy*cx)))


def angles_from_matrix(matrix):
    """Remove float32 gizmo drift and choose a stable XYZ representation at the poles."""
    u, _, vt = np.linalg.svd(np.asarray(matrix, dtype=float))
    r = u @ vt
    cy = np.hypot(r[0, 0], r[1, 0])
    y = np.arctan2(-r[2, 0], cy)
    if cy > 1e-7:
        x = np.arctan2(r[2, 1], r[2, 2])
        z = np.arctan2(r[1, 0], r[0, 0])
    else:
        x, z = 0., np.arctan2(-r[0, 1], r[1, 1])
    return triple(np.round(np.degrees((x, y, z)), 9))


def pivot(walls, indices):
    return np.mean([walls[i].center for i in indices], axis=0)


def translated(walls, indices, delta, symmetric=False):
    """The first index is the active handle. Mirror its delta for the other wall."""
    if symmetric and len(indices) != 2:
        raise ValueError("Select exactly two walls for symmetric movement.")
    result = list(walls)
    for j, i in enumerate(indices):
        shift = -np.asarray(delta) if symmetric and j else np.asarray(delta)
        result[i] = replace(walls[i], center=triple(np.round(walls[i].center + shift, 12)))
    return tuple(result)


def rotated(walls, indices, delta):
    """Apply a world-space rotation to centers and orientations about their centroid."""
    result = list(walls)
    origin = pivot(walls, indices)
    for i in indices:
        w = walls[i]
        center = origin + delta @ (w.center - origin)
        angles = angles_from_matrix(delta @ rotation_matrix(w.angles))
        result[i] = replace(w, center=triple(np.round(center, 12)), angles=angles)
    return tuple(result)


def corridor(walls, indices):
    """Normal points toward the first wall. Width is the signed face-to-face gap."""
    if len(indices) != 2:
        return None
    a, b = (walls[i] for i in indices)
    # Use the thin local axis for each panel, including walls added along Y.
    i, j = np.argmin(a.size), np.argmin(b.size)
    normal = rotation_matrix(a.angles)[:, i]
    other = rotation_matrix(b.angles)[:, j]
    if np.linalg.norm(np.cross(normal, other)) > 1e-7:
        return None
    distance = np.dot(np.subtract(a.center, b.center), normal)
    if distance < 0:
        normal = -normal
    return normal, abs(distance) - (a.size[i] + b.size[j]) / 2


def set_gap(walls, indices, width):
    pair = corridor(walls, indices)
    if pair is None or width < 0:
        raise ValueError("A clear width requires two parallel wall faces and a nonnegative gap.")
    normal, old_width = pair
    return translated(walls, indices, normal * ((width - old_width) / 2), symmetric=True)
