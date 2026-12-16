# 自定义墙体与三种生长策略对照

Windows 下双击项目根目录的 [start_custom_walls.cmd](../../start_custom_walls.cmd)。沿用项目的 Python 环境和 Polyscope 2.6.1，需要图形桌面与 OpenGL。也可以从仓库根目录运行以下命令。

```powershell
conda activate cg_tree
cd code
python -m cg_tree.custom_viewer --seed 42
```

## 从一面墙开始

1. 选 **One wall**。绿色线框是目标树冠，棕色竖线是固定树干。**Open** 清空墙体，**Corridor** 恢复原双墙通道。切换预设会替换墙体，保留种子。
2. 拖动墙中心的红、绿、蓝箭头，分别沿 X、Y、Z 移动。拖动平面手柄可同时移动两个轴。**Oblique / Front / Top** 切换视角，移动较远后点 **Fit view** 重新取景。
3. 拖动 **Center** 或 **Full size** 下的数字，或按住 Ctrl 单击数字精确输入。Center 是墙中心，Full size 是 X、Y、Z 方向的完整边长。Z 轴向上，改变高度时中心不动。让墙底贴地可设 Center Z 为 Full size Z 的一半。**Min / Max** 显示实际碰撞盒的边界。
4. **+ Add wall** 新增并选中一面墙。用 **Wall** 下拉框切换，**Delete selected** 只删除选中墙。墙体可以接触或重叠，也可以全部删除。青绿色轮廓标出选中墙，红色标出接触树干的墙。
5. 在 **Random seed** 设置非负整数，点 **Generate M0 + M1 + M2**。生长、评价和保存完成后，左中右分别显示 M0、M1、M2。生成过程中窗口可能短暂停顿。
6. 用 **Start / Play / Round** 回放，**View** 聚焦单树，**Garden view** 查看枝叶。**Coverage difference** 开启后可选 **Check wall occlusion**。橙色表示相交枝段，金色表示改向成功。按 H 切换控制面板，空格暂停或继续。
7. 点 **Edit walls** 返回编辑区。只要配置与上次生成相同，就可以点 **View current results** 返回结果。改动墙或种子后显示 **DRAFT**，只预览墙体、树冠和初始树干。重新生成后显示 **GENERATED**。结果页的 **Walls** 只控制可见性。

![三面墙场景，平移手柄在选中墙的中心](editor.png)

## 如何确认墙体生效

试将默认通道第一面墙的 Center X 设为 0.075，保留 Full size X 为 0.150。此时墙面恰好接触树干，出现红色 **CHECK LAYOUT** 和墙号，生成按钮禁用。把 X 调回 0.495 后即可生成。树干固定在 X=Y=0，Z 从 0 到 1.76，程序不会替用户移动墙或树干。

可复现图中场景的方法是选择 **Corridor**，将第一面墙的 Full size X 改成 0.380，设种子 43，然后点一次 **+ Add wall** 并生成。下图中 M0 的 66 条新增中心线与墙接触，M1 和 M2 均为零。删除第三面墙再生成，同一种子下 M0 的相交数降至 62。这个例子用于验证交互，无法代表其他布局的平均收益。

![种子 43 的三墙对照。M0 出现相交，M1 与 M2 均无相交](comparison.png)

## 数据、限制与复查

每次生成单独保存在 `code/runs/custom_walls/<时间戳>_s<种子>/`。终端打印完整路径，结果面板的 Data 行显示批次名。无需覆盖任何历史目录。

- `protocol.json` 记录墙中心、完整尺寸、AABB 上下界、参数与源码哈希。
- `runs.csv` 含三种方法各一次实验记录，含原计时协议下的三次测量。
- `skeletons/custom_seed<种子>.npz` 存放共享输入、骨架、评价点与逐轮轨迹。
- 结果页 **Export PNG** 写入本批次的 `screenshots/`。重复导出自动编号。

在 code 目录可通过原查看器重开结果。将下方批次名替换为 Data 行实际显示的目录名，种子替换为该批次的种子。

```powershell
python -m cg_tree.viewer --results "runs/custom_walls/<批次名>" --scene custom --seed 43
```

编辑器支持平移和沿坐标轴改变尺寸，不支持旋转。位置与尺寸以 0.001 为步进精度，单轴尺寸范围 0.001 到 100。各墙独立判交，边界接触计入碰撞。覆盖评价需要树冠内保留足够的无墙空间，无法采样时请缩小或移动墙。枝条粗细和叶片仅用于显示。保存的是已生成的结果，退出时未生成的草稿不会保留。

## 2026-12-16 开发与验证记录

- [场景模块](../../code/cg_tree/custom_scene.py) 从同一个 `make_scene` 输入替换墙体，复用 `evaluate_pair`、统一协议与 `ResultSet`。M0/M1/M2 共享 9 个初始节点、600 个吸引点和 5,000 个独立评价点。没有修改原生长、计时、32 候选顺序、重复端点过滤或闭线段判交。
- [编辑器](../../code/cg_tree/custom_viewer.py) 使用 Polyscope 的平移手柄，回放复用 `ComparisonViewer`。窗口在草稿与结果之间切换。旧实验加载入口及正式归档保持原样。
- 在 code 目录运行 `python -m unittest discover -s tests`，原 39 项及 [5 项新增测试](../../code/tests/test_custom_scene.py) 全部通过。真实 OpenGL 窗口验证了三轴鼠标拖动、改尺寸、种子、增删墙、碰树干提示、重复生成、回放、遮挡图层和 PNG 导出。另用原导览脚本复查六段演示和 511 次改向决策。
