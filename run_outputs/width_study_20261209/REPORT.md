# 通道宽度对照实验

净宽 0.60 / 0.84 / 1.20 在运行前固定，0.84 对应原狭窄场景。每档 30 个配对种子，共 270 组；只改变左右墙的 x 位置，主评价距离 0.30。

| 净宽 | M1 / M2 覆盖率 | 平均差（百分点）与 95% 区间 | 改善 / 持平 / 下降 | M1 / M2 时间（ms） | M1/M2 相交总数 |
|---|---|---|---|---|---:|
| 0.60 | 44.963% / 69.127% | +24.164 [+14.103, +34.562] | 23 / 0 / 7 | 11.40 / 189.37 | 0 |
| 0.84 | 69.317% / 69.597% | +0.281 [-0.601, +1.150] | 14 / 0 / 16 | 13.72 / 161.80 | 0 |
| 1.20 | 70.706% / 71.279% | +0.573 [-0.679, +1.717] | 19 / 0 / 11 | 11.62 / 123.36 | 0 |

![通道宽度对照](width_comparison.png)

区间以种子配对差为单位重采样 20,000 次。各档使用同一批种子和吸引点；评估点在各自障碍外体积内独立采样，因此跨宽度的绝对覆盖率不等于同一评估点集合上的变化。

本表用于比较各宽度内 M2 相对 M1 的收益，三个单独区间不能直接证明宽度间差异显著。墙高、长度和树冠保持固定，结论不自动推广至其他布局。

补充的逐种子分布和终止提案诊断可用 `python -m cg_tree.diagnose_widths --results runs_width` 生成，见 [事后诊断](diagnostics/REPORT.md)。

## 复现

```powershell
python -m cg_tree.width_study --output runs_width
python scripts/verify_results.py --results runs_width
python -m cg_tree.viewer --results runs_width --scene corridor-0.84 --seed 42
```

完整参数及源码哈希见 `protocol.json`；区间协议见 `statistics/protocol.json`。
