// Local editable PPTX build using the supplied Artifact Tool runtime.
// Environment: RUNTIME_NODE_MODULES, CG_DOCUMENT_PYTHON, CG_PRESENTATION_SKILL.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT = path.join(ROOT, 'deliverables');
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
const coverTitle = defineLayoutSlot(coverLayout,{name:'Title',type:'title',index:0,position:{left:80,top:178,width:1120,height:150},style:style(40,green,true)});
const coverSubtitle = defineLayoutSlot(coverLayout,{name:'Subtitle',type:'subtitle',index:1,position:{left:80,top:354,width:1120,height:84},style:style(20,muted)});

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
      cell.text.style={...style(size,r===0?'#FFFFFF':ink,r===0),alignment:'left',verticalAlignment:'middle'};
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
text(s,'Course','计算机图形学期末项目',80,72,1100,42,16,muted);
text(s,'Authors','Zhang Peng · Liu Weihan · Xu Shiwen',80,518,1100,46,18);
text(s,'Date','2026-12-09',80,578,1100,38,14,muted);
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

s=add('第 28 个候选首次绕开墙面','原狭窄场景 · seed 42 · 第 6 轮 · 父节点 15','来源：决策记录与实际查看器截图；共 24,542 次事件已核验',[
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

s=add('更窄通道中，直接拒绝可能提前停滞','净宽 0.60 · seed 12；事后选择的最低 M1 覆盖案例','来源：宽度实验 diagnostics/；全部 30 个种子均纳入统计',[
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

s=add('验证覆盖中心线，结论限定于测试布局','保留负结果、原始存档和独立评价，明确显示与计算的区别','来源：实验核验日志；代码测试；推进计划',[
  '验证包括碰撞边界、穿墙线段、全部候选失败、重复拒绝以及重放一致性。当前二十五项测试通过，两批各二百七十组存档指标已分别核验。',
  '局限包括轴对齐箱体、固定树冠和有限参数。粗细变化只是展示网格，没有进入碰撞计算。覆盖邻域并不等于真实叶面积或视觉自然度。候选评分型 M2 加号仍是可选后续，本次没有实现或声称验证。'
],['run_outputs/presentation_20261209/tests.log','run_outputs/followup_20261209/verification.json','run_outputs/width_study_20261209/verification.json','DEVELOPMENT_PLAN.md'],35);
text(s,'Panel heading verified','已验证',64,216,530,48,24,green,true);
text(s,'Verified scope','25 项测试通过\n存档指标与决策重放核验\n原宽度复测的 1,020 个数组一致\n视频直接读取存档轮次',64,294,530,280,21);
text(s,'Panel heading limits','适用边界',680,216,536,48,24,green,true);
text(s,'Limits','轴对齐箱体与有限参数组合\n覆盖率随评价距离变化\n显示粗细未参与碰撞\n不模拟叶面积或生物力学',680,294,536,280,21);

s=add('局部改向的价值取决于空间约束','原布局收益有限；更窄通道可缓解停滞，同时增加计算成本','演示入口：工作区启动脚本；deliverables/media/；code/DEMO.md',[
  '最终结论有三点：线段约束有效控制穿墙；局部改向收益依赖布局和评价尺度；收益需要与额外计算成本一起衡量。',
  '现场演示先打开共同视角，切换生长轮次，再检查一次改向事件。如果没有图形窗口环境，可以播放两段从存档导出的 MP4。所有数据和复现命令随项目提供。'
],['deliverables/FINAL_REPORT.md','code/DEMO.md','deliverables/media/narrow_seed42.json','deliverables/media/corridor060_seed12.json'],30);
text(s,'Demonstration order','01　原狭窄场景的三方法同步回放\n\n02　更窄通道中 M1 停滞与 M2 拓展\n\n03　检查原方向、候选顺序与接受结果',64,226,1152,294,24);
text(s,'Handoff','可复现代码 · 完整实验数据 · PDF 报告 · 可编辑幻灯片 · 两段 MP4',64,564,1152,60,18,muted);

const speakerMarkdown=['# 答辩讲稿与演示顺序','','建议总时长约 6 分 30 秒，可按课堂要求压缩。页码对应最终 PPTX。所有统计均来自本地存档；每页 PPT 备注内也保留讲稿与来源。',''];
notes.forEach((n,i)=>{speakerMarkdown.push(`## 第 ${i+1} 页：${n.title}（约 ${n.seconds} 秒）`,'',...n.cues.flatMap(x=>[x,'']),`来源：${n.sources.map(x=>'`'+x+'`').join('；')}`,'');});
speakerMarkdown.push('## 演示操作','','1. 双击工作区 `start_presentation_viewer.cmd`。先回到第 0 轮，再播放；说明三种方法共用输入和视角。','2. 双击 `start_width_viewer.cmd`，勾选 Garden view，展示净宽 0.60、seed 12 的停滞案例。','3. 在原 narrow / seed 42 中点击 Inspect M2 decision。第 1 个事件从 0 推进到 27、28 个候选；再看第 5 个全部阻挡事件。','4. 无法现场运行图形窗口时，播放 `media/narrow_seed42.mp4` 和 `media/corridor060_seed12.mp4`。两段都显示当前轮次和最终指标；无需网络。','','## 常见追问','','**M2 是不是更好？** 原主实验的覆盖差区间包含零；净宽 0.60 的平均覆盖改善较大，但仍有 7 个下降种子。结果依赖布局与尺度。','','**为何选择 seed 12？** 它是事后选出的最低 M1 覆盖案例，用于解释机制。统计保留全部 30 个种子，不能以该例代替平均结果。','','**粗枝看起来碰到墙，为什么说零碰撞？** 碰撞与覆盖使用保存的中心线。显示半径仅用于展示，没有进行实体枝条碰撞验证。','','**是否用评价点指导改向？** 没有。生成只使用吸引点和障碍物，独立评价点仅在生长结束后计算覆盖。','','**优化加速是否改变了树？** 750 个数组与旧实现完全一致。2.1–2.3 倍是 M2 自身的实现优化；当前 M2 仍比 M1 慢。','','**新实验增加了多少独立证据？** 宽度批次 270 组中，0.84 的 90 组是原 narrow 复测，不能重复计入独立种子。','','**下一步是什么？** 可选 M2+ 只改变候选选择规则，用生长时吸引点评分并以新种子验证；当前交付没有实现这个扩展。','');
await fs.writeFile(path.join(OUT,'SPEAKER_NOTES.md'),speakerMarkdown.join('\n'),'utf8');
await fs.mkdir(path.join(BUILD,'slides'),{recursive:true});
for (const [i,slide] of presentation.slides.items.entries()) {
  const png=await presentation.export({slide,format:'png',scale:1});
  await fs.writeFile(path.join(BUILD,'slides',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
  console.log(`Rendered slide ${i+1}`);
}
const candidate=path.join(BUILD,'candidate.pptx');
await(await PresentationFile.exportPptx(presentation)).save(candidate);
const tableOwners=[2,3,5,6,7,9];
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:candidate,finalPath:path.join(OUT,'Constrained_Tree_Final.pptx'),pythonExecutable:process.env.CG_DOCUMENT_PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(ROOT,'run_outputs/presentation_20261209/presentation.validation.json')});
console.log(JSON.stringify(result));
