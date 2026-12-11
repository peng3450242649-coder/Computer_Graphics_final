"""Build the Chinese final report and shared presentation data from saved CSVs.

Run with a Python environment containing reportlab and Pillow; generation does
not import or rerun the tree algorithm.
"""
import csv
import json
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'deliverables/release_20261210_extended'
ASSETS = OUT / 'assets'
MAIN = ROOT / 'run_outputs/final_20261209'
WIDTH = ROOT / 'run_outputs/width_study_20261209'
PLUS = ROOT / 'run_outputs/m2plus_20261209'
ASYMMETRIC = ROOT / 'run_outputs/asymmetric_20261210'


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def number(row, key, digits=3, signed=False):
    return format(float(row[key]), f'+.{digits}f' if signed else f'.{digits}f')


def build():
    ASSETS.mkdir(parents=True, exist_ok=True)
    (OUT / 'build').mkdir(exist_ok=True)
    summaries = read_csv(MAIN / 'summary.csv')
    labels = {'open': '开阔', 'one-wall': '单墙', 'narrow': '狭窄'}
    main_rows = [['场景 / 方法', '覆盖率（%）\n均值 ± 标准差', '相交段总数', '相交率均值\n（%）', '时间均值\n（ms）']]
    for r in summaries:
        main_rows.append([f"{labels[r['scene']]} / {r['method']}", f"{number(r, 'mean_coverage_pct')} ± {number(r, 'sd_coverage_pct')}", r['total_intersecting_new_edges'], number(r, 'mean_intersection_rate_pct'), number(r, 'mean_generation_ms', 2)])
    def intervals(directory, names):
        rows = [['场景', 'M2 − M1\n（百分点）', '95% 配对区间', '改善 / 下降']]
        for r in read_csv(directory / 'statistics/paired_intervals.csv'):
            if r['metric'] == 'coverage_pp':
                rows.append([names.get(r['scene'], r['scene'].replace('corridor-', '净宽 ')), number(r, 'mean', signed=True), f"[{number(r, 'ci95_lower', signed=True)}, {number(r, 'ci95_upper', signed=True)}]", f"{r['positive_seeds']} / {r['negative_seeds']}"])
        return rows
    main_ci = intervals(MAIN, labels)
    width_ci = intervals(WIDTH, {})
    width_summary = {(r['scene'], r['method']): r for r in read_csv(WIDTH / 'summary.csv')}
    width_rows = [['净宽', 'M1 / M2 覆盖率（%）', '覆盖差（百分点）', '95% 配对区间']]
    for ci in width_ci[1:]:
        scene = 'corridor-' + ci[0].split()[-1]
        width_rows.append([scene[-4:], ' / '.join(number(width_summary[scene, m], 'mean_coverage_pct') for m in ['M1', 'M2']), ci[1], ci[2]])
    sensitivity = read_csv(MAIN / 'analysis/sensitivity.csv')
    sensitivity_rows = [['评价距离', '单墙差值（百分点）', '狭窄差值（百分点）']]
    for distance in [.2, .3, .4]:
        row = [f'{distance:.2f}']
        for scene in ['one-wall', 'narrow']:
            values = [float(r['coverage_delta_pp']) for r in sensitivity if r['scene'] == scene and float(r['distance']) == distance]
            row.append(f'{sum(values)/len(values):+.3f}')
        sensitivity_rows.append(row)
    performance_rows = [['场景', '优化前 M2（ms）', '优化后 M2（ms）', '均值时间比']]
    for r in read_csv(ROOT / 'run_outputs/development/performance_summary.csv'):
        performance_rows.append([labels[r['scene']], number(r, 'mean_before_ms', 2), number(r, 'mean_after_ms', 2), number(r, 'ratio_of_mean_times', 2) + '×'])
    cost_rows = [['场景', 'M1 时间（ms）', 'M2 时间（ms）', 'M2 / M1']]
    for scene in ['one-wall', 'narrow']:
        values = {r['method']: float(r['mean_generation_ms']) for r in summaries if r['scene'] == scene}
        cost_rows.append([labels[scene], f"{values['M1']:.2f}", f"{values['M2']:.2f}", f"{values['M2']/values['M1']:.1f}×"])
    plus_rows = [['场景', 'M2+ − M2（百分点）', '95% 配对区间', '时间差（ms）']]
    plus_intervals = read_csv(PLUS / 'paired_intervals.csv')
    for scene, label in [('one-wall','单墙'),('narrow','净宽 0.84'),('corridor-0.60','净宽 0.60')]:
        coverage = next(r for r in plus_intervals if r['scene']==scene and r['metric']=='coverage_pp')
        timing = next(r for r in plus_intervals if r['scene']==scene and r['metric']=='generation_ms')
        plus_rows.append([label,number(coverage,'mean',signed=True),
            f"[{number(coverage,'ci95_lower',signed=True)}, {number(coverage,'ci95_upper',signed=True)}]",
            number(timing,'mean',2,signed=True)])
    asymmetric_rows = [['布局', '覆盖差（百分点）', '95% 配对区间', '改善 / 下降', '耗时差（ms）']]
    asymmetric_intervals = read_csv(ASYMMETRIC / 'statistics/paired_intervals.csv')
    for scene,label in [('offset-walls','错位双墙'),('l-corner','L 形墙角'),('partial-screen','局部遮挡')]:
        coverage = next(r for r in asymmetric_intervals if r['scene']==scene and r['metric']=='coverage_pp')
        timing = next(r for r in asymmetric_intervals if r['scene']==scene and r['metric']=='generation_ms')
        asymmetric_rows.append([label,number(coverage,'mean',signed=True),
            f"[{number(coverage,'ci95_lower',signed=True)}, {number(coverage,'ci95_upper',signed=True)}]",
            f"{coverage['positive_seeds']} / {coverage['negative_seeds']}",number(timing,'mean',2,signed=True)])
    asset_sources = {
        'asymmetric_layouts.png': ASYMMETRIC / 'layouts_seed200.png',
        'tour.png': ROOT / 'deliverables/tour_20261210/video_review/stage6.png',
        'garden.png': ROOT / 'deliverables/foliage/narrow_seed42_leaves_round36.png',
        'tight_garden.png': ROOT / 'deliverables/foliage/corridor060_seed12_leaves_round32.png',
        'foliage.png': ROOT / 'deliverables/foliage/open_M2_natural.png',
        'cover_tree.png': ROOT / 'deliverables/foliage/narrow_M2.png',
        'positive.png': MAIN / 'analysis/narrow_seed2_coverage.png',
        'negative.png': MAIN / 'analysis/one-wall_seed5_coverage.png',
        'widths.png': WIDTH / 'width_comparison.png',
        'all_seeds.png': WIDTH / 'diagnostics/all_seeds_width060.png',
        'decision.png': ROOT / 'run_outputs/followup_20261209/screenshots/narrow_seed42_accepted_shown28.png',
    }
    for name, source in asset_sources.items():
        shutil.copyfile(source, ASSETS / name)
    data = dict(main_rows=main_rows, main_ci=main_ci, width_rows=width_rows, width_ci=width_ci, plus_rows=plus_rows, asymmetric_rows=asymmetric_rows,
                sensitivity_rows=sensitivity_rows, performance_rows=performance_rows, cost_rows=cost_rows,
                asset_sources={k: str(v.relative_to(ROOT)).replace('\\', '/') for k, v in asset_sources.items()})
    (OUT / 'build/report_data.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

    pages = []
    def page(title, blocks):
        pages.append((title, blocks))
    def p(text): return ('p', text)
    def t(rows, widths=None): return ('table', rows, widths)
    def im(name, height, caption): return ('image', name, height, caption)
    page('受限庭院中的程序化树木生成', [
        p('Constrained Procedural Tree Generation for Limited Garden Spaces'),
        p('计算机图形学期末项目 / 不对称布局与自动演示整合版 / 2026-12-10'),
        p('Zhang Peng · Liu Weihan · Xu Shiwen'),
        im('garden.png', 250, '图 1　同一输入与视角下的 M0、M1、M2。原狭窄场景，seed 42，最终轮次。'),
        p('摘要　我们实现三维空间殖民算法（SCA），将墙面表示为轴对齐包围盒，并比较直接生长、碰撞拒绝、碰撞后局部改向三种策略。原三场景各采用 30 个配对种子。M1 与 M2 的 180 组生成结果均未产生新增中心线与障碍物相交；M2 相对 M1 在单墙、狭窄场景的平均覆盖差为 +0.539、+0.281 个百分点，但 95% 配对 bootstrap 区间均包含零。'),
        p('新增预先固定的三档通道宽度实验中，净宽 0.60 的平均覆盖差为 +24.164 个百分点，区间为 [+14.103, +34.562]。事后诊断显示，直接拒绝在部分种子中提前停滞，局部改向能继续拓展。收益取决于布局、随机输入与评价距离，同时伴随额外计算成本。'),
        p('扩展检验固定错位双墙、L 形墙角和局部悬空遮挡，另加开阔对照，使用新种子 200–229 完成 360 组运行。三个新布局主距离下的覆盖差区间仍均含零，M1/M2 的 240 组新增中心线均零相交。保留原 M2，并以一分钟自动演示解释机制与限制。'),
        p('关键词　三维程序化建模；SCA；线段–AABB；局部改向；配对实验'),
    ])
    page('1　研究问题与生成方法', [
        p('Proposal 的核心问题是：在相同无碰撞约束下，有限的局部方向搜索能否比直接拒绝更充分地利用目标树冠空间？交付对象是可复现的三维树骨架及其对照实验。'),
        t([['方法', '原始提案无碰撞', '原始提案碰撞'], ['M0 基本 SCA', '追加枝段', '仍追加枝段'], ['M1 碰撞拒绝', '追加枝段', '拒绝该提案'], ['M2 局部改向', '追加枝段', '按固定顺序寻找首个可行方向']], [95, 135, 257]),
        p('共同生长流程：将活动吸引点分配给影响半径内最近的节点；对每个受影响节点求指向分配点的单位向量之和并归一化；沿该方向提出固定长度的新枝段。批次结束后，移除距已接受节点小于移除距离的吸引点。无新增枝段或到达最大轮数时终止。所有方法沿用相同的重复端点过滤。'),
        p('碰撞规则：检查完整闭线段与所有 AABB 的相交情况，边界接触也视为碰撞。不能仅检查端点；两端均在墙外的线段仍可能穿墙。M1/M2 只接受通过该规则的新增中心线。'),
        p('局部改向：围绕原始方向建立局部正交基，依次检查偏转角 15°、30°、45°、60°；每个角度检查 8 个方位，总计 32 个候选。候选步长仍为 0.22。接受首个无碰撞候选，随后进行重复端点过滤；全部被阻挡时拒绝。该规则不对未来覆盖率做优化，也不读取独立评价点。'),
        p('范围：计算模型以直线中心线表示枝段。庭院中的渐变粗细和程序化叶片属于显示层，不参与碰撞或覆盖计算；当前未模拟植物生理生长或力学。'),
    ])
    page('2　实验协议与指标', [
        t([['设置', '固定值 / 规则'], ['随机种子', '42，以及 0–28；每个场景 30 个配对种子'], ['输入', '600 个吸引点；共同初始主干 9 节点，z=0–1.76'], ['生长参数', '步长 0.22；影响半径 1.12；移除距离 0.38；最多 120 轮'], ['树冠体积', '椭球中心 (0, 0, 3.65)，半轴 (1.65, 1.30, 1.70)'], ['评价', '5,000 个独立评价点，位于树冠内且在障碍物外'], ['覆盖距离', '主分析 0.30；敏感性分析 0.20 / 0.40'], ['时间', '只测树构建；一次预热、三次测量取中位数']], [95, 392]),
        p('原主实验：开阔、单墙、双墙狭窄三场景，共 3 × 30 × 3 = 270 组。狭窄场景净宽 0.84，墙厚 0.15、高 4.5，沿 y 方向范围为 ±1.55。完整箱体坐标记录于 protocol.json。'),
        p('宽度实验：运行前固定净宽 0.60 / 0.84 / 1.20，只改变两侧墙的位置，保持其他参数与种子不变，共 270 组。0.84 的 90 组是原狭窄场景复测，不能作为新增独立种子。各宽度中，三种方法共享输入和评价点。'),
        p('覆盖率 = 距最近输出线段不超过固定距离的评价点数 / 5,000。计算包含初始主干，采用点到有限线段距离。吸引点与评价点独立生成；评价点只用于完成生长后的统计。'),
        p('相交率 = 与至少一个障碍物相交的新增枝段数 / 新增枝段总数，同时报告原始相交数。没有新增枝段时该比率无定义。本批实验均产生了新增枝段。'),
        p('统计：以种子为配对单位，计算 M2 − M1 的覆盖差和时间差。对 30 个差值进行 20,000 次 percentile bootstrap，PCG64 随机种子为 20261209，报告 95% 区间。区间描述当前场景下的种子变动，不包括布局与评价尺度的不确定性。'),
        p('环境：Conda cg_tree，Python 3.12.16，NumPy 2.3.5，Matplotlib 3.10.8，Polyscope 2.6.1。时间来自同一台机器，未包含显示、截图、指标计算或决策轨迹记录。'),
    ])
    page('3　原三场景：无碰撞约束有效，覆盖收益有限', [
        t(main_rows, [91, 139, 75, 91, 91]),
        p('表 1　各场景、方法均含 30 个种子。相交段总数为 30 次运行之和；相交率列为各次运行比率的均值，二者含义不同。时间为各次运行三次计时中位数的均值。'),
        t(main_ci, [90, 110, 177, 110]),
        p('表 2　M2 相对 M1 的覆盖差。开阔场景 30 个种子全部持平。单墙改善 19 个、下降 11 个；狭窄改善 14 个、下降 16 个。'),
        p('M1/M2 的 180 组结果中新增中心线均零相交。开阔场景的三种方法输出一致。相较之下，M0 在单墙和狭窄场景分别出现 437、1,140 条相交新增枝段，说明仅靠吸引点分布不能确保满足障碍约束。'),
        p('单墙和狭窄场景的覆盖差区间均包含零，当前证据不足以确认这些布局下稳定的平均覆盖收益。不能将“零相交”直接解释为“更高覆盖”，也不能仅凭均值略高宣布 M2 普遍优于 M1。'),
        p('来源：run_outputs/final_20261209/summary.csv 与 statistics/paired_intervals.csv。'),
    ])
    page('4　局部改善、局部损失与评价尺度', [
        im('positive.png', 158, '图 2　狭窄场景 seed 2：覆盖差 +3.36 个百分点。'),
        im('negative.png', 158, '图 3　单墙场景 seed 5：覆盖差 −5.04 个百分点。'),
        p('空间差异图保留 M2 新覆盖和 M1 独有覆盖的评价点。改向改变了后续节点分布与吸引点竞争；局部继续生长不保证整个树冠覆盖增加。两例用于解释空间变化，整体结论仍使用全部 30 个种子。'),
        t(sensitivity_rows, [95, 196, 196]),
        p('表 3　同一批树骨架在不同评价距离下的平均覆盖差。距离为 0.20 时两场景均转为负值；0.30 的正均值不能脱离评价尺度解释。改变评价距离没有重新生成树，也未用于选择生长方向。'),
    ])
    page('5　更窄通道揭示局部改向的适用条件', [
        t(width_rows, [52, 156, 118, 161]),
        p('表 4　每档宽度 30 个配对种子。净宽 0.60 改善 / 下降为 23 / 7，0.84 为 14 / 16，1.20 为 19 / 11；本批 M1/M2 的 180 组新增中心线均零相交。'),
        im('all_seeds.png', 218, '图 4　净宽 0.60 的完整 30 个种子分布，包含下降样本。'),
        p('在净宽 0.60 下观察到较大的正平均覆盖差，区间不含零；0.84 和 1.20 的区间均包含零。这支持“有限改向在部分更受限的布局中有价值”，不支持对任意庭院或所有种子的普遍保证。不同宽度的单独区间不能直接作为宽度间差异显著的检验。'),
        p('事后诊断：以查看结果后选定的 20% 覆盖阈值描述，M1 有 12/30 个种子低于该值，范围为 5.22%–16.66%。其中 9 个在终止状态仍有非零原始提案，且这些提案全部被墙阻挡。完整 90 个场景/种子终止提案检查保存在 diagnostics/terminal_proposals.csv。'),
        p('复测一致性：净宽 0.84 的 30 份存档、1,020 个数组与原 narrow 存档逐元素相同。它验证了场景扩展的基线一致性，不增加独立样本量。'),
    ])
    page('6　可解释的停滞案例与单次决策', [
        im('tight_garden.png', 194, '图 5　净宽 0.60、seed 12：M1 提前停止，M2 继续拓展。'),
        p('seed 12 是事后选出的最低 M1 覆盖案例：M1 覆盖率为 5.22%，12 轮后停止，只新增 19 条枝段，最高节点 z=3.020，剩余 539 个吸引点，最后 8 个非零原始提案全部碰撞。同一输入的 M2 覆盖率为 67.76%，新增 219 条枝段，32 轮后停止。该案例说明一种停滞机制，不代表平均效果。'),
        im('decision.png', 194, '图 6　原 narrow / seed 42 的第 1 个改向事件，显示前 28 个候选。'),
        p('第 6 轮、父节点 15：前 27 个候选均被阻挡，第 28 个候选（偏转 60°、方位 135°）首次可行，最终接受为节点 20。第 5 个事件则在第 8 轮的父节点 20 处全部候选被阻挡。界面还区分“几何可行”和“通过重复端点过滤后接受”。'),
        p('已核验 90 个主实验场景/种子的 24,542 次改向事件：3,269 次接受、21,271 次全部阻挡、2 次重复端点拒绝。所有候选用独立标量判交复核，诊断重放骨架与旧存档一致。'),
    ])
    page('7　计算成本、验证与展示', [
        t(cost_rows, [95, 133, 133, 126]),
        p('表 5　原 30 种子主实验中，M2 相对 M1 的时间成本。候选搜索带来额外开销，覆盖收益与时间成本需要同时解释。'),
        t(performance_rows, [85, 144, 144, 114]),
        p('表 6　单独的 10 种子优化实验：批量候选判交与 slab 计算降低 M2 自身开销，750 个输出数组与原实现完全一致。这是同一方法的实现优化；表 5 是不同方法的比较，不能混为一谈。两表属于不同计时批次。'),
        p('验证：保留原算法、碰撞、统计、重放测试，加入 M2+、叶片几何与平滑过渡验证后共 32 项测试通过。主实验和宽度实验各有 270 组指标重算核验，另有 240 组 M2+ 对照核验。开阔一致性、线段穿墙、边界接触、全部候选阻挡和重复端点拒绝均有检查。'),
        p('展示：原骨架分析视图保留，Garden view 可切换渐变粗细、简单地面与半透明墙面。半径从当前可见枝条的后代叶节点数计算；仅构建显示网格，不改变节点、拓扑或评价指标。交互界面支持共同轮次回放、覆盖差异层和局部决策检查。'),
        p('当前演示：60 秒自动导览依次展示开阔一致性、碰撞对比、成功与失败的改向、同步生长和停滞。交互入口为 start_guided_demo.cmd，备用视频为本版 media/guided_demo.mp4。视频为 1600 × 900、30 fps、1,800 帧，完整解码与 5,400 项完成节点数核验通过。历史逐轮与平滑视频继续保留。'),
        p('新增可选编码工具为 imageio-ffmpeg 0.8.2 提供的 FFmpeg，放在工作区 .build_deps；树生成与查看器仍使用原 Conda cg_tree 环境。'),
    ])
    page('8　M2+：吸引点距离评分未带来稳定收益', [
        p('研究假设：原 M2 接受首个无碰撞候选，而 M2+ 尝试选择更接近当前吸引点的可行端点。运行前固定规则：最小化候选端点到本轮分配给父节点的活动吸引点的平均欧氏距离，精确同分保留原顺序。候选仍为 32 个，步长、碰撞与重复端点过滤均不变。独立评价点不参与生成。'),
        p('实验于 12 月 9 日开始、12 月 10 日完成。使用此前未参与开发的新种子 100–129，开阔、单墙、净宽 0.84 与 0.60 四布局，两方法共 240 组。主距离 0.30，次级距离 0.20 / 0.40，20,000 次配对 bootstrap。以下差值均为 M2+ − M2。'),
        t(plus_rows,[85,130,172,100]),
        p('表 7　三种受限布局的平均覆盖差区间均包含零。改善 / 下降数量依次为 17 / 13、18 / 12、17 / 13；狭窄 0.84 虽有较多改善种子，少数较大下降仍使平均差为负。次级评价距离下同样没有稳定平均收益证据。区间未作多重比较校正，作为探索性结果报告。'),
        p('两种狭窄布局平均耗时增加约 11–12 ms，时间差区间分别为 [+5.12, +17.64]、[+4.61, +18.46] ms。总时间差同时包含评分开销和后续路径变化。开阔场景不执行评分，其微小时间差不作为评分开销的证据。'),
        p('核验：240 组结果均无新增中心线相交，其中 180 组含障碍。开阔场景 30 对数组完全一致，旧 90 个 M2 存档重放一致。46,910 次 M2+ 改向事件通过独立核验，5,628 次接受，41,282 次全部阻挡。'),
        p('决定：保留原 M2 为默认方法，M2+ 作为可复现研究变体。当前结果不足以确认稳定收益，也不等同于证明两者等效。不根据同一批验证种子继续调参。'),
        p('来源：M2PLUS_PROTOCOL.md；run_outputs/m2plus_20261209/paired_intervals.csv、sensitivity_summary.csv、verification.json。'),
    ])
    page('9　程序化叶片与庭院展示', [
        im('foliage.png',315,'图 7　开阔场景 seed 42，M2，自然密度。实际 OpenGL 渲染。'),
        p('叶片通过当前可见末梢几何生成，每片有 11 个顶点、12 个三角形，包含折叠叶面和叶柄。相同有向枝段得到相同装饰；开阔场景三方法的叶片顶点和颜色逐元素一致。初始种子主干没有叶片，不使用未来节点或评价点布叶。'),
        p('庭院模式支持 Sparse / Natural / Lush 三档密度、单树与三方法视角、自然木色和种植底座。关闭 Leaves 可查看枝条，关闭 Garden view 恢复原彩色骨架。靠墙叶片采用联合包围盒保守省略，避免明显视觉穿墙。'),
        p('装饰叶片与实体枝条不进入中心线指标。叶片数量、视觉茂密度不代表覆盖率提升。逐轮展示与平滑过渡均只读取存档，固定轮次的实验骨架仍是定量证据。'),
        p('显示优化将枝条和叶片构网批量化，同一拓扑下仅更新顶点。在固定位置采样中，三树整帧中位数从 99.43 降至 39.00 ms，单树从 44.09 降至 6.84 ms。该显示性能实验与算法生成时间分开，不承诺稳定帧率。优化前后网格一致，6 组增量/完整重建画面逐像素一致。Studio 柔影模式另以轮廓表示墙体。'),
    ])
    page('10　不对称布局：预先固定新场景与种子', [
        p('为了检验对称双墙之外的适用范围，在运行前固定三个不对称布局并加入开阔对照，使用此前未参与方法开发的种子 200–229。四布局 × 30 种子 × 三方法，共 360 组。原 M0/M1/M2、树冠、初始树干、600 个吸引点和所有生长参数均保持不变。'),
        im('asymmetric_layouts.png',285,'图 8　预先指定 seed 200，绿色为 M1、紫色为 M2。上排俯视，下排侧视。'),
        t([['布局', '闭 AABB：lower 到 upper'],
           ['错位双墙','(-0.45,-1.50,0) 到 (-0.30,0.65,4.50)\n(0.55,-0.65,0) 到 (0.70,1.50,4.50)'],
           ['L 形墙角','(0.42,-1.00,0) 到 (0.57,1.10,4.20)\n(-0.95,0.95,0) 到 (0.57,1.10,4.20)'],
           ['局部悬空遮挡','(-0.75,0.35,2.30) 到 (0.90,0.50,4.20)']], [88,399]),
        p('图中矩形是墙体投影，局部屏障从 z=2.30 开始。所有初始树干均在墙外。吸引点沿用原协议，可能位于墙内；每个场景独立生成 5,000 个障碍外评价点，同一场景三方法共享这些点，评价点不指导生长。跨布局的评价点不同，不把绝对覆盖率当作同点集比较。'),
        p('主距离 0.30，次级 0.20/0.40。预热后轮换方法顺序测三次，取中位数；按种子配对重采样 20,000 次。完整规则、坐标与源码快照见 ASYMMETRIC_PROTOCOL.md 和 run_outputs/asymmetric_20261210/。'),
    ])
    page('11　新布局仍未显示稳定的平均覆盖收益', [
        t(asymmetric_rows,[73,101,143,82,88]),
        p('表 8　各差值为 M2−M1。三个主覆盖差的 95% 区间均包含零，每个布局仍有 13–14 个下降样本。均值略正不足以确认稳定改善。开阔场景三方法在 30 个种子上的几何完全一致。'),
        p('碰撞约束：三个受限布局的 M0 分别产生 1,030、716、448 条新增相交段；全部 240 组 M1/M2 新增中心线为零相交。没有运行达到轮数上限。'),
        p('计算代价：M2 相对 M1 的平均生成时间增加 73.53、58.91、12.28 ms。对应 95% 配对区间分别为 [69.88,77.26]、[54.02,65.79]、[9.92,14.81] ms。这里比较同一批次的完整构建时间，包括搜索及后续生长变化。'),
        p('评价尺度：次级距离 0.40 下，错位双墙的覆盖差为 +0.485 [0.020,0.925] 个百分点；同布局在 0.20 下为 -0.533 [-1.109,0.039]。各布局和尺度区间未做多重比较校正，次级正结果不替代主距离的判断。'),
        p('验证：全部 360 组覆盖/碰撞重新计算并确定性重放，节点、父节点、批次及剩余点与存档一致。120 组输入与协议一致，评价点均在障碍外；三个预先指定的 seed 200 案例通过真实图形查看器渲染。'),
        p('解释：这批固定的新布局扩展了测试范围，仍不足以支持任意庭院中的普遍收益。它保留了“避障有效、覆盖收益取决于条件、改向增加成本”的结论。种子 200–229 已成为观察过的数据，不再作为后续调参的未见验证集。'),
        p('来源：run_outputs/asymmetric_20261210/summary.csv、statistics/paired_intervals.csv、sensitivity_summary.csv、verification.json、input_replay_verification.json。'),
    ])
    page('12　结论、局限与复现索引', [
        p('结论：直接线段约束能消除本实验中的新增中心线穿墙。局部改向在原单墙与狭窄布局的覆盖收益较小且不稳定，在净宽 0.60 的固定设置下显著缓解了一部分低覆盖停滞结果；这种改善伴随额外构建时间。项目回答的是何时值得采用改向，而不是预设改向一定优于拒绝。'),
        p('局限：测试包含对称双墙及三个不对称布局，仍仅覆盖轴对齐箱体、固定椭球树冠和有限参数组合。置信区间只刻画种子变动。首个可行策略不评估未来收益。指标衡量线段邻域覆盖，不等同于叶面积、真实树冠体积或视觉自然度。显示半径没有参与碰撞，零相交结论仅适用于中心线。'),
        p('扩展结论：M2+ 的吸引点距离评分未显示稳定平均收益；三个不对称布局的主覆盖差区间也均含零。保留原 M2 和完整负结果。下一项可独立研究的内容是带枝条半径的碰撞约束，需要先定义半径规则并使用新的种子。'),
        t([['内容', '工作区相对路径'], ['主实验 / 宽度实验', 'run_outputs/final_20261209\nrun_outputs/width_study_20261209'], ['协议与逐次数据', '各结果目录内 protocol.json、runs.csv、skeletons/'], ['统计 / 诊断', '各结果目录内 statistics/；宽度目录内 diagnostics/'], ['算法和运行说明', 'code/README.md、code/EXPERIMENT.md、code/DEMO.md'], ['检查与开发记录', 'run_outputs/followup_20261209/\nrun_outputs/presentation_20261209/\nEXPERIMENT_LOG.md、DEVELOPMENT_PLAN.md'], ['报告 / 幻灯片 / 视频', 'deliverables/；PDF 位于 output/pdf/']], [105, 382]),
        p('运行：激活 cg_tree 后进入 code。python -m cg_tree.demo_tour 启动一分钟导览；start_asymmetric_viewer.cmd 打开新布局。新实验位于 run_outputs/asymmetric_20261210，复现命令为 python -m cg_tree.asymmetric_study --output ../run_outputs/asymmetric_repeat。本版报告、16 页 PPT、讲稿和备用视频集中在 deliverables/release_20261210_extended/。'),
        p('来源与背景：本报告的目标和术语依据本地 CG_Final_Project_Proposal.pdf；实验结论来自本项目 CSV、NPZ 与核验日志。背景文献沿用 Proposal：A. Runions, B. Lane, P. Prusinkiewicz, Modeling Trees with a Space Colonization Algorithm, Eurographics Workshop on Natural Phenomena, 2007, pp. 63–70；Polyscope for Python, Curve Networks。报告未以外部文献替代本地实验结果。'),
    ])
    pdfmetrics.registerFont(TTFont('CJK', 'C:/Windows/Fonts/msyh.ttc', subfontIndex=0))
    pdfmetrics.registerFont(TTFont('CJKBold', 'C:/Windows/Fonts/msyhbd.ttc', subfontIndex=0))
    normal = ParagraphStyle('body', fontName='CJK', fontSize=10, leading=15.5, spaceAfter=10, wordWrap='CJK', textColor=colors.HexColor('#25372F'))
    title = ParagraphStyle('title', parent=normal, fontName='CJKBold', fontSize=19, leading=27, spaceAfter=20)
    caption = ParagraphStyle('caption', parent=normal, fontSize=8.5, leading=12, textColor=colors.HexColor('#52655B'), spaceAfter=12)
    cell = ParagraphStyle('cell', parent=normal, fontSize=9, leading=13, spaceAfter=0)
    headcell = ParagraphStyle('headcell', parent=cell, fontName='CJKBold', textColor=colors.white)
    def para(text, style): return Paragraph(escape(text).replace('\n', '<br/>'), style)
    flow = []
    markdown = ['<!-- Generated by code/scripts/build_extended_report.py from frozen experiment CSVs. -->']
    for i, (heading, blocks) in enumerate(pages):
        if i: flow.append(PageBreak())
        flow.append(para(heading, title))
        markdown.extend(['', '# ' + heading, ''])
        for block in blocks:
            kind = block[0]
            if kind == 'p':
                flow.append(para(block[1], normal))
                markdown.extend([block[1], ''])
            elif kind == 'table':
                rows, widths = block[1:]
                if widths is None: widths = [487 / len(rows[0])] * len(rows[0])
                table = Table([[para(v, headcell if j == 0 else cell) for v in row] for j, row in enumerate(rows)], colWidths=widths, repeatRows=1)
                table.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#214D3C')), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.HexColor('#F0F5F1'), colors.white]), ('VALIGN', (0,0), (-1,-1), 'TOP'), ('TOPPADDING', (0,0), (-1,-1), 7), ('BOTTOMPADDING', (0,0), (-1,-1), 7), ('LINEBELOW', (0,0), (-1,0), .5, colors.HexColor('#214D3C'))]))
                flow.extend([table, Spacer(1,12)])
                for j, row in enumerate(rows):
                    markdown.append('| ' + ' | '.join(v.replace('\n', '<br>') for v in row) + ' |')
                    if j == 0: markdown.append('|' + '|'.join(['---'] * len(row)) + '|')
                markdown.append('')
            elif kind == 'image':
                name, maxheight, cap = block[1:]
                w, h = PILImage.open(ASSETS / name).size
                scale = min(487/w, maxheight/h)
                flow.extend([Image(str(ASSETS / name), width=w*scale, height=h*scale), Spacer(1,5), para(cap, caption)])
                markdown.extend([f'![{cap}](assets/{name})', ''])
    (OUT / 'FINAL_REPORT.md').write_text('\n'.join(markdown), encoding='utf-8')
    destination = ROOT / 'output/pdf/Constrained_Tree_Final_Report_20261210_extended.pdf'
    destination.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=54, rightMargin=54, topMargin=44, bottomMargin=42, title='受限庭院中的程序化树木生成', author='Zhang Peng; Liu Weihan; Xu Shiwen')
    def footer(canvas, document):
        canvas.setFont('CJK', 8)
        canvas.setFillColor(colors.HexColor('#52655B'))
        canvas.drawString(54, 24, '计算机图形学期末项目 | 新布局与演示整合版 2026-12-10')
        canvas.drawRightString(A4[0]-54, 24, str(document.page))
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    print(json.dumps({'pdf': str(destination), 'planned_pages': len(pages)}, ensure_ascii=False))


if __name__ == '__main__':
    build()
