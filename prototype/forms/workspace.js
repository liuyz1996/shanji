function cardButtons(v){
  return `<span class="item-tools">${act('star','star',v.star?'取消收藏':'加入收藏',v.id,16,v.star?'starred':'') }${act('item-menu','more','更多操作',v.id,17)}</span>`;
}
function itemTitle(v){
  return escapeHTML(v.name).replace(/(12\s?V)/g,'<strong>$1</strong>');
}
function material(v,wide=false){
  const style=v.type==='image'?v.image:v.type==='file'?'document':v.source==='wechat'?'quote':'memo';
  const smallTime=`<time>${escapeHTML(v.time)}</time>`;
  const tools=cardButtons(v);
  const head=`<div class="item-head">${chip(v)}${smallTime}${tools}</div>`;
  let content='';
  if(style==='board'||style==='diagram'){
    const visual=`<div class="thumb"><img draggable="false" src="${images[v.image]}" alt="${escapeHTML(v.name)}"><span class="on-image">${icon('expand',16)}</span></div>`;
    const boardName=`<div class="image-caption"><span>${v.linked?icon('link',15):icon('focus',15)}<b>${escapeHTML(v.name)}</b></span>
      <small>${v.linked?'关联原件':'图片'} · ${v.size}</small></div>`;
    content=style==='board'?`${tools}${visual}${boardName}`:`${head}${visual}`;
  } else if(style==='document'){
    content=`<div class="file-top">${fileArt(v)}${tools}</div><b>${escapeHTML(v.name)}</b>
    <div class="footline">${icon('link',13)}关联原件 · ${escapeHTML(v.size)}</div>`;
  } else {
    content=`${head}<p>${itemTitle(v)}</p>`;
  }
  return `<article class="material is-${style}${wide?' wide-tile':''}" data-record="${v.id}" data-act="detail" data-id="${v.id}" tabindex="0" role="group"
      aria-label="${escapeHTML(v.name)}" draggable="true">${content}</article>`;
}
function taskRow(v){
  return `<article class="task-line ${v.done?'finished':''}" data-act="detail" data-id="${v.id}" data-record="${v.id}" role="group" tabindex="0">
    ${act('complete',v.done?'done':'','切换完成状态',v.id,15,'tick'+(v.done?' checked':''))}
    ${v.image?`<img alt="任务缩略图" src="${images[v.image]}">`:''}
    <div class="task-caption"><b>${escapeHTML(v.name)}</b><small>${state.active===-1?'<span>'+escapeHTML(pathName(v.p))+'</span>':''}${chip(v)}
    ${v.due?`<em>${icon('calendar',13)}${escapeHTML(v.due)}</em>`:''}
    ${v.priority?'<em class="urgent">重要</em>':''}</small></div>${cardButtons(v)}</article>`;
}
function taskGroups(rows){
  return [0,1,2].map(g=>{
    const subset=rows.filter(v=>(v.done?2:v.later?1:0)===g).sort((a,b)=>Number(b.priority)-Number(a.priority));
    return `<div class="task-group" data-g="${g}"><header>${icon(['sun','calendar','circ'][g],17)}<b>${['今天','稍后','已完成'][g]}</b>
      <small>${subset.length}</small>${g!==2?act('new-task','plus','添加待办',g,16):''}</header>
      ${subset.length?subset.map(taskRow).join(''):'<span class="no-tasks">暂无任务</span>'}</div>`;
  }).join('');
}
function ribbon(){
  const active=state.active;
  const ids=state.pinned.slice(0,3);
  if(!ids.includes(active))ids.push(active);
  return `<div class="project-tabs" role="group" aria-label="常用项目">${ids.map((id,index)=>{
    const sel=id===active,p=getP(id);
    const duplicate=ids.filter(other=>cust(getP(other))===cust(p)).length>1;
    const title=id===-1?'总览':duplicate?pathName(id):cust(p);
    return `<button class="file-tab${sel?' chosen':''}" style="--pc:${projectAccent(id)};--order:${4-index}" data-act="${sel?'switch':'project'}" data-id="${id}" aria-pressed="${sel}" title="${escapeHTML(pathName(id))}">
    <svg class="folder-tab-shape" viewBox="0 0 210 60" preserveAspectRatio="none" aria-hidden="true"><path d="M0 60V21Q0 1 21 1H148Q164 1 171 17L183 43Q190 58 210 58V60Z"/></svg>
    <span>${icon(sel?'folderOpen':'folder',18)}<b>${escapeHTML(title)}</b>${sel?icon('down',13):''}</span></button>`;
  }).join('')}<button class="all-projects" data-act="switch">${icon('grid',15)}全部项目<span>${state.projects.length}</span>${icon('down',14)}</button></div>`;
}
function rail(){
  return `<nav class="category" aria-label="资料类别">${sections.map(([id,title,sym])=>`<button data-act="section" data-id="${id}" aria-pressed="${state.section===id}">${icon(sym,21)}<span>${title}</span>
  ${id==='todo'&&countOf(state.active,'todo')?`<small>${countOf(state.active,'todo')}</small>`:''}</button>`).join('')}</nav>`;
}
function queryBar(){
  return `<div class="find-field">${icon('search',16)}<input id="find" type="search" placeholder="查找资料" aria-label="查找资料" value="${escapeHTML(state.search)}">${state.searching?act('end-search','close','关闭搜索','',15):'<kbd>Ctrl F</kbd>'}</div>`;
}
function windowTools(){
  return `<div class="tools">${queryBar()}
  ${act('pin-window','pin',state.lock?'取消固定':'固定展开','',18,state.lock?'fixed':'')}
  ${act('menu','more','更多设置')}
  ${act('min','minus','收起到边缘')}</div>`;
}
function writeBar(){
  const ph={data:'记一句，或添加资料…',todo:'添加待办，回车保存…',star:'写下并收藏…',history:'补一条工作记录…'}[state.section];
  return `<form id="compose" autocomplete="off">${act('select-file','clip','关联样例文件')}
    <input id="quick" aria-label="快速记录" maxlength="1000" value="${escapeHTML(state.drafts[draftId()]||'')}" placeholder="${ph}">
    <button class="send" type="submit" aria-label="保存记录">${icon('send',18)}</button></form>`;
}
function boardGrid(rows){
  if(!rows.length)return '';
  const tail=rows.length>=6?6:0;
  if(!tail||state.search||rows[0].id!==1)return `<div class="free-grid">${rows.map(v=>material(v)).join('')}</div>`;
  return `<div class="tile-columns">
    <div>${material(rows[0])}${material(rows[5])}</div>
    <div>${material(rows[1])}${material(rows[2])}</div>
    <div>${rows.slice(3,5).map(v=>material(v)).join('')}${rows.length>6?material(rows[6]):''}</div>
  </div>${rows.length>7?`<div class="free-grid">${rows.slice(7).map(v=>material(v)).join('')}</div>`:''}`;
}
function listHTML(){
  const rows=listFor();
  const history=state.section==='history',todo=state.section==='todo';
  if(!rows.length && (!todo||state.search))return `<div class="zero">${icon(state.search?'search':history?'clock':'folderOpen',36)}<b>${state.search?'没有匹配的资料':'这里还没有'+modeName[state.section]}</b>
    <span>${state.search?'试试别的关键词':'用底部输入框记一句，或从上方选择收取场景'}</span></div>`;
  if(history)return `<div class="timeline">${rows.map(v=>`<button data-act="detail" data-id="${v.id}"><time>${escapeHTML(v.time)}</time><i></i><div><small>${escapeHTML(v.action)} · ${escapeHTML(pathName(v.p))}</small><b>${escapeHTML(v.title)}</b></div>${icon('chevron',16)}</button>`).join('')}</div>`;
  if(todo)return `<div class="task-groups">${taskGroups(rows)}</div>`;
  if(state.scene==='strip')return `<div class="film">${rows.map(v=>material(v,true)).join('')}</div>`;
  return boardGrid(rows);
}
function contentPane(){
  const list=$('#library');
  if(!list)return;
  const scroll=list.scrollTop,left=$('.film',list)?.scrollLeft||0;
  list.innerHTML=listHTML();
  list.scrollTop=scroll;
  const film=$('.film',list);
  if(film){
    film.scrollLeft=left;
    film.addEventListener('wheel',e=>{
      if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){film.scrollLeft+=e.deltaY;e.preventDefault()}
    },{passive:false});
  }
  const displayed=listFor();
  $('#counter').textContent=state.section==='todo'?displayed.filter(row=>!row.done).length:displayed.length;
}
function renderWorkspace(){
  const m=$('#manager'),strip=state.scene==='strip';
  m.className=strip?'strip-mode':'folder-mode';
  m.style.setProperty('--pc',projectAccent(state.active));
  applyDimensions();
  m.style.setProperty('--alpha',state.alpha/100);
  const active=getP(state.active);
  const title=state.active===-1?'全部项目':sub(active);
  const wrapTitle=`<div class="section-title">
    <button class="project-name" data-act="switch" title="切换项目">${strip?`<i class="proj-dot"></i>${escapeHTML(state.active===-1?'总览':cust(active))}${icon('chevron',14)}`:''}
    <b>${escapeHTML(title)}</b>${strip?icon('down',15):''}</button>
    <span>${modeName[state.section]} <em id="counter"></em></span></div>`;
  m.innerHTML=`<div class="manager-shell">
    ${strip?'':rail()}
    <div class="case">
      ${strip?'':ribbon()}
      <div class="folder-body"><div class="sheet-paper">
        <header class="window-bar" data-drag="window">${wrapTitle}
        ${strip?rail():''}${windowTools()}</header>
        <section id="library" class="scroll" aria-label="${modeName[state.section]}"></section>
        ${strip?'':writeBar()+'<span class="size-grip" title="拖动调整项目夹大小" data-drag="resize" aria-hidden="true"></span>'}
      </div></div>
    </div>
    ${strip?writeBar():''}
  </div>`;
  $('#quick').addEventListener('input',e=>{state.drafts[draftId()]=e.target.value});
  $('#compose').onsubmit=e=>{
    e.preventDefault();
    const content=$('#quick').value.trim();if(!content){$('#quick').focus();return}
    const part=state.section;
    state.drafts[draftId()]='';
    if(part==='history'){
      const rec={p:state.active,title:content,action:'手动记录',id:-1,time:now()};
      state.logs.unshift(rec);renderWorkspace();inform('已记入工作记录',{undo:()=>{state.logs=state.logs.filter(v=>v!==rec);redraw()}});return;
    }
    const row=addRecord({name:content,source:'manual',type:'text'},state.active===-1?-2:state.active,part);
    renderWorkspace();$('#quick').focus();receipt(row);
  };
  $('#find').addEventListener('focus',()=>{state.searching=true});
  $('#find').addEventListener('input',e=>{state.search=e.target.value;contentPane()});
  contentPane();
}
function project(id,part=state.section){
  deskFocus=null;
  state.active=id;state.section=part;state.origin='all';state.search='';state.searching=false;
  remember(id);closeSheet();if(!isPane())navigate('folder');else renderWorkspace();
}
function toggleRecord(id,key){
  const r=getItem(id);if(!r)return;
  r[key]=!r[key];historyRow(r,key==='done'?(r.done?'完成待办':'恢复待办'):(r.star?'加入收藏':'取消收藏'));
  const after=r[key];redraw();
  inform(key==='done'?(after?'待办已完成':'已恢复待办'):(after?'已加入收藏':'已取消收藏'),{
    undo:()=>{r[key]=!after;historyRow(r,'撤销变更');redraw()}
  });
}
function redraw(){
  if(isPane())renderWorkspace();
  renderEdge();
}
