"""Fixed new-seed experiment for the single M2+ attraction-distance rule."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection
import numpy as np

from .analyze import decorate_axis
from .experiment import evaluate_pair, experiment_protocol, write_csv
from .metrics import covered_point_count, covered_point_mask
from .paired_statistics import paired_mean_interval, BOOTSTRAP_SEED, RESAMPLES
from .plot_results import read_csv
from .scenes import make_scene
from .width_study import corridor_scene

SEEDS = tuple(range(100, 130))
SCENES = ('open', 'one-wall', 'narrow', 'corridor-0.60')
METHODS = ('M2', 'M2+')


def study_scene(name, seed):
    return corridor_scene(.60, seed) if name == 'corridor-0.60' else make_scene(name, seed)


def interval_row(scene, metric, values):
    mean, lower, upper = paired_mean_interval(values)
    return dict(scene=scene, metric=metric, seeds=len(values), mean=mean,
                ci95_lower=lower, ci95_upper=upper, positive_seeds=sum(v > 0 for v in values),
                equal_seeds=sum(v == 0 for v in values), negative_seeds=sum(v < 0 for v in values))


def case_figure(output, scene, seed, kind):
    with np.load(output / 'skeletons' / f'{scene}_seed{seed}.npz') as data:
        points = data['evaluation_points']
        masks = [covered_point_mask(points, data[f'{m}_nodes'], data[f'{m}_edges'], .30) for m in METHODS]
        gain, loss = masks[1] & ~masks[0], masks[0] & ~masks[1]
        saved = SimpleNamespace(obstacles=data['obstacles'], crown_center=data['crown_center'], crown_radii=data['crown_radii'])
        fig, axes = plt.subplots(1, 2, figsize=(9, 6.5), subplot_kw={'projection':'3d','computed_zorder':False})
        fig.subplots_adjust(top=.81, bottom=.12, left=.01, right=.99)
        fig.suptitle(f'{scene} / seed {seed} | post-hoc {kind}\nM2+ - M2: {(int(gain.sum())-int(loss.sum()))*.02:+.2f} pp', y=.96)
        for axis, method, mask, color in zip(axes, METHODS, masks, ('#8260A9', '#16826C')):
            decorate_axis(axis, saved)
            axis.add_collection3d(Line3DCollection(data[f'{method}_nodes'][data[f'{method}_edges']], colors=color, linewidths=1.1))
            axis.scatter(*points[gain].T, s=3, color='#1CB6A0', alpha=.6, depthshade=False)
            axis.scatter(*points[loss].T, s=3, color='#DD6492', alpha=.6, depthshade=False)
            axis.set_title(f'{method}: {mask.mean()*100:.2f}%')
        fig.text(.5,.055,f'Teal: M2+ only ({gain.sum()}) | Pink: M2 only ({loss.sum()})\nShared independent evaluation points; identical view and scale',ha='center',fontsize=10)
        file = f'{scene}_seed{seed}_{kind}.png'
        fig.savefig(output / 'cases' / file, dpi=150)
        plt.close(fig)
    return dict(scene=scene, seed=seed, selection=kind, M2plus_only_points=int(gain.sum()),
                M2_only_points=int(loss.sum()), delta_pp=(int(gain.sum())-int(loss.sum()))*.02, image=file)


def analyze(output):
    rows = read_csv(output / 'runs.csv')
    lookup = {(r['scene'],int(r['seed']),r['method']): r for r in rows}
    summaries, paired, intervals, sensitivity = [], [], [], []
    for scene in SCENES:
        for method in METHODS:
            group = [lookup[scene,seed,method] for seed in SEEDS]
            summaries.append(dict(scene=scene,method=method,seeds=len(group),
                mean_coverage_pct=np.mean([float(r['coverage'])*100 for r in group]),
                sd_coverage_pct=np.std([float(r['coverage'])*100 for r in group],ddof=1),
                mean_generation_ms=np.mean([float(r['generation_ms']) for r in group]),
                total_intersecting_new_edges=sum(int(r['intersecting_new_edges']) for r in group),
                mean_intersection_rate_pct=np.mean([float(r['intersection_rate'])*100 for r in group]),
                iteration_limit_runs=sum(r['termination']=='iteration_limit' for r in group)))
        for seed in SEEDS:
            a,b = (lookup[scene,seed,m] for m in METHODS)
            paired.append(dict(scene=scene,seed=seed,M2_coverage_pct=float(a['coverage'])*100,
                M2plus_coverage_pct=float(b['coverage'])*100,
                coverage_delta_pp=(int(b['covered_points'])-int(a['covered_points']))*.02,
                M2_generation_ms=float(a['generation_ms']),M2plus_generation_ms=float(b['generation_ms']),
                generation_delta_ms=float(b['generation_ms'])-float(a['generation_ms'])))
            with np.load(output / 'skeletons' / f'{scene}_seed{seed}.npz') as saved:
                for distance in (.20,.30,.40):
                    counts = ([int(a['covered_points']),int(b['covered_points'])] if distance==.30 else
                              [covered_point_count(saved['evaluation_points'],saved[f'{m}_nodes'],saved[f'{m}_edges'],distance) for m in METHODS])
                    sensitivity.append(dict(scene=scene,seed=seed,distance=distance,
                        M2_covered_points=counts[0],M2plus_covered_points=counts[1],coverage_delta_pp=(counts[1]-counts[0])*.02))
        for metric,key in [('coverage_pp','coverage_delta_pp'),('generation_ms','generation_delta_ms')]:
            intervals.append(interval_row(scene,metric,[r[key] for r in paired if r['scene']==scene]))
        print(f'Analysis complete: {scene}',flush=True)
    sensitivity_summary = [dict(scene=scene,distance=distance,**{k:v for k,v in interval_row(scene,'coverage_pp',
        [r['coverage_delta_pp'] for r in sensitivity if r['scene']==scene and r['distance']==distance]).items() if k not in ('scene','metric')})
        for scene in SCENES for distance in (.20,.30,.40)]
    for name,data in [('summary',summaries),('paired',paired),('paired_intervals',intervals),
                      ('sensitivity',sensitivity),('sensitivity_summary',sensitivity_summary)]:
        write_csv(output / f'{name}.csv',data)
    fig, axes = plt.subplots(1,2,figsize=(12,4.7))
    for axis,(metric,key,label) in zip(axes,[('coverage_pp','coverage_delta_pp','M2+ - M2 coverage (pp)'),
                                           ('generation_ms','generation_delta_ms','M2+ - M2 construction time (ms)')]):
        for i,scene in enumerate(SCENES):
            values = [r[key] for r in paired if r['scene']==scene]
            row = next(r for r in intervals if r['scene']==scene and r['metric']==metric)
            axis.scatter(values,i+np.linspace(-.12,.12,len(values)),s=16,color='#A0BDB1')
            axis.plot([row['ci95_lower'],row['ci95_upper']],[i,i],lw=3,color='#214D3C')
            axis.scatter(row['mean'],i,marker='D',s=40,color='#214D3C',zorder=3)
        axis.axvline(0,color='#888',lw=.8)
        axis.set(yticks=range(4),yticklabels=SCENES,xlabel=label,ylim=(3.5,-.5))
        axis.spines[['top','right']].set_visible(False)
    fig.suptitle('New seeds 100-129 | Every pair, mean and 95% bootstrap interval')
    fig.tight_layout()
    fig.savefig(output/'paired_comparison.png',dpi=170)
    plt.close(fig)
    (output/'cases').mkdir(exist_ok=True)
    cases=[]
    for scene in SCENES[1:]:
        group = [r for r in paired if r['scene']==scene]
        best = min(group,key=lambda r:(-r['coverage_delta_pp'],r['seed']))
        worst = min(group,key=lambda r:(r['coverage_delta_pp'],r['seed']))
        for kind,row in [('maximum_delta',best),('minimum_delta',worst)]:
            cases.append(case_figure(output,scene,row['seed'],kind))
    write_csv(output/'cases/cases.csv',cases)
    write_report(output,summaries,intervals,sensitivity_summary,cases)


def write_report(output,summaries,intervals,sensitivity,cases):
    lookup = {(r['scene'],r['method']):r for r in summaries}
    lines=['# M2+：吸引点距离评分的独立扩展实验','','本报告是 A–I 交付之后的 J 阶段补充，不替换原 Proposal 的 M0/M1/M2 结果。规则与种子在运行前固定，完整协议见 [PREDECLARED_PROTOCOL.md](PREDECLARED_PROTOCOL.md)。',
        '', '## 单一变化', '', '碰撞后，M2+ 在原有 32 个候选中选择到当前分配给父节点的活动吸引点平均欧氏距离最小的无碰撞端点。精确同分保留原顺序。重复端点检查仍在选定候选之后执行，不回退到次优候选。其他生长和评价规则不变；评价点从未传入生成器。',
        '', '## 主结果：M2+ − M2', '', '新种子 100–129，每场景 30 对；4 布局 × 2 方法共 240 组。主覆盖距离 0.30。每方法一次预热、轮换顺序测三次取中位数；区间以种子配对差重采样 20,000 次，PCG64 种子 20261209。',
        '', '| 场景 | M2 / M2+ 覆盖率（%） | 平均覆盖差（百分点） | 95% 区间 | 改善 / 持平 / 下降 | 相交段总数 M2 / M2+ |',
        '|---|---|---:|---|---|---|']
    for r in intervals:
        if r['metric']!='coverage_pp': continue
        a,b=(lookup[r['scene'],m] for m in METHODS)
        lines.append(f"| {r['scene']} | {a['mean_coverage_pct']:.3f} / {b['mean_coverage_pct']:.3f} | {r['mean']:+.3f} | [{r['ci95_lower']:+.3f}, {r['ci95_upper']:+.3f}] | {r['positive_seeds']} / {r['equal_seeds']} / {r['negative_seeds']} | {a['total_intersecting_new_edges']} / {b['total_intersecting_new_edges']} |")
    lines += ['', '![配对分布与区间](paired_comparison.png)', '', '## 同批次时间与终止状态', '',
        '| 场景 | M2 / M2+ 时间（ms） | 平均差与 95% 区间（ms） | M2 / M2+ 到达轮数上限 |', '|---|---|---|---|']
    for r in intervals:
        if r['metric']!='generation_ms': continue
        a,b=(lookup[r['scene'],m] for m in METHODS)
        lines.append(f"| {r['scene']} | {a['mean_generation_ms']:.2f} / {b['mean_generation_ms']:.2f} | {r['mean']:+.2f} [{r['ci95_lower']:+.2f}, {r['ci95_upper']:+.2f}] | {a['iteration_limit_runs']} / {b['iteration_limit_runs']} |")
    lines += ['', '时间是完整生成过程的成本，包含不同候选选择造成的轮数、枝段数和后续碰撞变化。不能仅凭总时间差分离评分函数自身开销；也不能与旧批次时间直接当作同一次对照。', '',
        '## 固定骨架的评价尺度敏感性', '', '| 场景 | 距离 | 覆盖差（百分点） | 95% 区间 | 改善 / 持平 / 下降 |','|---|---:|---:|---|---|']
    for r in sensitivity:
        lines.append(f"| {r['scene']} | {r['distance']:.2f} | {r['mean']:+.3f} | [{r['ci95_lower']:+.3f}, {r['ci95_upper']:+.3f}] | {r['positive_seeds']} / {r['equal_seeds']} / {r['negative_seeds']} |")
    lines += ['', '次级距离结果不用于修改主评价距离或评分规则。布局与尺度分别报告，区间未做多重比较校正。', '', '## 事后案例：最大与最小覆盖差', '', '各受限布局按已固定的选取方式展示最大与最小差，同分选最小种子；这些图片仅用于解释，统计包含全部种子。']
    for row in cases:
        lines += ['', f"### {row['scene']} / seed {row['seed']} / {row['selection']}", '',f"覆盖差 {row['delta_pp']:+.2f} 个百分点；M2+ 独有覆盖 {row['M2plus_only_points']} 点，M2 独有覆盖 {row['M2_only_points']} 点。", '',f"![空间变化](cases/{row['image']})"]
    lines += ['', '## 判断边界', '', '局部端点距离是吸引点上的启发式，不是独立评价覆盖率的直接目标。若区间包含零，不能确认该布局上的稳定平均改善；即便某个区间为正，也只支持本次固定布局和参数的探索性结果。原始 M2 仍保留为 Proposal 方法，是否采用变体应结合覆盖、下降样本与构建时间。', '',
        '## 复现与证据', '', '`python -m cg_tree.m2plus_study --output ../run_outputs/m2plus_repeat`', '',
        '`python scripts/verify_m2plus.py --results ../run_outputs/m2plus_20261209 --baseline ../run_outputs/final_20261209`', '',
        '目录包含 runs.csv、summary.csv、paired.csv、paired_intervals.csv、sensitivity.csv、NPZ、源码快照与协议。核验结果保存为 verification.json；协议哈希和源代码哈希在 protocol.json。本扩展存档只含 M2/M2+，用本报告和 cases/ 图比较；原三方法交互查看器仍使用原结果目录。', '']
    (output/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output
    if (output/'protocol.json').exists():
        parser.error('Choose a new directory; a protocol already exists here.')
    (output/'skeletons').mkdir(parents=True,exist_ok=True)
    (output/'source_snapshot').mkdir(exist_ok=True)
    for source in Path(__file__).parent.glob('*.py'):
        shutil.copyfile(source,output/'source_snapshot'/source.name)
    predeclared=Path(__file__).resolve().parents[2]/'M2PLUS_PROTOCOL.md'
    shutil.copyfile(predeclared,output/'PREDECLARED_PROTOCOL.md')
    protocol=experiment_protocol(SEEDS,{s:study_scene(s,100).obstacles for s in SCENES})
    protocol.update(study='single M2+ assigned-attraction distance rule',methods=METHODS,
        selection_score='mean Euclidean distance from candidate endpoint to active points assigned to its parent within influence radius',
        tie_break='first exact minimum in original candidate order',duplicate_filter='after selection, no second-best fallback',
        predeclared_sha256=hashlib.sha256(predeclared.read_bytes()).hexdigest(),
        bootstrap_seed=BOOTSTRAP_SEED,bootstrap_resamples=RESAMPLES,bootstrap_quantile_method='linear',
        confidence=.95,secondary_coverage_distances=[.2,.4],seed_order='ascending',multiple_comparison_adjustment=None)
    (output/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n',encoding='utf-8')
    rows=[]
    for scene in SCENES:
        for seed in SEEDS:
            rows.extend(evaluate_pair(study_scene(scene,seed),output/'skeletons',methods=METHODS))
        print(f'{scene}: {len(SEEDS)} pairs complete',flush=True)
        write_csv(output/'runs.csv',[asdict(r) for r in rows])
    analyze(output)


if __name__=='__main__':
    main()
