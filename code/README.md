# 受限庭院空间的程序化树木生成

比较三维 Space Colonization 的三种策略：M0 基础生长、M1 碰撞拒绝、M2 局部改向。通过开阔、单墙、双墙狭窄三种场景，研究避障约束下的树冠覆盖率与计算代价。

## 当前版本

2026-12-14 更新了演示入口、实验目录保护、遮挡敏感性分析和 M2 缓存。[数值结果、截图与复现命令](../run_outputs/review_20261214/README.md)包含 39 项测试和完整主实验复跑记录。

- 单场景和主实验省略 `--output` 后写入当前目录下带时间戳的 `runs/` 子目录。终端会打印实际路径。指定目录只接受新目录或空目录，已有分析、图表和统计文件受保护。复跑示例命令时请更换目录并同步更新 `--results`。
- 在 code 目录运行 `python -m cg_tree.occlusion --results ../run_outputs/final_20261209`，输出每个种子的原始与无遮挡覆盖、配对区间和报告。输入需同时包含 M0/M1/M2。
- M2 的单次生长缓存默认启用。Python 调用可传 `grow(..., cache_m2=False)` 关闭。运行 `python -m cg_tree.benchmark_cache` 核对结果和计时。


最新 S（2026-12-11 完成）：[13 页报告、16 页 PPT、讲稿与一分钟视频](../deliverables/release_20261210_extended/README.md) 已整合新布局结果；建议讲解 9 分钟加 60 秒演示。完整源数据与历史材料保留。

Q–R：完成 [不对称布局 360 组实验](../run_outputs/asymmetric_20261210/REPORT.md)，新增 [60 秒自动演示](../deliverables/tour_20261210/README.md)。双击根目录 `start_guided_demo.cmd` 自动播放，`start_asymmetric_viewer.cmd` 查看新布局。三个新布局主覆盖差区间均包含零，M1/M2 的 240 组新增中心线均零相交。原算法和历史材料保持不变。

最新 O–P：枝条/叶片批量构网、同轮增量更新、可切换的 Studio 柔影模式。`--studio` 显示叶面材质、底座柔影和墙体轮廓；普通模式保留半透明墙。性能与验证见 [本轮记录](../deliverables/rendering_20261210/README.md)。

2026-12-10 整合版新增平滑生长、三种相机预设、单树旋转和 H 键隐藏面板。双击工作区 `start_clean_demo.cmd` 查看纯净单树，按空格播放；原入口继续有效。[新版报告、PPT、讲稿与视频](../deliverables/release_20261210/README.md) 已整合 M2+ 和叶片。当时 32 项测试通过，实验算法和存档指标保持不变。

- 2026-12-10：庭院展示新增程序化叶片、自然木色、种植底座与单树视角；支持三档叶片密度和逐轮回放。双击根目录 `start_foliage_viewer.cmd` 查看单树，`start_presentation_viewer.cmd` 查看三方法对照。见 [叶片展示说明与图片](../deliverables/FOLIAGE_SHOWCASE.md)。
- 2026-12-10：独立研究变体 M2+ 已完成；240 组新种子实验尚未证明稳定覆盖收益，默认三方法保持不变。见 [补充报告](../deliverables/M2PLUS_SUPPLEMENT.md)。

- 实验支持任意不重复的非负种子列表；所有方法共享输入及独立评估点。
- Polyscope 查看器支持场景/种子切换、逐轮回放、树冠与吸引点图层、改向枝段高亮、M1/M2 覆盖差异。
- 几何与界面指标读取同一个结果目录，PNG 可带标签导出，支持中文 Windows 路径。
- 候选方向批量判交保持原有候选顺序与首次可行规则。
- 诊断轨迹在不计时的预热阶段记录，正式耗时仍只计 `grow()`。

本工作区的新结果在 [`../run_outputs/final_20261209`](../run_outputs/final_20261209/)，分析报告在 [`analysis/REPORT.md`](../run_outputs/final_20261209/analysis/REPORT.md)。根目录的 `start_viewer.cmd` 打开这批数据。

后续实验已完成配对置信区间和三档通道宽度比较，见 [实验记录](../EXPERIMENT_LOG.md)、[主实验配对区间](../run_outputs/final_20261209/statistics/REPORT.md)、[宽度实验](../run_outputs/width_study_20261209/REPORT.md)。根目录 `start_width_viewer.cmd` 可打开宽度实验。

仓库原有 `results/` 和 `runs_seed42_repro/` 保留为历史参考，不会自动被新结果覆盖。原始提交为 `7ef0364`；新实验的 `protocol.json` 保存实际源码 SHA-256、环境及参数。

## 环境与五条常用命令

在本目录打开 Anaconda PowerShell Prompt。已有 `cg_tree` 环境时只需激活；首次使用可按环境文件创建：

```powershell
conda env create -f environment.yml
conda activate cg_tree
```

之后执行：

```powershell
# 1. 验证算法、覆盖统计、回放轨迹及批量判交
python -m unittest discover -s tests -v

# 2. 单场景生成（JSON + NPZ；不包含完整实验的独立评估数据）
python -m cg_tree --scene narrow --method all --seed 42 --output runs_smoke

# 3. 完整对照实验：30 个预定种子，共 270 组输出
python -m cg_tree.experiment --seeds 42 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 --output runs_final

# 4. 图表与案例报告；敏感性分析重用相同骨架与评估点
python -m cg_tree.plot_results --results runs_final
python -m cg_tree.analyze --results runs_final --sensitivity

# 5. 交互查看相同实验数据
python -m cg_tree.viewer --results runs_final --scene narrow --seed 42
```

省略 `--seeds` 会使用原始 10 个种子。快速检查可用 `--seeds 42 1 5 2 4`。查看器需要完整实验目录中的 `runs.csv`、`protocol.json` 和 `skeletons/`，不能直接读取单场景命令的输出目录。

Windows 入口支持环境变量 `CG_TREE_PYTHON` 指定解释器，随后依次尝试 code/.venv、已激活的 Conda 环境、名为 cg_tree 的 Conda 环境和系统 Python。

## 查看器操作

| 操作 | 行为 |
|---|---|
| Scene / Seed | 切换已有存档，保留共同视角、位置和尺度 |
| Play / Pause / 空格 | 播放或暂停；庭院默认平滑过渡，已结束的方法停留在最终帧 |
| Smooth growth | 切换平滑显示与准确整数轮次回放 |
| Camera | 斜视、正面、俯视预设 |
| Rotate single tree | 单树自动旋转，All 时自动选择 M2 |
| Hide panel / H | 隐藏或恢复面板，并重新取景 |
| Start / Final / Round | 查看初始树、最终树或指定轮次 |
| Rounds/s | 设置播放速度 |
| Target crown | 显示共同目标椭球的三个截面线框 |
| Attraction points | 显示所有初始吸引点 |
| Remaining points | 显示当前轮次尚未退休的吸引点 |
| Redirected branches | 金色标记成功接受的改向枝段；橙色仍用于碰撞 |
| Coverage difference | 跳到最终帧，显示 M2 独有覆盖点（青绿）与 M1 独有覆盖点（粉色） |
| Check wall occlusion | 启用 Coverage difference 后可见，切换无遮挡覆盖差和 M1/M2 覆盖率，原始统计表保持不变 |
| Reset view | 恢复共同正交视角 |
| Export PNG / Include labels | 导出当前视角，可选择包含控制栏和指标 |
| Inspect M2 decision | 从存档输入重放 M2，进入单次碰撞与候选选择视图 |

界面明确区分当前轮次的枝段数与 **FINAL METRICS**。覆盖率、生成时间和最终相交数来自完整实验，不会冒充当前回放帧的指标。

截图保存在所选结果目录的 `screenshots/` 中，文件名包含场景、种子和轮次；重复导出自动追加编号。原始历史存档没有改向追踪时，界面会说明这一点；其生长回放和剩余点仍可使用。

在决策视图中，Outcome filter 可选择成功接受、全部阻挡、重复拒绝；Event in filter 切换事件，Candidates shown 滑块按原始顺序逐步显示候选。红色表示阻挡，绿色表示几何可行，金色表示首个可行候选；只有 outcome 为 accepted 时才新增枝段。Back to comparison 返回共同视角。局部墙面为显示裁切，判交使用完整墙体；决策重放不修改正式计时数据。

## 后续实验命令

```powershell
# 在已有结果上计算配对区间，不重新生成树木
python -m cg_tree.paired_statistics --results runs_final

# 固定三档净宽 0.60 / 0.84 / 1.20、30 个种子的独立对照
python -m cg_tree.width_study --output runs_width
python -m cg_tree.diagnose_widths --results runs_width
python scripts/verify_results.py --results runs_width
python -m cg_tree.viewer --results runs_width --scene corridor-0.60 --seed 12

# 保存并校验真实的候选决策（零起始事件索引保存在 JSON）
python -m cg_tree.decisions --results runs_final --scene narrow --seed 42 --output decision_records
```

宽度实验保留原主实验设置；0.84 与原 narrow 布局完全相同。诊断中的低覆盖阈值和示例是查看结果后用于解释的描述性选择，完整种子分布始终保留。

## 结果文件

| 文件 | 内容 |
|---|---|
| `runs.csv` | 每个场景、种子和方法的原始指标及三次计时 |
| `summary.csv` | 各场景、各方法的均值、覆盖标准差和相交数 |
| `paired.csv` / `paired_summary.csv` | 逐种子 M2 − M1 差异与场景汇总 |
| `protocol.json` | 种子、参数、评价尺度、环境、源码哈希 |
| `skeletons/*.npz` | 共同输入、独立评估点、三种骨架及回放数据 |
| `skeletons_seed42.png` | 同视角九宫格骨架 |
| `paired_comparison.png` | 全部种子的覆盖与耗时配对差 |
| `analysis/REPORT.md` | 总体统计、改善/下降案例、解释边界与敏感性分析 |
| `analysis/*_coverage.png` | 覆盖区域收益与损失 |
| `analysis/*_trace.png` | 接受枝段、活跃吸引点及阻挡次数随轮次变化 |

NPZ 中 `nodes` 是节点坐标，`parents` 是父节点索引，`edges` 是父子索引对。`batches` 给出每轮接受枝段数；`retired_round` 的 `-1` 表示最终仍活跃，`0` 表示被初始种子树退休；`redirected_nodes` 存储成功改向枝段的子节点索引；`blocked_per_round` 记录每轮原方向碰撞次数。

## 实验解释

主评价距离固定为 0.30。覆盖点必须位于目标树冠且在障碍外，并在任意输出有限线段（含种子树）的该距离内。相交率按新增枝段统计，整条线段接触障碍边界也算碰撞。

M2 的局部绕障会改变后续分支和吸引点分配，覆盖改善与损失可能同时出现。应报告所有配对种子，包括下降案例；不把局部无碰撞当作全局覆盖最优的保证。

详见 [实验协议](EXPERIMENT.md) 与 [演示说明](DEMO.md)。

## 庭院展示和最终材料

M2+ 的独立实验入口：`python -m cg_tree.m2plus_study --output ../run_outputs/m2plus_repeat`。生成器也接受 `grow(..., method='M2+')`；它只改变碰撞后可行候选的选择，其他行为沿用 M2。评分定义和运行前固定的种子见 [协议](../M2PLUS_PROTOCOL.md)。本扩展结果目录只含 M2/M2+，用其 `REPORT.md` 与同视角案例图查看，原交互查看器仍使用三方法目录。

查看器新增 `--presentation` 与 **Garden view** 开关，支持当前轮次的粗细渐变、地面和半透明墙面；显示半径不参与中心线碰撞或覆盖计算。

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene narrow --seed 42 --presentation
```

工作区 [交付索引](../deliverables/README.md) 包含 9 页 PDF 报告、Markdown 源文、11 页可编辑 PPTX、讲稿、两段 MP4。视频由 `cg_tree.export_video` 直接读取存档生成，使用可选 FFmpeg 编码器，安装与复现命令见 [DEMO.md](DEMO.md)。报告构建脚本为 `scripts/build_report.py`，PPT 构建脚本为 `scripts/build_presentation.mjs`，文档工具与树生成环境分开。
