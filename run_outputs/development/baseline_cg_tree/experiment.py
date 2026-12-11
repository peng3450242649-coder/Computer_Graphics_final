"""Run the fixed paired comparison and export data for the project report."""

import argparse
import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import platform
from statistics import mean, median, stdev
from time import perf_counter

import numpy as np

from .collision import REDIRECTION_ANGLES_DEGREES, REDIRECTION_AZIMUTHS
from .metrics import covered_point_count, evaluation_points, intersecting_edges
from .sca import DUPLICATE_ENDPOINT_RELATIVE_TOLERANCE, METHODS, GrowthParameters, GrowthResult, grow
from .scenes import DEFAULT_POINT_COUNT, SCENE_OBSTACLES, Scene, make_scene

SEEDS = (42, 0, 1, 2, 3, 4, 5, 6, 7, 8)
EVALUATION_COUNT = 5000
COVERAGE_DISTANCE = 0.30
REPEATS = 3
PARAMETERS = GrowthParameters()


@dataclass(frozen=True)
class Run:
    scene: str
    seed: int
    method: str
    covered_points: int
    evaluation_points: int
    coverage: float
    new_edges: int
    intersecting_new_edges: int
    intersection_rate: float | None
    generation_ms: float
    trial_1_ms: float
    trial_2_ms: float
    trial_3_ms: float
    rounds: int
    termination: str
    remaining_attraction_points: int
    blocked_proposals: int
    redirected_proposals: int
    duplicate_proposals: int


def measure_growth(scene: Scene) -> tuple[dict[str, GrowthResult], dict[str, list[float]]]:
    inputs = (scene.attraction_points, scene.seed_nodes, scene.seed_parents, PARAMETERS)
    for method in METHODS:
        grow(*inputs, method=method, obstacles=scene.obstacles)

    results = {}
    elapsed = {method: [] for method in METHODS}
    for trial in range(REPEATS):
        offset = (scene.random_seed + trial) % len(METHODS)
        for method in METHODS[offset:] + METHODS[:offset]:
            start = perf_counter()
            result = grow(*inputs, method=method, obstacles=scene.obstacles)
            elapsed[method].append((perf_counter() - start) * 1000)
            results[method] = result
    return results, elapsed


def evaluate_pair(scene: Scene, directory: Path) -> list[Run]:
    points = evaluation_points(scene, EVALUATION_COUNT)
    results, elapsed = measure_growth(scene)
    arrays = {
        "evaluation_points": points,
        "attraction_points": scene.attraction_points,
        "seed_nodes": scene.seed_nodes,
        "seed_parents": scene.seed_parents,
        "crown_center": np.asarray(scene.crown_center),
        "crown_radii": np.asarray(scene.crown_radii),
        "obstacles": np.asarray([(box.lower, box.upper) for box in scene.obstacles]).reshape(-1, 2, 3),
    }
    rows = []
    for method, result in results.items():
        edges = result.edges
        new_edges = edges[len(scene.seed_nodes) - 1:]
        hits = intersecting_edges(result.nodes, new_edges, scene.obstacles)
        covered = covered_point_count(points, result.nodes, edges, COVERAGE_DISTANCE)
        trials = elapsed[method]
        rows.append(Run(
            scene=scene.name,
            seed=scene.random_seed,
            method=method,
            covered_points=covered,
            evaluation_points=len(points),
            coverage=covered / len(points),
            new_edges=len(new_edges),
            intersecting_new_edges=len(hits),
            intersection_rate=len(hits) / len(new_edges) if len(new_edges) else None,
            generation_ms=median(trials),
            trial_1_ms=trials[0],
            trial_2_ms=trials[1],
            trial_3_ms=trials[2],
            rounds=result.rounds,
            termination=result.termination,
            remaining_attraction_points=len(result.remaining_point_indices),
            blocked_proposals=result.blocked_proposals,
            redirected_proposals=result.redirected_proposals,
            duplicate_proposals=result.duplicate_proposals,
        ))
        for field in ("nodes", "parents", "batches", "remaining_point_indices"):
            arrays[f"{method}_{field}"] = getattr(result, field)
        arrays[f"{method}_edges"] = edges
        arrays[f"{method}_intersecting_new_edges"] = hits

    file = directory / f"{scene.name}_seed{scene.random_seed}.npz"
    np.savez_compressed(file, **arrays)
    return sorted(rows, key=lambda row: row.method)


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[Run]) -> tuple[list[dict], list[dict], list[dict]]:
    by_pair = {(row.scene, row.seed, row.method): row for row in rows}
    by_method, paired, paired_summary = [], [], []
    for scene in SCENE_OBSTACLES:
        for method in METHODS:
            group = [by_pair[scene, seed, method] for seed in SEEDS]
            rates = [row.intersection_rate for row in group if row.intersection_rate is not None]
            by_method.append({
                "scene": scene,
                "method": method,
                "seeds": len(group),
                "mean_coverage_pct": mean(row.coverage * 100 for row in group),
                "sd_coverage_pct": stdev(row.coverage * 100 for row in group),
                "total_intersecting_new_edges": sum(row.intersecting_new_edges for row in group),
                "mean_intersection_rate_pct": mean(rates) * 100 if rates else None,
                "mean_generation_ms": mean(row.generation_ms for row in group),
                "iteration_limit_runs": sum(row.termination == "iteration_limit" for row in group),
            })

        differences = []
        for seed in SEEDS:
            rejection, redirection = (by_pair[scene, seed, method] for method in ("M1", "M2"))
            delta_count = redirection.covered_points - rejection.covered_points
            differences.append({
                "scene": scene,
                "seed": seed,
                "M1_coverage_pct": rejection.coverage * 100,
                "M2_coverage_pct": redirection.coverage * 100,
                "M2_minus_M1_coverage_pp": delta_count * 100 / redirection.evaluation_points,
                "M1_generation_ms": rejection.generation_ms,
                "M2_generation_ms": redirection.generation_ms,
                "M2_minus_M1_generation_ms": redirection.generation_ms - rejection.generation_ms,
                "M1_termination": rejection.termination,
                "M2_termination": redirection.termination,
            })
        paired.extend(differences)
        coverage = [row["M2_minus_M1_coverage_pp"] for row in differences]
        duration = [row["M2_minus_M1_generation_ms"] for row in differences]
        paired_summary.append({
            "scene": scene,
            "seeds": len(differences),
            "mean_coverage_delta_pp": mean(coverage),
            "min_coverage_delta_pp": min(coverage),
            "max_coverage_delta_pp": max(coverage),
            "coverage_improved_seeds": sum(delta > 0 for delta in coverage),
            "coverage_equal_seeds": sum(delta == 0 for delta in coverage),
            "coverage_worse_seeds": sum(delta < 0 for delta in coverage),
            "mean_generation_delta_ms": mean(duration),
        })
    return by_method, paired, paired_summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()

    skeletons = args.output / "skeletons"
    skeletons.mkdir(parents=True, exist_ok=True)
    rows = []
    for scene in SCENE_OBSTACLES:
        for seed in SEEDS:
            rows.extend(evaluate_pair(make_scene(scene, seed, DEFAULT_POINT_COUNT), skeletons))
        print(f"{scene}: {len(SEEDS)} paired seeds complete", flush=True)

    by_method, paired, paired_summary = summarize(rows)
    write_csv(args.output / "runs.csv", [asdict(row) for row in rows])
    write_csv(args.output / "summary.csv", by_method)
    write_csv(args.output / "paired.csv", paired)
    write_csv(args.output / "paired_summary.csv", paired_summary)

    scene = make_scene()
    protocol = {
        "growth_seeds": SEEDS,
        "attraction_points_per_seed": DEFAULT_POINT_COUNT,
        "evaluation_points_per_seed": EVALUATION_COUNT,
        "coverage_distance": COVERAGE_DISTANCE,
        "coverage_includes_seed_segments": True,
        "evaluation_seed_sequence_spawn_key": [1],
        "random_generator": "PCG64",
        "crown_center": scene.crown_center,
        "crown_radii": scene.crown_radii,
        "seed_nodes": scene.seed_nodes.tolist(),
        "seed_parents": scene.seed_parents.tolist(),
        "scenes": {name: [asdict(box) for box in boxes] for name, boxes in SCENE_OBSTACLES.items()},
        "growth_parameters": asdict(PARAMETERS),
        "redirection_angles_degrees": REDIRECTION_ANGLES_DEGREES,
        "redirection_azimuths_per_angle": REDIRECTION_AZIMUTHS,
        "duplicate_endpoint_relative_tolerance": DUPLICATE_ENDPOINT_RELATIVE_TOLERANCE,
        "timed_repeats": REPEATS,
        "untimed_warmups_per_method": 1,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
    }
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
