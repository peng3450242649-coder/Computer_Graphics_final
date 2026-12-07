# 受限庭院空间的程序化树木生成

三维 Space Colonization 的 M0、M1、M2 对照实验。共 3 个场景、每场景 10 个配对种子，得到 90 组树骨架与指标。每组计时取 3 次测量的中位数。

## 先看结果

| 文件 | 内容 |
|---|---|
| [skeletons_seed42.png](results/skeletons_seed42.png) | 同一视角下的九格骨架图。三行是开阔、单墙和窄场景，三列是 M0、M1、M2。 |
| [paired_comparison.png](results/paired_comparison.png) | 每个种子的 M2 − M1 覆盖率与耗时差，菱形表示场景均值。 |
| [summary.csv](results/summary.csv) | 三种方法在各场景的覆盖率、相交率、用时和达到迭代上限的次数。 |
| [runs.csv](results/runs.csv) | 每个场景、种子和方法的完整指标，包含三次计时及终止原因。 |
| [paired.csv](results/paired.csv) · [paired_summary.csv](results/paired_summary.csv) | 逐种子计算的配对差与场景级汇总。 |
| [protocol.json](results/protocol.json) · [skeletons](results/skeletons) | 实验设置，以及 30 组精确输入与三种输出骨架的 NumPy 数组。 |
| [runs_seed42_repro](runs_seed42_repro) | 开阔和窄场景各三种方法的 seed 42 复跑记录与骨架。 |
| [narrow_seed42.png](screenshots/narrow_seed42.png) | Polyscope 导出的窄场景截图，从左到右为 M0、M1、M2。 |

## 结果解读

| 场景 | M0 平均覆盖率 | M1 平均覆盖率 | M2 平均覆盖率 | M2 − M1 覆盖差 | M2 − M1 平均耗时差 |
|---|---:|---:|---:|---:|---:|
| 开阔 | 71.29% | 71.29% | 71.29% | 0.00 个百分点 | +0.39 ms |
| 单墙 | 71.03% | 71.14% | 71.05% | −0.09 个百分点 | +41.38 ms |
| 窄场景 | 71.25% | 69.27% | 69.91% | +0.64 个百分点 | +186.57 ms |

- 全部 60 个 M1、M2 样本的相交枝段数均为零。M0 在单墙场景共相交 145 条，平均相交率 6.66%，在窄场景共相交 357 条，平均相交率 16.37%。相交率是每个样本的比率再取平均。
- 单墙的 M2 有 6 个种子覆盖率提高，4 个下降，配对差范围为 −5.04 至 +2.46 个百分点。窄场景中各有 5 个种子提高和下降，范围为 −3.44 至 +3.36 个百分点。
- 九格图固定展示 seed 42。单墙中 M2 的覆盖率低于 M1（67.58% 对 69.52%），而窄场景中 M2 高于 M1（69.18% 对 66.96%）。单张图用于定位几何差异，跨种子结果见配对图。
- 这一组场景、参数和种子下，局部改向的覆盖收益随场景和种子变化。耗时在同一 AMD EPYC 9V74 云端环境中测得，具体毫秒值会随机器与运行状态变化。开阔场景中的小幅计时差也可能来自测量波动。

## 重复枝段修复与验证

旧版窄场景 seed 42 的 M1 在第 26 轮首次重复提交同一父节点的同一终点，第 36 至 120 轮只提交重复枝段。M2 在第 29 轮首次重复，第 32 至 120 轮只提交重复枝段。这些轮次未消耗新的吸引点。

三个方法现共用一条提交规则。同一父节点已有的子枝端点与候选端点距离至多为步长的 `1e-9` 倍时，跳过本次提交。M2 先按原有角度顺序挑出第一个无碰撞方向，再应用这条规则。若一轮没有新增枝段，则以空轮结束。种子树、场景几何和生长参数采用原版配置。

| 窄场景 seed 42 | 旧版轮数 | 修复后轮数 | 修复后新增枝段 | 修复后未移除吸引点 |
|---|---:|---:|---:|---:|
| M1 | 120 | 36 | 198 | 15 |
| M2 | 120 | 32 | 228 | 8 |

全部 90 组都以空轮结束。开阔场景的 10 个种子均通过三种方法的骨架逐元素一致检查。开阔场景 seed 42 的骨架还与前版逐元素一致，仍为 214 条新增枝段、20 轮。

## 在 VS Code 复现

在本目录打开 PowerShell 终端。以下用 Python 3.11 举例，亦可使用本机已跑通的 Python 环境。参考数据使用 Python 3.12.14 和 NumPy 2.3.5。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m cg_tree.experiment --output runs_experiment
```

如果启动器无法创建环境，可用上次成功运行项目时的 Python 解释器创建，或直接调用已有虚拟环境里的 `python.exe`。实验程序会写入 CSV、JSON 和 NPZ。原来的单场景命令也可使用：

```powershell
.\.venv\Scripts\python.exe -m cg_tree --scene narrow --method all --seed 42 --output runs
```

交付包已包含两张 PNG。要从新跑的数据重绘图表，再安装可选依赖并执行：

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib==3.10.8
.\.venv\Scripts\python.exe -m cg_tree.plot_results --results runs_experiment
```

[EXPERIMENT.md](EXPERIMENT.md) 记录采样、度量和计时口径。骨架数组使用 `nodes`（坐标）、`parents`（父索引）和 `edges`（父子索引对）表示。覆盖率使用独立评估点到有限线段的距离，计时包含生长循环中的判交及重复提交检查。

## Polyscope 交互对比

在实验项目目录的 PowerShell 中，将 Polyscope 安装到运行项目的 Python 环境后启动查看器。

```powershell
.\.venv\Scripts\python.exe -m pip install polyscope==2.6.1
.\.venv\Scripts\python.exe -m cg_tree.viewer --scene narrow --seed 42
```

查看器读取 `results/skeletons/` 的存档并采用现有场景的障碍盒。**Scene** 菜单可在 `open`、`one-wall` 和 `narrow` 之间切换，当前视角、平移和缩放会保留。每个场景从左到右并排显示 M0、M1、M2。拖动旋转，滚轮缩放，点击 **Reset comparison view** 恢复初始视角。灰色线框显示障碍物，橙色枝段表示相交。`--scene` 设置启动时显示的场景，`--seed` 设定各场景共用的存档种子。

点击 **Export PNG** 可将当前视角下的三组骨架、障碍物和相交标记保存到项目的 `screenshots/` 目录。PNG 使用当前窗口分辨率，去除工具栏，保留不透明背景。文件名包含场景和种子，例如 `narrow_seed42.png`。重复导出会生成 `narrow_seed42_2.png` 等新文件。
