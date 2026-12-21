'use strict';
// Synthetic library. File labels and paths never address a real disk.
const paneNames={all:'全部资料',inbox:'待整理',tasks:'待办',stars:'收藏',trash:'回收站'};
const kinds={image:'图片',sheet:'表格',pdf:'PDF',chat:'微信',mail:'邮件',doc:'文档',note:'笔记',link:'链接'};
const originNames=['全部来源','微信','邮件','文件','截图','网页','手动'];
const rawRows=[
 // Type, name, project, origin, source detail, text, flags, preview
 ['image','12V 电源板样机.jpg',0,'文件','1.8 MB','样机正面，已标记电源输入端和灯组接口。第二轮评审时与原理图一起核对。','★','board'],
 ['chat','电源改成 12V，请重新报价。',7,'微信','林工','客户需要在明天上午确认更新后的报价和交付时间。','!'],
 ['sheet','控制器报价单 V3.xlsx',7,'文件','128 KB','本次报价含试产物料与样机费用。更新后发给客户复核。','★'],
 ['mail','照明样品寄送确认',1,'邮件','王经理','第二批灯具样品请周五寄出，共两套。请附上色温和亮度测试结果。','!'],
 ['pdf','门禁控制器规格书.pdf',6,'文件','642 KB','门禁主控板技术规格 · Rev 2.1。含外形、安装孔位与接口说明。',''],
 ['image','调光曲线测试.png',1,'截图','265 KB','两轮调光测试记录。蓝色为本次样板数据。','','graph'],
 ['note','本周项目评审要点',null,'手动','随手写','需要确认结构、电气和报价三个部分。周四前把变更点汇总发给项目组。','!'],
 ['chat','门锁主板尺寸保持不变',2,'微信','周工','门锁主板尺寸保持不变，接口往左移 2 mm。',''],
 ['doc','照明方案评审纪要.docx',1,'文件','96 KB','会议已确定先核对亮度和色温，保留两套样机供现场对照。','★'],
 ['link','连接器选型参考',0,'网页','设计资料库','选型时请比对采购清单中的料号与板端插头间距。',''],
 ['sheet','物料清单 BOM.xlsx',2,'文件','112 KB','核对新版本的端子、线材和交期。','!'],
 ['mail','试产计划调整',null,'邮件','张经理','试产时间调整至下周二，待确认工装到厂时间。',''],
 ['image','灯具实测.png',1,'截图','264 KB','照明样机的外观示意和安装方向。','','lamp'],
 ['pdf','12V 电源原理图.pdf',0,'文件','286 KB','客户确认改版后归档的电源设计说明。页面为模拟缩略图。','★'],
 ['chat','首批试产先安排五十套',8,'微信','周工','五十套试产后先做小批验证，再确认正式投产的数量。',''],
 ['sheet','报价单.xlsx',8,'文件','124 KB','恒大电子 · 商务。首轮报价待确认。',''],
 ['note','跟进门禁样板的交期',6,'手动','随手写','供应商来电确认可按原约定日期交付。','!✓'],
 ['mail','包装印刷稿定版',9,'邮件','林工','蓝牙音箱的彩盒改用第二套方案，说明书沿用现有版本。',''],
 ['doc','测试工装需求.docx',0,'文件','78 KB','样机功能测试工装的工位和数量需求。',''],
 ['link','供应商资料目录',null,'网页','采购资料','原材料、报价记录和交付周期的分类目录。',''],
 ['note','首轮硬件评审',38,'手动','项目记录','讨论范围包括电源、门禁和结构设计。',''],
 ['chat','灯具色温方案已确认',1,'微信','王经理','请随样板附上测试数据。','!✓'],
 ['pdf','温控面板设计说明.pdf',5,'文件','351 KB','温控面板的外观、按键及安装说明。',''],
 ['mail','控制板验证反馈',3,'邮件','顾工','电源模块的验证反馈，请安排项目复查。','']
];
function newLibrary(){
  const projects=makeProjects(), clock=Date.now();
  const rows=rawRows.map(([kind,title,projectId,origin,from,body,flags,asset],index)=>({
    id:index+1,kind,title,projectId,origin,from,body,asset,note:'',raw:title,
    file:origin==='文件',star:flags.includes('★'),task:flags.includes('!'),
    done:flags.includes('✓'),deleted:false,time:clock-(index<6?(index*21+4)*60000:((index-5)*5+13)*3600000)
  }));
  return {projects,rows,pins:[7,1,2],recent:[0,3,4,6,9,12],nextId:rows.length+1,nextProject:projects.length,
    nav:'all',view:'list',mode:'type',source:'全部来源',sort:'time',direction:-1,selected:[1],focus:1,rangeBase:1,
    openFolders:new Set([38]),multi:false,side:'auto',inspector:true,drawer:'',past:[],future:[],undo:[],
    state:'shown',dock:'',pin:false,max:false,rect:null,unmax:null,dialog:'',review:false,scene:'chat',sample:'0'};
}
function catById(model,id){
  return model.projects.find(p=>p.id===id);
}
function inCategory(m,r,id){
  return catById(m,r.projectId)?.path.some(p=>p.id===id) || false;
}
function categoryLabel(m,id){return catById(m,id)?.label || '待整理';}
function byView(m,r,nav=m.nav){
  if(nav==='trash')return r.deleted;
  if(r.deleted)return false;
  if(typeof nav==='number')return inCategory(m,r,nav);
  if(nav==='inbox')return r.projectId===null;
  if(nav==='stars')return r.star;
  if(nav==='tasks')return r.task;
  return true;
}
function stamp(time,verbose=false){
  const t=new Date(time),now=new Date(),two=n=>String(n).padStart(2,'0');
  const diff=Math.round((new Date(now.getFullYear(),now.getMonth(),now.getDate())-new Date(t.getFullYear(),t.getMonth(),t.getDate()))/86400000);
  const h=two(t.getHours())+':'+two(t.getMinutes());
  return verbose?t.getFullYear()+'-'+two(t.getMonth()+1)+'-'+two(t.getDate())+' '+h:
    diff===0?h:diff===1?'昨天':two(t.getMonth()+1)+'-'+two(t.getDate());
}
function filteredRows(m,query){
  const needle=query.normalize('NFKC').toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  return m.rows.filter(r=>{
    if(!byView(m,r)||m.source!=='全部来源'&&m.source!==r.origin)return false;
    const target=[r.title,r.raw,r.from,r.origin,r.body,r.note,kinds[r.kind],categoryLabel(m,r.projectId)].join(' ').normalize('NFKC').toLocaleLowerCase();
    return needle.every(value=>target.includes(value));
  }).sort((a,b)=>{
    const value=r=>m.sort==='projectId'?categoryLabel(m,r.projectId):r[m.sort];
    const diff=m.sort==='time'?a.time-b.time:String(value(a)).localeCompare(String(value(b)),'zh-CN',{numeric:true});
    return (diff||a.id-b.id)*m.direction;
  });
}
function checkpoint(m){
  m.undo.push({rows:m.rows,projects:m.projects,recent:m.recent,pins:m.pins,selected:[...m.selected],focus:m.focus});
  if(m.undo.length>60)m.undo.shift();
}
function revert(m){
  const last=m.undo.pop();
  if(!last)return false;
  Object.assign(m,last);
  if(typeof m.nav==='number'&&!catById(m,m.nav))m.nav='all';
  m.openFolders=new Set([...m.openFolders].filter(id=>catById(m,id)));
  return true;
}
function changeRows(m,ids,fn){
  if(!ids.length || !m.rows.some(r=>ids.includes(r.id)))return false;
  checkpoint(m);
  m.rows=m.rows.map(r=>ids.includes(r.id)?{...r,...fn(r)}:r);
  return true;
}
function addProject(m,name,parent){
  const id=m.nextProject++;
  const p=ProjectSearch.project(id,parent,name,id+1,parent?.color??id%folders.length);
  m.projects=[...m.projects,p];
  if(parent)for(const item of parent.path)m.openFolders.add(item.id);
  return p;
}
function importRows(m,sources,action){
  const {projectId,purpose,draft}=action;
  if(!sources.length||!['资料','待办','收藏'].includes(purpose))return null;
  if(!draft&&projectId!==null&&!catById(m,projectId))return null;
  const parent=draft?.parent||null;
  if(parent&&!m.projects.includes(parent))return null;
  const name=draft?.name?.trim()||'';
  if(draft && !ProjectSearch.compact(name))return null;
  const found=draft&&m.projects.find(p=>p.parent===parent&&ProjectSearch.compact(p.name)===ProjectSearch.compact(name));
  checkpoint(m);
  const dest=draft?(found||addProject(m,name,parent)).id:projectId;
  const items=sources.map(source=>{
    if(source.shot){
      return {id:m.nextId++,title:source.text,raw:source.text,body:'',kind:'image',origin:'截图',
        from:'微信 · '+source.shot.info,projectId:dest,shot:source.shot,asset:'screenshot',
        time:Date.now(),file:false,star:purpose==='收藏',task:purpose==='待办',done:false,deleted:false,note:''};
    }
    const image=source.kind==='image';
    const file=source.scene==='files';
    const kind=image?'image':file?(source.icon==='sheet'?'sheet':'pdf'):source.scene==='doc'?'note':source.scene;
    const text=source.text.trim();
    return {id:m.nextId++,title:source.scene==='mail'?source.title:text.slice(0,100),raw:text,kind,origin:sceneNames[source.scene]||'手动',
      from:source.client+' · '+source.title,body:text,projectId:dest,asset:image?'lamp':'',time:Date.now(),file,star:purpose==='收藏',task:purpose==='待办',done:false,deleted:false,note:''};
  });
  if(dest!==null)m.recent=[dest,...m.recent.filter(id=>id!==dest)];
  m.rows=items.concat(m.rows);
  return {items,dest,created:!!draft&&!found};
}
