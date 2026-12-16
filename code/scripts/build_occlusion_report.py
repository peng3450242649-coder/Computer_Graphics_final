"""Build the existing report with a source-derived occlusion analysis section."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT/'code/scripts/build_extended_report.py').read_text(encoding='utf-8-sig')
source = source.replace("deliverables/release_20261210_extended'", "deliverables/release_occlusion_20261216'")
source = source.replace('Constrained_Tree_Final_Report_20261210_extended.pdf', 'Constrained_Tree_Report_Occlusion_20261216.pdf')
source = source.replace('新布局与演示整合版 2026-12-10', '墙体遮挡补充版 2026-12-16')
source = source.replace('本版报告、16 页 PPT、讲稿和备用视频集中在 deliverables/release_20261210_extended/。', '本版报告与 17 页 PPT 的入口见 deliverables/release_occlusion_20261216/README.md。')
marker = "    page('12　结论、局限与复现索引', ["
insert = '''    review = ROOT / 'run_outputs/review_20261214'
    occlusion_rows = [['布局', '原覆盖差', '遮挡覆盖差', '遮挡 95% 区间']]
    selections = [('final_20261209', 'one-wall', '单墙'),
                  ('width_study_20261209', 'corridor-0.84', '净宽 0.84'),
                  ('width_study_20261209', 'corridor-0.60', '净宽 0.60'),
                  ('width_study_20261209', 'corridor-1.20', '净宽 1.20'),
                  ('asymmetric_20261210', 'offset-walls', '错位双墙'),
                  ('asymmetric_20261210', 'l-corner', 'L 形墙角'),
                  ('asymmetric_20261210', 'partial-screen', '悬空遮挡')]
    for folder, scene, label in selections:
        group = [r for r in read_csv(review/folder/'summary.csv') if r['scene']==scene]
        raw = next(r for r in group if r['metric']=='original')
        visible = next(r for r in group if r['metric']=='visible')
        occlusion_rows.append([label, number(raw,'mean_pp',signed=True), number(visible,'mean_pp',signed=True),
            f"[{number(visible,'ci95_lower',signed=True)}, {number(visible,'ci95_upper',signed=True)}]"])
    page('12　补充分析：墙体遮挡改变部分覆盖结论', [
        p('原指标只检查评价点到任意枝段的距离，不检查两者之间是否有墙。补充分析同时要求评价点到该枝段最近点的连线不接触墙；任意一条满足条件的枝段均可提供覆盖。两种指标使用同一批已保存的树与评价点，覆盖距离均为 0.30。'),
        t(occlusion_rows,[105,99,112,171]),
        p('表 9　各行 30 个配对种子，差值均为 M2−M1，单位为百分点。区间是遮挡指标的 95% 配对 bootstrap 区间。净宽 0.84 是原狭窄场景复测，不增加独立样本。'),
        p('净宽 0.60 的遮挡覆盖差为 +19.844 [9.989,30.003]，仍观察到正平均差；原狭窄净宽 0.84 为 -3.461 [-4.373,-2.529]。其他布局也展示了指标定义对方向和幅度的影响，不能据此称 M2 普遍更优。'),
        p('该分析在查看原结果后追加，未做多重比较校正，不能替代预先固定的主指标。它只检查每条枝段的最近点，没有搜索同一枝段上更远但可见的位置，因此是偏保守的近似。复算 900 组是重用既有存档，不是新增独立生长实验。'),
        p('来源：run_outputs/review_20261214/README.md、各实验目录 summary.csv 与 paired.csv。'),
    ])
'''
assert marker in source
source = source.replace(marker, insert + marker.replace('12　','13　'))
source = source.replace("p('扩展结论：M2+", "p('遮挡补充：评价点与枝段之间增加墙体遮挡检查后，净宽 0.60 仍有正平均差，原狭窄布局转为负差；该分析是事后探索，不能替代主指标。'),\n        p('扩展结论：M2+")
namespace = {'__file__': str(ROOT/'code/scripts/build_extended_report.py'), '__name__': 'occlusion_report'}
exec(compile(source, str(ROOT/'code/scripts/build_extended_report.py'), 'exec'), namespace)
namespace['build']()
