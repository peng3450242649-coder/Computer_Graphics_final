"""Predefined corridor-width experiment; only wall positions change."""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from .collision import AABB
from .experiment import evaluate_pair, experiment_protocol, summarize, write_csv
from .paired_statistics import analyze_intervals
from .plot_results import read_csv
from .scenes import make_scene

WIDTHS = (.60, .84, 1.20)
SEEDS = (42, *range(29))


def corridor_scene(width, seed):
    half = width / 2
    walls = (AABB((half, -1.55, 0.), (half + .15, 1.55, 4.5)),
             AABB((-half - .15, -1.55, 0.), (-half, 1.55, 4.5)))
    return replace(make_scene('narrow', seed), name=f'corridor-{width:.2f}', obstacles=walls)


def report(output):
    intervals = analyze_intervals(output)
    paired = read_csv(output / 'paired_summary.csv')
    summary = {(r['scene'], r['method']): r for r in read_csv(output / 'summary.csv')}
    ci = {r['scene']: r for r in intervals if r['metric'] == 'coverage_pp'}
    lines = ['# 通道宽度对照实验', '',
             '净宽 0.60 / 0.84 / 1.20 在运行前固定，0.84 对应原狭窄场景。每档 30 个配对种子，共 270 组；只改变左右墙的 x 位置，主评价距离 0.30。', '',
             '| 净宽 | M1 / M2 覆盖率 | 平均差（百分点）与 95% 区间 | 改善 / 持平 / 下降 | M1 / M2 时间（ms） | M1/M2 相交总数 |',
             '|---|---|---|---|---|---:|']
    for width, r in zip(WIDTHS, paired):
        scene = r['scene']
        a, b = summary[scene, 'M1'], summary[scene, 'M2']
        c = ci[scene]
        lines.append(f"| {width:.2f} | {float(a['mean_coverage_pct']):.3f}% / {float(b['mean_coverage_pct']):.3f}% | {c['mean']:+.3f} [{c['ci95_lower']:+.3f}, {c['ci95_upper']:+.3f}] | {r['coverage_improved_seeds']} / {r['coverage_equal_seeds']} / {r['coverage_worse_seeds']} | {float(a['mean_generation_ms']):.2f} / {float(b['mean_generation_ms']):.2f} | {int(a['total_intersecting_new_edges']) + int(b['total_intersecting_new_edges'])} |")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    values = list(ci.values())
    means = np.array([r['mean'] for r in values])
    errors = np.array([means - [r['ci95_lower'] for r in values],
                       [r['ci95_upper'] for r in values] - means])
    axes[0].errorbar(WIDTHS, means, yerr=errors, marker='o', capsize=5, color='#246653')
    axes[0].axhline(0, color='gray', lw=.8)
    axes[0].set(ylabel='M2 - M1 coverage (pp)', title='Paired mean and 95% interval')
    for method in ('M1', 'M2'):
        axes[1].plot(WIDTHS, [float(summary[f'corridor-{w:.2f}', method]['mean_generation_ms']) for w in WIDTHS], marker='o', label=method)
    axes[1].set(ylabel='Mean generation time (ms)', title='Construction cost')
    axes[1].legend()
    for axis in axes:
        axis.set(xlabel='Clear corridor width', xticks=WIDTHS)
        axis.spines[['top', 'right']].set_visible(False)
    fig.tight_layout()
    fig.savefig(output / 'width_comparison.png', dpi=170)
    plt.close(fig)
    lines += ['', '![通道宽度对照](width_comparison.png)', '',
              '区间以种子配对差为单位重采样 20,000 次。各档使用同一批种子和吸引点；评估点在各自障碍外体积内独立采样，因此跨宽度的绝对覆盖率不等于同一评估点集合上的变化。', '',
              '本表用于比较各宽度内 M2 相对 M1 的收益，三个单独区间不能直接证明宽度间差异显著。墙高、长度和树冠保持固定，结论不自动推广至其他布局。', '',
              '补充的逐种子分布和终止提案诊断可用 `python -m cg_tree.diagnose_widths --results runs_width` 生成，见 [事后诊断](diagnostics/REPORT.md)。', '',
              '## 复现', '', '```powershell',
              'python -m cg_tree.width_study --output runs_width',
              'python scripts/verify_results.py --results runs_width',
              'python -m cg_tree.viewer --results runs_width --scene corridor-0.84 --seed 42',
              '```', '', '完整参数及源码哈希见 `protocol.json`；区间协议见 `statistics/protocol.json`。', '']
    (output / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'runs.csv').exists():
        parser.error('Choose a new output directory; completed study already exists.')
    skeletons = output / 'skeletons'
    skeletons.mkdir(exist_ok=True)
    scenes = {f'corridor-{w:.2f}': corridor_scene(w, 42).obstacles for w in WIDTHS}
    protocol = experiment_protocol(SEEDS, scenes)
    protocol.update(study='predefined corridor width', clear_widths=WIDTHS,
                    wall_thickness=.15, baseline_width=.84)
    (output / 'protocol.json').write_text(json.dumps(protocol, indent=2) + '\n', encoding='utf-8')
    rows = []
    for width in WIDTHS:
        for seed in SEEDS:
            rows.extend(evaluate_pair(corridor_scene(width, seed), skeletons))
        print(f'width {width:.2f}: {len(SEEDS)} paired seeds complete', flush=True)
    by_method, paired, paired_summary = summarize(rows)
    for name, data in (('runs', [asdict(r) for r in rows]), ('summary', by_method),
                       ('paired', paired), ('paired_summary', paired_summary)):
        write_csv(output / f'{name}.csv', data)
    report(output)


if __name__ == '__main__':
    main()
