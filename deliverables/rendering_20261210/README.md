# 动画性能与柔影展示（2026-12-10）

本轮优化显示几何计算与动画更新，新增柔影模式。算法、评价指标和实验存档保持不变，报告与幻灯片仍使用 [整合交付版](../release_20261210/README.md)。

## 查看效果

双击 [纯净单树入口](../../start_clean_demo.cmd)，默认开启 Studio shading。**H** 恢复面板，**空格** 播放/暂停。普通庭院入口仍使用半透明墙；勾选 **Studio shading (wall outlines)** 可切换柔影模式。

Studio 增加叶面材质与底座柔影，以轮廓显示墙，方便观察枝叶。关闭后恢复半透明墙。它使用 Matcap 外观和地面投影，不是物理光照模拟。渲染器的透明模式与地面阴影存在兼容限制，因此分别保留两种模式。依据：[Polyscope 材质](https://polyscope.run/py/features/materials/)、[地面与阴影](https://polyscope.run/py/features/ground_and_shadows/)。

![柔影单树](studio_open_M2.png)

![三方法比较](studio_narrow_All.png)

## 性能与实现

同机、1440 × 900、2 倍抗锯齿、Natural 密度、narrow / seed 42。在第 8、16、24 轮分别采样 .1/.3/.5/.8 四个位置，预热后测量两遍，每种视图 24 帧。整帧耗时包括更新和 `frame_tick()` 返回前的等待，包含换轮与叶片出现时的重建。

| 视图 | 更新中位数：前 → 后 | 整帧中位数：前 → 后 | 整帧 P95：前 → 后 |
|---|---:|---:|---:|
| 三方法 | 89.08 → 14.34 ms | 99.43 → 39.00 ms | 744.91 → 131.84 ms |
| 单棵 M2 | 34.08 → 4.58 ms | 44.09 → 6.84 ms | 250.84 → 31.33 ms |

最终复测的整帧中位数降低约 61% / 84%。早一次优化复测为三树 28.37 ms、单树 9.36 ms，全部记录保留，体现驱动、同步及系统负载波动；采样倒数不代表稳定交互帧率。原算法 `grow()` 计时没有变化。

Studio 单独测得整帧中位数 27.62 / 13.41 ms；墙体和透明设置不同，不作为同画质加速证据。

枝条截面、三角面片与叶面改为批量计算。同一轮内且叶片拓扑不变时，仅更新已有模型顶点，复用墙体、地面和底座；换轮、叶片出现或图层改变时重建。视频按标签高度重新取景，减少顶部空白，并修复首次回调前缩放窗口时取景未更新的问题。

## 验证与视频

- 32 项测试通过；72 组枝条、216 组叶片与旧实现的拓扑、附着节点、槽位、颜色、坐标全部一致，最大坐标差为 0。
- 两种模式下 6 个增量更新画面与完整重建逐像素一致；拓扑切换、关闭叶片、密度/焦点切换、返回分析视图和小窗口通过真实 OpenGL 检查。
- 182 份主实验与宽度实验源文件的前后哈希一致。
- [柔影生长视频](open_M2_studio.mp4)：open / seed 42 / M2 / Lush，1600 × 900、30 fps、349 帧、11.633 秒、H.264、无音轨。完整解码通过，201 个显示位置与 21 个整数端点核对一致。JSON 保存帧表与来源哈希，PNG 保存首、中、末帧。

## 复现

在 `code` 下使用 Conda `cg_tree`：

```powershell
python -m cg_tree.viewer --results ../run_outputs/final_20261209 --scene open --seed 42 --presentation --focus M2 --studio
python scripts/benchmark_viewer.py --tag another_run
python scripts/benchmark_viewer.py --tag another_studio_run --studio
python scripts/verify_render_geometry.py
python scripts/verify_incremental_viewer.py
python scripts/verify_render_video.py
python -m cg_tree.export_video --results ../run_outputs/final_20261209 --scene open --seed 42 --smooth --rounds-per-second 3 --studio --focus M2 --leaf-density 7 --output ../deliverables/new_studio.mp4
```

计时、剖析、核验与前后源码见 [rendering_20261210](../../run_outputs/rendering_20261210/)。旧 PDF/PPT、视频和实验存档保留。
