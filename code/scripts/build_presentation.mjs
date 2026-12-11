// Local editable PPTX build using the supplied Artifact Tool runtime.
// Environment: RUNTIME_NODE_MODULES, CG_DOCUMENT_PYTHON, CG_PRESENTATION_SKILL.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'deliverables/release_20261210');
const BUILD = path.join(OUT, 'build');
const SKILL = process.env.CG_PRESENTATION_SKILL;
const { Presentation, PresentationFile } = await import(pathToFileURL(path.join(process.env.RUNTIME_NODE_MODULES, '@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const { defineLayoutSlot, fillLayoutSlot, addSlideNumber } = await import(pathToFileURL(path.join(SKILL, 'container_tools/native_layout_slots.mjs')).href);
const { makeSpeakerNotesParagraphs, finalizePresentation } = await import(pathToFileURL(path.join(SKILL, 'container_tools/artifact_tool_utils.mjs')).href);
const data = JSON.parse(await fs.readFile(path.join(BUILD, 'report_data.json'), 'utf8'));
const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });
const FONT = 'Microsoft YaHei';
presentation.theme.defaultFont = FONT;
const green = '#214D3C', ink = '#25372F', muted = '#52655B';
const style = (size, color=ink, bold=false) => ({ typeface: FONT, fontSize: `${size}pt`, color, bold, insets: 0, verticalAlignment: 'top' });
const bodyMaster = presentation.masters.add('正文母版');
const bodyLayout = presentation.layouts.add('正文：标题、副标题、来源');
bodyLayout.setParentLayoutId(bodyMaster.id);
const titleSlot = defineLayoutSlot(bodyLayout, {name: 'Title', type: 'title', index: 0, position: {left:64,top:42,width:1152,height:64},style:style(30,green,true)});
const subtitleSlot = defineLayoutSlot(bodyLayout, {name: 'Subtitle', type: 'subtitle', index:1,position:{left:64,top:116,width:1152,height:54},style:style(16,muted)});
const sourceSlot = defineLayoutSlot(bodyLayout, {name: 'Source footnote', type: 'body', index:2,position:{left:64,top:664,width:1080,height:30},style:style(10,muted)});
addSlideNumber(bodyMaster,{position:{left:1160,top:664,width:54,height:28},style:{...style(10,muted),alignment:'right'}});
const coverMaster = presentation.masters.add('封面母版');
const coverLayout = presentation.layouts.add('学术封面');
coverLayout.setParentLayoutId(coverMaster.id);
const coverTitle = defineLayoutSlot(coverLayout,{name:'Title',type:'title',index:0,position:{left:64,top:178,width:600,height:150},style:style(40,green,true)});
const coverSubtitle = defineLayoutSlot(coverLayout,{name:'Subtitle',type:'subtitle',index:1,position:{left:64,top:354,width:560,height:100},style:style(20,muted)});

const notes = [];
function text(slide,name,value,x,y,w,h,size=19,color=ink,bold=false) {
  const shape = slide.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{style:'solid',fill:'none',width:0}});
  shape.text=value; shape.text.style=style(size,color,bold); return shape;
}
function add(title,subtitle,source,cues,sources,seconds=35) {
  const slide=presentation.slides.add({layoutId:bodyLayout.id});
  slide.background.fill='#FFFFFF';
  fillLayoutSlot(slide,titleSlot,title);fillLayoutSlot(slide,subtitleSlot,subtitle);fillLayoutSlot(slide,sourceSlot,source);
  slide.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});
  notes.push({title,cues,sources,seconds}); return slide;
}
function table(slide,rows,{y=212,height=280,widths,size=17}={}) {
  const values=rows.map(row=>row.map(value=>value.replace(/\n/g,' ')));
  const tbl=slide.tables.add({rows:values.length,columns:values[0].length,left:64,top:y,width:1152,height,values,columnWidths:widths});
  tbl.borders.assign({style:'solid',fill:'#FFFFFF',width:1});
  for(let r=0;r<values.length;r++) {
    tbl.rows[r].height=height/values.length;
    for(let c=0;c<values[0].length;c++) {
      const cell=tbl.getCell(r,c); cell.fill=r===0?green:(r%2?'#F0F5F1':'#FAFCFA');
      cell.text.style={...style(size,r===0?'#FFFFFF':ink,r===0),alignment:r>0 && c>0 && /^[\d+\-.,\s/%×\[\]]+$/.test(values[r][c])?'right':'left',verticalAlignment:'middle'};
    }
  }
  return tbl;
}
async function picture(slide,name,x,y,w,h) {
  slide.images.add({blob:new Uint8Array(await fs.readFile(path.join(OUT,'assets',name))),contentType:'image/png',alt:name,fit:'contain',position:{left:x,top:y,width:w,height:h}});
}

let s=presentation.slides.add({layoutId:coverLayout.id});
s.background.fill='#F0F5F1';
fillLayoutSlot(s,coverTitle,'受限庭院中的\n程序化树木生成');
fillLayoutSlot(s,coverSubtitle,'有限的局部改向，何时比直接拒绝更有效？');
text(s,'Course','计算机图形学期末项目',64,72,600,42,16,muted);
text(s,'Authors','Zhang Peng / Liu Weihan / Xu Shiwen',64,518,600,46,16);
text(s,'Date','2026-12-10',64,578,600,38,14,muted).text.style={...style(14,muted),italic:true};
await picture(s,'cover_tree.png',680,0,600,720);
const intro=['我们研究墙边和狭窄庭院里的程序化树木生成。核心问题不是让每根枝条都继续生长，而是在相同无碰撞约束下，有限的局部改向是否比直接拒绝更充分地利用目标空间。下面依次介绍方法、公平对照、结果与代价。'];
s.speakerNotes.text=makeSpeakerNotesParagraphs({cues:intro,sources:['CG_Final_Project_Proposal.pdf']});
notes.push({title:'受限庭院中的程序化树木生成',cues:intro,sources:['CG_Final_Project_Proposal.pdf'],seconds:25});

s=add('三种方法只改变碰撞后的处理','共享三维 SCA、初始主干、吸引点、步长和重复端点过滤','依据：Proposal；cg_tree/sca.py、collision.py',[
  '三种方法都从同一主干出发，吸引点被分配给附近最近节点，节点沿合成方向提出固定长度枝段。M0 直接添加，M1 遇墙拒绝，M2 遇墙才尝试改向。',
  '碰撞检查覆盖整个线段，边界接触也算碰撞。M2 按四个偏转角、每角八个方位检查，接受第一个无碰撞候选，而不是评价所有方向后选择覆盖率最高者。独立评价点不参与生长。'
],['CG_Final_Project_Proposal.pdf','code/cg_tree/sca.py','code/cg_tree/collision.py'],40);
table(s,[['方法','没有碰撞','原方向碰撞'],['M0 基本 SCA','追加原始枝段','仍追加原始枝段'],['M1 碰撞拒绝','追加原始枝段','拒绝该提案'],['M2 局部改向','追加原始枝段','尝试首个可行方向']],{widths:[290,330,532],height:280});
text(s,'Candidate rule','候选：15° / 30° / 45° / 60° × 8 方位，共 32 个；步长始终为 0.22',64,530,1152,70,19);

s=add('同一输入配对，独立评价覆盖','原三场景各 30 个种子；主实验共 270 组','来源：主实验 protocol.json；statistics/protocol.json',[
  '每个场景使用 seed 42 和 0 到 28，共三十个种子。每个种子内三个方法共用输入；五千个评价点与六百个吸引点独立，且评价点位于墙外。',
  '覆盖衡量评价点是否靠近输出线段，主距离是零点三，并包含初始主干。时间只测生成，预热后测三次取中位数。区间按种子配对重采样两万次，不能解释为对所有庭院布局的保证。'
],['run_outputs/final_20261209/protocol.json','run_outputs/final_20261209/statistics/protocol.json'],40);
table(s,[['项目','固定设置'],['共同输入','9 节点主干；600 吸引点；相同障碍物'],['生长参数','步长 0.22；影响 1.12；移除 0.38；上限 120 轮'],['覆盖评价','5,000 个独立墙外评价点；主距离 0.30'],['时间与统计','预热 + 3 次取中位数；20,000 次配对 bootstrap']],{widths:[270,882],height:350,size:18});

s=add('第 28 个候选首次绕开墙面','原狭窄场景，seed 42，第 6 轮，父节点 15','来源：决策记录与实际查看器截图；共 24,542 次事件已核验',[
  '这里展示一次真实决策。原方向穿墙，前二十七个候选都被阻挡。第一个可行候选是第二十八个，偏转六十度、方位一百三十五度，最终接受为节点二十。',
  '还有所有候选都失败的事件，以及几何可行但因重复端点被拒绝的事件。我们核验了全部九十个场景与种子的两万四千五百四十二次事件，重放结果与旧骨架一致。'
],['run_outputs/followup_20261209/verification.json',data.asset_sources['decision.png']],35);
await picture(s,'decision.png',64,192,820,438);
text(s,'Decision result','候选 1–27\n被墙阻挡\n\n候选 28\n偏转 60°，方位 135°\n接受为节点 20',920,232,296,310,20);

s=add('原布局的平均覆盖收益尚不稳定','M1 与 M2 的 180 组新增中心线均零相交','来源：主实验 summary.csv；statistics/paired_intervals.csv',[
  '开阔场景三个方法输出一致。单墙和狭窄场景中，M0 分别有四百三十七和一千一百四十条穿墙新增段，而 M1 和 M2 都是零。',
  '但无碰撞不等于覆盖更高。M2 在单墙平均提高零点五三九个百分点，狭窄提高零点二八一个百分点。两个区间均包含零，改善和下降种子也同时存在，因此不能宣布普遍优越。'
],['run_outputs/final_20261209/summary.csv','run_outputs/final_20261209/statistics/paired_intervals.csv'],40);
table(s,data.main_ci,{widths:[180,280,450,242],height:280});
text(s,'Interpretation','区间包含零：当前证据不足以确认稳定的平均覆盖收益',64,535,1152,66,22,green,true);

s=add('覆盖结论取决于评价尺度','同一批骨架，改变点到线段的覆盖距离；没有重新生长','来源：主实验 analysis/sensitivity.csv；正负案例空间差异图',[
  '同一棵树是否覆盖一个评价点，取决于允许的距离。将距离从零点三改为零点二，两个受限场景的平均覆盖差都转为负值。这个分析只是重新评价旧骨架，没有用评价点调整算法。',
  '空间上也存在得失：狭窄 seed 2 提高三点三六个百分点，单墙 seed 5 下降五点零四个百分点。改向会改变后续节点和吸引点竞争，局部继续生长不保证整体覆盖增加。'
],['run_outputs/final_20261209/analysis/sensitivity.csv',data.asset_sources['positive.png'],data.asset_sources['negative.png']],35);
table(s,data.sensitivity_rows,{widths:[240,456,456],height:265});
text(s,'Case examples','改善案例：狭窄 seed 2，+3.36 个百分点\n下降案例：单墙 seed 5，−5.04 个百分点',64,518,1152,104,20);

s=add('净宽 0.60 时观察到较大覆盖收益','预先固定三档净宽，其他参数不变；每档仍为 30 个配对种子','来源：宽度实验 summary.csv；statistics/paired_intervals.csv',[
  '为研究适用条件，我们在运行前固定零点六、零点八四和一点二三档通道净宽。零点八四是原狭窄布局的复测，不能当成新增独立样本。',
  '零点六的平均覆盖差为二十四点一六四个百分点，区间不含零，二十三个种子改善、七个下降。其他两档区间包含零。这个发现只支持当前更窄双墙布局下的收益，不能从三个单独区间直接断言宽度间差异显著。'
],['run_outputs/width_study_20261209/summary.csv','run_outputs/width_study_20261209/statistics/paired_intervals.csv','run_outputs/width_study_20261209/baseline_equivalence.json'],40);
table(s,data.width_rows,{widths:[110,380,270,392],height:285,size:16});
text(s,'All seeds retained','0.60：23 个改善，7 个下降；本批 M1/M2 共 180 组零相交',64,538,1152,64,20);

s=add('更窄通道中，直接拒绝可能提前停滞','净宽 0.60，seed 12，事后选择的最低 M1 覆盖案例','来源：宽度实验 diagnostics/；全部 30 个种子均纳入统计',[
  '这个例子是查看结果后选择的最低 M1 覆盖案例，不能代表平均效果。M1 只新增十九段，十二轮后停止，最后八个非零原始提案全部碰撞，仍剩五百三十九个吸引点。M2 则继续生成到三十二轮。',
  '全体结果中，按事后选定的百分之二十阈值，M1 有十二个低覆盖种子，其中九个最后仍有非零提案且全部被墙阻挡。因此这是对停滞机制的诊断，而不是预先注册的额外假设检验。'
],['run_outputs/width_study_20261209/diagnostics/REPORT.md',data.asset_sources['tight_garden.png']],40);
await picture(s,'tight_garden.png',64,194,824,432);
text(s,'Coverage comparison','M1 覆盖率\n5.22%\n\nM2 覆盖率\n67.76%',920,233,280,300,24,green,true);

s=add('改向有时间成本，批量判交能降低开销','方法比较与实现优化属于不同实验批次','来源：主实验 summary.csv；development/performance_summary.csv',[
  '主实验中，M2 在单墙和狭窄场景分别约为 M1 时间的四点四倍和十二倍。这个成本来自候选搜索，即使最终覆盖提升很小也可能存在。',
  '另一方面，批量候选判交优化让 M2 自身在十种子性能批次中加速约二点二九倍和二点一三倍，输出数组完全一致。下面两张表分别比较不同方法和同一方法优化前后，不能将加速倍数当作 M2 比 M1 更快。'
],['run_outputs/final_20261209/summary.csv','run_outputs/development/performance_summary.csv'],35);
text(s,'Panel heading current','当前 M1 与 M2：30 个种子',64,192,1152,36,18,green,true);
table(s,data.cost_rows,{y:240,height:156,widths:[250,300,300,302],size:16});
text(s,'Panel heading optimized','M2 实现优化前后：独立的 10 种子批次',64,423,1152,36,18,green,true);
table(s,data.performance_rows,{y:472,height:155,widths:[190,330,330,302],size:16});

s=add('M2+ 评分未带来稳定的覆盖提升','新种子 100–129，四布局、两方法，共 240 组运行','来源：M2+ 运行前协议与配对实验',[
  '我们进一步检验了一个固定评分规则：在相同无碰撞候选中，选择到当前父节点分配的活动吸引点平均距离最小的端点。同分沿用原顺序，评价点不参与生成。规则在运行新种子前固定。',
  '三个受限布局的覆盖差区间都包含零，次级评价距离也没有稳定收益证据，两种狭窄布局还增加约十一到十二毫秒。因此我们保留原始 M2 为默认方法，保留这个负结果。区间含零不等于证明两种方法等效。'
],['M2PLUS_PROTOCOL.md','run_outputs/m2plus_20261209/paired_intervals.csv','run_outputs/m2plus_20261209/sensitivity_summary.csv'],45);
table(s,data.plus_rows,{widths:[200,320,400,232],height:270,size:16});
text(s,'Variant decision','保留原 M2：局部距离评分尚不能稳定改善最终空间覆盖',64,526,1152,78,21,green,true);

s=add('叶片让树冠形态更直观','程序化叶面依附可见末梢，独立评价仍使用存档中心线','来源：实际 OpenGL 渲染与叶片展示核验',[
  '每片叶由折叠叶面和叶柄组成，形态来自当前可见的枝条。我们提供稀疏、自然和茂密三档密度，以及单树和三方法对照视角。叶片只用于呈现，切换密度不会改变覆盖率。',
  '播放时可以观察存档枝条逐轮生长，也可以使用平滑过渡。分析碰撞和覆盖时关闭 Leaves 或 Garden view，恢复骨架。靠墙叶片的省略属于显示过滤，不能把它解释为实体树木的碰撞验证。'
],['deliverables/FOLIAGE_SHOWCASE.md','run_outputs/foliage_20261210/render_verification.json','run_outputs/foliage_20261210/media_verification.json'],30);
await picture(s,'foliage.png',64,188,600,440);
text(s,'Foliage controls','单树 / 三方法同视角\n\n三档疏密，可随时隐藏\n\n叶片随可见末梢出现\n\n骨架与定量指标保持一致',720,224,496,356,21);

s=add('验证覆盖中心线，结论限定于测试布局','保留负结果、原始存档和独立评价，明确显示与计算的区别','来源：实验核验日志与显示层测试',[
  '验证包括碰撞边界、穿墙线段、全部候选失败、重复拒绝以及重放一致性。M2+ 的二百四十组指标与四万六千九百一十次改向事件也完成核验。叶片改动前后，一百八十二份实验源文件保持一致。',
  '局限包括轴对齐箱体、固定树冠和有限参数。粗细与叶片属于展示网格，没有进入中心线碰撞和覆盖计算。现有结果不等同于真实叶面积、生物力学或对任意庭院的保证。'
],['run_outputs/foliage_20261210/tests.log','run_outputs/m2plus_20261209/verification.json','run_outputs/followup_20261209/verification.json','run_outputs/width_study_20261209/verification.json'],30);
text(s,'Panel heading verified','已验证',64,216,530,48,24,green,true);
text(s,'Verified scope','算法、统计与显示几何测试\n新增 240 组 M2+ 对照核验\n原宽度复测的 1,020 个数组一致\n视频直接读取存档轮次',64,294,530,280,21);
text(s,'Panel heading limits','适用边界',680,216,536,48,24,green,true);
text(s,'Limits','轴对齐箱体与有限参数组合\n覆盖率随评价距离变化\n显示粗细和叶片未参与指标\n未验证生物力学与真实叶面积',680,294,536,280,21);

s=add('局部改向的价值取决于空间约束','原布局收益有限；更窄通道可缓解停滞，同时增加计算成本','演示：三方法生长回放、单树叶片与改向决策',[
  '最终结论有三点：线段约束有效控制穿墙；局部改向收益依赖布局和评价尺度；收益需要与额外计算成本一起衡量。',
  '现场演示先打开共同视角，切换生长轮次，再检查一次改向事件。如果没有图形窗口环境，可以播放两段从存档导出的 MP4。所有数据和复现命令随项目提供。'
],['deliverables/release_20261210/FINAL_REPORT.md','code/DEMO.md','deliverables/media/narrow_seed42.json','deliverables/media/corridor060_seed12.json'],30);
text(s,'Demonstration order','01　原狭窄场景的三方法同步回放\n\n02　更窄通道中 M1 停滞与 M2 拓展\n\n03　检查原方向、候选顺序与接受结果',64,226,1152,294,24);
text(s,'Handoff','代码与完整数据随项目提供，报告、讲稿和视频可离线查看',64,564,1152,60,18,muted);

const speakerMarkdown=['# 答辩讲稿与演示顺序（2026-12-10 整合版）','',`建议讲解约 ${Math.floor(notes.reduce((sum,n)=>sum+n.seconds,0)/60)} 分 ${notes.reduce((sum,n)=>sum+n.seconds,0)%60} 秒，另留约 1 分钟演示。页码对应本目录的 13 页 PPTX。每页备注保留讲稿和来源。`,''];
notes.forEach((n,i)=>{speakerMarkdown.push(`## 第 ${i+1} 页：${n.title}（约 ${n.seconds} 秒）`,'',...n.cues.flatMap(x=>[x,'']),`来源：${n.sources.map(x=>'`'+x+'`').join('；')}`,'');});
speakerMarkdown.push('## 演示操作','',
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
  '**宽度实验都是新证据吗？** 0.84 的 90 组复测不增加独立样本。M2+ 的种子 100–129 此后也属于已观察数据。','');
await fs.writeFile(path.join(OUT,'SPEAKER_NOTES.md'),speakerMarkdown.join('\n'),'utf8');
await fs.mkdir(path.join(BUILD,'slides'),{recursive:true});
for (const [i,slide] of presentation.slides.items.entries()) {
  const png=await presentation.export({slide,format:'png',scale:1});
  await fs.writeFile(path.join(BUILD,'slides',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
  console.log(`Rendered slide ${i+1}`);
}
const candidate=path.join(BUILD,'candidate.pptx');
await(await PresentationFile.exportPptx(presentation)).save(candidate);
const tableOwners=[2,3,5,6,7,9,10];
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:candidate,finalPath:path.join(OUT,'Constrained_Tree_Final.pptx'),pythonExecutable:process.env.CG_DOCUMENT_PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(ROOT,'run_outputs/release_20261210/presentation.validation.json')});
console.log(JSON.stringify(result));
