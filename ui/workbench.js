// Desktop only. The manager and floating window are views of one workspace.
// All document mutations go through the original save and undo functions.
window.mountWorkbench = function (host, panel, frame, sync, records, artwork, browse) {
  const config = window.sjWindowConfig;
  const body = document.body;
  const header = panel.querySelector('header');
  const nav = panel.querySelector('nav');
  function installNavigation() {
    // A project switch within a search keeps its source. A category change
    // starts a fresh filter, including programmatic navigation to another tab.
    const openTab = go, openProject = selectP;
    go = id => {
      if (id !== tab) origin = '';
      return navigate(openTab, id);
    };
    selectP = id => navigate(openProject, id);
    const selectTab = nav.onclick;
    nav.onclick = event => browse(() => selectTab.call(nav, event));
  }
  installNavigation();
  const searchForm = $('#search');
  const compose = $('#quick');
  const sizes = {standard:['标准',15], comfort:['舒适',17], large:['大字',19]};
  const names = ['资料','待办','收藏','记忆'];
  const symbols = ['Library','Task','Star','History'];
  // dot() reads the original colors array in the picker and in record tags.
  // Assign its entries by customer, never by the order of the pinned buttons.
  const tones = colors.slice();
  let colorLabels = [];
  function assignColors() {
    if (colorLabels.length === projects.length && projects.every((name,id)=>colorLabels[id]===name)) return;
    colorLabels = projects.slice();
    const owners = new Map();
    colors.length = Math.max(tones.length,projects.length);
    projects.forEach((name,id)=>{
      const owner = (nameParts(id)[0] || name).trim().toLowerCase();
      if (!owners.has(owner)) owners.set(owner, tones[owners.size % tones.length]);
      colors[id] = owners.get(owner);
    });
  }
  const updateKeys = syncKeys;
  syncKeys = () => { assignColors(); updateKeys(); };
  assignColors();
  window.sjProjectColor = id => projects[id] ? colors[id] : '#9aa7b7';
  const drafts = new Map();
  const scroll = new Map();
  let current = '';
  let switching = false;
  const large = () => body.classList.contains('library-mode');
  const node = (tag, name='', text) => {
    const el = document.createElement(tag);
    el.className = name;
    if (text !== undefined) el.textContent = text;
    return el;
  };
  function button(id, title, symbol, action) {
    const b = node('button','ic');
    b.type = 'button';
    b.id = id;
    b.title = title;
    b.setAttribute('aria-label',title);
    if (symbol) b.innerHTML = ic(symbol,19);
    b.onclick = action;
    return b;
  }
  const chooseProjects = browse => {
    if (!popup.hidden || !drop.hidden) return;
    picker();
    $('#projectChooser [data-cmd="'+(browse?'all':'new')+'"]')?.click();
    if (!browse) {
      popup.querySelector('strong').textContent='新建项目';
      $('#projectChooser input').focus();
    } else popup.querySelector('strong').textContent='全部项目';
  };
  function buildRail() {
    const logo = '<img class="sj-mark" src="shanji.svg" alt="" draggable="false">';
    $('#logo').innerHTML = logo;
    $('#logo').onclick = () => $('#pickP').click();
    const title = node('div','sj-title');
    title.innerHTML = '<h1></h1><span class="sj-total"></span>';
    const rail = node('aside','sj-rail');
    rail.id = 'libraryRail';
    rail.innerHTML = '<div class="sj-identity">'+logo+'<b>闪记</b></div><div class="sj-frequent">常用项目</div>' +
      '<div class="sj-projects"></div><div class="sj-spacer"></div>';
    panel.prepend(rail);
    frame.gesture(rail.querySelector('.sj-identity'),'');
    frame.gesture(rail.querySelector('.sj-spacer'),'');
    rail.querySelector('.sj-frequent').append(button('newProject','新建项目','Plus',()=>chooseProjects(false)));
    const all = button('showProjects','全部项目','AllProjects',()=>chooseProjects(true));
    all.append(node('span','','全部项目'),node('small'));
    const prefs = button('sjSettings','偏好设置','Sliders',()=>$('#pin').click());
    prefs.append(node('span','','偏好设置'));
    rail.querySelector('.sj-spacer').before(all);
    rail.append(prefs);
    return {rail,all,title};
  }
  const {rail,all,title}=buildRail();
  function nameParts(id) {
    return (id === -1 ? '全部项目' : projectName(id)).split(/\s*[/\\›＞>]\s*/).filter(Boolean);
  }
  function projectLabel(id) {
    const parts = nameParts(id);
    const name = node('span','sj-project-name');
    name.append(node('b','',parts[0] || projectName(id)));
    if (parts.length>1) name.append(node('small','',parts.slice(1).join(' › ')));
    return name;
  }
  function updateRail() {
    if (!large()) return;
    const targets = [...new Set([...pinnedIds,...usedIds])].filter(id=>projects[id]).slice(0,3);
    if (project!==-1 && !targets.includes(project)) targets.push(project);
    const group = rail.querySelector('.sj-projects');
    const previous = [...group.querySelectorAll(':scope > button')];
    all.querySelector('small').textContent = projects.length;
    if (targets.length && previous.length === targets.length &&
        targets.every((id,i) => previous[i].dataset.project === String(id) && previous[i].title === projectName(id) &&
          previous[i].style.getPropertyValue('--folder-color') === window.sjProjectColor(id))) {
      for (const entry of previous) {
        entry.setAttribute('aria-pressed', String(Number(entry.dataset.project) === project));
      }
      return;
    }
    group.replaceChildren();
    if (!targets.length) {
      const create = node('button','sj-first','新建第一个项目');
      create.onclick = () => chooseProjects(false);
      group.append(create);
    }
    for (const id of targets) {
      const entry = node('button','sj-folder');
      entry.type='button';
      entry.dataset.project = String(id);
      entry.title = projectName(id);
      entry.setAttribute('aria-pressed',String(project===id));
      entry.style.setProperty('--folder-color',window.sjProjectColor(id));
      entry.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" class="sj-folder-icon">'+
        '<path fill="currentColor" d="M2 6.2C2 4.6 3 3.6 4.6 3.6h4.2c1.5 0 1.9.6 3.6 2.5H19q3 0 3 3v8.4H2Z"/>'+
        '<path fill="white" opacity=".94" d="M3.8 8.2h16.4V17H3.8Z"/>'+
        '<path fill="currentColor" d="M1.3 12.6Q1 10.4 3.6 10.4h16.8q2.5 0 2.2 2.2l-.9 5.5q-.3 2.1-2.7 2.1H5q-2.4 0-2.7-2.1Z"/>'+
        '<path fill="white" opacity=".18" d="M1.3 12.6Q1 10.4 3.6 10.4h16.8q2.5 0 2.2 2.2l-.8 4.9-20.1-2.8Z"/></svg>';
      entry.append(projectLabel(id));
      entry.onclick = () => {
        if (id===project) picker();
        else {browse(() => selectP(id)); searchForm.hidden=true;}
      };
      group.append(entry);
    }
  }

  function prepareQueries() {
    sourceSelect.querySelector('option').textContent='全部来源';
    sourceSelect.onchange = () => {
      $('#origin').value=sourceSelect.value;
      $('#origin').dispatchEvent(new Event('change',{bubbles:true}));
    };
    filter.innerHTML=ic('Sliders',16);
    filter.append(sourceSelect);
    filter.insertAdjacentHTML('beforeend',ic('ChevronDown',14));
    list.before(bar);
    searchHost.append($('#find'), searchForm);
    bar.append(title,searchHost,count,filter);
    search.addEventListener('focus',()=>{searchForm.hidden=false;});
    search.addEventListener('blur',()=>{
      if (!search.value) setTimeout(()=>{if(document.activeElement!==search&&!search.value) searchForm.hidden=true;},0);
    });
  }
  const sourceSelect = $('#origin').cloneNode(true);
  sourceSelect.id = 'sjSource';
  const filter=node('label','sj-source');
  const bar=node('div','sj-tools');
  const count=node('span','sj-total');
  const searchHost=node('div','sj-search');
  prepareQueries();
  function installCapture() {
    const attach=button('sjAttach','关联本地文件','Paperclip',()=>{
      if ($('#collectFile')) $('#collectFile').click();
      else window.sjDesktop.importText('');
    });
    compose.prepend(attach);
    const collect=button('sjCollect','收取剪贴板','CaptureIn',()=>{
      if (popup.hidden && !quickActive && drop.hidden && menu.hidden) host.collectClipboard();
    });
    collect.append(node('span','','收取'));
    panel.querySelector('footer').append(collect);
  }
  installCapture();
  const switcher=button('sjSwitch','打开资料管理','OpenManager',()=>switchView());
  $('#hide').before(switcher);
  function setupHeading() {
    $('#hide').onclick=()=>{
      if (!popup.hidden || !drop.hidden) return;
      if (large()) switchView();
      else {menu.hidden=true;host.foldPanel();}
    };
    sizeButton.textContent='Aa';
    $('#windowPin').before(sizeButton);
    levels.innerHTML='<b>文字大小</b>';
    levels.append(options);
    for (const [value,[label,number]] of Object.entries(sizes)) {
      const option=node('button');
      option.type='button';option.dataset.reading=value;
      option.innerHTML=label+' <small>'+number+'</small>';
      option.onclick=()=>applySetting('changeReading',value);
      options.append(option);
    }
    menu.prepend(levels);
  }
  const sizeButton=button('sjType','调整字号','',()=>showLevels());
  const levels=node('div','sj-levels');
  const options=node('div','sj-options');
  setupHeading();
  function showLevels() {
    if (menu.hidden) $('#pin').click();
    menu.scrollTop=0;
    options.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
  }
  const menuMode=button('sjView','切换窗口','Mini',()=>{menu.hidden=true;switchView();});
  levels.after(menuMode);
  function applyReading() {
    document.documentElement.dataset.reading=config.reading;
    for(const item of options.querySelectorAll('button')) item.setAttribute('aria-pressed',String(item.dataset.reading===config.reading));
  }
  function showMode() {
    const library=large();
    const label=library?'缩为悬浮窗口':'打开资料管理';
    const min=library?'缩为悬浮窗口':'贴边隐藏';
    panel.setAttribute('aria-label',library?'闪记 · 资料管理':'闪记 · 悬浮窗口');
    rail.hidden=!library;
    if(library){
      rail.querySelector('.sj-frequent').before(nav);
      header.querySelector('#sjType').before(searchHost);
    } else {
      bar.before(nav);
      count.before(searchHost);
    }
    q.placeholder = library?['记一句，或添加资料…','添加待办，回车保存…','写下并收藏…','补一条记录…'][tab]:
      ['记一句…','添加待办…','写下并收藏…','补一条记录…'][tab];
    menuMode.innerHTML=ic(library?'Mini':'OpenManager')+label;
    menuMode.title=label; menuMode.setAttribute('aria-label',label);
    $('#hide').title=min; $('#hide').setAttribute('aria-label',min);
    switcher.hidden=library;
    sizeButton.hidden=!library;
    updateRail();
    window.sjMotion?.prime();
  }
  function applySetting(method,value) {
    if (switching || quickActive || !drop.hidden || !popup.hidden) return;
    frame.finishGesture();
    window.sjMotion?.cancel();
    switching=true;
    const focused=[search,q].includes(document.activeElement)?document.activeElement:null;
    host[method](value, raw=>{
      switching=false;
      const next=JSON.parse(raw);
      const position=readingPosition();
      const library=next.mode==='library';
      const modeChange=method==='changeView' && library!==large();
      if (modeChange) storeReading(displayed,position);
      Object.assign(config,next);
      applyReading();
      if (method==='changeView') {
        panel.style.removeProperty('--panel-x');
        panel.style.removeProperty('--panel-y');
        body.classList.toggle('library-mode',library);
        showMode();
      }
      frame.size(next.width,next.height);
      if (modeChange) displayed=readingView();
      restoreReading(modeChange ? savedReading(displayed) : position);
      focused?.focus({preventScroll:true});
      sync(true);
    });
  }
  function switchView() {
    menu.hidden=true;
    applySetting('changeView',large()?'floating':'library');
  }
  for (const b of [switcher,sizeButton,$('#hide')]) {
    b.addEventListener('pointerdown', event=>{if(!event.button) event.preventDefault();});
  }
  $('#resetpos').onclick=()=>{
    menu.hidden=true;
    host.resetPanel();
    applySetting('changeView',large()?'library':'floating');
  };
  const idOfView=()=>project+'/'+tab;
  function saveDraft() {
    if (!current) return;
    if (q.value) drafts.set(current,q.value);
    else drafts.delete(current);
  }
  window.sjOtherDrafts=()=>[...drafts].filter(([key,v])=>key!==current&&v.trim()).length;
  function changeDraft() {
    if (idOfView()===current) return false;
    saveDraft();current=idOfView();
    q.value=drafts.get(current)||'';
    return true;
  }

  function updateHeading() {
    const projectBtn=$('#pickP');
    if (projectBtn) {
      projectBtn.replaceChildren(projectLabel(project));
      if (project >= 0) projectBtn.insertAdjacentHTML('afterbegin',dot(project));
      projectBtn.insertAdjacentHTML('beforeend',ic('ChevronDown',15));
    }
    const localCount=records.total() ?? list.querySelectorAll('article').length;
    const total=tab===1 && !search.value ? items.filter(v=>scope(v)&&v.todo&&!v.done).length : localCount;
    title.querySelector('h1').textContent=tab===0?'项目资料':names[tab];
    title.querySelector('span').textContent=String(total);
    count.textContent=tab===1&&!search.value?'':total+' 条';
    const menuSource=$('#origin');
    menuSource.value=sourceSelect.value=origin;
    menuSource.closest('label').hidden=filter.hidden=tab===3;
    filter.classList.toggle('active',!!origin);
    const findInput=searchForm.querySelector('input');
    if(searchForm.hidden) findInput.placeholder='查找'+names[tab];
    q.placeholder = large()?['记一句，或添加资料…','添加待办，回车保存…','写下并收藏…','补一条记录…'][tab]:
      ['记一句…','添加待办…','写下并收藏…','补一条记录…'][tab];
    for (const [i,b] of [...nav.querySelectorAll(':scope > button[data-tab]')].entries()) {
      const badge=b.querySelector('small');
      const label = node('span','',names[i]);
      b.innerHTML=ic(symbols[i],20);
      b.append(label);
      if (badge && badge.textContent!=='0') b.append(badge);
      b.setAttribute('aria-pressed',String(i===tab));
      b.setAttribute('aria-label',names[i]+(badge?' '+badge.textContent:''));
      b.title=names[i];
    }
    updateRail();
  }
  const stamp = date => [date.getFullYear(), date.getMonth()+1, date.getDate()].join('-');
  const insert=add;
  add=function(value,...args) {
    return insert({...value,created:stamp(new Date())},...args);
  };
  function updateDays() {
    if (tab!==0 || search.value.trim()) return;
    const today=new Date(), prior=new Date();
    prior.setDate(prior.getDate()-1);
    const days=[stamp(today),stamp(prior)];
    const headers=Array.from(list.querySelectorAll(':scope > .head'));
    const first=headers.find(n=>n.textContent==='最近收纳');
    if (!first) return;
    let label='';
    function visit(v, insertHeading) {
      const day=days.indexOf(v.created);
      const currentLabel=day<0?'较早收下':day?'昨天':'今天';
      if(!label) first.textContent=currentLabel;
      else if(currentLabel!==label) insertHeading(node('div','head',currentLabel));
      label=currentLabel;
    }
    for(let el=first.nextElementSibling;el;el=el.nextElementSibling) {
      if (records.deferredDays(el,visit)) continue;
      const entry=itemsById.get(Number(el.dataset.id));
      if (entry) visit(entry, heading=>el.before(heading));
    }
    if (label==='较早收下' &&
        first.textContent==='较早收下') first.textContent='最近收下';
  }
  function sourceIcon(v) {
    const tag=source(v);
    const mark=node('span','sj-symbol');
    const [symbol,colour]=({微信:['MessagesSquare','green'],邮件:['Mail','blue'],截图:['ScanLine','violet'],
      网页:['Globe','blue'],文档:['Files','blue'],图片:['Image','violet']})[tag]||['Pencil','amber'];
    mark.dataset.tone=colour;
    mark.innerHTML=ic(symbol,20);
    mark.setAttribute('aria-hidden','true');
    return mark;
  }
  function prepareRow(article,entry) {
    const meta=article.querySelector('.meta'), line=article.querySelector('.row');
    if(!line || !meta || !entry) return;
    const {todo,k}=entry;
    article.classList.add('sj-record');
    if (todo) article.classList.add('sj-task');
    article.setAttribute('aria-label',entry.t);
    const text=line.querySelector('p'),photo=line.querySelector('img.photo');
    let content=line.querySelector('.bodytext');
    if(!content){
      content=node('div','bodytext');
      if (text) content.append(text);
      else content.append(node('b','',entry.t));
      line.append(content);
    }
    if (!todo && k==='text') line.prepend(sourceIcon(entry));
    const byline=node('div','sj-byline');
    const projectTag=meta.querySelector('.labelP');
    if (projectTag) byline.append(projectTag);
    const prior=content.querySelector('.sub');
    if(prior) byline.append(prior);
    else byline.append(node('span','sub',entry.sub || [source(entry),entry.sourceRef?'关联原件':''].filter(Boolean).join(' · ')));
    content.append(byline);
    decorateActions(meta,byline,entry);
    if (photo) photo.alt=entry.t;
    const tag=article.querySelector('.tag');
    if(tag) byline.append(tag);
    window.sjPeekButton?.(article,entry);
  }
  function decorateActions(meta,byline,entry) {
    const star=meta.querySelector('[data-act=star]');
    const more=meta.querySelector('[data-act=options]');
    const clock=node('time','sj-time',entry.time==='昨天'?'':entry.time || '');
    meta.replaceChildren(clock);
    if (entry.pin) {
      const pin=node('span','sj-pinned');
      pin.innerHTML=ic('Pin',13);pin.title='已置顶';byline.prepend(pin);
    }
    for(const b of [more,star]){
      if(!b) continue;
      b.setAttribute('aria-label',b.title);
      meta.append(b);
    }
  }
  const itemsById=new Map();
  function decorateRow(article, item) {
    // Use the same model and decorators for the first screen and later pages.
    // The photo path only uses the local thumbnail, never a linked original.
    artwork.decorateCard(article, item);
    window.sjMedia.decorateTask(article, item);
    prepareRow(article, item);
  }
  function paintRows() {
    itemsById.clear();
    for (const item of items) itemsById.set(item.id,item);
    artwork.resetRows();
    for (const el of list.querySelectorAll('article[data-id]')) {
      const item=itemsById.get(Number(el.dataset.id));
      if (item) decorateRow(el,item);
    }
    records.watch(decorateRow, artwork.releaseRows);
    updateDays();
    const empty=$('#blank');
    if (empty && (origin || search.value.trim())) {
      const clear=node('button','sj-reset-filter','清除筛选和搜索');
      clear.type='button';
      clear.onclick=()=>{origin=''; search.value=''; searchForm.hidden=true;render();};
      empty.append(clear);
    } else if (empty && projects.length===0 && tab===0) {
      const b=node('button','sj-first','新建第一个项目');
      b.onclick=()=>chooseProjects(false);empty.append(b);
    }
  }
  const redraw=render;
  // Positions are local to a manager, project and category. A query has a
  // separate slot so switching modes mid-search cannot overwrite the list.
  let displayed = null, navigating = false;
  function readingView() {
    const query=search.value.trim();
    const key=(large()?'library/':'floating/')+idOfView()+'/'+origin;
    return {key,tab,query,slot:key+(query?'/search':'/list')};
  }
  function readingPosition() {
    return {top:list.scrollTop,anchor:records.remember(displayed?.tab,true)};
  }
  function storeReading(view, position) {
    if (!view || frame.interrupted() || !list.clientHeight) return;
    scroll.set(view.slot, {query:view.query,position});
  }
  function savedReading(view) {
    const saved=scroll.get(view.slot);
    return saved?.query===view.query ? saved.position : null;
  }
  function restoreReading(position) {
    if (!position) {list.scrollTop=0;return;}
    if (position.top != null) list.scrollTop=position.top;
    records.restore(position.anchor);
  }
  // The reference handlers reset scrollTop after rendering. Restore only
  // after they return. Explicit reveal() calls can still select a new row.
  function navigate(action,id) {
    const previous=current;
    navigating=true;
    try {return action(id);}
    finally {
      navigating=false;
      if (previous!==current) restoreReading(savedReading(displayed));
    }
  }
  function capturePosition(changed, next) {
    if (!displayed) return null;
    if (changed || (!displayed.query && next.query)) {
      storeReading(displayed,readingPosition());
    }
    if (changed) return savedReading(next);
    if (displayed.key!==next.key) return null;
    if (displayed.query===next.query) return {anchor:records.remember()};
    return next.query ? null : savedReading(next);
  }
  render = function (...args) {
    if (tab===3) origin='';
    const changed=changeDraft();
    const next=readingView();
    const position=capturePosition(changed,next);
    displayed=next;
    redraw(...args);
    paintRows();updateHeading();
    window.sjMotion?.prime();
    if (!navigating || !changed) restoreReading(position);
    if (changed) window.sjMotion?.scheduleView();
  };
  search.oninput=()=>render({filterOnly:true});
  // A normal click inspects a record. Only an explicit copy action writes
  // to the clipboard. Keep the existing editing and media paths.
  list.addEventListener('click',event=>{
    const article=event.target.closest('article');
    if (!article || event.target.closest('button') || !popup.hidden || !drop.hidden) return;
    const value=itemsById.get(Number(article.dataset.id));
    if (value) {
      event.stopImmediatePropagation();
      detail(value);
      return;
    }
    if (article.dataset.h!=null) {
      event.stopImmediatePropagation();
      const entry=history[Number(article.dataset.h)];
      const live=entry?.value&&itemsById.get(entry.value.id);
      if (!entry) return;
      dialog('操作记录','<div class="sub">'+esc(entry.time)+' · '+esc(entry.src)+'</div><p>'+esc(entry.value?.t||entry.t)+'</p>');
      if (entry.value?.memo) popup.append(node('p','sub','备注 · '+entry.value.memo));
      if (entry.value?.captureNote && entry.value.captureNote !== entry.value.memo) {
        popup.append(node('p','sub','导入备注 · '+entry.value.captureNote));
      }
      if(live){
        const see=node('button','act','查看当前记录');
        see.onclick=()=>detail(live);
        popup.append(see);
      }
    }
  },true);
  window.addEventListener('keydown',event=>{
    if (event.isComposing || event.key!=='Escape' || quickActive || !isOpen() || !popup.hidden ||
        !menu.hidden || !drop.hidden || !searchForm.hidden || panel.classList.contains('resizing')) return;
    if(!large()){
      event.preventDefault();event.stopImmediatePropagation();
      if(panel.contains(document.activeElement)) document.activeElement.blur();
    }
  },true);
  // List and folder targets are the actual elements on screen. Do not
  // replace the management view with an additional drag-and-drop screen.
  let hover=null;
  function markTarget(target) {
    if (target===hover) return;
    hover?.classList.remove('sj-destination');
    hover=target;
    hover?.classList.add('sj-destination');
  }
  const destination = (element,moving=false)=>{
    if(!element || !panel.contains(element) || !popup.hidden || !menu.hidden) return null;
    if(!large()) return moving?null:panel;
    const folder=element.closest('#libraryRail [data-project]');
    if(folder) return folder;
    if (!moving && tab===0 && project!==-1 && element.closest('#list') && !element.closest('button')) return list;
    return null;
  };
  const destinationId = target=>target===list ? project : Number(target?.dataset?.project);
  window.sjLibraryHover = (action,x,y)=>{
    if (quickActive || !drop.hidden || drag) {markTarget(null);return false;}
    markTarget(action==='dragleave'?null:destination(document.elementFromPoint(x,y)));
    return true;
  };
  window.sjLibraryDrop = (rows,target)=>{
    markTarget(null);
    if(!large()) return false;
    const place=destination(target);
    if (!place) return true;
    const id=destinationId(place);
    if (id!==-2 && !projects[id]) return true;
    host.activity('libraryDrop');
    window.sjLibrarySaving=true;
    try {putMany(rows,0,id);}
    finally {window.sjLibrarySaving=false;}
    return true;
  };
  function moveExisting(event) {
    if (!drag?.id || !popup.hidden || quickActive || !drop.hidden) return;
    const dest=destination(event.target,true);
    const group=event.target.closest('#list [data-group]');
    const validGroup=drag.todo && group;
    if (validGroup && !dest) return;
    event.preventDefault();event.stopImmediatePropagation();
    if(event.type==='drop'){
      const value=drag;
      markTarget(null);
      stop();
      if(dest && items.includes(value)){
        window.sjMoveRecord(value,destinationId(dest));
        host.activity('libraryDrop');
      }
    } else {
      markTarget(dest);
      if (event.dataTransfer) event.dataTransfer.dropEffect=dest?'move':'none';
    }
  }
  for(const type of ['dragenter','dragover','drop']) window.addEventListener(type,moveExisting,true);
  window.addEventListener('dragend',()=>markTarget(null),true);
  window.addEventListener('dragleave',e=>{if(!e.relatedTarget) markTarget(null);},true);
  applyReading();showMode();render();
};
