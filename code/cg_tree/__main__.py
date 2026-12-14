"""Generate paired skeletons and save the exact inputs plus run metadata."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import platform

import numpy as np

from .collision import REDIRECTION_ANGLES_DEGREES, REDIRECTION_AZIMUTHS
from .metrics import intersecting_edges
from .output_paths import new_output
from .sca import METHODS, GrowthParameters, grow
from .scenes import DEFAULT_POINT_COUNT, DEFAULT_SEED, SCENE_OBSTACLES, make_scene


def main() -> None:
    defaults = GrowthParameters()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", choices=tuple(SCENE_OBSTACLES), default="open")
    parser.add_argument("--method", choices=("all", *METHODS), default="all")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--points", type=int, default=DEFAULT_POINT_COUNT)
    parser.add_argument("--step-length", type=float, default=defaults.step_length)
    parser.add_argument("--influence-radius", type=float, default=defaults.influence_radius)
    parser.add_argument("--removal-distance", type=float, default=defaults.removal_distance)
    parser.add_argument("--max-iterations", type=int, default=defaults.max_iterations)
    parser.add_argument("--output", type=Path, help="new/empty directory (default: runs/tree_<timestamp>)")
    args = parser.parse_args()

    try:
        scene = make_scene(args.scene, args.seed, args.points)
        parameters = GrowthParameters(
            args.step_length, args.influence_radius, args.removal_distance, args.max_iterations
        )
    except ValueError as error:
        parser.error(str(error))

    methods = METHODS if args.method == "all" else (args.method,)
    arrays = {
        "attraction_points": scene.attraction_points,
        "seed_nodes": scene.seed_nodes,
        "seed_parents": scene.seed_parents,
        "crown_center": np.asarray(scene.crown_center),
        "crown_radii": np.asarray(scene.crown_radii),
        "obstacles": np.array([(box.lower, box.upper) for box in scene.obstacles]).reshape(-1, 2, 3),
    }
    report = {
        "scene": scene.name,
        "seed": scene.random_seed,
        "random_generator": "PCG64",
        "attraction_points": len(scene.attraction_points),
        "seed_nodes": len(scene.seed_nodes),
        "crown_center": scene.crown_center,
        "crown_radii": scene.crown_radii,
        "obstacles": [asdict(box) for box in scene.obstacles],
        "growth_parameters": asdict(parameters),
        "redirection_angles_degrees": REDIRECTION_ANGLES_DEGREES,
        "redirection_azimuths_per_angle": REDIRECTION_AZIMUTHS,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "m2_search_cache": True,
        "methods": {},
    }
    for method in methods:
        result = grow(
            scene.attraction_points,
            scene.seed_nodes,
            scene.seed_parents,
            parameters,
            method=method,
            obstacles=scene.obstacles,
        )
        new_edges = result.edges[len(scene.seed_nodes) - 1:]
        hits = intersecting_edges(result.nodes, new_edges, scene.obstacles)
        for field in ("nodes", "parents", "edges", "batches", "remaining_point_indices"):
            arrays[f"{method}_{field}"] = getattr(result, field)
        arrays[f"{method}_intersecting_new_edges"] = hits
        intersections = len(hits)
        report["methods"][method] = {
            "nodes": len(result.nodes),
            "total_edges": len(result.edges),
            "new_edges": len(new_edges),
            "rounds": result.rounds,
            "termination": result.termination,
            "remaining_attraction_points": len(result.remaining_point_indices),
            "intersecting_new_edges": intersections,
            "intersection_rate": intersections / len(new_edges) if len(new_edges) else None,
            "blocked_proposals": result.blocked_proposals,
            "redirected_proposals": result.redirected_proposals,
            "duplicate_proposals": result.duplicate_proposals,
        }

    args.output = new_output(parser, args.output, "tree")
    stem = args.output / f"{scene.name}_seed{args.seed}_{args.method}"
    np.savez_compressed(stem.with_suffix(".npz"), **arrays)
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["methods"], indent=2))


if __name__ == "__main__":
    main()
