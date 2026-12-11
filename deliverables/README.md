# 最终交付与复现索引

**当前使用 S：[新布局与自动演示整合版](release_20261210_extended/README.md)**，包含 13 页报告、16 页 PPT、9 分钟讲稿和 60 秒备用视频。新布局统计和结论已加入正式材料，旧版本保留。完成于 2026-12-11，文件沿用本轮开始时的 20261210 版本名。

**Q–R**：[一分钟自动演示与备用视频](tour_20261210/README.md)，双击 [自动演示入口](../start_guided_demo.cmd) 即可播放六个环节；[不对称布局报告](../run_outputs/asymmetric_20261210/REPORT.md) 新增 360 组实验。三个新布局主覆盖差区间均含零，所有 M1/M2 新增中心线零相交。

**最新显示改进**：[动画性能与柔影展示](rendering_20261210/README.md)，包含优化前后计时、柔影单树/三树截图及 11.633 秒视频。纯净单树入口默认启用 Studio，普通庭院入口保留半透明墙。正式报告仍使用下列整合版。

**上一版本：[2026-12-10 整合交付版](release_20261210/README.md)**。包含 [11 页报告](../output/pdf/Constrained_Tree_Final_Report_20261210.pdf)、[13 页 PPT](release_20261210/Constrained_Tree_Final.pptx)、讲稿、两段平滑生长视频，以及视角预设、隐藏面板和单树旋转。M2+ 与叶片已写入正式材料。下列旧版保留用于追溯。

2026-12-10 更新：J 的 M2+ 已实现并完成新种子实验，见 [M2+ 补充报告](M2PLUS_SUPPLEMENT.md)。未观察到稳定平均覆盖收益，原 M2 继续作为默认方法。

同日新增 K 的叶片呈现：程序化叶面与叶柄、自然木色、庭院底座、三档疏密和单树视角，见 [叶片图集与视频](FOLIAGE_SHOWCASE.md)。双击 [单树展示入口](../start_foliage_viewer.cmd) 可直接查看；原三方法庭院入口也已支持叶片。

下列 PDF/PPT 和视频保留 2026-12-09 的 H、I 交付版本；其中“尚未实现 M2+”是当时状态，最新扩展结论以上述补充报告为准。原报告区分三场景主实验与宽度实验，保留下降样本、评价尺度敏感性与时间成本。

| 内容 | 文件 |
|---|---|
| 叶片呈现与新版视频 | [FOLIAGE_SHOWCASE.md](FOLIAGE_SHOWCASE.md)，实际渲染图、两段带叶回放、使用说明 |
| M2+ 最新扩展结论 | [补充报告](M2PLUS_SUPPLEMENT.md)，240 组新种子实验、完整正负结果和验证 |
| 正式报告，9 页 | [PDF](../output/pdf/Constrained_Tree_Final_Report.pdf) |
| 可编辑报告源文 | [FINAL_REPORT.md](FINAL_REPORT.md) |
| 答辩幻灯片，11 页 | [Constrained_Tree_Final.pptx](Constrained_Tree_Final.pptx) |
| 约 6 分钟讲稿、演示顺序与问答 | [SPEAKER_NOTES.md](SPEAKER_NOTES.md)；PPT 每页也含讲稿和来源备注 |
| 原狭窄场景同步回放 | [narrow_seed42.mp4](media/narrow_seed42.mp4)，10.833 秒 |
| 更窄通道停滞案例 | [corridor060_seed12.mp4](media/corridor060_seed12.mp4)，10.167 秒 |
| 视频来源与帧表 | `media/` 中同名 JSON 和首、中、末轮 PNG |
| 图形窗口入口 | [庭院展示](../start_presentation_viewer.cmd)、[宽度实验](../start_width_viewer.cmd) |
| 数字与图像构建输入 | [report_data.json](build/report_data.json)、`assets/` |
| 本轮核验与图形测试 | [presentation_20261209](../run_outputs/presentation_20261209/) |

两段 MP4 均为 1600 × 900、30 fps、H.264，无音轨；开头停留 2 秒，中间每轮 5 帧，末轮停留 3 秒。画面上 NOW 表示当前轮次，FINAL 表示存档最终指标。几何来自存档，没有重新生长。枝条粗细仅用于显示，零碰撞结论适用于中心线。

PPT 的标题、正文和 7 张表格均可编辑，场景图为实际程序截图。已完成 Artifact Tool 重新导入、逐页渲染及结构检查；没有将这些检查等同于在原生 PowerPoint 中人工放映测试。

## 数据来源

- 主实验：`../run_outputs/final_20261209/`，3 场景 × 30 种子 × 3 方法。
- 宽度实验：`../run_outputs/width_study_20261209/`，3 档净宽 × 30 种子 × 3 方法。净宽 0.84 是原狭窄场景复测，不能作为新增独立样本。
- 性能优化：`../run_outputs/development/performance_summary.csv`，单独的 10 种子批次。
- 图表路径、逐页来源与具体解释见报告、PPT 备注和实验日志。

## 重建材料

树生成和查看器继续使用 `conda activate cg_tree`。实验、分析、视频的命令见 [代码说明](../code/README.md) 和 [演示说明](../code/DEMO.md)。

报告构建使用带 `reportlab`、`Pillow` 的 Python，运行 `python code/scripts/build_report.py`（工作区根目录）。它读取存档 CSV 和图片，生成 PDF、Markdown 和幻灯片数据，不重新运行树算法。本机使用已安装的文档运行时：

```powershell
& "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe" -X utf8 code/scripts/build_report.py
```

幻灯片构建使用本机提供的 Artifact Tool。将 `RUNTIME_NODE_MODULES` 指向运行时 `node/node_modules`，`CG_DOCUMENT_PYTHON` 指向该运行时的 `python/python.exe`，`CG_PRESENTATION_SKILL` 指向演示文稿技能目录，再运行 `node code/scripts/build_presentation.mjs`。脚本保留最终文件；再次构建前在脚本中指定新的最终文件名。构建过程不需要将这些工具装入 Conda 生成环境。

当前整合版核验：用文档运行时执行 `python -X utf8 code/scripts/verify_release_documents.py`；平滑视频使用 Conda `cg_tree` 执行 `python code/scripts/verify_smooth_media.py`。原 `verify_deliverables.py` 对应 12 月 9 日版本，会重写旧范围的交付清单，不用于当前整合版。
