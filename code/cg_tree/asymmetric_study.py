"""Predeclared asymmetric layouts; original M0/M1/M2 and new seeds."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from .collision import AABB
from .experiment import evaluate_pair, experiment_protocol, summarize, write_csv
from .metrics import covered_point_count
from .paired_statistics import analyze_intervals, paired_mean_interval
from .plot_results import read_csv
from .scenes import make_scene

SEEDS = tuple(range(200, 230))
LAYOUTS = {
    'open': (),
    'offset-walls': (AABB((-.45,-1.50,0.),(-.30,.65,4.50)),
                     AABB((.55,-.65,0.),(.70,1.50,4.50))),
    'l-corner': (AABB((.42,-1.,0.),(.57,1.10,4.20)),
                 AABB((-.95,.95,0.),(.57,1.10,4.20))),
    'partial-screen': (AABB((-.75,.35,2.30),(.90,.50,4.20)),),
}


def asymmetric_scene(name, seed):
    return replace(make_scene('open', seed), name=name, obstacles=LAYOUTS[name])


def figures(output):
    fig, axes = plt.subplots(2, 3, figsize=(12, 7))
    for col, name in enumerate(tuple(LAYOUTS)[1:]):
        with np.load(output/'skeletons'/f'{name}_seed200.npz') as data:
            for row, (a, b, label) in enumerate(((0,1,'Top: x / y'),(1,2,'Side: y / z'))):
                ax = axes[row,col]
                for box in LAYOUTS[name]:
                    lo, hi = np.array(box.lower), np.array(box.upper)
                    ax.add_patch(Rectangle((lo[a],lo[b]),hi[a]-lo[a],hi[b]-lo[b],color='#88939a',alpha=.35))
                for method, color in (('M1','#287f66'),('M2','#8357a0')):
                    segments = data[f'{method}_nodes'][data[f'{method}_edges']]
                    from matplotlib.collections import LineCollection
                    ax.add_collection(LineCollection(segments[:,:,[a,b]],colors=color,linewidths=.65,label=method))
                ax.set(xlim=(-1.9,1.9),ylim=(-1.7,1.7) if row==0 else (0,5.6),
                       title=f'{name} | {label}',aspect='equal')
                ax.spines[['top','right']].set_visible(False)
                ax.legend(loc='lower left',fontsize=8)
    fig.suptitle('Fixed example: seed 200 | M1 green, M2 purple | projected wall bounds')
    fig.tight_layout()
    fig.savefig(output/'layouts_seed200.png',dpi=170)
    plt.close(fig)


def analyze(output):
    intervals = analyze_intervals(output)
    summaries = read_csv(output/'summary.csv')
    lookup = {(r['scene'],r['method']):r for r in summaries}
    sensitivity = []
    for name in LAYOUTS:
        for seed in SEEDS:
            with np.load(output/'skeletons'/f'{name}_seed{seed}.npz') as data:
                for distance in (.20,.30,.40):
                    counts = [covered_point_count(data['evaluation_points'],data[f'{m}_nodes'],data[f'{m}_edges'],distance) for m in ('M1','M2')]
                    sensitivity.append(dict(scene=name,seed=seed,distance=distance,
                        M1_covered_points=counts[0],M2_covered_points=counts[1],delta_pp=(counts[1]-counts[0])*.02))
        print(f'Analysis complete: {name}',flush=True)
    write_csv(output/'sensitivity.csv',sensitivity)
    secondary = []
    for name in LAYOUTS:
        for distance in (.20,.30,.40):
            values = [r['delta_pp'] for r in sensitivity if r['scene']==name and r['distance']==distance]
            mean,lower,upper = paired_mean_interval(values)
            secondary.append(dict(scene=name,distance=distance,mean=mean,ci95_lower=lower,ci95_upper=upper,
                positive_seeds=sum(v>0 for v in values),equal_seeds=sum(v==0 for v in values),negative_seeds=sum(v<0 for v in values)))
    write_csv(output/'sensitivity_summary.csv',secondary)
    figures(output)
    lines = ['# 不对称布局：原 M2 的新种子检验','',
        '固定三个不对称布局和开阔对照；种子 200–229，4 × 30 × 3 = 360 组。运行前规则见 [协议](PREDECLARED_PROTOCOL.md)，所有结果均保留。',
        '', '## 主结果：M2 − M1','',
        '| 布局 | M1 / M2 覆盖率（%） | 平均差（百分点） | 95% 区间 | 改善 / 持平 / 下降 |',
        '|---|---|---:|---|---|']
    for r in intervals:
        if r['metric']!='coverage_pp': continue
        a,b=(lookup[r['scene'],m] for m in ('M1','M2'))
        lines.append(f"| {r['scene']} | {float(a['mean_coverage_pct']):.3f} / {float(b['mean_coverage_pct']):.3f} | {r['mean']:+.3f} | [{r['ci95_lower']:+.3f}, {r['ci95_upper']:+.3f}] | {r['positive_seeds']} / {r['equal_seeds']} / {r['negative_seeds']} |")
    lines += ['', '![配对分布](statistics/paired_intervals.png)', '', '## 三方法与计算代价','',
        '| 布局 | 方法 | 平均覆盖率（%） | 新增相交段总数 | 平均生成时间（ms） | 达到轮数上限 |',
        '|---|---|---:|---:|---:|---:|']
    for r in summaries:
        lines.append(f"| {r['scene']} | {r['method']} | {float(r['mean_coverage_pct']):.3f} | {r['total_intersecting_new_edges']} | {float(r['mean_generation_ms']):.2f} | {r['iteration_limit_runs']} |")
    lines += ['', '各组时间为三次计时中位数，上表再对种子取平均。预热与决策采集不计时。耗时差区间见 [完整统计](statistics/REPORT.md)。',
        '', '## 固定骨架的尺度敏感性','', '| 布局 | 距离 | 覆盖差（百分点） | 95% 区间 |','|---|---:|---:|---|']
    for r in secondary:
        lines.append(f"| {r['scene']} | {r['distance']:.2f} | {r['mean']:+.3f} | [{r['ci95_lower']:+.3f}, {r['ci95_upper']:+.3f}] |")
    lines += ['', '## 固定案例与解释','', '![seed 200 布局与骨架](layouts_seed200.png)', '',
        '示例种子 200 在运行前固定。图中的墙是各视角的投影范围；局部悬空屏障在俯视图中也投影为矩形，不能据此认为屏障从地面开始。', '',
        '覆盖评价基于中心线与障碍外独立点；吸引点沿用原规则，可能位于墙内。跨布局的评价点不同，各布局内部的方法比较保持配对。', '',
        '这些区间仅描述固定布局/参数下输入种子的变化，未做多重比较校正。区间含零表示平均收益证据不足，不表示等效；单个正区间也不支持普遍优越。原 M2 规则保持不变，这批种子不用于后续调参。', '',
        '## 复现与查看','', '```powershell',
        'python -m cg_tree.asymmetric_study --output ../run_outputs/asymmetric_repeat',
        'python scripts/verify_results.py --results ../run_outputs/asymmetric_repeat',
        'python -m cg_tree.viewer --results ../run_outputs/asymmetric_repeat --scene offset-walls --seed 200 --presentation',
        '```', '', '原始数据见 runs.csv、skeletons/；统计见 paired.csv、statistics/、sensitivity_summary.csv；协议与运行时源码保存在 protocol.json、source_snapshot/。','']
    (output/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output
    if (output/'protocol.json').exists():
        parser.error('Choose a new directory; protocol already exists.')
    (output/'skeletons').mkdir(parents=True,exist_ok=True)
    (output/'source_snapshot').mkdir(exist_ok=True)
    for source in Path(__file__).parent.glob('*.py'):
        shutil.copyfile(source,output/'source_snapshot'/source.name)
    predeclared=Path(__file__).resolve().parents[2]/'ASYMMETRIC_PROTOCOL.md'
    shutil.copyfile(predeclared,output/'PREDECLARED_PROTOCOL.md')
    protocol=experiment_protocol(SEEDS,LAYOUTS)
    protocol.update(study='predeclared asymmetric layouts, unchanged original M0/M1/M2',
        predeclared_sha256=hashlib.sha256(predeclared.read_bytes()).hexdigest(),
        bootstrap_seed=20261209,bootstrap_resamples=20000,secondary_coverage_distances=[.2,.4],
        multiple_comparison_adjustment=None,illustration_seed=200)
    (output/'protocol.json').write_text(json.dumps(protocol,indent=2)+'\n',encoding='utf-8')
    rows=[]
    for name in LAYOUTS:
        for seed in SEEDS:
            rows.extend(evaluate_pair(asymmetric_scene(name,seed),output/'skeletons'))
            if (seed+1)%10==0: print(f'{name}: seeds 200-{seed} complete',flush=True)
        write_csv(output/'runs.csv',[asdict(r) for r in rows])
    by_method,paired,paired_summary=summarize(rows)
    for name,data in [('summary',by_method),('paired',paired),('paired_summary',paired_summary)]:
        write_csv(output/f'{name}.csv',data)
    analyze(output)


if __name__=='__main__':
    main()
