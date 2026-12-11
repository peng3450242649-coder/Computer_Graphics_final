# 带叶庭院展示

2026-12-10 · 在已有实验骨架上新增程序化叶片与庭院呈现，原算法和指标保持不变。

双击 [单树展示入口](../start_foliage_viewer.cmd) 查看开阔场景 M2，默认茂密叶片；双击 [三方法庭院入口](../start_presentation_viewer.cmd) 查看狭窄场景对照。两者均使用已有 Conda `cg_tree`，无需安装新依赖。

![开阔场景 M2，自然密度](foliage/open_M2_natural.png)

上图为真实 OpenGL 渲染，来自主实验 `open / seed 42 / M2`，Natural 密度。折叠叶面、微微弯曲的叶尖、叶柄与多层绿色明暗提供叶片细节，木色枝条保留原始分叉形态；地面增加种植区和薄底座。

## 查看和切换

| 控件 | 用途 |
|---|---|
| Garden view | 在庭院展示与原彩色骨架分析之间切换 |
| Leaves | 显示或隐藏装饰叶片 |
| Foliage | Sparse / Natural / Lush，对应每个符合条件的末梢枝段 3 / 5 / 7 片叶 |
| View | All 为三方法对照，M0 / M1 / M2 为单棵树视角 |
| Start / Play / Final | 查看种子主干、同步逐轮生长与最终结果 |
| Export PNG | 保存当前视角；取消 Include labels 可导出不带面板的图片 |

同样的有向枝段几何会获得同样的叶片，切换方法标签或节点编号不会额外改变装饰；开阔场景三种方法的叶片位置和颜色已核验一致。三档疏密使用相同叶片序列的前缀，因此调高密度主要增加叶片，而非重抽整棵树。

叶片只装饰当前可见的末梢三段，初始种子主干没有叶片。随着枝条继续延伸，旧内枝可能退出末梢范围，其装饰叶片会移除；当前回放仍是离散轮次，不是连续植物生长模拟。

## 三方法同视角对比

![狭窄场景三方法](foliage/narrow_comparison.png)

`narrow / seed 42`，从左到右为 M0、M1、M2；最终 Natural 密度分别保留 459、451、461 片装饰叶。图中的覆盖率、碰撞和生成时间读取原存档，不因叶片密度改变。关闭叶片可以清晰检查枝条走向；关闭 Garden view 返回原分析骨架。

![关闭庭院效果后的原始分析视图](foliage/narrow_analysis.png)

![更窄通道的停滞案例](foliage/corridor060_comparison.png)

`corridor-0.60 / seed 12` 为已有的事后停滞案例，并非新增算法实验或代表性平均效果；完整种子统计仍以原宽度实验报告为准。

## 带叶生长视频

| 视频 | 时长与内容 |
|---|---|
| [狭窄场景 seed 42](foliage/narrow_seed42_leaves.mp4) | 10.833 秒、325 帧，0–36 轮同步回放 |
| [净宽 0.60，seed 12](foliage/corridor060_seed12_leaves.mp4) | 10.167 秒、305 帧，0–32 轮同步回放 |

两段均为 1600 × 900、30 fps、H.264，无音轨，完整解码通过。每段附同名 JSON，记录源 NPZ/CSV 哈希、轮次、当前节点数和装饰叶片数；首、中、末轮 PNG 也保存在 `foliage/`。原 `media/` 下的无叶视频保留。

![狭窄场景生长中间轮次](foliage/narrow_midgrowth.png)

## 显示规则与验证

叶片网格不读取吸引点或独立评价点，只使用当前可见的枝段。叶面及叶柄的联合包围盒与墙接触时，整片叶被保守省略，避免明显穿墙。这个显示过滤可能省略实际未相交的叶片；它不改变生长算法，也不代表已实现实体枝条碰撞。

叶片不是覆盖率计算对象：覆盖仍测量独立采样点到存档中心线的距离。界面和视频已标明装饰效果与骨架指标的区别。M0 的穿墙枝条仍保留橙色，M2 的改向可使用金色高亮查看。

- 30 项测试通过，新增叶面非退化三角形、叶柄依附、原输入保持、稳定布叶、密度前缀及墙边省略验证。
- 11 组实际 OpenGL 视图：初始/中间/最终轮次、带叶/无叶/分析模式、单树三档密度、单墙和更窄通道。
- 验证从庭院返回分析时骨架恢复显示、播放到最终轮停止、切换数据后叶片数量可复现。
- 182 份主实验与宽度实验源文件哈希未变；开阔场景三方法叶片几何和颜色完全一致。
- 两段视频共 210 个“方法 × 轮次”节点数和叶片数核对通过，视频源哈希与原存档一致。

证据：[渲染核验](../run_outputs/foliage_20261210/render_verification.json)、[视频核验](../run_outputs/foliage_20261210/media_verification.json)、[实验记录](../EXPERIMENT_LOG.md)。

## 复现

在 `code` 目录激活 `cg_tree` 后：

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene open --seed 42 --presentation --focus M2 --leaf-density 7
python -m cg_tree.export_video --results ../run_outputs/final_20261209 --scene narrow --seed 42 --output ../deliverables/foliage/narrow_repeat.mp4
python scripts/verify_foliage_viewer.py
python scripts/verify_foliage_media.py
```

视频输出须使用新文件名。渲染核验脚本会更新本图集的固定截图；视频核验脚本检查本次交付的两段 `*_leaves` 视频元数据。更详细的操作步骤见 [演示说明](../code/DEMO.md)。
