// Extend the existing editable deck, preserving imported slides and layouts.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const OUT=path.join(ROOT,'deliverables/release_20261210_extended');
const RECORD=path.join(ROOT,'run_outputs/release_20261210_extended');
const BUILD=path.join(OUT,'build');
const SOURCE=path.join(ROOT,'deliverables/release_20261210/Constrained_Tree_Final.pptx');
const SKILL=process.env.CG_PRESENTATION_SKILL;
const {FileBlob,PresentationFile}=await import(pathToFileURL(path.join(process.env.RUNTIME_NODE_MODULES,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const {makeSpeakerNotesParagraphs,finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const presentation=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
const original=[...presentation.slides.items];
const inspected=(await presentation.inspect({select:'$.slides[*]',include:['id','index','elements.name','elements.text','notes.text']})).records;
const data=JSON.parse(await fs.readFile(path.join(BUILD,'report_data.json'),'utf8'));
const FONT='Microsoft YaHei', green='#214D3C', ink='#25372F', muted='#52655B';
const style=(size,color=ink,bold=false)=>({typeface:FONT,fontSize:`${size}pt`,color,bold,insets:0,verticalAlignment:'top'});
const noteMap=new Map();
const oldSeconds=[25,40,40,35,40,35,40,40,35,45,30,30,30];
for (const [i,slide] of original.entries()) {
  const raw=inspected[i].notes.text;
  const [cueText,sourceText]=raw.replace(/^Notes\n/,'').split(/\n\n\nSources\n/);
  noteMap.set(slide.id,{cues:cueText.split('\n'),sources:sourceText.split('\n'),seconds:oldSeconds[i]});
}
function edit(slide,name,value) {
  const shape=slide.shapes.items.find(s=>s.name===name);
  shape.text=value;
}
function notes(slide,cues,sources,seconds) {
  slide.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});
  noteMap.set(slide.id,{cues,sources,seconds});
}
function text(slide,name,value,x,y,w,h,size=19,color=ink,bold=false) {
  const shape=slide.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{style:'solid',fill:'none',width:0}});
  shape.text=value;shape.text.style=style(size,color,bold);return shape;
}
function add(title,subtitle,source,cues,sources,seconds) {
  const slide=presentation.slides.add({layoutId:original[1].layout.id});
  slide.background.fill='#FFFFFF';
  slide.placeholders.getItem('Title').text=title;
  slide.placeholders.getItem('Subtitle').text=subtitle;
  slide.placeholders.getItem('Source footnote').text=source;
  notes(slide,cues,sources,seconds);return slide;
}
function table(slide,rows,widths) {
  const values=rows.map(row=>row.map(v=>v.replace(/\n/g,' ')));
  const tbl=slide.tables.add({rows:values.length,columns:values[0].length,left:64,top:220,width:1152,height:270,values,columnWidths:widths});
  tbl.borders.assign({style:'solid',fill:'#FFFFFF',width:1});
  values.forEach((row,r)=>{
    tbl.rows[r].height=270/values.length;
    row.forEach((value,c)=>{
      const cell=tbl.getCell(r,c);cell.fill=r===0?green:(r%2?'#F0F5F1':'#FAFCFA');
      cell.text.style={...style(16,r===0?'#FFFFFF':ink,r===0),alignment:r>0&&c>0?'right':'left',verticalAlignment:'middle'};
    });
  });
}

const layouts=add('三个不对称布局检验更广的适用范围','规则和坐标在运行前固定，新种子 200–229，连同开阔对照共 360 组',
  '来源：ASYMMETRIC_PROTOCOL.md；新布局 protocol.json',[
    '前面的宽度变化仍是对称双墙。这次另设左右出口错位、两面相邻墙和局部悬空屏障，保持方法和生长参数不变。',
    '种子二百到二百二十九此前没有参与方法开发。每个布局内部三方法共享输入和独立评价点，所有结果都保留，图片种子也提前固定。'
  ],['ASYMMETRIC_PROTOCOL.md','run_outputs/asymmetric_20261210/protocol.json'],30);
const layoutsData=[
  ['错位双墙',[[[-.45,-1.50],[-.30,.65]],[[.55,-.65],[.70,1.50]]],'两侧出口沿 y 方向错位'],
  ['L 形墙角',[[[.42,-1.00],[.57,1.10]],[[-.95,.95],[.57,1.10]]],'两面相邻墙限制不同方向'],
  ['局部悬空遮挡',[[[-.75,.35],[.90,.50]]],'屏障高度 z = 2.30–4.20'],
];
for (const [i,[label,boxes,caption]] of layoutsData.entries()) {
  const x=64+i*392, cx=x+170,cy=369,scale=76;
  text(layouts,`Panel heading ${i}`,label,x,204,340,44,23,green,true);
  layouts.shapes.add({name:`Canopy projection ${i}`,geometry:'ellipse',position:{left:cx-1.65*scale,top:cy-1.3*scale,width:3.3*scale,height:2.6*scale},fill:'#F0F5F1',line:{style:'solid',fill:'#ADC3B6',width:1}});
  boxes.forEach(([lo,hi],j)=>layouts.shapes.add({name:`Wall ${i}-${j}`,geometry:'rect',position:{left:cx+lo[0]*scale,top:cy-hi[1]*scale,width:(hi[0]-lo[0])*scale,height:(hi[1]-lo[1])*scale},fill:'#8C9995',line:{style:'solid',fill:'#52655B',width:1}}));
  layouts.shapes.add({name:`Trunk ${i}`,geometry:'ellipse',position:{left:cx-5,top:cy-5,width:10,height:10},fill:ink,line:{style:'solid',fill:ink,width:1}});
  text(layouts,`Layout explanation ${i}`,caption,x,508,350,62,17);
}
text(layouts,'Projection note','俯视投影示意：黑点为初始树干，灰色为障碍范围，浅绿为目标树冠',64,591,1152,45,17,muted);

const results=add('新布局未显示稳定的平均覆盖收益','主评价距离 0.30，每个布局 30 对种子，差值均为 M2−M1',
  '来源：新布局 statistics/paired_intervals.csv；各区间未作多重比较校正',[
    '三个平均覆盖差都略为正，但三个区间全部跨过零，每个布局有十三到十四个下降样本。因此仍不能确认稳定的平均收益。',
    'M1 和 M2 的二百四十组新增中心线保持零相交。与此同时，M2 平均增加约七十四、五十九和十二毫秒。次级距离零点四的错位双墙区间略正，但零点二下均值为负，说明尺度仍影响结论。'
  ],['run_outputs/asymmetric_20261210/statistics/paired_intervals.csv','run_outputs/asymmetric_20261210/summary.csv','run_outputs/asymmetric_20261210/sensitivity_summary.csv'],40);
table(results,data.asymmetric_rows,[180,230,330,180,232]);
text(results,'Collision result','M1 / M2：240 组新增中心线均零相交',64,529,1152,45,22,green,true);
text(results,'Coverage interpretation','每个布局仍有 13–14 个下降样本，改向的时间成本需要一并衡量',64,590,1152,43,18);

edit(original[11],'Verified scope','32 项算法、统计与显示测试\n新增 360 组新布局指标与重放核验\n120 组输入符合预定协议\n60 秒视频逐帧来源核对');
notes(original[11],[
  '本次新增三百六十组指标重算和确定性重放。所有节点、父节点、轮次批次和剩余吸引点都与保存结果一致，一百二十组输入符合预先固定的协议。',
  '这些检查验证了实现与实验记录的一致性。当前仍以中心线计算碰撞，实体枝条增粗和叶面积不在结论范围内。'
],['run_outputs/asymmetric_20261210/verification.json','run_outputs/asymmetric_20261210/input_replay_verification.json','run_outputs/tour_20261210/unittest.log','run_outputs/tour_20261210/media_verification.json'],30);

const tour=add('一分钟看完生长、改向与停滞','同一存档自动串联六幕，保留成功和失败事件',
  '来源：一分钟自动演示及其帧表；停滞案例为事后选取的 seed 12',[
    '下面播放一分钟导览。注意两个区别：改向并非每次成功，最后的明显改善案例也不代表所有种子。视频结束后回到结论页。'
  ],['deliverables/tour_20261210/README.md','run_outputs/tour_20261210/media_verification.json'],10);
tour.images.add({blob:new Uint8Array(await fs.readFile(path.join(OUT,'assets/tour.png'))),contentType:'image/png',alt:'Stored corridor example in guided tour',fit:'contain',position:{left:64,top:205,width:680,height:390}});
text(tour,'Tour timeline','00–08 秒　开阔一致性\n08–18 秒　碰撞对比\n18–28 秒　首个可行改向\n28–36 秒　所有候选受阻\n36–52 秒　同步生长\n52–60 秒　提前停滞案例',784,221,432,316,19);
text(tour,'Playback entry','播放本目录 media/guided_demo.mp4，或运行项目根目录 start_guided_demo.cmd',64,602,1152,42,16,muted);

edit(original[12],'Subtitle','原布局和三个新布局收益不稳定，更窄通道可缓解部分停滞');
edit(original[12],'Source footnote','来源：主实验、宽度实验、新布局配对统计与 M2+ 对照');
edit(original[12],'Demonstration order','线段约束有效控制测试布局中的新增穿墙\n\n覆盖收益依赖布局、随机输入与评价尺度\n\n局部改向增加计算成本，保留原 M2 与完整负结果');
edit(original[12],'Handoff','后续研究：定义枝条半径约束，固定新协议后用新种子验证');
notes(original[12],[
  '新布局没有改变核心判断：我们可以可靠执行中心线避障，但局部改向的收益具有条件性。更窄双墙中观察到的平均收益不能推广到任意庭院。',
  '下一步若继续研究，应单独定义带半径的碰撞约束并使用新的验证种子。当前交付保留全部正负结果，代码、报告和一分钟视频均可复现。'
],['run_outputs/asymmetric_20261210/REPORT.md','run_outputs/final_20261209/statistics/REPORT.md','run_outputs/width_study_20261209/REPORT.md','run_outputs/m2plus_20261209/REPORT.md'],25);
presentation.slides.reorder([...original.slice(0,10),layouts,results,original[10],original[11],tour,original[12]].map(s=>s.id));

const finalInspection=(await presentation.inspect({select:'$.slides[*]',include:['id','index','elements.name','elements.text','notes.text']})).records;
await fs.writeFile(path.join(BUILD,'extended_inspection.json'),JSON.stringify(finalInspection,null,2));
const total=presentation.slides.items.reduce((sum,s)=>sum+noteMap.get(s.id).seconds,0);
const md=['# 答辩讲稿：新布局与自动演示整合版','',`16 页幻灯片。建议讲解 ${Math.floor(total/60)} 分 ${total%60} 秒，另留 60 秒播放演示，合计约 ${Math.floor((total+60)/60)} 分 ${(total+60)%60} 秒。时间为建议预算，尚未进行课堂限时演练。`,''];
for (const [i,slide] of presentation.slides.items.entries()) {
  const n=noteMap.get(slide.id),title=finalInspection[i].elements.find(e=>e.name==='Title').text.replace(/\n/g,'');
  md.push(`## 第 ${i+1} 页：${title}（约 ${n.seconds} 秒）`,'',...n.cues.flatMap(c=>[c,'']),`来源：${n.sources.map(s=>'`'+s+'`').join('；')}`,'');
}
md.push('## 演示操作与接话','',
  '第 15 页讲解后播放本目录 media/guided_demo.mp4，或双击项目根目录 start_guided_demo.cmd。视频无音轨，可按以下时间表讲解。', '',
  '| 时间 | 讲解提示 |','|---|---|',
  '| 0–8 秒 | 没有障碍时三方法结果完全一致，说明它们共享生长机制。 |',
  '| 8–18 秒 | M0 穿墙，M1 拒绝，M2 尝试局部改向。 |',
  '| 18–28 秒 | 前 27 个方向受阻，第 28 个首次可行。 |',
  '| 28–36 秒 | 这个事件全部受阻，有限搜索也会失败。 |',
  '| 36–52 秒 | 三方法按相同轮次播放，M1 在这一案例中较早停滞。 |',
  '| 52–60 秒 | 该案例用于解释机制，整体结论仍看全部种子的配对统计。 |','',
  '结束后切回第 16 页。交互版空格暂停/继续，Previous/Next 切章节，Replay 重播。较慢电脑可直接使用备用视频。','',
  '## 常见追问','',
  '**三个新布局是否证明 M2 更好？** 没有。主距离下均值为正但区间均含零，每个布局仍有 13–14 个下降样本，且 M2 更耗时。','',
  '**为什么还保留 M2？** 它是 Proposal 的原方法，局部决策可解释，净宽 0.60 的固定设置下观察到较大平均收益。M2+ 评分没有显示稳定收益，因此不替换原策略。','',
  '**0.40 距离下错位双墙区间为正，如何解释？** 这是未做多重比较校正的次级探索结果，同布局 0.20 下均值为负，不能取代预先固定的 0.30 主判断。','',
  '**零相交是否包含树干厚度和叶子？** 不包含。现有约束只检验中心线。叶片省略、增粗和柔影属于显示层。','',
  '**新布局能代表所有庭院吗？** 不能。三个布局是预先指定的案例，区间刻画种子差异，不涵盖任意场景。','',
  '**为何演示选 seed 12？** 它是已有结果中事后选择的最低 M1 覆盖案例，帮助解释停滞。正式统计保留全部种子。','',
  '**以后还用 200–229 调参吗？** 这批种子已经观察过。新的方法验证应另设协议和新种子。','',
  '**显示性能优化能降低生成时间吗？** 两者分开计量。枝叶批量构网与顶点更新提升回放速度，不改变 grow() 的实验时间或输出骨架。','');
await fs.writeFile(path.join(OUT,'SPEAKER_NOTES.md'),md.join('\n'),'utf8');
await fs.mkdir(path.join(BUILD,'slides'),{recursive:true});
for (const [i,slide] of presentation.slides.items.entries()) {
  const png=await presentation.export({slide,format:'png',scale:1});
  await fs.writeFile(path.join(BUILD,'slides',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
  console.log(`Rendered slide ${i+1}`);
}
const candidate=path.join(BUILD,'candidate.pptx');
await(await PresentationFile.exportPptx(presentation)).save(candidate);
const tableOwners=[2,3,5,6,7,9,10,12];
const final=await finalizePresentation({workspaceDir:ROOT,candidatePath:candidate,finalPath:path.join(OUT,'Constrained_Tree_Extended.pptx'),
  pythonExecutable:process.env.CG_DOCUMENT_PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--cover-role','preserve',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
  sourcePresentationPath:SOURCE,requestedSlideCount:16,requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:[],
  fontPolicy:{basis:'reference',families:[FONT],referencePath:SOURCE,referenceSha256:crypto.createHash('sha256').update(await fs.readFile(SOURCE)).digest('hex')},
  verifyArtifactToolImport:true,receiptPath:path.join(RECORD,'presentation.validation.json')});
console.log(JSON.stringify(final));
