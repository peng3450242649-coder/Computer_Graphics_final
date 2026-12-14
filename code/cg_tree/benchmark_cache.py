"""Compare both M2 paths with paired timings and exact output checks."""

import argparse
from dataclasses import fields
import json
from pathlib import Path
import platform
from statistics import mean, median
from time import perf_counter

import numpy as np

from .experiment import write_csv
from .output_paths import new_output
from .sca import grow
from .scenes import make_scene


def check_equal(first, second):
    for field in fields(first):
        np.testing.assert_array_equal(getattr(first, field.name), getattr(second, field.name),
                                      err_msg=field.name)


def measure(scene):
    inputs = scene.attraction_points, scene.seed_nodes, scene.seed_parents

    def run(enabled):
        return grow(*inputs, method="M2", obstacles=scene.obstacles, cache_m2=enabled)

    reference = run(False)
    check_equal(reference, run(True))
    trials = {False: [], True: []}
    for trial in range(3):
        order = (False, True) if (scene.random_seed + trial) % 2 == 0 else (True, False)
        for enabled in order:
            start = perf_counter()
            result = run(enabled)
            trials[enabled].append((perf_counter() - start) * 1000)
            check_equal(reference, result)
    row = dict(scene=scene.name, seed=scene.random_seed, blocked=reference.blocked_proposals)
    for enabled, label in ((False, "uncached"), (True, "cached")):
        for i, ms in enumerate(trials[enabled], 1):
            row[f"{label}_trial_{i}_ms"] = ms
        row[f"{label}_ms"] = median(trials[enabled])
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = new_output(parser, args.output, "cache")
    rows, summary = [], []
    seeds = [42, *range(29)]
    for scene in ("open", "one-wall", "narrow"):
        group = [measure(make_scene(scene, seed)) for seed in seeds]
        rows.extend(group)
        old, new = (mean(r[key] for r in group) for key in ("uncached_ms", "cached_ms"))
        summary.append(dict(scene=scene, seeds=len(seeds), uncached_ms=old, cached_ms=new,
                            reduction_pct=100 * (1 - new / old)))
        print(f"{scene}: {old:.2f} -> {new:.2f} ms, all outputs identical", flush=True)
    write_csv(output / "timings.csv", rows)
    write_csv(output / "summary.csv", summary)
    protocol = dict(python=platform.python_version(), numpy=np.__version__, platform=platform.system(),
                    machine=platform.machine(), seeds=seeds, warmups=1, repeats=3, method="M2",
                    order="uncached first for even seed + trial (0-based), cached first otherwise",
                    statistic="mean of seed medians (ms)", exact_growth_result=True)
    (output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
