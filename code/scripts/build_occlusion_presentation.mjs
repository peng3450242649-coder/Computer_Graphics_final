// Extend the saved 16-slide deck with a source-derived occlusion sensitivity slide.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const OUT=path.join(ROOT,'deliverables/release_occlusion_20261216');
const RECORD=path.join(ROOT,'run_outputs/release_occlusion_20261216');
const SOURCE=path.join(ROOT,'deliverables/release_20261210_extended/Constrained_Tree_Extended.pptx');
const SKILL=process.env.CG_PRESENTATION_SKILL;
const {FileBlob,PresentationFile}=await import(pathToFileURL(path.join(process.env.RUNTIME_NODE_MODULES,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const {makeSpeakerNotesParagraphs,finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
await fs.mkdir(OUT,{recursive:true});await fs.mkdir(RECORD,{recursive:true});
const deck=await PresentationFile.importPptx(await FileBlob.load(SOURCE));
const original=[...deck.slides.items];
const slide=deck.slides.add({layoutId:original[1].layout.id});
slide.background.fill='#FFFFFF';
slide.placeholders.getItem('Title').text='墙体遮挡会改变部分覆盖结论';
slide.placeholders.getItem('Subtitle').text='同一批树与评价点，覆盖距离 0.30，差值为 M2−M1';
slide.placeholders.getItem('Source footnote').text='来源：墙体遮挡敏感性分析，各布局 30 个配对种子';
const specs=[['final_20261209','one-wall','单墙'],['width_study_20261209','corridor-0.84','净宽 0.84'],['width_study_20261209','corridor-0.60','净宽 0.60'],['width_study_20261209','corridor-1.20','净宽 1.20'],['asymmetric_20261210','offset-walls','错位双墙'],['asymmetric_20261210','l-corner','L 形墙角'],['asymmetric_20261210','partial-screen','悬空遮挡']];
const csv=async f=>{const lines=(await fs.readFile(f,'utf8')).trim().split(/\r?\n/);const keys=lines.shift().replace(/^\uFEFF/,'').split(',');return lines.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))};
const rows=[['布局','原覆盖差','遮挡覆盖差','遮挡 95% 区间']];
const signed=x=>(+x>=0?'+':'')+(+x).toFixed(3);
for(const [folder,scene,label] of specs){const data=await csv(path.join(ROOT,'run_outputs/review_20261214',folder,'summary.csv'));const a=data.find(r=>r.scene===scene&&r.metric==='original'),b=data.find(r=>r.scene===scene&&r.metric==='visible');rows.push([label,signed(a.mean_pp),signed(b.mean_pp),`[${signed(b.ci95_lower)}, ${signed(b.ci95_upper)}]`]);}
const table=slide.tables.add({rows:rows.length,columns:4,left:64,top:195,width:1152,height:320,values:rows,columnWidths:[248,230,260,414]});
table.borders.assign({style:'solid',fill:'#FFFFFF',width:1});
for(let r=0;r<rows.length;r++){table.rows[r].height=40;for(let c=0;c<4;c++){const cell=table.getCell(r,c);cell.fill=r===0?'#214D3C':(r%2?'#F0F5F1':'#FAFCFA');cell.text.style={typeface:'Microsoft YaHei',fontSize:'16pt',color:r===0?'#FFFFFF':'#25372F',bold:r===0,insets:0,alignment:r>0&&c>0?'right':'left',verticalAlignment:'middle'};}}
function txt(name,value,y,size,color='#25372F'){const shape=slide.shapes.add({name,geometry:'textbox',position:{left:64,top:y,width:1152,height:42},fill:'none',line:{style:'solid',fill:'none',width:0}});shape.text=value;shape.text.style={typeface:'Microsoft YaHei',fontSize:`${size}pt`,color,insets:0,verticalAlignment:'top'};}
txt('Interpretation','净宽 0.60 仍为正差，多个布局的覆盖差转负。单位：百分点。',535,19);
txt('Qualification','事后敏感性分析，未作多重比较校正；最近点可见性是保守近似。',587,16,'#52655B');
slide.speakerNotes.text=makeSpeakerNotesParagraphs({cues:['原指标只看距离，隔墙但足够近的评价点也算覆盖。补充定义还要求评价点到每条枝段最近点的连线不碰墙，任一合格枝段即可。','同一批存档重新评价。净宽 0.60 的差值仍为正，而净宽 0.84 转负；不同布局对指标定义的敏感程度不同。','该分析为事后探索，未做多重比较校正。仅检查每条枝段的最近点，未搜索更远的可见位置，因此是保守近似。'],sources:['run_outputs/review_20261214/README.md','run_outputs/review_20261214/final_20261209/summary.csv','run_outputs/review_20261214/width_study_20261209/summary.csv','run_outputs/review_20261214/asymmetric_20261210/summary.csv']});
const conclusion=original[15];
const shape=conclusion.shapes.items.find(s=>s.name==='Demonstration order');
shape.text='线段约束有效控制测试布局中的新增穿墙\n\n覆盖收益依赖布局、随机输入和评价方式\n\n遮挡分析显示部分布局差值转负';
conclusion.speakerNotes.text=makeSpeakerNotesParagraphs({cues:['中心线避障在测试中有效。极窄通道中观察到的收益随覆盖定义改变，但在遮挡分析中仍为正；部分其他布局则转负。','遮挡分析属于事后探索，不能替代预先固定的原指标。下一步可定义包含枝条半径的碰撞规则并使用新种子。'],sources:['run_outputs/review_20261214/README.md','run_outputs/width_study_20261209/REPORT.md','run_outputs/asymmetric_20261210/REPORT.md']});
deck.slides.reorder([...original.slice(0,15),slide,original[15]].map(s=>s.id));
await fs.writeFile(path.join(RECORD,'occlusion_rows.json'),JSON.stringify(rows,null,2));
const candidate=path.join(RECORD,'candidate.pptx');await(await PresentationFile.exportPptx(deck)).save(candidate);
const owners=[2,3,5,6,7,9,10,12,16];
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:candidate,finalPath:path.join(OUT,'Constrained_Tree_Occlusion.pptx'),pythonExecutable:process.env.CG_DOCUMENT_PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--cover-role','preserve',...owners.flatMap(n=>['--require-native-table-slide',String(n)])],sourcePresentationPath:SOURCE,requestedSlideCount:17,requiredNativeTableOwnerSlides:owners,requiredNativeChartOwnerSlides:[],fontPolicy:{basis:'reference',families:['Microsoft YaHei'],referencePath:SOURCE,referenceSha256:crypto.createHash('sha256').update(await fs.readFile(SOURCE)).digest('hex')},verifyArtifactToolImport:true,receiptPath:path.join(RECORD,'presentation.validation.json')});
console.log(JSON.stringify({finalPath:result.finalPath,sha:result.finalSha256}));
