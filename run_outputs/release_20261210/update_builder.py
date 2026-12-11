from pathlib import Path
p=Path('code/scripts/build_presentation.mjs')
s=p.read_text(encoding='utf-8')
s=s.replace("text(s,'Date','2026-12-10',64,578,600,38,14,muted).text.italic=true;", "text(s,'Date','2026-12-10',64,578,600,38,14,muted).text.style={...style(14,muted),italic:true};")
s=s.replace('run_outputs/presentation_20261209/presentation.validation.json','run_outputs/release_20261210/presentation.validation.json')
s=s.replace('deliverables/FINAL_REPORT.md','deliverables/release_20261210/FINAL_REPORT.md')
s=s.replace('演示入口：工作区启动脚本；deliverables/media/；code/DEMO.md','演示：三方法生长回放、单树叶片与改向决策')
s=s.replace('可复现代码 · 完整实验数据 · PDF 报告 · 可编辑幻灯片 · 两段 MP4','代码与完整数据随项目提供，报告、讲稿和视频可离线查看')
s=s.replace('原狭窄场景 · seed 42 · 第 6 轮 · 父节点 15','原狭窄场景，seed 42，第 6 轮，父节点 15')
s=s.replace('净宽 0.60 · seed 12；事后选择的最低 M1 覆盖案例','净宽 0.60，seed 12，事后选择的最低 M1 覆盖案例')
line=next(x for x in s.splitlines() if x.startswith("speakerMarkdown.push('## 演示操作'"))
replacement="""speakerMarkdown.push('## 演示操作','',
  '1. 双击工作区 start_presentation_viewer.cmd。使用预设视角查看三方法，回到第 0 轮后播放。',
  '2. 切换到净宽 0.60、seed 12，解释事后停滞案例与全部种子统计的区别。',
  '3. 单树视图展示叶片细节，隐藏面板后旋转。说明叶片与平滑插值只用于显示。',
  '4. 返回分析视图，检查 narrow / seed 42 的首个改向事件，依次展示第 27、28 个候选。',
  '5. 备用视频位于 ../foliage/，新增平滑视频位于本目录 media/。可直接离线播放。','',
  '## 常见追问','',
  '**M2 是不是更好？** 原主实验覆盖差区间包含零。净宽 0.60 平均收益较大，仍有 7 个下降种子，结论依赖布局与尺度。','',
  '**M2+ 是否有效？** 已用新种子 100–129 完成 240 组对照，三个受限布局覆盖差区间均含零，狭窄布局额外耗时约 11–12 ms，因此保留原 M2。','',
  '**叶片越多，覆盖越好吗？** 叶片只是显示网格。覆盖衡量独立采样点到存档有限线段的距离，密度开关不会改变指标。','',
  '**为什么粗枝靠墙仍说零相交？** 现有碰撞验证针对中心线，没有验证实体枝条体积。叶片包围盒过滤只处理视觉穿墙。','',
  '**动画中的中间帧也通过了实验验证吗？** 平滑帧是相邻存档轮次间的显示插值，正式指标只对应存档骨架。逐轮模式保留用于分析。','',
  '**是否用评价点指导改向？** 没有。M2+ 评分也只读取当前父节点分配的活动吸引点。','',
  '**为何选择 seed 12？** 它是事后选出的最低 M1 覆盖案例，统计保留全部种子。','',
  '**优化改变了树吗？** 750 个数组与旧实现一致。2.1–2.3 倍是 M2 自身实现优化，M2 仍比 M1 慢。','',
  '**宽度实验都是新证据吗？** 0.84 的 90 组复测不增加独立样本。M2+ 的种子 100–129 此后也属于已观察数据。','');"""
s=s.replace(line,replacement)
p.write_text(s,encoding='utf-8')
p=Path('code/scripts/render_presentation.mjs')
s=p.read_text(encoding='utf-8').replace('deliverables/Constrained_Tree_Final.pptx','deliverables/release_20261210/Constrained_Tree_Final.pptx').replace('deliverables/build/final_slides','deliverables/release_20261210/build/final_slides')
p.write_text(s,encoding='utf-8')
