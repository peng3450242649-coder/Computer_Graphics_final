"""Batched 3D Space Colonization with NumPy nearest-node assignment."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .collision import AABB, intersects_obstacles, redirected_endpoint, redirection_search
from .candidate_selection import attraction_candidate

Points = NDArray[np.float64]
Indices = NDArray[np.int64]
METHODS = ("M0", "M1", "M2")
DUPLICATE_ENDPOINT_RELATIVE_TOLERANCE = 1e-9


@dataclass
class RedirectionEvent:
    round: int
    parent: int
    start: Points
    original_endpoint: Points
    candidates: Points
    blocked: NDArray[np.bool_]
    selected: int | None
    outcome: str = 'all_blocked'
    child: int | None = None
    assigned_point_indices: Indices | None = None


@dataclass
class GrowthTrace:
    """Optional demonstration data, collected outside benchmark timing."""
    retired_round: Indices = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    redirected_nodes: list[int] = field(default_factory=list)
    blocked_per_round: list[int] = field(default_factory=list)
    capture_decisions: bool = False
    decisions: list[RedirectionEvent] = field(default_factory=list)


@dataclass(frozen=True)
class GrowthParameters:
    step_length: float = 0.22
    influence_radius: float = 1.12
    removal_distance: float = 0.38
    max_iterations: int = 120

    def __post_init__(self) -> None:
        distances = (self.step_length, self.influence_radius, self.removal_distance)
        if not all(np.isfinite(value) and value > 0 for value in distances):
            raise ValueError("Growth distances must be finite and positive.")
        if self.removal_distance >= self.influence_radius:
            raise ValueError("Removal distance must be smaller than the influence radius.")
        if self.max_iterations < 0:
            raise ValueError("The iteration limit cannot be negative.")


@dataclass(frozen=True)
class GrowthResult:
    nodes: Points
    parents: Indices
    batches: Indices
    remaining_point_indices: Indices
    termination: str
    blocked_proposals: int
    redirected_proposals: int
    duplicate_proposals: int = 0

    @property
    def edges(self) -> Indices:
        """Pairs of parent and child indices, including the seed trunk."""
        return np.column_stack((self.parents[1:], np.arange(1, len(self.nodes))))

    @property
    def rounds(self) -> int:
        return len(self.batches)


def _nearest_nodes(points: Points, nodes: Points) -> tuple[Indices, Points]:
    """Return nearest indices and squared distances, breaking ties by node order."""
    nearest = np.empty(len(points), dtype=np.int64)
    distances = np.empty(len(points), dtype=np.float64)
    for start in range(0, len(points), 128):
        block = slice(start, start + 128)
        offsets = points[block, None, :] - nodes[None, :, :]
        square = np.einsum("ijk,ijk->ij", offsets, offsets)
        index = square.argmin(axis=1)
        nearest[block] = index
        distances[block] = square[np.arange(len(index)), index]
    return nearest, distances


def grow(
    attraction_points: Points,
    seed_nodes: Points,
    seed_parents: Indices,
    parameters: GrowthParameters = GrowthParameters(),
    *,
    method: str = "M0",
    obstacles: tuple[AABB, ...] = (),
    trace: GrowthTrace | None = None,
    cache_m2: bool = True,
) -> GrowthResult:
    """Grow from a shared seed tree without modifying the caller's inputs.

    A batch uses the nearest-node assignments established before any node in
    that batch is added. Only newly accepted branches can update assignments.
    """
    if method not in (*METHODS, "M2+"):
        raise ValueError(f"Unknown growth method: {method}")
    points = np.asarray(attraction_points, dtype=np.float64)
    nodes = np.array(seed_nodes, dtype=np.float64, copy=True)
    parents = np.asarray(seed_parents)
    for name, array in (("attraction_points", points), ("seed_nodes", nodes)):
        if array.ndim != 2 or array.shape[1] != 3 or not np.isfinite(array).all():
            raise ValueError(f"{name} must be a finite array of shape (N, 3).")
    if (
        len(nodes) == 0
        or parents.shape != (len(nodes),)
        or not np.issubdtype(parents.dtype, np.signedinteger)
        or parents[0] != -1
        or np.any(parents[1:] < 0)
        or np.any(parents[1:] >= np.arange(1, len(nodes)))
    ):
        raise ValueError("Seed parents must start with -1 and refer to earlier nodes.")
    parents = parents.astype(np.int64, copy=True)
    constrained = method != "M0" and bool(obstacles)
    if constrained and (
        intersects_obstacles(nodes[0], nodes[0], obstacles)
        or any(
            intersects_obstacles(nodes[parent], nodes[child], obstacles)
            for child, parent in enumerate(parents[1:], start=1)
        )
    ):
        raise ValueError("The shared seed tree intersects an obstacle.")

    removal_squared = parameters.removal_distance ** 2
    influence_squared = parameters.influence_radius ** 2
    nearest, squared = _nearest_nodes(points, nodes)
    keep = squared > removal_squared
    active = np.flatnonzero(keep)
    if trace is not None:
        trace.retired_round = np.full(len(points), -1, dtype=np.int64)
        trace.retired_round[~keep] = 0
        trace.redirected_nodes.clear()
        trace.blocked_per_round.clear()
        trace.decisions.clear()
    nearest, squared = nearest[keep], squared[keep]
    batches = []
    termination = "iteration_limit"
    blocked_proposals = 0
    redirected_proposals = 0
    duplicate_proposals = 0
    endpoint_tolerance = parameters.step_length * DUPLICATE_ENDPOINT_RELATIVE_TOLERANCE
    # Parent coordinates, obstacles and step length are fixed for this grow().
    # Cache exact headings only. Full decision capture needs all 32 candidates,
    # and M2+ scores depend on the current point assignments.
    cache: dict[tuple[int, bytes], Points | None] = {}
    child_endpoints: dict[int, list[Points]] = {}
    for child, parent in enumerate(parents[1:], start=1):
        child_endpoints.setdefault(int(parent), []).append(nodes[child])

    for _ in range(parameters.max_iterations):
        blocked_before = blocked_proposals
        influenced = squared <= influence_squared
        assigned = nearest[influenced]
        offsets = points[active[influenced]] - nodes[assigned]
        unit_vectors = offsets / np.sqrt(squared[influenced, None])
        directions = np.zeros_like(nodes)
        np.add.at(directions, assigned, unit_vectors)
        magnitudes = np.linalg.norm(directions, axis=1)

        # Near-zero sums cannot define a stable heading.
        growing_parents = np.flatnonzero(magnitudes > 1e-12)
        headings = directions[growing_parents] / magnitudes[growing_parents, None]
        new_nodes = nodes[growing_parents] + parameters.step_length * headings
        accepted = np.zeros(len(new_nodes), dtype=bool)
        for index, parent in enumerate(growing_parents):
            endpoint = new_nodes[index]
            redirected = False
            decision = None
            if constrained and intersects_obstacles(nodes[parent], endpoint, obstacles):
                blocked_proposals += 1
                if method == "M1":
                    continue
                if method == 'M2+' or (trace is not None and trace.capture_decisions):
                    candidates, blocked = redirection_search(
                        nodes[parent], headings[index], parameters.step_length, obstacles
                    )
                    feasible = np.flatnonzero(~blocked)
                    targets = None
                    if method == 'M2+':
                        targets = active[influenced][assigned == parent]
                        selected = attraction_candidate(candidates, blocked, points[targets])
                    else:
                        selected = int(feasible[0]) if len(feasible) else None
                    if trace is not None and trace.capture_decisions:
                        decision = RedirectionEvent(
                            len(batches) + 1, int(parent), nodes[parent].copy(), endpoint.copy(),
                            candidates, blocked, selected, assigned_point_indices=targets
                        )
                        trace.decisions.append(decision)
                    candidate = candidates[selected] if selected is not None else None
                elif cache_m2:
                    key = (int(parent), headings[index].tobytes())
                    if key not in cache:
                        endpoint_or_none = redirected_endpoint(
                            nodes[parent], headings[index], parameters.step_length, obstacles
                        )
                        # Keep just the endpoint, without retaining the candidate array.
                        cache[key] = None if endpoint_or_none is None else endpoint_or_none.copy()
                    candidate = cache[key]
                else:
                    candidate = redirected_endpoint(
                        nodes[parent], headings[index], parameters.step_length, obstacles
                    )
                if candidate is None:
                    continue
                endpoint = candidate
                redirected = True

            siblings = child_endpoints.setdefault(int(parent), [])
            if any(np.linalg.norm(endpoint - child) <= endpoint_tolerance for child in siblings):
                duplicate_proposals += 1
                if decision is not None:
                    decision.outcome = 'duplicate_rejected'
                continue
            siblings.append(endpoint.copy())
            new_nodes[index] = endpoint
            accepted[index] = True
            redirected_proposals += int(redirected)
            if decision is not None:
                decision.outcome = 'accepted'
                decision.child = len(nodes) + int(np.count_nonzero(accepted)) - 1
            if trace is not None and redirected:
                trace.redirected_nodes.append(len(nodes) + int(np.count_nonzero(accepted)) - 1)
        growing_parents = growing_parents[accepted]
        new_nodes = new_nodes[accepted]

        batches.append(len(new_nodes))
        if trace is not None:
            trace.blocked_per_round.append(blocked_proposals - blocked_before)
        if len(new_nodes) == 0:
            termination = "no_segments_added"
            break

        # Old nodes are unchanged, so compare only against the accepted batch.
        new_nearest, new_squared = _nearest_nodes(points[active], new_nodes)
        improved = new_squared < squared
        nearest[improved] = len(nodes) + new_nearest[improved]
        squared[improved] = new_squared[improved]
        keep = squared > removal_squared
        if trace is not None:
            trace.retired_round[active[~keep]] = len(batches)
        active, nearest, squared = active[keep], nearest[keep], squared[keep]
        nodes = np.concatenate((nodes, new_nodes))
        parents = np.concatenate((parents, growing_parents))

    return GrowthResult(
        nodes,
        parents,
        np.asarray(batches, dtype=np.int64),
        active,
        termination,
        blocked_proposals,
        redirected_proposals,
        duplicate_proposals,
    )
