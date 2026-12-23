// Embed assets once. Cards reference page-owned Blob URLs, never file paths.
for(const [id,src] of Object.entries(images)){
  const comma=src.indexOf(',');
  const bytes=Uint8Array.from(atob(src.slice(comma+1)),ch=>ch.charCodeAt(0));
  const type=src.slice(5,src.indexOf(';'));
  images[id]=URL.createObjectURL(new Blob([bytes],{type}));
}
const scenes=[
  ['desk','桌面','monitor'],['text','收文字','chat'],['shot','收截图','focus'],
  ['file','收文件','folder'],['folder','项目夹','folderOpen'],['strip','资料带','strip']
];
const sections=[['data','资料','layers'],['todo','待办','checkSquare'],['star','收藏','star'],['history','记忆','clock']];
const sources={wechat:'微信',photo:'图片',file:'文件',snap:'截图',mail:'邮件',word:'文档',manual:'手动',link:'网页'};
const sourceIcons={wechat:'wechat',photo:'picture',file:'doc',snap:'focus',mail:'mail',word:'note',manual:'pencil',link:'link'};
const modeName={data:'资料',todo:'待办',star:'收藏',history:'记忆'};
const homeId=6,otherId=1;
const askText='电源从 24V 改为 12V，请按新方案重新报价。';
const initialDraft='本轮样机采用可调光驱动器。首轮光学测试已经完成，下一步核对低亮度下的稳定性和色温偏差。';
const blankFile={source:'file',type:'file',size:'186 KB',name:'门禁控制板 BOM V3.xlsx',ext:'xlsx',linked:true};
const photo={source:'file',type:'image',name:'控制板样机.png',image:'board',size:'2.48 MB',dim:'1448 × 1086',linked:true};
const shot={source:'snap',type:'image',name:'12V 电源输入保护与滤波',image:'diagram',dim:'1200 × 630',size:'58 KB',linked:false};
const dataSamples={
  message:{source:'wechat',type:'text',name:askText,person:'林工',when:'10:42'},
  mail:{source:'mail',type:'text',name:'请核对接口定义，周五前将图纸和新报价一并发给我。',person:'林工'},
  doc:{source:'word',type:'text',name:initialDraft},photo,shot,bom:blankFile,
  pdf:{source:'file',type:'file',name:'门禁产品规格书.pdf',ext:'pdf',size:'2.1 MB',linked:true}
};
const mint='#169e82',cobalt='#336ced';
function initial(){
  const rows=[];
  function seed(id,p,kind,time,extra={}){
    rows.push({id,p,mode:'data',star:false,done:false,later:false,priority:false,due:'',note:'',time,...dataSamples[kind],...extra});
  }
  seed(1,6,'photo','10:46',{star:true});
  seed(2,6,'message','10:42',{star:true});
  seed(3,6,'shot','10:18');
  seed(4,6,'bom','09:56');
  seed(5,6,'pdf','09:32');
  seed(6,6,'mail','昨天',{name:'周五前请寄出两套样机，附上测试报告。'});
  seed(19,6,'doc','昨天',{name:'接口位置向左移动 2 mm。',source:'manual'});
  seed(7,6,'message','10:42',{mode:'todo',name:'更新 12V 电源方案报价',original:askText,priority:true,star:true});
  seed(8,6,'photo','10:26',{mode:'todo',name:'核对样机接口位置',original:photo.name,due:'明天'});
  seed(9,6,'mail','09:25',{mode:'todo',name:'提交第二轮测试报告',later:true,due:'周五'});
  seed(10,6,'message','昨天',{mode:'todo',name:'确认首批样机数量',done:true});
  seed(11,1,'message','10:15',{person:'王经理',name:'照明样机需要两套，色温改为 4000 K。',star:true});
  seed(12,1,'doc','09:08',{name:initialDraft});
  seed(13,1,'pdf','昨天',{name:'照明光学测试报告.pdf'});
  seed(14,1,'mail','10:08',{name:'复核调光范围',mode:'todo'});
  seed(15,2,'message','09:51',{name:'门锁主板外形不变，接口左移 2 mm。',person:'周工'});
  seed(16,2,'photo','09:45',{name:'主板结构样机.png'});
  seed(17,7,'bom','09:42',{name:'初版报价清单.xlsx'});
  seed(18,7,'mail','09:18',{name:'报价更新后请发采购部。'});
  return {projects:makeProjects(),pinned:[6,1,2],recent:[7,3,4,5,0,8],active:6,section:'data',rows,
    logs:[{p:6,title:rows[0].name,action:'关联原件',time:'10:46',id:1},{p:6,title:askText,action:'收下微信消息',time:'10:42',id:2},
      {p:6,title:shot.name,action:'收下截图',time:'10:18',id:3},{p:6,title:blankFile.name,action:'关联报价清单',time:'09:56',id:4}],
    drafts:{},draft:initialDraft,scene:'folder',before:'desk',dock:'right',dockY:.45,lock:false,
    clip:'shot',key:'Alt',trigger:'double',alpha:96,search:'',searching:false,origin:'all',serial:30};
}
let state=initial(),capture=null,pick=null,modal=null,savedSelection=null,toastTimer=0,undoAction=null;
let trigger=SJPress.create(), pendingReturn=null,modalPicker=null, notice=null;
const getP=id=>state.projects.find(p=>p.id===Number(id));
const getItem=id=>state.rows.find(r=>r.id===Number(id));
const cust=p=>p?.parent?.name||p?.name||'未分类';
const sub=p=>p?.parent?p.name:(p?'全部资料':'未分类');
const pathName=id=>id===-1?'全部项目':getP(id)?.label.replaceAll(' / ',' › ')||'未分类';
const projectAccent=id=>[cobalt,mint,'#d57637','#8559c2','#417fb2','#aa607a'][getP(id)?.color]||'#72849d';
const num=i=>String(i).padStart(2,'0');
const now=()=>{const d=new Date();return num(d.getHours())+':'+num(d.getMinutes())};
const shownKey=()=>state.key==='Control'?'Ctrl':state.key;
const isPane=()=>['folder','strip'].includes(state.scene);
const draftId=()=>state.active+'-'+state.section;
function remember(p){
  if(p>=0)state.recent=[p,...state.recent.filter(i=>i!==p)];
}
function pin(id,replace){
  if(state.pinned.includes(id))state.pinned=state.pinned.filter(i=>i!==id);
  else if(state.pinned.includes(replace)){
    state.pinned=state.pinned.map(p=>p===replace?id:p);
    remember(replace);
  }else if(state.pinned.length<3)state.pinned.push(id);
  if(!capture)redraw();
  return state.pinned;
}
function createProject(draft){
  let label=ProjectSearch.compact(draft.label);
  const existing=state.projects.find(p=>ProjectSearch.compact(p.label)===label);
  if(existing)return existing.id;
  const id=state.projects.length,parent=draft.parent||null;
  state.projects.push(ProjectSearch.project(id,parent,draft.name,id+1,parent?.color??id%6));
  return id;
}
function historyRow(row,action){
  state.logs.unshift({p:row.p,id:row.id,title:row.name,action,time:now()});
}
function addRecord(v,p,how){
  const title=how==='todo' && v.type==='image'?'核对'+(v.source==='snap'?'截图':'图片')+' · '+now():v.name;
  const row={...v,id:state.serial++,p,mode:how==='todo'?'todo':'data',star:how==='star',time:now(),
    done:false,later:false,priority:false,due:'',name:title,original:v.name};
  state.rows.unshift(row);
  remember(p); historyRow(row, '收为'+modeName[how]);return row;
}
function listFor(p=state.active,section=state.section){
  const text=state.search.trim().toLowerCase();
  return (section==='history'?state.logs:state.rows).filter(r=>(p===-1||r.p===p)&&
    (section==='history'||(section==='star'?r.star:r.mode===section))&&
    (state.origin==='all'||section==='history'||r.source===state.origin)&&
    (!text||[r.name,r.original,r.title,r.note,r.person,pathName(r.p)].join(' ').toLowerCase().includes(text)));
}
function countOf(id,part){return state.rows.filter(r=>(r.p===id||id===-1)&&(part==='todo'?r.mode==='todo'&&!r.done:r.mode==='data')).length}
function fileArt(v){
  const ext=v.ext||'png';
  return `<span class="file-art f-${ext}">${icon(ext==='xlsx'?'sheet':ext==='png'?'picture':'doc',26)}<i>${ext.toUpperCase()}</i></span>`;
}
function chip(v){
  return `<span class="channel s-${v.source}">${icon(sourceIcons[v.source],15)}${sources[v.source]}${v.person?' · '+escapeHTML(v.person):''}</span>`;
}
