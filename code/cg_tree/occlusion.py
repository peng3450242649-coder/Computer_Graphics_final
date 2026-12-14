"""Re-evaluate saved three-method experiments with and without wall occlusion."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from .collision import AABB
from .experiment import write_csv
from .metrics import coverage_masks
from .output_paths import new_output
from .paired_statistics import BOOTSTRAP_SEED, RESAMPLES, paired_mean_interval
from .saved_results import ResultSet


def compare(saved, distance):
    boxes = tuple(AABB(tuple(lo), tuple(hi)) for lo, hi in saved.obstacles)
    points = saved.evaluation_points
    row = {"evaluation_points": len(points)}
    for method in ("M0", "M1", "M2"):
        tree = saved.trees[method]
        raw, visible = coverage_masks(points, tree.nodes, tree.edges, distance, boxes)
        if len(points) != int(tree.stats["evaluation_points"]) or raw.sum() != int(tree.stats["covered_points"]):
            raise ValueError(f"Original coverage does not match runs.csv for {method}")
        row[f"{method}_original"] = int(raw.sum())
        row[f"{method}_visible"] = int(visible.sum())
        row[f"{method}_lost"] = int(raw.sum() - visible.sum())
    for key in ("original", "visible"):
        row[key + "_delta_pp"] = 100 * (row["M2_" + key] - row["M1_" + key]) / len(points)
    return row


def analyze(results, output):
    pairs, summary = [], []
    lines = ["# 墙体遮挡敏感性分析", "",
             f"输入为 {results.directory.name}，覆盖半径为 {results.coverage_distance:.2f}。表中为 M2 减 M1 的平均覆盖差及 95% 配对区间，单位为百分点。", "",
             "| 场景 | 种子数 | 原定义 | 加入遮挡检查 |",
             "|---|---:|---:|---:|"]
    for scene in results.scenes:
        group = []
        for seed in sorted(results.seeds(scene)):
            try:
                row = compare(results.saved[scene, seed], results.coverage_distance)
            except ValueError as error:
                raise ValueError(f"{scene} seed {seed}: {error}") from error
            group.append(dict(scene=scene, seed=seed, **row))
        pairs.extend(group)
        cells = []
        for key in ("original", "visible"):
            values = np.array([r[key + "_delta_pp"] for r in group])
            avg, low, high = paired_mean_interval(values)
            rates = {m + "_pct": 100 * np.mean([r[m + "_" + key] / r["evaluation_points"] for r in group])
                     for m in ("M0", "M1", "M2")}
            summary.append(dict(scene=scene, metric=key, seeds=len(group), **rates, mean_pp=avg,
                                ci95_lower=low, ci95_upper=high, improved=int((values > 0).sum()),
                                tied=int((values == 0).sum()), worse=int((values < 0).sum())))
            cells.append(f"{avg:+.3f} [{low:+.3f}, {high:+.3f}]")
        lines.append(f"| {scene} | {len(group)} | {cells[0]} | {cells[1]} |")
        print(lines[-1], flush=True)
    lines += ["", "原定义只检查点到有限枝段的距离。补充定义还要求评价点到该枝段最近点的闭线段不碰墙，任意一条枝段满足即可。"
              "该近似没有搜索同一枝段上更远的可见点。它属于事后敏感性分析，不改变生长、主指标或原计时。", "",
              f"按种子升序配对，采用 {RESAMPLES:,} 次百分位 bootstrap。区间仅反映固定布局的种子差异，未作多重比较校正。"
              "三种方法的原始覆盖点数均与 runs.csv 一致。M0 允许穿墙，不能仅凭覆盖率判断可行性。", "",
              "[逐种子点数及差值](paired.csv) · [分方法汇总](summary.csv) · [参数与输入校验值](protocol.json)", ""]
    write_csv(output / "paired.csv", pairs)
    write_csv(output / "summary.csv", summary)
    protocol = dict(source=results.directory.name, coverage_distance=results.coverage_distance,
                    metric="any edge with unobstructed clamped projection within radius",
                    contact_blocks=True, bootstrap_seed=BOOTSTRAP_SEED, resamples=RESAMPLES,
                    numpy=np.__version__, original_counts_checked=len(pairs) * 3,
                    input_sha256={f: hashlib.sha256((results.directory / f).read_bytes()).hexdigest()
                                  for f in ("protocol.json", "runs.csv")})
    (output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    (output / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True, help="archive containing M0, M1 and M2")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        results = ResultSet(args.results)
        output = new_output(parser, args.output, "occlusion")
        analyze(results, output)
    except (OSError, KeyError, ValueError) as error:
        parser.error(f"Check the three-method input archive: {error}")


if __name__ == "__main__":
    main()
