// Desktop only. The manager and floating window are views of one workspace.
// All document mutations go through the original save and undo functions.
window.mountWorkbench = function (host, panel, frame, sync) {
  const config = window.sjWindowConfig;
  const body = document.body;
  const header = panel.querySelector('header');
  const nav = panel.querySelector('nav');
  const searchForm = $('#search');
  const compose = $('#quick');
  const sizes = {standard:['标准',15], comfort:['舒适',17], large:['大字',19]};
  const names = ['资料','待办','收藏','记忆'];
  const symbols = ['Inbox','CircleCheck','Star','History'];
  const tones = ['#119f91','#8a7ac8','#eb9758','#578ec4'];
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
  Object.assign(icons,{
    OpenManager:'<path d="M14 4h6v6m0-6-7 7M4 14v6h6m-6 0 7-7"/>',
    Mini:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M14 4v16M6 8h5"/>',
    Sliders:'<path d="M4 6h5m5 0h6M4 17h9m5 0h2"/><circle cx="11" cy="6" r="2.3"/><circle cx="15" cy="17" r="2.3"/>',
    AllProjects:'<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>'
  });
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
    const logo = '<svg viewBox="0 0 42 42" class="sj-mark" aria-hidden="true">' +
      '<path d="M5 28C0 12 12 0 29 2c8 1 12 8 11 18-2 13-10 21-22 20C11 40 7 35 5 28Z" fill="url(#sj-jade)"/>' +
      '<path d="M6 29C12 20 25 30 39 14c-1 14-9 27-22 26Q9 39 6 29" fill="#00665f" opacity=".27"/>' +
      '<path d="M23 9q3-2 2 1l-2 8h6q3 0 1 2L18 33q-3 2-2-1l2-8h-6q-3 0-1-2Z" fill="white"/></svg>';
    body.insertAdjacentHTML('afterbegin','<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>' +
      '<linearGradient id="sj-jade" x2=".7" y2=".9"><stop stop-color="#58e7cc"/><stop offset=".54" stop-color="#00a58d"/><stop offset="1" stop-color="#007673"/></linearGradient></defs></svg>');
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
    return (id === -1 ? '全部项目' : projectName(id)).split(/\s*(?:\/|›|＞|>)\s*/).filter(Boolean);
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
    group.replaceChildren();
    if (!targets.length) {
      const create = node('button','sj-first','新建第一个项目');
      create.onclick = () => chooseProjects(false);
      group.append(create);
    }
    for (const [index,id] of targets.entries()) {
      const entry = node('button','sj-folder');
      entry.type='button';
      entry.dataset.project = String(id);
      entry.title = projectName(id);
      entry.setAttribute('aria-pressed',String(project===id));
      entry.style.setProperty('--folder-color',tones[index%tones.length]);
      entry.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="var(--folder-color)" aria-hidden="true">'+
        '<path d="M2 6Q2 4 4 4h5l3 3h8q2 0 2 2v10H2Z"/><path d="M3.5 8.5h17V14h-17Z" fill="white"/>'+
        '<path d="M1 12q0-2 2-2h18q2 0 2 2l-1 6q0 2-2 2H4q-2 0-2-2Z"/></svg>';
      entry.append(projectLabel(id));
      entry.onclick = () => {
        if (id===project) picker();
        else {selectP(id); searchForm.hidden=true;}
      };
      group.append(entry);
    }
    all.querySelector('small').textContent = projects.length;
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
    const collect=button('sjCollect','收取剪贴板','Plus',()=>{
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
    for(const item of options.children) item.setAttribute('aria-pressed',String(item.dataset.reading===config.reading));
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
  }
  function applySetting(method,value) {
    if (switching || quickActive || !drop.hidden || !popup.hidden) return;
    frame.finishGesture();
    switching=true;
    const focused=[search,q].includes(document.activeElement)?document.activeElement:null;
    const top=list.scrollTop;
    host[method](value, raw=>{
      switching=false;
      const next=JSON.parse(raw);
      Object.assign(config,next);
      applyReading();
      const library=next.mode==='library';
      if (method==='changeView') {
        panel.style.removeProperty('--panel-x');
        panel.style.removeProperty('--panel-y');
        body.classList.toggle('library-mode',library);
        showMode();
      }
      frame.size(next.width,next.height);
      list.scrollTop=top;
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
    scroll.set(current,list.scrollTop);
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
      projectBtn.insertAdjacentHTML('beforeend',ic('ChevronDown',15));
    }
    const localCount=list.querySelectorAll('article').length;
    const total=tab===1 && !search.value ? items.filter(v=>scope(v)&&v.todo&&!v.done).length : localCount;
    title.querySelector('h1').textContent=tab===0?'项目资料':names[tab];
    title.querySelector('span').textContent=String(total);
    count.textContent=tab===1&&!search.value?'':total+' 条';
    sourceSelect.value=origin;
    filter.hidden=tab===3 && !search.value;
    filter.classList.toggle('active',!!origin);
    const findInput=searchForm.querySelector('input');
    if(searchForm.hidden) findInput.placeholder='查找'+names[tab];
    q.placeholder = large()?['记一句，或添加资料…','添加待办，回车保存…','写下并收藏…','补一条记录…'][tab]:
      ['记一句…','添加待办…','写下并收藏…','补一条记录…'][tab];
    for (const [i,b] of [...nav.children].entries()) {
      const badge=b.querySelector('small');
      const label = node('span','',names[i]);
      b.innerHTML=ic(symbols[i],18);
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
    for(let el=first.nextElementSibling;el;el=el.nextElementSibling) {
      const v=itemsById.get(Number(el.dataset.id));
      if (!v) continue;
      const day=days.indexOf(v.created);
      const currentLabel=day<0?'较早收下':day?'昨天':'今天';
      if(!label) first.textContent=currentLabel;
      else if(currentLabel!==label) el.before(node('div','head',currentLabel));
      label=currentLabel;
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
    mark.innerHTML=ic(symbol,17);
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
  let itemsById=new Map();
  function paintRows() {
    itemsById=new Map(items.map(v=>[v.id,v]));
    for(const el of list.querySelectorAll('article[data-id]')) prepareRow(el,itemsById.get(Number(el.dataset.id)));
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
  render = function (...args) {
    const changed=changeDraft();
    redraw(...args);
    paintRows();updateHeading();
    if(changed) list.scrollTop=scroll.get(current)||0;
  };
  search.oninput=()=>render();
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
