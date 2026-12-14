"""Post-experiment diagnosis of low-coverage corridor runs, retaining all seeds."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from .analyze import coverage_figure, trace_figure
from .collision import AABB, intersects_obstacles
from .experiment import write_csv
from .metrics import covered_point_mask
from .output_paths import require_unused
from .saved_results import ResultSet


def diagnose(results):
    output = results.directory / 'diagnostics'
    output.mkdir(exist_ok=True)
    parameters = results.protocol['growth_parameters']
    rows = []
    for (scene, seed), saved in results.saved.items():
        tree = saved.trees['M1']
        points = saved.attraction_points[tree.remaining]
        offsets = points[:, None, :] - tree.nodes[None, :, :]
        squared = np.sum(offsets**2, axis=2)
        nearest = np.argmin(squared, axis=1)
        distances = squared[np.arange(len(points)), nearest]
        influenced = distances <= parameters['influence_radius']**2
        directions = np.zeros_like(tree.nodes)
        np.add.at(directions, nearest[influenced],
                  (points[influenced] - tree.nodes[nearest[influenced]]) / np.sqrt(distances[influenced, None]))
        magnitudes = np.linalg.norm(directions, axis=1)
        parents = np.flatnonzero(magnitudes > 1e-12)
        ends = tree.nodes[parents] + parameters['step_length'] * directions[parents] / magnitudes[parents, None]
        obstacles = tuple(AABB(tuple(lo), tuple(hi)) for lo, hi in saved.obstacles)
        blocked = sum(intersects_obstacles(tree.nodes[p], end, obstacles) for p, end in zip(parents, ends))
        with np.load(results.directory / 'skeletons' / f'{scene}_seed{seed}.npz') as archive:
            assert blocked == int(archive['M1_blocked_per_round'][-1])
        assert tree.batches[-1] == 0
        rows.append(dict(scene=scene, seed=seed, M1_coverage_pct=float(tree.stats['coverage'])*100,
                         M2_coverage_pct=float(saved.trees['M2'].stats['coverage'])*100,
                         M1_max_height=float(tree.nodes[:, 2].max()),
                         M1_new_edges=int(tree.stats['new_edges']), M1_rounds=len(tree.batches),
                         M1_remaining=len(points), final_original_proposals=len(parents),
                         final_blocked_original_proposals=blocked,
                         final_all_proposals_blocked=bool(len(parents) and blocked == len(parents))))
    write_csv(output / 'terminal_proposals.csv', rows)
    narrowest = 'corridor-0.60'
    group = sorted((r for r in rows if r['scene'] == narrowest), key=lambda r: r['M1_coverage_pct'])
    fig, axis = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(group))
    axis.plot(x, [r['M1_coverage_pct'] for r in group], 'o-', label='M1 rejection', color='#268969')
    axis.plot(x, [r['M2_coverage_pct'] for r in group], 'o-', label='M2 redirection', color='#8b61b1')
    axis.set(xticks=x, xticklabels=[str(r['seed']) for r in group], xlabel='Seed (sorted by M1 coverage)',
             ylabel='Coverage (%)', title='Width 0.60: every paired seed, including lower M2 outcomes')
    axis.legend()
    axis.spines[['top', 'right']].set_visible(False)
    fig.tight_layout()
    fig.savefig(output / 'all_seeds_width060.png', dpi=170)
    plt.close(fig)
    # This is explicitly a post-hoc explanatory example, not a new primary endpoint.
    worst = group[0]
    seed = worst['seed']
    saved = results.saved[narrowest, seed]
    masks = tuple(covered_point_mask(saved.evaluation_points, saved.trees[m].nodes,
                                    saved.trees[m].edges, results.coverage_distance) for m in ('M1', 'M2'))
    coverage_figure(saved, narrowest, seed, masks, output)
    trace_figure(saved, narrowest, seed, output, results.removal_distance)
    low = [r for r in group if r['M1_coverage_pct'] < 20]
    lines = ['# 通道宽度实验的事后诊断', '',
             '本页在查看完整宽度实验后生成，用于解释观察到的分布；低覆盖阈值及示例选择不是预注册假设或新的显著性检验。', '',
             '![全部种子的覆盖率](all_seeds_width060.png)', '',
             f'净宽 0.60 时，M1 有 {len(low)}/30 个种子覆盖率低于 20%；这些样本覆盖率范围为 {min(r["M1_coverage_pct"] for r in low):.2f}%–{max(r["M1_coverage_pct"] for r in low):.2f}%。剩余样本仍在完整图表与 CSV 中保留。', '',
             f'上述低覆盖样本中，{sum(r["final_all_proposals_blocked"] for r in low)} 个在最终状态仍有非零原始延伸提案，且所有提案均与墙相交。这支持“碰撞拒绝使当前生长停滞”的直接几何解释；不把其等同于证明所有局部改向都有收益。', '',
             f'## 示例：{narrowest} / seed {seed}', '',
             '事后选择规则：该宽度中 M1 覆盖率最低的种子，作为失败机制的明确示例。', '',
             f'M1 覆盖 {worst["M1_coverage_pct"]:.2f}%，M2 覆盖 {worst["M2_coverage_pct"]:.2f}%。M1 新增 {worst["M1_new_edges"]} 条枝段，运行 {worst["M1_rounds"]} 轮，最高节点 z={worst["M1_max_height"]:.3f}，剩余 {worst["M1_remaining"]} 个吸引点。最后有 {worst["final_original_proposals"]} 个原始延伸提案，其中 {worst["final_blocked_original_proposals"]} 个被墙阻挡。', '',
             f'![覆盖空间差异]({narrowest}_seed{seed}_coverage.png)', '',
             f'![生长轨迹]({narrowest}_seed{seed}_trace.png)', '',
             '终止诊断从存档的最终节点和剩余吸引点重建原始提案，使用完整墙体进行标量线段判交；全部 90 个场景/种子的结果保存在 `terminal_proposals.csv`。', '']
    (output / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'Width diagnosis saved: {output}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    args = parser.parse_args()
    require_unused(parser, args.results / 'diagnostics')
    diagnose(ResultSet(args.results))


if __name__ == '__main__':
    main()
