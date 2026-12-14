# 演示与方法说明

## 跨电脑启动与遮挡图层

双击根目录 `start_guided_demo.cmd` 启动导览，`start_viewer.cmd` 打开自由查看。自定义解释器可设置 `CG_TREE_PYTHON`。演示重放仅允许节点坐标绝对误差不超过 1e-12，父索引、批次和剩余点仍逐项核对。正式决策导出的严格校验保持不变。

在自由查看中选择 narrow / 42，打开 **Coverage difference**，再切换 **Check wall occlusion**。观察绿色和粉色点以及 Overlay 行。上方表格始终显示原指标。隐藏墙体显示不影响判交。运行 `python scripts/verify_demo_tour.py` 可验证各段导览并在新目录生成截图。


## 一分钟自动演示与新布局（2026-12-10）

双击根目录 [start_guided_demo.cmd](../start_guided_demo.cmd)，自动串联开阔一致性、碰撞对比、成功/失败改向、平滑生长和停滞案例。空格暂停/继续，Previous/Next 切章节，Replay 重播，Explore freely 返回原查看器。完整时间表、真实截图和 [60 秒备用视频](../deliverables/tour_20261210/guided_demo.mp4) 见 [说明](../deliverables/tour_20261210/README.md)。

新实验使用 200–229 共 30 个种子，固定错位双墙、L 形墙角、局部悬空遮挡与开阔对照，共 360 组。三个受限布局主评价区间均含零；讲解时需保留条件性收益和时间代价。通过 [新布局入口](../start_asymmetric_viewer.cmd) 查看，统计见 [报告](../run_outputs/asymmetric_20261210/REPORT.md)。

## 平滑演示与新材料（2026-12-10）

最新性能和柔影效果见 [本轮图集](../deliverables/rendering_20261210/README.md)。纯净单树入口默认使用 Studio shading；H 恢复面板后可关闭。Studio 使用底座柔影、叶面材质与墙体轮廓，普通模式保留半透明墙。视频导出新增 `--studio --focus M2`，示例与核验见图集。

最新 [13 页报告、16 页 PPT 和讲稿](../deliverables/release_20261210_extended/README.md) 已整合 M2+、叶片、不对称布局和一分钟演示。第 15 页切换到同目录 `media/guided_demo.mp4`，视频结束返回第 16 页；讲解与视频预算共约十分钟。双击根目录 `start_clean_demo.cmd` 打开无面板的单棵 M2；**H** 恢复或隐藏面板，**空格** 播放或暂停，到终点后按空格从头播放。

- Camera 选择 Oblique / Front / Top；Rotate single tree 旋转单树，开启时若为 All 会自动切到 M2。
- Garden view 默认启用 Smooth growth，默认每秒 3 轮。新枝渐长、叶片渐展；取消勾选恢复离散回放。Round 滑块定位到准确存档轮次。
- 当前枝段数按已完成整数轮次计算，FINAL 始终是最终存档指标。插值不重新运行算法，不参与定量评价。
- 窗口缩小时重新取景；面板占比较大时按 H 展示完整树木。关闭 Garden view 恢复分析骨架。
- CLI 支持 `--camera Front`、`--hide-panel`、`--discrete`；视频导出增加 `--smooth --rounds-per-second 3`。

两段备用平滑 MP4 在 `deliverables/release_20261210/media/`。旧版离散视频和以下方法说明继续保留。

## 庭院展示与视频（2026-12-09）

工作区双击 `start_presentation_viewer.cmd`，或在本目录运行：

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene narrow --seed 42 --presentation
```

**Garden view** 可切换渐变粗细、简单地面和半透明墙面；默认命令仍打开原骨架分析视图。粗细由当前可见树的后代叶节点数决定，不读取未来轮次。显示网格不改变存档中心线、覆盖或碰撞指标；三方法维持共同视角与尺度。

两段已导出的 MP4、正式报告、11 页可编辑 PPTX 与讲稿见 [交付索引](../deliverables/README.md)。视频中 NOW 为当前状态，FINAL 为最终存档指标；金色是已接受的改向枝段，橙色是相交枝段。净宽 0.60、seed 12 是事后解释案例，完整种子统计同时保留。

重新导出（需要桌面 OpenGL；输出使用新文件名）：

```powershell
# 可选编码工具，安装在工作区；不改变生成环境的依赖
python -m pip install --target ../.build_deps -r requirements-media.txt
python -m cg_tree.export_video --results ../run_outputs/final_20261209 --scene narrow --seed 42 --output ../deliverables/media/narrow_seed42_new.mp4
python -m cg_tree.export_video --results ../run_outputs/width_study_20261209 --scene corridor-0.60 --seed 12 --output ../deliverables/media/corridor060_seed12_new.mp4
```

也可用 `--ffmpeg C:/path/to/ffmpeg.exe` 指定已有编码器。导出会保存来源哈希、帧数和轮次表，完整解码成功后写入 JSON；同时保留首、中、末帧 PNG。当前默认 1600 × 900、30 fps，无音轨。

## 建议的 3–5 分钟演示

### 带叶庭院展示（2026-12-10 新增）

双击根目录 `start_foliage_viewer.cmd` 可打开开阔场景的单棵 M2 树，默认茂密叶片；`start_presentation_viewer.cmd` 仍打开狭窄场景的三方法对照，现在默认带叶。

- **Garden view**：自然木色、庭院底座和种植区；关闭后回到原彩色骨架分析视图。
- **Leaves**：开关装饰叶片。**Foliage** 的 Sparse / Natural / Lush 分别为每个符合条件的末梢枝段 3 / 5 / 7 片叶，近墙处可被省略。
- **View**：All 显示三方法；M0 / M1 / M2 聚焦单树，仍保留同一场景的完整指标表。
- **Start / Play**：随当前可见枝条显示叶片，成熟内枝会退出装饰范围。整合版默认在相邻存档之间平滑过渡；取消 Smooth growth 恢复离散回放，两种模式都不是植物生理模拟。
- 分析碰撞和覆盖时，关闭 Leaves 或 Garden view，再打开 Redirected branches / Coverage difference。叶片密度不改变存档指标。

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene open --seed 42 --presentation --focus M2 --leaf-density 7
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene narrow --seed 42 --presentation --no-leaves
python -m cg_tree.export_video --results ../run_outputs/final_20261209 --scene narrow --seed 42 --output ../deliverables/foliage/narrow_repeat.mp4
```

整数轮次的叶片使用该轮末梢几何生成，带折叠叶面和叶柄，不读取吸引点或独立评价点；平滑过渡读取相邻两轮的存档几何。整数轮次下，接触墙面的叶片包围盒被保守省略；这属于显示规则，不是新增生长策略，也不构成对所有插值中间帧的碰撞验证。原中心线结论不扩展为实体树木的碰撞保证。

[图集、视频与操作说明](../deliverables/FOLIAGE_SHOWCASE.md) 保留初始、中间和最终状态；旧版无叶视频保持原文件。

### 实验讲解顺序

1. **共同基线**：打开 `open / seed 42`，三种方法的骨架与覆盖率一致。开启 Target crown 和 Attraction points，解释吸引点如何引导树冠生长。
2. **碰撞约束**：切换 `one-wall / seed 1`。M0 的橙色枝段穿墙，M1 拒绝这类延伸，M2 尝试有限数量的替代方向。
3. **生长过程**：切换 `narrow / seed 42`，开启 Redirected branches 与 Remaining points，点击 Start 后 Play。三种方法按相同轮次推进，金色枝段显示成功改向；停止的方法保持最终形态。
4. **改善案例**：选择 `narrow / seed 2`，开启 Coverage difference。青绿点是 M2 新增覆盖，粉色点是 M1 独有覆盖。此案例净增加 3.36 个百分点。
5. **下降案例**：选择 `narrow / seed 4`，仍显示覆盖差异。M2 虽接受更多枝段，但净覆盖下降 3.44 个百分点。强调更多枝段或更多成功改向不等于更高覆盖率。
6. **总体结果**：展示全部 30 个种子的配对图和均值，说明零碰撞约束成立，但覆盖收益较小且依赖种子，局部改向有额外计算代价。

### 后续新增的决策与宽度演示

- 在 `narrow / seed 42` 点击 **Inspect M2 decision**。第 1 个事件发生于第 6 轮、父节点 15；候选 1–27 被阻挡，第 28 个（60° 偏转、135° 方位）首次可行，最终接受为节点 20。将候选滑块从 27 移到 28，可直接观察选择依据。
- 选择 **All blocked**，第一个匹配事件是全局事件 5：第 8 轮、父节点 20，32 个候选全部碰撞，因此没有接受节点。
- `narrow / seed 20` 的 **Duplicate rejected** 中有真实实例：几何上可行的方向仍可能因为同父节点已有相同端点而拒绝，金色不能单独代表新增成功。
- 打开根目录的 `start_width_viewer.cmd`，默认 `corridor-0.60 / seed 12`：M1 覆盖 5.22%，M2 为 67.76%。这是事后选取的最低 M1 覆盖案例，需与全部种子分布一起展示。对照净宽 0.84 和 1.20，说明原始布局中的平均改善较小，而更窄布局存在明显的提前停滞现象。
- 主实验置信区间包含零，宽度 0.60 的配对区间为正。区分这两组结果，不将新场景的收益替代原主实验结论。

截图可保留标签用于报告，也可取消 Include labels 得到纯几何图。演示中的性能数值读取所选结果目录，不使用另一批实验的数字。

## 方法流程

```mermaid
flowchart TD
    A[共同种子树与吸引点] --> B[为有效吸引点分配最近节点]
    B --> C[汇总单位方向并提出固定长度枝段]
    C --> D{生长策略}
    D -->|M0| H[候选枝段]
    D -->|M1 / M2| E{整段是否接触 AABB}
    E -->|否| H
    E -->|是且 M1| R[拒绝]
    E -->|是且 M2| F[按固定角度和方位顺序测试候选]
    F --> G{存在无碰撞方向}
    G -->|是| H
    G -->|否| R
    H --> I{同父节点是否已有相同端点}
    I -->|是| R
    I -->|否| J[接受枝段]
    J --> K[整轮结束后更新与退休吸引点]
    R --> K
    K --> L{本轮新增枝段且未达迭代上限}
    L -->|是| B
    L -->|否| M[保存骨架并独立评估]
```

### 线段—AABB 判交

将线段写作 `p(t) = start + t × (end - start)`，`t ∈ [0,1]`。分别计算线段位于三个坐标轴闭区间内时的参数范围，取其交集。交集非空即为碰撞，边界接触也算碰撞；平行且位于区间外时直接判为不相交。新增枝段两端都在墙外，也可能整段穿过墙，因此不能只检测端点。

### 局部改向

以原方向为轴构造局部正交基，依次使用 `15°、30°、45°、60°` 的偏转角，每个角度取 8 个方位，共 32 个候选。始终接受顺序中第一个无碰撞方向，保持原步长。当前优化只批量计算这些候选的碰撞结果，没有改写候选顺序或选择规则。

### 度量

- 相交率：相交新增枝段数 / 全部新增枝段数；一条枝段即使碰到多面墙也只计一次。
- 覆盖率：在树冠内部、障碍外独立采样 5,000 个点，统计距任意输出有限线段不超过 0.30 的比例。种子树也计入覆盖。
- 时间：共同输入下预热一次，轮换方法顺序测量三次 `grow()`，取中位数；不包含采样、评价、文件保存和查看器。

## 讨论时需要区分的内容

- 绿色与粉色点显示覆盖变化的位置，不是对改向策略的额外奖励，也不参与树木生成。
- 剩余吸引点与独立评估点不是同一集合，剩余吸引点更少不必然意味着覆盖率更高。
- 当前树木是线段骨架；可视化中的枝条半径没有参与碰撞检测。
- 局部改向确保候选满足当前几何约束，不求全局最优覆盖。候选排序导致某个案例下降的因果解释，需要额外消融才能确认。
