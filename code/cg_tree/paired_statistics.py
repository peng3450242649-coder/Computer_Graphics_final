"""Seed-paired percentile bootstrap intervals from an existing experiment."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from .experiment import write_csv
from .output_paths import require_unused
from .plot_results import read_csv

BOOTSTRAP_SEED = 20261209
RESAMPLES = 20_000


def paired_mean_interval(differences, *, seed=BOOTSTRAP_SEED, resamples=RESAMPLES):
    """Resample whole seed-pair differences, never the two methods separately."""
    values = np.asarray(differences, dtype=float)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError('Expected a nonempty finite vector of paired differences.')
    rng = np.random.Generator(np.random.PCG64(seed))
    indices = rng.integers(len(values), size=(resamples, len(values)))
    means = values[indices].mean(axis=1)
    lower, upper = np.quantile(means, (.025, .975))
    return float(values.mean()), float(lower), float(upper)


def analyze_intervals(directory):
    directory = Path(directory)
    source = directory / 'paired.csv'
    pairs = read_csv(source)
    rows = []
    for scene in dict.fromkeys(r['scene'] for r in pairs):
        group = sorted((r for r in pairs if r['scene'] == scene), key=lambda r: int(r['seed']))
        for metric, key in (('coverage_pp', 'M2_minus_M1_coverage_pp'),
                            ('generation_ms', 'M2_minus_M1_generation_ms')):
            values = [float(r[key]) for r in group]
            mean, lower, upper = paired_mean_interval(values)
            rows.append(dict(scene=scene, metric=metric, seeds=len(values), mean=mean,
                             ci95_lower=lower, ci95_upper=upper,
                             positive_seeds=sum(v > 0 for v in values),
                             equal_seeds=sum(v == 0 for v in values),
                             negative_seeds=sum(v < 0 for v in values)))
    output = directory / 'statistics'
    output.mkdir(exist_ok=True)
    write_csv(output / 'paired_intervals.csv', rows)
    protocol = dict(method='paired percentile bootstrap of seed-level mean differences',
                    confidence=.95, resamples=RESAMPLES, random_generator='PCG64',
                    seed=BOOTSTRAP_SEED, quantile_method='linear',
                    paired_csv_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    seed_order='ascending within each scene', numpy=np.__version__)
    (output / 'protocol.json').write_text(json.dumps(protocol, indent=2) + '\n', encoding='utf-8')
    coverage = [r for r in rows if r['metric'] == 'coverage_pp']
    fig, axis = plt.subplots(figsize=(8, 4.4))
    for i, row in enumerate(coverage):
        values = [float(r['M2_minus_M1_coverage_pp']) for r in pairs if r['scene'] == row['scene']]
        axis.scatter(values, i + np.linspace(-.10, .10, len(values)), s=15, color='#97b9b1', alpha=.7)
        axis.plot([row['ci95_lower'], row['ci95_upper']], [i, i], color='#246653', lw=3)
        axis.scatter(row['mean'], i, marker='D', s=55, color='#163f35', zorder=3)
    axis.axvline(0, color='#777', lw=.8)
    axis.set(yticks=range(len(coverage)), yticklabels=[r['scene'] for r in coverage],
             xlabel='M2 - M1 coverage (percentage points)',
             title='Seed-paired means and 95% bootstrap intervals')
    axis.invert_yaxis()
    axis.spines[['top', 'right']].set_visible(False)
    fig.tight_layout()
    fig.savefig(output / 'paired_intervals.png', dpi=170)
    plt.close(fig)
    lines = ['# 配对种子置信区间', '',
             '固定 PCG64 种子 20261209，以种子配对差为单位重采样 20,000 次，报告均值的 95% percentile bootstrap 区间。', '',
             '![覆盖差与区间](paired_intervals.png)', '',
             '| 场景 | 指标（M2 − M1） | 均值 | 95% 区间 |', '|---|---|---:|---|']
    for r in rows:
        label = '覆盖差（百分点）' if r['metric'] == 'coverage_pp' else '耗时差（ms）'
        lines.append(f"| {r['scene']} | {label} | {r['mean']:+.3f} | [{r['ci95_lower']:+.3f}, {r['ci95_upper']:+.3f}] |")
    lines += ['', '区间描述固定布局、参数和输入采样规则下种子的变化，不覆盖场景选择、评价距离或计时系统误差。耗时差的区间基于每个种子的三次计时中位数，不是三次测量本身的区间。', '',
              '若覆盖差区间包含零，当前数据不足以稳定区分平均改善与平均下降；这不等于证明两种方法等效。开阔场景的零区间对应已验证的完全相同骨架。', '',
              '各布局的区间单独报告，未进行多重比较校正；不据此挑选最佳布局。', '']
    (output / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'Paired intervals saved: {output}', flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    args = parser.parse_args()
    require_unused(parser, args.results / 'statistics')
    analyze_intervals(args.results)


if __name__ == '__main__':
    main()
