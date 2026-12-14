"""Render the comparison CSV and saved skeletons with optional Matplotlib."""

import argparse
import csv
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection
import numpy as np

from .output_paths import require_unused
from .sca import METHODS

SCENES = ("open", "one-wall", "narrow")
LABELS = ("Open space", "Single wall", "Narrow space")
COLORS = ("#537980", "#3d8271", "#236555")
BACKGROUND = "#f6f8f5"
INK = "#19362d"
MUTED = "#516960"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def paired_figure(results: Path) -> None:
    rows = read_csv(results / "paired.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    fig.patch.set_facecolor(BACKGROUND)
    fig.subplots_adjust(left=.15, right=.96, top=.75, bottom=.22, wspace=.28)
    fig.text(.055, .92, "M2 versus M1 across paired seeds", fontsize=22, weight="bold", color=INK)
    fig.text(.055, .845, "Each dot is one matched seed. Diamonds show the mean difference.",
             fontsize=10, color=MUTED)
    columns = (
        ("M2_minus_M1_coverage_pp", "Coverage difference (percentage points)"),
        ("M2_minus_M1_generation_ms", "Generation time difference (ms)"),
    )
    for axis, (key, label) in zip(axes, columns):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.grid(axis="x", color="#dce5de", linewidth=.8)
        axis.axvline(0, color="#71847b", linewidth=1.05)
        for index, (scene, color) in enumerate(zip(SCENES, COLORS)):
            values = np.array([float(row[key]) for row in rows if row["scene"] == scene])
            height = index + np.linspace(-.15, .15, len(values))
            axis.scatter(values, height, color=color, alpha=.68, s=19, zorder=3)
            axis.scatter(values.mean(), index, marker="D", color=color, edgecolors=INK,
                         linewidths=.9, s=61, zorder=4)
        axis.set_xlabel(label, fontsize=10, color=INK)
        axis.set_yticks(range(len(SCENES)), LABELS)
        axis.set_ylim(2.5, -.5)
        axis.tick_params(length=0, pad=8, colors=MUTED)
        for spine in axis.spines.values():
            spine.set_visible(False)
    fig.text(.15, .065, "Positive values indicate higher coverage or longer generation time with M2.",
             fontsize=9, color=MUTED)
    fig.savefig(results / "paired_comparison.png", dpi=170, facecolor=BACKGROUND)
    plt.close(fig)


def skeleton_figure(results: Path, seed: int) -> None:
    rows = read_csv(results / "runs.csv")
    stats = {(row["scene"], row["method"]): row for row in rows if int(row["seed"]) == seed}
    fig, axes = plt.subplots(3, 3, figsize=(11, 12.5), subplot_kw={
        "projection": "3d", "computed_zorder": False,
    })
    fig.patch.set_facecolor(BACKGROUND)
    fig.subplots_adjust(left=.12, right=.98, top=.86, bottom=.065, wspace=.08, hspace=.24)
    fig.text(.06, .952, "Branch skeletons by scene and method", fontsize=23, weight="bold", color=INK)
    fig.text(.06, .92, f"Seed {seed}  ·  Shared attraction points  ·  Identical scale and view",
             fontsize=10, color=MUTED)
    for axis, method in zip(axes[0], METHODS):
        x = axis.get_position().x0 + axis.get_position().width / 2
        fig.text(x, .88, method, fontsize=15, ha="center", weight="bold", color=INK)
    for index, (scene, label, row_axes) in enumerate(zip(SCENES, LABELS, axes)):
        y = row_axes[0].get_position().y0 + row_axes[0].get_position().height / 2
        fig.text(.055, y, label, fontsize=12, rotation=90, ha="center", va="center", color=INK)
        with np.load(results / "skeletons" / f"{scene}_seed{seed}.npz") as data:
            for axis, method in zip(row_axes, METHODS):
                nodes = data[f"{method}_nodes"]
                edges = data[f"{method}_edges"]
                hits = data[f"{method}_intersecting_new_edges"]
                axis.set_facecolor(BACKGROUND)
                axis.set(xlim=(-1.9, 1.9), ylim=(-1.55, 1.55), zlim=(0, 5.5))
                axis.set_box_aspect((3.8, 3.1, 5.5), zoom=1.22)
                axis.set_proj_type("ortho")
                axis.view_init(elev=17, azim=-61)
                axis.set_axis_off()
                axis.add_collection3d(Line3DCollection(
                    nodes[edges], colors=COLORS[index], linewidths=1.15, zorder=2,
                ))
                for lower, upper in data["obstacles"]:
                    corners = np.array(list(product(*zip(lower, upper))))
                    faces = [
                        (0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4),
                        (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5),
                    ]
                    axis.add_collection3d(Poly3DCollection(
                        [corners[list(face)] for face in faces],
                        facecolors=(.36, .49, .58, .16),
                        edgecolors=(.36, .49, .58, .65), linewidths=.55, zorder=1,
                    ))
                if len(hits):
                    axis.add_collection3d(Line3DCollection(
                        nodes[hits], colors="#c35334", linewidths=1.8, zorder=3,
                    ))
                coverage = float(stats[scene, method]["coverage"])
                axis.text2D(.5, -.035, f"{coverage:.1%} coverage  ·  {len(hits)} intersections",
                            transform=axis.transAxes, fontsize=8.5, ha="center", color=MUTED)
    fig.text(.12, .024, "Gray boxes show obstacles. Orange segments intersect a box.", fontsize=9, color=MUTED)
    fig.savefig(results / f"skeletons_seed{seed}.png", dpi=160, facecolor=BACKGROUND)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    require_unused(parser, args.results / 'paired_comparison.png', args.results / f'skeletons_seed{args.seed}.png')
    paired_figure(args.results)
    skeleton_figure(args.results, args.seed)


if __name__ == "__main__":
    main()
