// Every preview is built exclusively from the in-memory fixture being hovered.
const toolsIcon=(kind,sym,title,extra='')=>`<button type="button" class="peek-icon ${extra}" data-peek="${kind}" aria-label="${title}" title="${title}">${icon(sym,17)}</button>`;
const smallCommand=(kind,sym,name,extra='')=>`<button type="button" data-peek="${kind}" class="peek-cmd ${extra}">${icon(sym,16)}<span>${name}</span></button>`;
const peekHeader=(label,sub,stamp)=>`<header class="peek-head">
  <span class="peek-origin">${label}</span>${stamp?`<time>${escapeHTML(stamp)}</time>`:''}
  <i></i>${toolsIcon('pin','pin','固定预览','hold-preview') }${toolsIcon('close','x','关闭预览')}</header>`;
function fileSample(v){
  const xlsx=v.ext==='xlsx';
  if(xlsx) {
    const parts=[['F1','自恢复保险丝','2 A','1'],['D1','防反接二极管','SS34','1'],
      ['C1 / C2','滤波电容','100 μF','2'],['L1','电源电感','10 μH','1'],['J1','电源端子','2P','1']];
    return `<div class="peek-spreadsheet"><div>${icon('sheet',17)}物料清单 <small>示例</small></div>
      <table><thead><tr><th>位号</th><th>名称</th><th>规格</th><th>数量</th></tr></thead><tbody>
      ${parts.map(([a,b,c,d])=>`<tr><td>${a}</td><td>${b}</td><td>${c}</td><td>${d}</td></tr>`).join('')}
      </tbody></table></div>`;
  }
  return `<div class="peek-doc">
    <div><span>产品设计部</span><small>规格书 · 示例</small></div>
    <b>${escapeHTML((v.original||v.name).replace(/\.pdf$/i,''))}</b>
    <p>01　产品概述</p>
    <section class="doc-strokes"><i></i><i></i><i></i></section>
    <p>02　电气参数</p>
    <section class="doc-strokes"><i></i><i></i></section><span>01</span>
  </div>`;
}
function smallProject(p,fromEdge){
  const id=p.id, records=state.rows.filter(v=>v.p===id);
  const jobs=records.filter(v=>v.mode==='todo'&&!v.done);
  const recent=records.filter(v=>v.mode==='data');
  const line=(v)=>`<button class="preview-row" data-peek="item" data-row="${v.id}">
    ${v.image?`<img src="${images[v.image]}" alt="">`:`<i class="s-${v.source}">${icon(v.mode==='todo'?'circ':sourceIcons[v.source],17)}</i>`}
    <span>${escapeHTML(v.name)}</span><small>${escapeHTML(v.time)}</small></button>`;
  const body=`<div class="peek-project">
    <div class="project-readout"><div class="project-symbol">${icon('folderOpen',26)}</div>
    <div><strong>${escapeHTML(p.label.replaceAll(' / ',' › '))}</strong>
    <small>${recent.length} 份资料　·　${jobs.length} 个未完成待办</small></div></div>
    ${recent.length?'<div class="x-label">最近收取</div>'+recent.slice(0,2).map(line).join(''):''}
    ${jobs.length?'<div class="x-label">待办</div>'+jobs.slice(0,2).map(line).join(''):''}
    ${!recent.length&&!jobs.length?'<div class="peek-empty">这里还没有资料</div>':''}</div>`;
  surface.innerHTML=peekHeader('<i class="pc-mark"></i>项目预览','',null)+body;
  peekActions.innerHTML=smallCommand('visit','folderOpen','进入项目')+
      smallCommand('tasks','checkSquare','查看待办')+
      (fromEdge?smallCommand('all','grid','全部项目'):'');
}
function previewSource(node){
  if(node.matches('.file-tab,.etag')){
    const p=getP(node.dataset.id);
    return p?{mode:'project',p,key:'p'+p.id}:null;
  }
  if(node.matches('.shortcut[data-source]')){
    const value=dataSamples[node.dataset.source];
    return value?{mode:'sample',value,key:'s'+node.dataset.source}:null;
  }
  const v=getItem(node.dataset.record);
  return v?{mode:'record',value:v,key:'r'+v.id}:null;
}
function readSnapshot(v){
  if(v.image){
    return `<button class="peek-image ${v.image==='diagram'?'sheet-image-peek':'photo-peek'}" data-peek="expand" title="查看大图">
      <img src="${images[v.image]}" alt="${escapeHTML(v.name)}" draggable="false">
      <span>${icon('expand',16)}</span></button>`;
  }
  if(v.type==='file')return fileSample(v);
  const title=v.original||v.name;
  const text=escapeHTML(title).replace(/12\s?V/gi,t=>'<b>'+t+'</b>');
  return `<div class="preview-text type-${v.source}">
    ${v.person?`<div class="person"><span>${escapeHTML(v.person.slice(0,1))}</span><div><b>${escapeHTML(v.person)}</b><small>${escapeHTML(cust(getP(v.p)))}</small></div></div>`:icon(sourceIcons[v.source]||'text',25)}
    <p>${text}</p></div>`;
}
function composePreview(target,meta){
  const v=meta.value;
  const pc=meta.p?.id??v?.p??state.active;
  peek.style.setProperty('--cue',projectAccent(pc));
  peek.dataset.kind=meta.mode==='project'?'project':v.image||v.type;
  peek.setAttribute('aria-label',meta.mode==='project'?'项目预览':'资料预览');
  if(meta.mode==='project'){
    smallProject(meta.p,target.matches('.etag'));return;
  }
  const task=v.mode==='todo';
  let source=chip(v);
  if(task)source=icon('checkSquare',17)+'待办预览';
  const caption=task||v.image||v.type==='file'?escapeHTML(v.name):'';
  const info=task?[v.done?'已完成':v.later?'稍后':'今天',v.due,v.priority?'重要':'']:
    v.image?[v.dim,v.size,v.linked?'关联原件':'']:v.type==='file'?[v.ext?.toUpperCase(),v.size,'仅关联原件']:[];
  surface.innerHTML=peekHeader(source,'',v.time)+readSnapshot(v)+
    `<div class="peek-caption">
      ${caption?`<strong>${caption}</strong>`:''}
      <div>${icon(v.linked?'link':'folder',14)}
      <span>${meta.mode==='sample'?'桌面样例':escapeHTML(pathName(v.p))}</span>
      ${info.filter(Boolean).length?`<small>${info.filter(Boolean).map(escapeHTML).join(' · ')}</small>`:''}
      </div></div>`;
  if(meta.mode==='sample'){
    peekActions.innerHTML=smallCommand('take','bolt','收进闪记')+
      (v.image?smallCommand('expand','expand','放大'):'');return;
  }
  peekActions.innerHTML=smallCommand('detail','external',task?'任务详情':'查看详情')+
      (task?smallCommand('done','circ',v.done?'恢复待办':'完成'):smallCommand('todo','checkSquare','转待办'))+
      smallCommand('star','star',v.star?'已收藏':'收藏',v.star?'on-star':'');
}
function runCommand(cmd,elem,session){
  const data=session.meta,v=data.value;
  const projectId=data.p?.id;
  if(cmd==='pin'){lockPreview(!session.locked);return}
  if(cmd==='close'){dismiss(true);return}
  if(cmd==='expand'&&v?.image){
    dismiss(true,true);
    if(data.mode==='record'){openImage(v.id)}
    else {
      const root=$('#loupe');root.dataset.ref='sample';
      root.innerHTML=`<button type="button" class="zoom-out" data-act="unzoom" title="收起">
       <img src="${images[v.image]}" alt="${escapeHTML(v.name)}"><span>${escapeHTML(v.name)}　·　单击或按 Esc 返回</span></button>`;
      root.hidden=false;$('.zoom-out').focus({preventScroll:true});
    }
    return;
  }
  disposePreview();
  if(cmd==='all'){openSheet('switch');return}
  if(cmd==='take'){fromSource(data.key.slice(1));return}
  if(cmd==='visit'||cmd==='tasks'){
    project(projectId,cmd==='tasks'?'todo':'data');return;
  }
  if(cmd==='item')openSheet('detail',Number(elem.dataset.row));
  else if(cmd==='detail')openSheet('detail',v.id);
  else if(cmd==='todo')changePurpose(v,'todo');
  else if(cmd==='done')toggleRecord(v.id,'done');
  else if(cmd==='star')toggleRecord(v.id,'star');
}
