# 新布局与一分钟演示整合版

2026-12-10，S 阶段。把三个不对称布局的 360 组实验、显示性能改进和 60 秒演示整合进正式答辩材料；原 11 页报告与 13 页 PPT 保留在上一版本。

| 使用内容 | 文件 |
|---|---|
| 正式报告，13 页 | [PDF](../../output/pdf/Constrained_Tree_Final_Report_20261210_extended.pdf) |
| 可编辑幻灯片，16 页 | [Constrained_Tree_Extended.pptx](Constrained_Tree_Extended.pptx) |
| 逐页讲稿与问答 | [SPEAKER_NOTES.md](SPEAKER_NOTES.md)，PPT 中也含备注及来源 |
| 60 秒备用视频 | [media/guided_demo.mp4](media/guided_demo.mp4)，1600 × 900、30 fps、无音轨 |
| 视频来源与帧表 | [media/guided_demo.json](media/guided_demo.json) |
| 一键播放备用视频 | [play_demo.cmd](play_demo.cmd)，调用系统默认播放器 |
| 交互自动演示 | [start_guided_demo.cmd](../../start_guided_demo.cmd)，需要本机 Conda cg_tree |
| 可编辑报告源文 | [FINAL_REPORT.md](FINAL_REPORT.md) |
| 数字与图像输入 | [build/report_data.json](build/report_data.json)、assets/ |
| 本轮检查记录 | [release_20261210_extended](../../run_outputs/release_20261210_extended/) |

建议讲解 9 分钟，在第 15 页切换到 60 秒视频，再回第 16 页总结，总计约 10 分钟。视频作为同目录的外部文件提供，没有嵌入 PPT；转移到其他电脑时一并复制 PPT、讲稿和 media 文件夹。时间为预算，尚未进行实际课堂限时演练。

第 11 页解释错位双墙、L 形墙角和局部悬空屏障，第 12 页报告全部配对种子的统计结果。三个新布局主距离 0.30 的区间均包含零；240 组 M1/M2 新增中心线零相交，但 M2 增加生成时间。保留原 M2、下降样本与尺度依赖结论。第 15 页的 seed 12 是事后选择的停滞案例，不能当作平均收益。

## 检查与复建

13 页 PDF 和最终保存后重新导入的 16 页 PPT 已逐页检查；9 张原生可编辑表格，108 个定量表格单元格（含表头）与构建输入一致。新布局表与原始 CSV 交叉核对，旧 8 张原生表格内容保持一致；16 页讲稿备注、字体和包结构通过检查。视频与已核验版本的 SHA-256 相同。未测试原生 PowerPoint 放映和课堂投影。

在项目根目录使用已安装的文档运行时执行 `python -X utf8 code/scripts/build_extended_report.py`。幻灯片使用 Artifact Tool：设置 `RUNTIME_NODE_MODULES`、`CG_DOCUMENT_PYTHON`、`CG_PRESENTATION_SKILL`，依次执行 `node code/scripts/build_extended_presentation.mjs` 和 `node code/scripts/render_extended_presentation.mjs`。它导入上一版 PPT，沿用原布局和字体；重建前应在脚本中指定新的最终文件名和收据路径，最终文件不会被静默覆盖。

核验命令为 `python -X utf8 code/scripts/verify_extended_documents.py`，不重新运行树算法。材料与运行记录归档使用 `python -X utf8 code/scripts/finalize_extended_release.py`。这些文档工具使用已有文档环境，树生成与查看器仍使用 Conda cg_tree，没有新增项目运行依赖。
