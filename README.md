# 受限庭院中的程序化树木生成

计算机图形学期末项目：比较三维空间殖民算法中的基础生长 M0、碰撞拒绝 M1 与局部改向 M2，研究相同避障约束下的空间覆盖和计算代价。

## 当前成果

- [最新报告、16 页 PPT、讲稿和一分钟演示](deliverables/release_20261210_extended/README.md)
- [开发推进计划](DEVELOPMENT_PLAN.md)与[实验记录](EXPERIMENT_LOG.md)
- [完整运行说明](code/README.md)与[查看器操作](code/DEMO.md)
- [Proposal](CG_Final_Project_Proposal.pdf)

原布局和三个不对称布局尚未显示稳定的平均覆盖收益；净宽 0.60 的通道中观察到较大收益。M2 增加生成时间，M2+ 距离评分未稳定改善覆盖，因此默认保留 M2。零碰撞结论适用于新增中心线；装饰枝条粗细与叶片不参与统计。

## 从 GitHub 下载后运行

仓库现在采用项目根目录结构：算法位于 `code/`，实验存档位于 `run_outputs/`，答辩材料位于 `deliverables/`，PDF 位于 `output/pdf/`。保留完整目录即可沿用相对路径；旧提交中的源码在仓库根目录，本版本移入 `code/`。

在 Anaconda Prompt 中，从仓库根目录执行：

```powershell
conda env create -f code/environment.yml
conda activate cg_tree
cd code
python -m unittest discover -s tests -v
python -m cg_tree.demo_tour
```

已有 `cg_tree` 环境可省略创建步骤。自动演示读取已提交的存档，运行时需要图形桌面/OpenGL。按空格暂停或继续，也可返回自由查看。

```powershell
# 在 code/ 下查看三个新布局之一
python -m cg_tree.viewer --results ../run_outputs/asymmetric_20261210 --scene offset-walls --seed 200
```

不运行 Python 也可直接播放 [60 秒 MP4](deliverables/release_20261210_extended/media/guided_demo.mp4)，或使用同目录 `play_demo.cmd`。根目录旧 `start_*.cmd` 保留本机 Conda 安装路径；其他电脑使用上述命令，或自行替换解释器路径。

## 实验与复现

主实验 270 组；宽度实验 270 组（其中净宽 0.84 的 90 组是复测）；M2+ 新种子实验 240 组；不对称布局新种子实验 360 组。各目录保留协议、源码快照、逐次 CSV、骨架 NPZ 和核验记录，批次不能简单相加当作独立样本。

报告与幻灯片已完成数值核对、最终文件重新导入和逐页渲染检查，尚未在实际课堂电脑做 PowerPoint 放映。讲稿建议 9 分钟加 60 秒演示。文档构建依赖与命令见最新版交付说明；树生成环境不依赖文档工具。

归档清单使用 SHA-256，因此 Git 保留文件原始字节，不自动转换换行。仓库不包含 Conda 环境、下载的 FFmpeg、缓存或临时发布工作区。
