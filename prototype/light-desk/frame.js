// New hierarchy. The project collection is navigation, the reading surface
// belongs to one project. No individual material is a separate card.
Object.assign(ICONS,{
  emptyCircle:'<circle cx="12" cy="12" r="9.4"/>',
  inboxFlow:'<path d="M3 13 6.5 5h11l3.5 8v5q0 2-2 2H5q-2 0-2-2z"/><path d="M3 13h5l2 3h4l2-3h5"/>',
  archived:'<path d="M4 5h16v15H4zM8 2h8M8 10h8m-8 5h5"/>',
  shrinkFlow:'<path d="M4 5h16v10H4zM8 19.5h8"/>',
  dotMore:'<path stroke-width="3.1" d="M5 12h.05M12 12h.05M19 12h.05"/>',
  pushright:'<path d="M6 5h12M6 12h12M6 19h8"/>',
  sidePane:'<rect x="3" y="4" width="18" height="16" rx="4"/><path d="M10 4v16"/>',
  control:'<path d="M4 7h5m4 0h7M4 17h9m4 0h3"/><circle cx="11" cy="7" r="2.2"/><circle cx="15" cy="17" r="2.2"/>',
  dockPill:'<rect x="2.5" y="7" width="19" height="10" rx="5"/><circle cx="7.5" cy="12" r="1.4" fill="currentColor"/>',
  littleArrow:'<path d="M6 9l6 6 6-6"/>',
  smallRight:'<path d="m9 6 6 6-6 6"/>'
});
const lightSymbol=(sz=36)=>`<svg class="light-symbol" width="${sz}" height="${sz}" viewBox="0 0 42 42" fill="none" aria-hidden="true">
  <path d="M5.1 27.6C.4 12.3 11.4.2 28.8 1.6c7.2.6 12.8 8 11.4 17.6C38.4 32.6 31 40.5 18.3 40 12.7 39.7 6.9 35.1 5.1 27.6Z" fill="url(#oceanLogo)"/>
  <path d="M6.2 29C12.1 20.6 25.3 30.2 39.2 13.5c1.4 10.7-5 24.7-19.6 26.3C12 39.8 8.1 35 6.2 29Z" fill="#00645d" opacity=".27"/>
  <path d="M22.7 8.6c1.3-1.2 2.6-.5 2.3.9l-2.2 8.1 6.9-.2c1.6-.1 2.1 1.3 1.1 2.4l-13 13.1c-1.3 1.1-2.7.4-2.3-1.1l2.4-8-6.2.2c-1.8 0-2.2-1.5-1.2-2.5Z" fill="white"/></svg>`;
const logoDefs=`<svg aria-hidden="true" width="0" height="0" style="position:absolute"><defs><linearGradient id="oceanLogo" x1="8" y1="4" x2="34" y2="37" gradientUnits="userSpaceOnUse"><stop stop-color="#50dec5"/><stop offset=".6" stop-color="#00a28e"/><stop offset="1" stop-color="#007e80"/></linearGradient></defs></svg>`;
const activeText=()=>state.active===-1?'全部项目':state.active===-2?'未分类':pathName(state.active);
const conciseProject=id=>{
  const p=getP(id);
  if(!p)return pathName(id);
  if(!p.parent)return p.name;
  return shortRoute(p).split(' › ').filter((s,i,a)=>i===0||i===a.length-1).join(' · ');
};
const lightProjects=()=>{
  const ids=state.pinned.slice(0,3);
  if(!ids.includes(state.active)&&state.active!==-1)ids.push(state.active);
  return ids;
};
const folderMark=(id,size=22)=>{
  const colors=['#0f9c91','#8a7ac8','#e89154','#4692be','#c7718d','#5fa579'];
  const i=lightProjects().indexOf(id);
  const color=colors[i>=0?i%colors.length:0];
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="${color}">
    <path d="M2.1 6.1A2.1 2.1 0 0 1 4.2 4h4.5c.7 0 1.2.2 1.8.9l1.4 1.6h7.4c1.6 0 2.5 1.2 2.5 2.6l.1 8.6c0 1.4-.9 2.5-2.4 2.5h-15a2.4 2.4 0 0 1-2.4-2.4Z"/>
    <path d="M4.5 8.1h15c1 0 1.3.5 1.3 1.3v6H3.3v-6c0-.8.4-1.3 1.2-1.3Z" fill="white" opacity=".92"/>
    <path d="M1.6 11.7c-.1-1.1.6-1.8 1.6-1.8h17.7c1 0 1.6.7 1.5 1.9l-.8 6.4c-.1 1.2-1.1 2-2.4 2H4.8c-1.4 0-2.2-.8-2.4-2.1Z"/>
    <path d="M1.6 11.7c-.1-1.1.6-1.8 1.6-1.8h17.7c1 0 1.6.7 1.5 1.9l-.8 6.4c-.1 1.2-1.1 2-2.4 2H4.8c-1.4 0-2.2-.8-2.4-2.1Z" fill="#fff" opacity=".19"/>
  </svg>`;
};
// Reuse the familiar library symbols in quick capture.
const purposeGlyphs=Object.freeze({data:'inboxFlow',todo:'circ',star:'star'});
function lightNavigation(float=false){
  const symbols={...purposeGlyphs,history:'clock'};
  return `<nav class="category${float?' orbit-actions':''}" aria-label="切换资料类型">${sections.map(([key,title])=>{
    const count=countOf(state.active,'todo');
    return `<button data-act="section" title="${title}" data-id="${key}" aria-pressed="${state.section===key}" aria-label="${title}">
      ${icon(symbols[key],float?18:19)}<span>${title}</span>${key==='todo'&&count?`<small>${count}</small>`:''}</button>`;
  }).join('')}</nav>`;
}
function projectLinks(){
  return `<div class="project-tabs" role="group" aria-label="常用项目">${lightProjects().map(id=>{
    const p=getP(id),on=id===state.active;
    const title=p?.path[0].name||pathName(id);
    const branch=p?.path.slice(1).map(node=>node.name).join(' › ');
    return `<button type="button" class="file-tab${on?' chosen':''}" data-id="${id}" data-act="${on?'switch':'project'}" aria-pressed="${on}" aria-label="${escapeHTML(pathName(id))}">
      ${folderMark(id,22)}<span><b>${escapeHTML(title)}</b>${branch?`<small>${escapeHTML(branch)}</small>`:''}</span>
      ${on?'<i class="current-dot"></i>':''}</button>`;
  }).join('')}</div>`;
}
function projectSidebar(){
  return `<aside class="project-tree">
    <header data-drag="window" class="identity">${lightSymbol(36)}<b>闪记</b></header>
    ${lightNavigation()}
    <div class="side-title"><span>常用项目</span>${act('new-project','plus','新建项目','',19)}</div>
    ${projectLinks()}
    <button class="all-projects" data-act="browse-projects" aria-label="浏览全部项目">${icon('grid',18)}<span>全部项目</span><small>${state.projects.length}</small></button>
    <div class="side-space" data-drag="window"></div>
    <button type="button" class="side-menu" data-act="preferences" aria-label="偏好设置" title="偏好设置">${icon('control',18)}<span>偏好设置</span></button>
  </aside>`;
}
const sectionLabel=()=>modeName[state.section];
function windowHead(){
  const active=getP(state.active),side=active?.parent?active.path.slice(0,-1).map(p=>p.name).join(' › '):'';
  const title=state.active===-1?'全部项目':active?.parent?active.name:cust(active);
  return `<div class="window-bar" data-drag="window">
    <button class="project-name${side&&(side.length>5||title.length>5)?' deep-title':''}" data-act="switch" title="${escapeHTML(activeText())} · 选择项目">
     ${side?`<small>${escapeHTML(side)}</small>${icon('smallRight',13)}`:''}
     <b>${escapeHTML(title)}</b>${icon('littleArrow',15)}
    </button>
    <div class="tools">${queryBar()}${typeButton()}${act('pin-window','pin',state.lock?'取消固定':'固定展开','',18,state.lock?'fixed':'')}
      ${act('menu','dotMore','更多设置','',17)}${act('min','minus','缩为悬浮条','',19)}</div>
  </div>
  <div class="list-title"><h1>${state.section==='data'?'项目资料':sectionLabel()}</h1><em id="counter"></em>
   <button type="button" ${state.section==='history'?'hidden':''} data-act="light-filter" class="source-choose" aria-label="筛选来源" aria-pressed="${state.origin!=='all'}">
    ${icon('control',15)}<span>${escapeHTML(state.origin==='all'?'全部来源':sources[state.origin]||'来源')}</span>${icon('littleArrow',14)}</button>
  </div>`;
}
function surfaceContents(){
  return `<section id="library" class="scroll" aria-label="${sectionLabel()}"></section>${writeBar()}`;
}
function renderFrame(){
  deskManager.className='folder-mode '+(state.compact?'light-island':'light-library');
  deskManager.style.setProperty('--pc','#007e74');
  deskManager.style.setProperty('--alpha',state.alpha/100);
  applyDimensions();
  deskManager.innerHTML=state.compact?islandHTML():
    `<div class="manager-shell">${projectSidebar()}<section class="sheet-paper">
      ${windowHead()}${surfaceContents()}
      <span class="size-grip" title="拖动调整窗口" data-drag="resize" aria-hidden="true"></span>
    </section></div>`;
  if(state.compact)refreshIsland();
}
function readingRow(v){
  const task=v.mode==='todo';
  const sty=v.image||v.type;
  const subline=v.type==='text'?[sources[v.source],v.person].filter(Boolean).join(' · '):
     v.image?[v.linked?'关联原件':'截图',v.size].filter(Boolean).join(' · '):
     [v.ext?.toUpperCase(),v.size].filter(Boolean).join(' · ');
  const info=state.active===-1?pathName(v.p)+'　'+subline:subline;
  const due=task&&v.due?'　'+escapeHTML(v.due):'';
  const art=v.image?`<img draggable="false" src="${images[v.image]}" alt="${escapeHTML(v.name)}">`:sampleArt(v);
  return `<article data-id="${v.id}" data-record="${v.id}" class="reading-row ${task?'task-line':'material'} is-${sty} ${v.done?'finished':''}" tabindex="0" role="group" aria-label="${escapeHTML(v.name)}" data-act="detail">
   ${task?act('complete',v.done?'done':'emptyCircle',v.done?'恢复待办':'完成待办',v.id,19,'tick'+(v.done?' checked':'')):''}
   <div class="record-art">${art}</div>
   <div class="record-name"><b>${itemTitle(v)}${v.excerpt?'<em>摘录</em>':''}</b><small>${escapeHTML(info)}${due}${task&&v.priority?'<em>重要</em>':''}</small></div>
   <time>${v.time==='昨天'?'':escapeHTML(v.time)}</time>${cardButtons(v)}</article>`;
}
function headingLine(text){return `<div class="time-heading"><span>${text}</span></div>`}
boardGrid=function(rows){
  if(!rows.length)return '';
  const groups=[['今天',rows.filter(r=>r.time!=='昨天')],['昨天',rows.filter(r=>r.time==='昨天')]];
  return groups.filter(([_,rs])=>rs.length).map(([t,rs])=>headingLine(t)+rs.map(readingRow).join('')).join('');
};
taskRow=readingRow;
function filterOpen(){
  const btn=$('.source-choose');
  if(!btn)return;
  const old=$('.filter-popover');
  if(old){old.remove();return}
  const menu=document.createElement('div');menu.className='filter-popover';
  for(const [key,title] of [['all','全部来源'],...Object.entries(sources)]){
    const b=document.createElement('button');b.type='button';b.dataset.origin=key;
    b.innerHTML=icon(sourceIcons[key]||'layers',16)+'<span>'+escapeHTML(title)+'</span>'+(state.origin===key?icon('check',15):'');
    b.onclick=()=>{state.origin=key;menu.remove();renderWorkspace()};menu.append(b);
  }
  $('.list-title').append(menu);
  menu.querySelector('button').focus({preventScroll:true});
}
// Keep a clear action accessible even after the search loses focus.
queryBar=function(){
  return `<div class="find-field">${icon('search',16)}
    <input type="search" id="find" autocomplete="off" aria-label="查找资料" placeholder="查找资料" value="${escapeHTML(state.search)}">
    ${act('end-search','x','清除搜索','',14,'stop-find')}</div>`;
};
const defaultActions=actOn;
actOn=function(a,id,btn){
  if(a==='light-filter'){filterOpen();return}
  if(a==='clear-origin'){state.origin='all';renderWorkspace();return}
  if(a==='island-toggle'){flipIsland();return}
  if(a==='island-receive'){takeFromIsland(btn);return}
  if(a==='island-section'){expandIsland();return defaultActions('section',id,btn)}
  if(a==='section'&&state.compact)expandIsland();
  if(a==='view-saved'&&state.compact)expandIsland();
  if(a==='reset-yes')closeIsland(true);
  return defaultActions(a,id,btn);
};
const paintLightScene=paintScene;
paintScene=function(){
  if(!state.compact||!folderIsOpen())closeIsland(true);
  paintLightScene();
  if(state.compact)refreshIsland();
};
const baseTitle=managerControls;
managerControls=function(){
  baseTitle();
  const items=$$('#scenes button');
  for(const [i,name] of ['资料管理','悬浮条','快速导入'].entries()){
    $('.mode-long',items[i]).textContent=name;
    items[i].setAttribute('aria-label',name);
  }
};
const originalUpdate=updateClock;
updateClock=function(){if($('#barTime'))originalUpdate()};
function startLightDesk(){
  document.body.insertAdjacentHTML('afterbegin',logoDefs);
  $('#play span').textContent='看演示';
  $('#play').setAttribute('aria-label','观看三种界面演示');
  $('#play').title='观看三种界面演示';
  $('#scenes').setAttribute('aria-label','切换界面');
  const duplicate=$('.tray-app');if(duplicate)duplicate.hidden=true;
  hookIsland();
  if(!location.hash||location.hash==='#island')switchManager(true);
  if(location.hash==='#quick')openHotkeyExample();
  document.addEventListener('change',e=>{if(e.target.id==='sourceFilter')renderWorkspace()});
  window.addEventListener('pointerdown',e=>{
    if(!e.target.closest('.source-choose,.filter-popover'))$('.filter-popover')?.remove();
  },true);
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&$('.filter-popover')){
      e.stopImmediatePropagation();e.preventDefault();$('.filter-popover').remove();
      $('.source-choose')?.focus({preventScroll:true});
    }
  },true);
}

helpHTML=()=>`<div class="help-content">
  <h3>调到合适的字号</h3>
  <p>点右上角「Aa」或打开偏好设置，选择标准、舒适或大字。浏览器允许本地存储时，下次打开会沿用所选字号。</p>
  <h3>悬浮条</h3>
  <p>悬浮条上的加号优先收取多选的条目，其次是消息或文档里的选中文字，没有选中内容时会预览模拟剪贴板。也可以把消息、图片或文件拖到悬浮条上，确认去向后才收下。</p>
  <p>鼠标靠近展开，移开收起。点项目名保持展开，再点收回。点闪电切项目，拖项目名移动，点斜箭头打开资料管理。展开后点减号可贴边隐藏。</p>
  <h3>资料管理</h3>
  <p>在常用项目之间切换、查找或编辑资料。拖一条已有记录到其他项目可以移动它，原来的待办和收藏状态保留。也可以把左侧示例拖到项目名或当前项目的资料列表，直接收为资料。按 Esc 取消。</p>
  <p>停在资料或项目名上可以预览。点「常用项目」旁的加号新建，点「全部项目」浏览或查找。多选后可以核对客户，分开导入。</p>
  <h3>快速导入</h3>
  <p>选择消息中的一段，按住 <kbd>${shownKey()}</kbd> 左击。输入「宏达商务」并回车。遇到相似词时，Tab 采纳后回车，直接回车按原字新建。先选「待办」或「收藏」再点候选也能指定用途。</p>
  <p>图片可点缩略图放大，文件只演示关联原件。点左上角截图图标只更新模拟剪贴板，点剪贴板图标才收取。只在本页面有效，不读取真实资料。</p>
  <p>输入「hdsw」时，宏达和恒大都有商务项目。请点选客户，或用 ↑ ↓ 选择再按回车。切到文件夹会保留输入。</p>
  <h3>摘录与改归属</h3>
  <p>只选中一段文字时，来源会保留全文。点回执的「改归属」可以更换项目或用途，也可以一起改动刚收下的一批。点「撤销改动」逐次回退，点「撤销」取消本次收取。</p>
  <h3>留下意见</h3><p>点底部的批注图标后拖框。反馈悬浮内容时，先点标题或图钉让内容留下来。通过批注列表导出带批注的 HTML。</p></div>`;
