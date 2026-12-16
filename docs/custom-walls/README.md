# 自定义墙体与三种生长策略对照

Windows 下双击项目根目录的 [start_custom_walls.cmd](../../start_custom_walls.cmd)。沿用项目的 Python 环境和 Polyscope 2.6.1，需要图形桌面与 OpenGL。也可以从仓库根目录运行以下命令。

```powershell
conda activate cg_tree
cd code
python -m cg_tree.custom_viewer --seed 42
```

## 先试双墙通道

1. 启动时已选中 **Corridor** 的两面墙。选择 **Group → Move**，拖动红、绿、蓝箭头沿 X、Y、Z 平移，两面墙保持相对位置。拖动平面手柄可沿两个轴移动。**Group center** 是所选墙中心的平均值。绿色线框表示目标树冠，棕色竖线表示固定树干。
2. 要保持中点不变，点 **Symmetric**。拖动当前墙，另一面墙会反向移动同样的距离。只想改变宽度时，直接拖动 **Clear width**，或点 **0.60 / 0.84 / 1.20**。这个控件在 Group 和 Symmetric 下都可用，要求选中两面平行墙。宽度按两面墙最短局部轴对应的内侧平面测量，沿法线对称调整，负值表示厚度方向重叠。错开的有限墙面可能没有实际通道。
3. 点 **Rotate** 拖动彩色圆环，或在 **Active rotation** 中按住 Ctrl 单击数字输入角度。Z 轴竖直，绕 Z 转动可保持直立，绕 X 或 Y 可倾斜。XYZ 角度以度为单位，先绕 X，再绕 Y，最后绕 Z。**Single** 绕当前墙的中心转，其余模式绕所选墙的共同中心转。数字是当前墙的绝对角度，其余联动墙随之一起转。
4. **Reset move** 恢复选中墙创建时的中心，**Reset angles** 将角度归零并保留当前中心。**Reset both** 同时恢复中心和角度，保留尺寸。**Corridor** 重新加载完整预设。**Oblique / Front / Top** 切换视角，移动较远后点 **Fit view** 重新取景。

![双墙联动，净宽 0.60，三轴旋转环位于通道中心](transform.png)

## 单独调整和多选

- **Single** 下直接单击三维视图中任意墙面或边框，青绿色高亮、操作手柄和下拉框会同步切到该墙。拖动箭头或旋转环只改变这一面墙。两面墙在视图中重叠时，点击会选中靠前的一面。可以旋转视角或用下拉框选择后面的墙。**Active wall center** 是世界坐标，**Active size** 是当前墙沿自身 X、Y、Z 的完整边长。尺寸始终只改变当前墙。数字可拖动，也可按 Ctrl 单击后输入。直立墙底部贴地时中心 Z 等于高度的一半。
- **+ Add wall** 增加一面墙并切回单墙模式。**Delete active** 只删除当前墙。**Group** 默认全选，点击 **Linked** 的编号可排除或加入其他墙。切到 **Symmetric** 后点编号可更换配对墙。青绿色标出联动墙，红色标出与树干接触的墙。墙之间允许接触和重叠。
- **Open** 清空墙体，**One wall** 和 **Corridor** 会替换当前墙体并保留种子。若要验证树干保护，选 **Corridor → Single**，将第一面墙中心 X 设为 0.075。此时墙面恰好接触树干，出现红色 **CHECK LAYOUT** 和墙号，生成按钮停用。点 **Reset move** 可恢复。树干固定在 X=Y=0，Z 从 0 到 1.76。

## 生成与回放

1. 在 **Random seed** 设置非负整数，点 **Generate M0 + M1 + M2**。生长、评价和保存完成后，左中右分别显示 M0、M1、M2。生成过程中窗口可能短暂停顿。
2. 用 **Start / Play / Round** 回放，**View** 聚焦单树，**Garden view** 查看枝叶。**Coverage difference** 开启后可选 **Check wall occlusion**。橙色表示相交枝段，金色表示改向成功。按 H 切换控制面板，空格暂停或继续。
3. 点 **Edit walls** 返回编辑区。只要配置与上次生成相同，就可以点 **View current results** 返回结果。改动墙或种子后显示 **DRAFT**，只预览墙体、树冠和初始树干。重新生成后显示 **GENERATED**。结果页的 **Walls** 只控制可见性。

以下截图可用 **Corridor → Group → 0.60** 复现。设置 XYZ 角度为 3、4、−25 度，种子为 42。此时 M0 有 50 条新增枝段碰墙，M1 与 M2 均为 0。此例仅用于验证交互。

![旋转后相同输入下的三种结果](rotated-trees.png)

## 数据、限制与复查

每次生成单独保存在 `code/runs/custom_walls/<时间戳>_s<种子>/`。终端打印完整路径，结果面板的 Data 行显示批次名。无需覆盖任何历史目录。

- `protocol.json` 记录墙中心、完整尺寸、XYZ 角度、旋转前的上下界、参数与源码哈希。
- `runs.csv` 含三种方法各一次实验记录，含原计时协议下的三次测量。
- `skeletons/custom_seed<种子>.npz` 存放共享输入、骨架、评价点与逐轮轨迹。存在旋转墙时，额外存放每面墙的 `obstacle_angles_deg`，读取旧文件时默认零旋转。
- 结果页 **Export PNG** 写入本批次的 `screenshots/`。重复导出自动编号。

在 code 目录可通过原查看器重开结果。将下方批次名替换为 Data 行实际显示的目录名，种子替换为该批次的种子。

```powershell
python -m cg_tree.viewer --results "runs/custom_walls/<批次名>" --scene custom --seed 42
```

位置与尺寸输入保留三位小数，单轴尺寸范围 0.001 到 100。各墙独立判交，边界接触计入碰撞。覆盖评价需要树冠内保留足够的无墙空间，无法采样时请缩小或移动墙。枝条粗细和叶片仅用于显示。墙体倾斜后允许穿过地面，编辑器不会自动对齐。保存的是已生成的结果，退出时未生成的草稿不会保留。

## 2026-12-16 开发与验证记录

- [场景模块](../../code/cg_tree/custom_scene.py) 从同一个 `make_scene` 输入替换墙体，复用 `evaluate_pair`、统一协议与 `ResultSet`。M0/M1/M2 共享 9 个初始节点、600 个吸引点和 5,000 个独立评价点。没有修改原生长、计时、32 候选顺序、重复端点过滤或闭线段判交。
- [编辑器](../../code/cg_tree/custom_viewer.py) 使用 Polyscope 的平移手柄，回放复用 `ComparisonViewer`。窗口在草稿与结果之间切换。旧实验加载入口及正式归档保持原样。
- 在 code 目录运行 `python -m unittest discover -s tests`，原 39 项及 [5 项新增测试](../../code/tests/test_custom_scene.py) 全部通过。真实 OpenGL 窗口验证了三轴鼠标拖动、改尺寸、种子、增删墙、碰树干提示、重复生成、回放、遮挡图层和 PNG 导出。另用原导览脚本复查六段演示和 511 次改向决策。

### 双墙联动与旋转

- [刚体变换](../../code/cg_tree/wall_transforms.py) 统一管理移动、旋转和净宽。旋转墙判交时将完整枝段逆变换到墙的局部坐标系，再使用原闭盒算法。评价点剔除、遮挡、叶片与 M2 回放按相同墙体方向处理。零旋转沿用原 AABB 路径。
- 增加 [8 项测试](../../code/tests/test_wall_transforms.py)，共 52 项通过。真实 OpenGL 环境实测整组拖动、反向拖动、旋转环、调宽、重置、冲突提示、增删、生成与回放。
- 在独立目录重跑 3 个原场景、30 个种子和 3 种策略。与这台机器在改动前的复跑结果逐项对比，90 组配对的 3,060 个数组完全一致。原导览和 511 次改向决策复查通过。计时随运行环境变化。
