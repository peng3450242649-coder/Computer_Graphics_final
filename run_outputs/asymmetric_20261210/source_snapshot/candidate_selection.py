"""M2+ ranks the unchanged candidate set using only assigned attraction points."""
import numpy as np


def attraction_candidate(candidates, blocked, assigned_points):
    """Minimum mean target distance; exact ties retain original candidate order."""
    feasible = np.flatnonzero(~blocked)
    if not len(feasible):
        return None
    offsets = candidates[feasible, None, :] - assigned_points[None, :, :]
    scores = np.linalg.norm(offsets, axis=2).mean(axis=1)
    return int(feasible[np.argmin(scores)])
