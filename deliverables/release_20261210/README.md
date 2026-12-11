# 2026-12-10 整合交付版

主实验、宽度实验、M2+ 扩展和叶片呈现已合并到报告与答辩材料，并加入平滑生长演示。原 M2 仍为默认方法，M2+ 未表现出稳定的平均覆盖收益。

| 内容 | 文件 |
|---|---|
| 11 页报告 | [PDF](../../output/pdf/Constrained_Tree_Final_Report_20261210.pdf)、[Markdown](FINAL_REPORT.md) |
| 13 页可编辑幻灯片 | [Constrained_Tree_Final.pptx](Constrained_Tree_Final.pptx) |
| 7 分 45 秒讲稿与问答 | [SPEAKER_NOTES.md](SPEAKER_NOTES.md)，PPT 每页也含讲稿和来源 |
| 原狭窄场景平滑生长 | [narrow_seed42_smooth.mp4](media/narrow_seed42_smooth.mp4)，seed 42 |
| 净宽 0.60 停滞案例 | [corridor060_seed12_smooth.mp4](media/corridor060_seed12_smooth.mp4)，seed 12 |
| 实际图形检查 | [screenshots/](screenshots/)，13 组视图与过渡帧 |
| 验证与源码快照 | [release_20261210](../../run_outputs/release_20261210/) |

## 直接演示

双击 [单树纯净展示](../../start_clean_demo.cmd)：开阔场景 seed 42，M2，茂密叶片。**H** 显示或隐藏面板，**空格** 播放或暂停；到终点后再按空格会从头播放。

三方法比较使用 [庭院入口](../../start_presentation_viewer.cmd)，更窄通道使用 [宽度入口](../../start_width_viewer.cmd)。Camera 提供 Oblique / Front / Top；View 选择 All 或单棵树；勾选 Rotate single tree 自动旋转。切换预设视角会停止旋转并重新取景。默认每秒 3 轮，可通过 Rounds/s 调整。

Garden view 下默认启用 Smooth growth：新枝段沿存档方向渐长，叶片稍后展开，退出末梢范围的叶片逐渐缩小。取消该选项恢复整数轮次；拖动 Round 滑块始终定位到准确存档轮次。NOW 显示已完成轮次的枝段数，FINAL 读取最终实验指标。窗口较小时按 H 可获得更大的展示区域。

关闭 Garden view 返回骨架分析，Inspect M2 decision 保留逐候选解释。平滑帧是显示插值，不是新增算法步骤；装饰叶片、显示粗细和动画不进入覆盖、碰撞或生成时间统计。

## 视频与核验

视频均为 1600 × 900、30 fps、H.264，无音轨；每轮 10 个显示间隔，初始停留 2 秒，末轮停留 3 秒。原狭窄视频 509 帧 / 16.967 秒，更窄通道 469 帧 / 15.633 秒。JSON 保存显示位置、节点与叶片数、源文件 SHA-256，PNG 保存首、中、末轮。

32 项算法、几何与统计测试通过。13 组真实 OpenGL 检查涵盖 1024 × 768 窗口、面板恢复、单树旋转、播放到终点和返回分析模式。两段视频完整解码通过；682 个显示位置、2,046 个方法位置的节点与叶片数核对一致，其中 210 个整数轮次方法位置精确对应源骨架。

PDF 11 页与最终 PPT 13 页已渲染检查。PPT 有 8 张原生表格，88 个定量表格单元格（含表头）与构建数据一致，M2+ 新表另与源 CSV 核对；13 页备注、字体、包结构和 Artifact Tool 重新导入通过。未进行原生 PowerPoint 人工放映测试。

## 重建

查看器与视频继续使用 Conda `cg_tree`，没有新增依赖。在 `code` 下运行：

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene narrow --seed 42 --presentation --camera Front
python -m cg_tree.export_video --results ../run_outputs/final_20261209 --scene narrow --seed 42 --smooth --rounds-per-second 3 --output ../deliverables/new_narrow.mp4
python -m cg_tree.export_video --results ../run_outputs/width_study_20261209 --scene corridor-0.60 --seed 12 --smooth --rounds-per-second 3 --output ../deliverables/new_corridor.mp4
python scripts/verify_release_viewer.py
python scripts/verify_smooth_media.py
```

导出时指定新文件名。固定交付核验脚本针对本版两段视频。文档构建环境见 [上级索引](../README.md)；当前 `build_report.py`、`build_presentation.mjs`、`render_presentation.mjs` 指向本版，文档核验使用 `code/scripts/verify_release_documents.py`。重建 PPT 时为最终文件和收据同时指定新路径。

12 月 9 日构建脚本已归档于 `run_outputs/presentation_20261209/source_builders/`。旧 PDF、PPT、讲稿、视频和实验存档保留。

![隐藏面板后的三方法对照](screenshots/comparison_clean.png)
