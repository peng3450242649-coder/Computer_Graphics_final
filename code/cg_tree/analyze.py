"""Generate coverage diagnostics and a reproducible results report."""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Line3DCollection
from .experiment import write_csv
from .metrics import covered_point_mask
from .output_paths import require_unused
from .plot_results import read_csv, BACKGROUND, INK, MUTED
from .saved_results import ResultSet, remaining_at_round
from .viewer import BOX_EDGES, GAIN_COLOR, LOSS_COLOR, METHOD_COLORS, crown_wireframe
from itertools import product

CASES = (('open',42),('one-wall',1),('one-wall',5),('narrow',2),('narrow',4))


def decorate_axis(axis, saved):
    axis.set(xlim=(-1.9,1.9),ylim=(-1.55,1.55),zlim=(0,5.5))
    axis.set_box_aspect((3.8,3.1,5.5),zoom=1.08)
    axis.set_proj_type('ortho')
    axis.view_init(elev=17,azim=-61)
    axis.set_axis_off()
    axis.set_facecolor(BACKGROUND)
    for lower,upper in saved.obstacles:
        corners = np.array(list(product(*zip(lower,upper))))
        axis.add_collection3d(Line3DCollection(corners[BOX_EDGES],colors='#a0a9af',linewidths=.7))
    nodes,edges = crown_wireframe(saved.crown_center,saved.crown_radii)
    axis.add_collection3d(Line3DCollection(nodes[edges],colors='#b9c7b2',linewidths=.5))


def coverage_figure(saved, scene, seed, masks, output):
    m1,m2 = masks
    gain,loss = m2 & ~m1,m1 & ~m2
    fig,axes = plt.subplots(1,3,figsize=(13,6.7),subplot_kw={'projection':'3d','computed_zorder':False})
    fig.patch.set_facecolor(BACKGROUND)
    fig.subplots_adjust(left=.02,right=.98,top=.81,bottom=.12,wspace=.02)
    fig.text(.04,.94,f'Where coverage changes | {scene} / seed {seed}',fontsize=20,weight='bold',color=INK)
    fig.text(.04,.885,f'M2 only: {gain.sum()} points    M1 only: {loss.sum()} points    Net: {(int(gain.sum())-int(loss.sum()))*100/len(m1):+.2f} percentage points',fontsize=11,color=MUTED)
    for i,axis in enumerate(axes):
        decorate_axis(axis,saved)
        if i<2:
            method=('M1','M2')[i]
            tree=saved.trees[method]
            axis.add_collection3d(Line3DCollection(tree.nodes[tree.edges],colors=METHOD_COLORS[i+1],linewidths=1.2,zorder=3))
            axis.set_title(f"{method}  |  {float(tree.stats['coverage']):.2%} coverage",fontsize=12,color=INK)
        else:
            axis.set_title('Same evaluation points / spatial difference',fontsize=11,color=INK)
        for mask,color in ((gain,GAIN_COLOR),(loss,LOSS_COLOR)):
            points=saved.evaluation_points[mask]
            axis.scatter(*points.T,color=color,s=3,alpha=.6,depthshade=False,zorder=2)
    handles=[Line2D([],[],marker='o',linestyle='',color=GAIN_COLOR,label='M2 only (gain)'),
             Line2D([],[],marker='o',linestyle='',color=LOSS_COLOR,label='M1 only (loss)')]
    fig.legend(handles=handles,loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,.035))
    fig.text(.04,.025,'Independent evaluation points; shared view and scale. Crown wireframe shows the target volume.',fontsize=9,color=MUTED)
    fig.savefig(output/f'{scene}_seed{seed}_coverage.png',dpi=160,facecolor=BACKGROUND)
    plt.close(fig)


def trace_figure(saved,scene,seed,output,removal_distance):
    fig,axes=plt.subplots(1,3,figsize=(12,4.3))
    fig.patch.set_facecolor(BACKGROUND)
    fig.subplots_adjust(left=.075,right=.98,top=.74,bottom=.18,wspace=.33)
    fig.text(.045,.91,f'Growth trace | {scene} / seed {seed}',fontsize=20,weight='bold',color=INK)
    for method,color in zip(('M1','M2'),METHOD_COLORS[1:]):
        tree=saved.trees[method]
        rounds=np.arange(len(tree.batches)+1)
        axes[0].plot(rounds,np.r_[0,np.cumsum(tree.batches)],color=color,label=method)
        remaining=[len(remaining_at_round(saved,tree,int(r),removal_distance)) for r in rounds]
        axes[1].plot(rounds,remaining,color=color)
        # Blocked candidates were recorded in the untimed warmup.
        with np.load(output.parent/'skeletons'/f'{scene}_seed{seed}.npz') as data:
            key=f'{method}_blocked_per_round'
            if key in data:
                axes[2].plot(rounds[1:],data[key],color=color)
    for axis,title in zip(axes,('Accepted new branches','Active attraction points','Blocked original proposals / round')):
        axis.set_title(title,fontsize=10,color=INK)
        axis.set_xlabel('Growth round',color=MUTED)
        axis.set_facecolor(BACKGROUND)
        axis.grid(alpha=.2)
        axis.spines[['top','right']].set_visible(False)
    axes[0].legend(frameon=False)
    fig.savefig(output/f'{scene}_seed{seed}_trace.png',dpi=160,facecolor=BACKGROUND)
    plt.close(fig)


def analyze(results, sensitivity=False):
    output=results.directory/'analysis'
    output.mkdir(parents=True,exist_ok=True)
    case_rows=[]
    for scene,seed in CASES:
        if (scene,seed) not in results.saved:
            continue
        saved=results.saved[scene,seed]
        masks=tuple(covered_point_mask(saved.evaluation_points,saved.trees[m].nodes,
                    saved.trees[m].edges,results.coverage_distance) for m in ('M1','M2'))
        m1,m2=masks
        gain,loss=m2 & ~m1,m1 & ~m2
        inside=np.zeros(len(saved.attraction_points),dtype=bool)
        for lower,upper in saved.obstacles:
            inside |= np.all((saved.attraction_points>=lower)&(saved.attraction_points<=upper),axis=1)
        lower_half=saved.evaluation_points[:,2]<saved.crown_center[2]
        row={'scene':scene,'seed':seed,'M2_only_points':int(gain.sum()),'M1_only_points':int(loss.sum()),
             'both_points':int((m1&m2).sum()),'neither_points':int((~m1&~m2).sum()),
             'net_coverage_pp':(int(gain.sum())-int(loss.sum()))*100/len(m1),
             'lower_half_net_points':int((gain&lower_half).sum())-int((loss&lower_half).sum()),
             'upper_half_net_points':int((gain&~lower_half).sum())-int((loss&~lower_half).sum()),
             'attraction_points_inside_walls':int(inside.sum())}
        for m in ('M1','M2'):
            tree=saved.trees[m]
            row[f'{m}_remaining_inside_walls']=int(inside[tree.remaining].sum())
            row[f'{m}_remaining_outside_walls']=len(tree.remaining)-row[f'{m}_remaining_inside_walls']
            row[f'{m}_blocked_proposals']=int(tree.stats['blocked_proposals'])
            row[f'{m}_redirected_proposals']=int(tree.stats['redirected_proposals'])
        case_rows.append(row)
        coverage_figure(saved,scene,seed,masks,output)
        trace_figure(saved,scene,seed,output,results.removal_distance)
    if case_rows:
        write_csv(output/'cases.csv',case_rows)
    sensitivity_rows=[]
    if sensitivity:
        for (scene,seed),saved in results.saved.items():
            for distance in (.20,.30,.40):
                counts=[int(covered_point_mask(saved.evaluation_points,saved.trees[m].nodes,
                        saved.trees[m].edges,distance).sum()) for m in ('M1','M2')]
                sensitivity_rows.append({'scene':scene,'seed':seed,'distance':distance,
                    'M1_coverage_pct':counts[0]*100/len(saved.evaluation_points),
                    'M2_coverage_pct':counts[1]*100/len(saved.evaluation_points),
                    'coverage_delta_pp':(counts[1]-counts[0])*100/len(saved.evaluation_points)})
        write_csv(output/'sensitivity.csv',sensitivity_rows)
        aggregated=[]
        for scene in results.scenes:
            for distance in (.20,.30,.40):
                values=[r['coverage_delta_pp'] for r in sensitivity_rows if r['scene']==scene and r['distance']==distance]
                aggregated.append({'scene':scene,'distance':distance,'seeds':len(values),
                                   'mean_coverage_delta_pp':float(np.mean(values)),
                                   'improved_seeds':sum(v>0 for v in values),'worse_seeds':sum(v<0 for v in values)})
        write_csv(output/'sensitivity_summary.csv',aggregated)
        fig,axis=plt.subplots(figsize=(7,4))
        for scene in results.scenes:
            rows=[r for r in aggregated if r['scene']==scene]
            axis.plot([r['distance'] for r in rows],[r['mean_coverage_delta_pp'] for r in rows],marker='o',label=scene)
        axis.axhline(0,color='gray',linewidth=.8)
        axis.set(xlabel='Evaluation distance',ylabel='Mean M2 - M1 coverage (pp)',title='Sensitivity to coverage distance',xticks=[.2,.3,.4])
        axis.legend(); fig.tight_layout()
        fig.savefig(output/'sensitivity.png',dpi=160); plt.close(fig)
    write_report(results,case_rows,sensitivity_rows,output)
    print(f'Analysis saved to {output}',flush=True)


def write_report(results,cases,sensitivity,output):
    summary=read_csv(results.directory/'summary.csv')
    paired=read_csv(results.directory/'paired_summary.csv')
    rows=read_csv(results.directory/'runs.csv')
    methods={(r['scene'],r['method']):r for r in summary}
    n=len(rows)
    constrained=[r for r in rows if r['method'] in ('M1','M2')]
    terminations=Counter(r['termination'] for r in rows)
    lines=['# 实验结果与案例分析','',f'数据目录：`{results.directory.name}`。共 {n} 组输出，场景内使用相同种子、初始树、吸引点与独立评估点。',
           '',f"Python {results.protocol['python']}，NumPy {results.protocol['numpy']}；每组预热 1 次、正式计时 3 次，取中位数。诊断轨迹在不计时的预热中采集。",
           '', '## 总体结果','', '| 场景 | M1 覆盖率 | M2 覆盖率 | 平均覆盖差（百分点） | 改善 / 持平 / 下降 | M1 / M2 耗时（ms） |',
           '|---|---:|---:|---:|---|---:|']
    for r in paired:
        scene=r['scene']; a,b=methods[scene,'M1'],methods[scene,'M2']
        lines.append(f"| {scene} | {float(a['mean_coverage_pct']):.3f}% | {float(b['mean_coverage_pct']):.3f}% | {float(r['mean_coverage_delta_pp']):+.3f} | {r['coverage_improved_seeds']} / {r['coverage_equal_seeds']} / {r['coverage_worse_seeds']} | {float(a['mean_generation_ms']):.2f} / {float(b['mean_generation_ms']):.2f} |")
    lines += ['',f"M1、M2 共 {len(constrained)} 组，累计相交枝段 {sum(int(r['intersecting_new_edges']) for r in constrained)} 条。终止状态：{dict(terminations)}。",
              '', '### 三种方法的完整统计','',
              '| 场景 | 方法 | 覆盖率均值 ± 标准差 | 相交枝段总数 | 平均相交率 | 平均耗时（ms） |',
              '|---|---|---:|---:|---:|---:|']
    for r in summary:
        lines.append(f"| {r['scene']} | {r['method']} | {float(r['mean_coverage_pct']):.3f}% ± {float(r['sd_coverage_pct']):.3f}% | {r['total_intersecting_new_edges']} | {float(r['mean_intersection_rate_pct']):.3f}% | {float(r['mean_generation_ms']):.2f} |")
    lines += ['', '标准差描述同场景不同种子的覆盖分散程度；相交率先按每组新增枝段计算，再对种子取平均。M0 未施加避障约束，其覆盖率不能脱离碰撞数单独作为合格方案比较。',
              '', '![配对覆盖与耗时差](../paired_comparison.png)', '', '![同视角骨架](../skeletons_seed42.png)',
              '', '## 覆盖收益和损失发生在哪里','',
              '以下案例在扩展实验之前，依据原始 10 个种子的改善/下降幅度固定选取；它们用于解释空间差异，不代表全部种子。绿色点仅被 M2 覆盖，粉色点仅被 M1 覆盖。',
              '', '| 场景 / 种子 | M2 新增覆盖点 | M1 独有覆盖点 | 净变化（百分点） | 下半冠 / 上半冠净点数 |', '|---|---:|---:|---:|---|']
    for r in cases:
        lines.append(f"| {r['scene']} / {r['seed']} | {r['M2_only_points']} | {r['M1_only_points']} | {r['net_coverage_pp']:+.2f} | {r['lower_half_net_points']:+d} / {r['upper_half_net_points']:+d} |")
    for r in cases:
        scene,seed=r['scene'],r['seed']
        lines += ['', f'### {scene} / seed {seed}', '',f'![覆盖差异]({scene}_seed{seed}_coverage.png)',
                  '',f'![生长轨迹]({scene}_seed{seed}_trace.png)', '',
                  f"M2 有 {r['M2_redirected_proposals']} 条成功改向枝段，触发 {r['M2_blocked_proposals']} 次原方向碰撞；M1 触发 {r['M1_blocked_proposals']} 次。初始墙内吸引点 {r['attraction_points_inside_walls']} 个。最终 M1 剩余墙内/墙外点 {r['M1_remaining_inside_walls']}/{r['M1_remaining_outside_walls']}，M2 为 {r['M2_remaining_inside_walls']}/{r['M2_remaining_outside_walls']}。",
                  '',f"覆盖新增 {r['M2_only_points']} 点，同时损失 {r['M1_only_points']} 点。" +
                  ('此案例覆盖区域完全相同。' if r['M2_only_points']==r['M1_only_points']==0 else
                   '此案例同时出现覆盖收益与损失，涉及覆盖区域的重新分配。')]
        if r['M2_only_points'] or r['M1_only_points']:
            lines += ['', f"以目标椭球中心高度为界，下半冠净变化 {r['lower_half_net_points']:+d} 点，上半冠 {r['upper_half_net_points']:+d} 点。"]
            remaining1 = r['M1_remaining_inside_walls'] + r['M1_remaining_outside_walls']
            remaining2 = r['M2_remaining_inside_walls'] + r['M2_remaining_outside_walls']
            if remaining2 < remaining1 and r['net_coverage_pp'] < 0:
                lines += ['', 'M2 最终剩余吸引点更少，独立评估覆盖率却更低。这说明吸引点退休数量不能替代空间覆盖指标。']
    lines += ['', '## 解释边界与结论','',
              '- 改向保持了本组实验的零碰撞约束，但覆盖收益由新增覆盖与损失覆盖共同决定。应同时报告平均变化与逐种子分布。',
              '- 轨迹显示实际接受枝段、剩余吸引点和碰撞尝试随轮次的变化；墙内点计数仅描述输入与残留分布，不能单凭计数断言它们造成了多少额外耗时。',
              '- 当前比较能观察到分支与覆盖区域变化，但没有执行候选排序的因果消融，尚不能把下降归因于“第一个可行方向”规则本身。',
              '- 评估点始终独立于吸引点，且从未用于指导生长。主评价距离保持 0.30；新增种子与参数范围事先固定。',
              '- 时间结果限于本机本次测量。不同代码版本的加速收益使用单独交替计时的基线比较，不混用两台机器的耗时。']
    if sensitivity:
        lines += ['', '## 评价距离敏感性','', '![评价距离敏感性](sensitivity.png)', '',
                  '| 场景 | 距离 | 平均覆盖差（百分点） | 改善 / 下降种子 |','|---|---:|---:|---|']
        for r in read_csv(output/'sensitivity_summary.csv'):
            lines.append(f"| {r['scene']} | {float(r['distance']):.2f} | {float(r['mean_coverage_delta_pp']):+.3f} | {r['improved_seeds']} / {r['worse_seeds']} |")
        lines += ['', '使用相同骨架与评估点，仅改变统计覆盖距离；这不是对生长参数的调优。']
        for scene in results.scenes:
            means=[float(r['mean_coverage_delta_pp']) for r in read_csv(output/'sensitivity_summary.csv') if r['scene']==scene]
            if min(means)<0<max(means):
                lines += ['',f'**{scene} 的平均覆盖差在所测评价距离范围内改变了符号。** 主尺度下的正平均收益不适用于所有尺度，需要与敏感性结果一起解读。']
    lines += ['', '## 复现与文件索引','',
              '- `../protocol.json`：环境、参数、种子与源码 SHA-256。',
              '- `../runs.csv`、`../summary.csv`、`../paired.csv`：完整数值结果。',
              '- `cases.csv`：案例的覆盖集合、上下半冠与剩余吸引点统计。',
              '- `../skeletons/`：几何、共享输入与不计时采集的回放轨迹。',
              '- `sensitivity.csv`、`sensitivity_summary.csv`：启用敏感性分析时生成。','']
    (output/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=Path('results'))
    parser.add_argument('--sensitivity',action='store_true')
    args=parser.parse_args()
    require_unused(parser, args.results / 'analysis')
    analyze(ResultSet(args.results),args.sensitivity)


if __name__=='__main__':
    main()
