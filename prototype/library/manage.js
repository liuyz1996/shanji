function smartButtons(){
    const holder=$('smart');
    holder.replaceChildren();
    for (const type of Object.keys(navIcons)){
      const b=control(paneNames[type],()=>navigate(type),'',navIcons[type],18);
      b.dataset.nav=type;b.append(el('small','',String(m.rows.filter(r=>byView(m,r,type)).length)));
      down(b,m.nav===type);
      if(type==='inbox')dropTarget(b,null);
      holder.append(b);
    }
    const bin=document.querySelector('.sideFoot [data-nav=trash]');
    bin.querySelector('small').textContent=m.rows.filter(r=>r.deleted).length||'';
    bin.onclick=()=>navigate('trash');down(bin,m.nav==='trash');
  }
  function makeTree(){
    const tree=$('tree'),prior=tree.scrollTop;tree.replaceChildren();
    const roots=branch(),pinned=[...new Set(m.pins.map(id=>category(id).path[0]).concat(roots))].slice(0,3);
    const current=category(m.nav);
    function put(p,depth){
      const parent=document.createElement('div');parent.className='treeLine';
      parent.style.setProperty('--level',Math.min(3,depth));
      const subs=branch(p),opened=m.openFolders.has(p.id);
      if(subs.length){
        const expand=tool((opened?'折叠':'展开')+p.name,opened?'down':'next',()=>{
          if(opened)m.openFolders.delete(p.id);else m.openFolders.add(p.id);
          makeTree();
        },'expander');expand.setAttribute('aria-expanded',String(opened));parent.append(expand);
      }else parent.append(el('span','treeSpace'));
      const b=control('',()=>navigate(p.id),'folderLink');b.dataset.project=p.id;b.title=p.label;
      b.append(folderArt(p),el('span','trim',p.name));
      if(m.pins.includes(p.id)){
        const flag=ico('pin',12,'softPin');flag.title='固定导入目标';b.append(flag);
      }
      down(b,m.nav===p.id);parent.classList.toggle('current',m.nav===p.id);
      b.oncontextmenu=e=>{e.preventDefault();menuAt(e.clientX,e.clientY,[
        ['folder','打开分类',()=>navigate(p.id)],
        ['plus','新建子类',()=>createFolder(p)],
        ['pencil','重命名',()=>renameFolder(p)],
        ['wheel','设为快投目标',()=>setupPins(p)]
      ])};
      dropTarget(parent,p.id);parent.append(b);tree.append(parent);
      if(opened)subs.forEach(c=>put(c,depth+1));
    }
    pinned.forEach(p=>put(p,0));
    const overflow=roots.filter(r=>!pinned.includes(r));
    if(current && overflow.includes(current.path[0]) && m.expandedFor!==current.id){m.expandAll=true;m.expandedFor=current.id;}
    if(overflow.length){
      const b=control((m.expandAll?'收起其他客户':'其他客户')+' · '+overflow.length,()=>{m.expandAll=!m.expandAll;makeTree();},'moreTree',m.expandAll?'up':'down',15);
      tree.append(b);
      if(m.expandAll)overflow.forEach(p=>put(p,0));
    }
    const manage=control('全部分类 · '+m.projects.length,()=>chooseProject('浏览分类'),'allFolders','search',15);
    tree.append(manage);
    tree.scrollTop=prior;
  }
  function navCrumb(){
    $('back').disabled=!m.past.length;$('forward').disabled=!m.future.length;
    const target=$('breadcrumb');target.replaceChildren();
    const current=category(m.nav);
    const root=control('资料库',()=>navigate('all'),'crumb');
    target.append(root);
    for(const c of current?.path||[]){
      const b=control(c.name,()=>navigate(c.id),'crumb');b.title=c.label;
      target.append(ico('next',13),b);
    }
    if(!current && m.nav!=='all')target.append(ico('next',13),el('b','crumb',paneNames[m.nav]));
    target.scrollLeft=target.scrollWidth;
  }
  function snapshotNav(){return {nav:m.nav,q:finder.value,source:m.source,view:m.view,focus:m.focus,top:items.scrollTop};}
  function navigate(next,push=true){
    if(typeof next==='number'?!category(next):!(next in paneNames))return;
    if(push&&(m.nav!==next||finder.value||m.source!=='全部来源')){
      m.past.push(snapshotNav());m.future=[];
    }
    m.nav=next;m.selected=[];m.focus=null;m.multi=false;m.rangeBase=null;
    m.source='全部来源';finder.value='';m.drawer='';
    m.expandedFor=null;
    if(typeof next==='number')for(const p of category(next).path)m.openFolders.add(p.id);
    render('fresh');
    $('tree').querySelector('.current')?.scrollIntoView({block:'nearest'});
    escapeFocus();
  }
  function travel(from,to){
    while(from.length){
      const last=from.pop();
      if(typeof last.nav==='number'&&!category(last.nav))continue;
      to.push(snapshotNav());m.nav=last.nav;finder.value=last.q;m.source=last.source;m.view=last.view;
      m.selected=[last.focus];m.focus=last.focus;m.multi=false;m.drawer='';
      render('fresh');items.scrollTop=last.top;escapeFocus();break;
    }
  }
  function searchLine(){
    const filtered=!!finder.value||m.source!=='全部来源';
    $('filterLine').hidden=!filtered;$('filterLine').replaceChildren();
    if(m.source!=='全部来源'){
      $('filterLine').append(control(m.source+' ×',()=>{m.source='全部来源';render('fresh')},'chip'));
    }
    if(finder.value&&m.nav!=='all'&&m.nav!=='trash'){
      $('filterLine').append(control('搜全部项目',()=>{
        const s=finder.value;navigate('all');finder.value=s;render('fresh');finder.focus();
      },'chip'));
    }
    if(filtered)$('filterLine').append(control('清除筛选',()=>{finder.value='';m.source='全部来源';render('fresh');finder.focus()},'textBtn'));
    $('clearSearch').hidden=!finder.value;
    finder.previousElementSibling.title='当前范围内搜索';
    $('filter').classList.toggle('active',m.source!=='全部来源');
  }
  function checkbox(selected){
    const box=el('i','selectBox');
    if(selected)box.innerHTML=glyph('done',13);
    return box;
  }
  function createRow(r){
    const compact=m.view==='columns',grid=m.view==='grid';
    const n=el('article','item '+(r.task&&r.done?'complete':''));
    n.dataset.item=r.id;n.tabIndex=-1;n.setAttribute('role','option');
    n.setAttribute('aria-label',r.title+'，'+categoryLabel(m,r.projectId)+'，'+r.origin);
    n.title=r.title+'\n'+categoryLabel(m,r.projectId);
    n.id='item-'+r.id;n.draggable=!r.deleted;
    const task=tool(r.done?'恢复待办':'完成待办',r.done?'circ':'checkBox',e=>{
      e.stopPropagation();mutate([r.id],()=>({done:!r.done}),r.done?'待办已恢复':'待办已完成');
    },'taskMark');
    const star=tool(r.star?'取消收藏':'加入收藏','star',e=>{
      e.stopPropagation();mutate([r.id],()=>({star:!r.star}),r.star?'已取消收藏':'已加入收藏');
    },'starMark');
    down(star,r.star);
    const checked=m.selected.includes(r.id);n.setAttribute('aria-selected',String(checked));
    const select=control('',e=>{e.stopPropagation();m.multi=true;selectItem(r.id,true,e.shiftKey)},'boxArea');
    select.title=checked?'取消选中':'选中资料';select.setAttribute('aria-label',select.title);select.append(checkbox(checked));
    n.append(select);
    if(grid){
      const art=el('div','tilePicture');art.append(thumb(r,true));n.append(art);
    }
    const name=el('div','nameCell');
    if(!grid)name.append(thumb(r));
    const title=el('div','fileTitle');
    title.append(el('b','trim',r.title),el('small','trim',grid||compact?categoryLabel(m,r.projectId):r.origin+' · '+r.from));
    name.append(title);
    n.append(name);
    if(!grid&&!compact){
      const cat=el('div','where');cat.title=categoryLabel(m,r.projectId);
      const p=category(r.projectId);
      if(p){cat.append(el('span','trim',p.path[0].name));if(p.parent)cat.append(el('small','trim',p.name));}
      else cat.append(el('span','unfiled','待整理'));
      n.append(cat,el('time','',stamp(r.time)));
    }
    const tools=el('div','itemTools');
    if(!r.deleted && r.task)tools.append(task);
    if(!r.deleted)tools.append(star);
    const more=tool('更多操作','more',e=>{
      e.stopPropagation();if(!m.selected.includes(r.id))selectSingle(r.id);
      rowMenu(pointOn(more));
    },'rowMore');
    tools.append(more);n.append(tools);
    n.onclick=e=>{if(!e.target.closest('button'))selectItem(r.id,e.ctrlKey||e.metaKey||m.multi,e.shiftKey)};
    n.ondblclick=e=>{if(!e.target.closest('button')){selectSingle(r.id);showDetail(r)}};
    n.oncontextmenu=e=>{e.preventDefault();if(!m.selected.includes(r.id))selectSingle(r.id);rowMenu({x:e.clientX,y:e.clientY})};
    n.ondragstart=e=>{
      if(r.deleted||e.target.closest('button')){e.preventDefault();return;}
      if(!m.selected.includes(r.id))selectSingle(r.id);
      dragRows=activeSelection();
      e.dataTransfer.effectAllowed='move';
      e.dataTransfer.setData('application/x-shanji-demo-rows',dragRows.join(','));
      win.classList.add('dragging');clearTimeout(timer);
    };
    n.ondragend=endDrag;
    return n;
  }
  function drawHead(){
    const area=$('headings');area.replaceChildren();area.hidden=m.view!=='list';
    if(area.hidden)return;
    const choose=control('',allSelected,'boxArea');choose.setAttribute('aria-label','全选当前列表');
    choose.title='全选当前列表';choose.append(checkbox(visibleRows.length>0&&m.selected.length===visibleRows.length));
    area.append(choose);
    for(const [sort,label,cls] of [['title','名称','sortTitle'],['projectId','所属项目','sortPath'],['time','收集时间','sortTime']]){
      const btn=control(label,()=>setSort(sort),cls);
      if(sort===m.sort)btn.append(ico(m.direction===1?'up':'down',13));
      area.append(btn);
    }
  }
  function selectSingle(id,show=false){
    m.focus=id;m.selected=[id];m.rangeBase=id;m.multi=false;
    if(show){m.inspector=true;if(isSlim())m.drawer='preview';}
    refreshSelection();
  }
  function selectItem(id,toggle,range){
    const ids=visibleRows.map(r=>r.id);
    if(range&&ids.includes(m.rangeBase)){
      const x=ids.indexOf(m.rangeBase),y=ids.indexOf(id);
      m.selected=ids.slice(Math.min(x,y),Math.max(x,y)+1);m.focus=id;
    }else if(toggle){
      m.selected=m.selected.includes(id)?m.selected.filter(key=>key!==id):[...m.selected,id];
      m.rangeBase=id;m.focus=m.selected.includes(id)?id:m.selected.at(-1);
    }else{
      selectSingle(id,isSlim());
      if(m.drawer!=='preview')escapeFocus();
      return;
    }
    refreshSelection();escapeFocus();
  }
  function allSelected(){
    m.multi=true;
    m.selected=m.selected.length===visibleRows.length?[]:visibleRows.map(r=>r.id);
    m.focus=m.selected.at(-1)||null;refreshSelection();
  }
  function refreshSelection(){
    for(const row of all('#items [data-item]')){
      const chosen=onList(m,+row.dataset.item);
      row.setAttribute('aria-selected',String(chosen));
      const btn=row.querySelector('.boxArea');
      btn.replaceChildren(checkbox(chosen));
      btn.setAttribute('aria-label',chosen?'取消选中':'选中资料');
    }
    if(m.focus)items.setAttribute('aria-activedescendant','item-'+m.focus);
    else items.removeAttribute('aria-activedescendant');
    drawHead();drawPreview();drawStatus();layout();
  }

function drawStatus(){
    const bar=$('statusLine'),ids=activeSelection();
    bar.replaceChildren();win.classList.toggle('multi',m.multi||ids.length>1);
    down($('selectMode'),m.multi||ids.length>1);
    if(m.multi||ids.length>1){
      const all=control(ids.length===visibleRows.length?'取消全选':'全选',allSelected,'textBtn');
      bar.append(all,el('span','','已选 '+ids.length+' 项'));
      if(!ids.length)return;
      if(m.nav!=='trash'){
        bar.append(control('移动',()=>chooseProject('移动到',ids),'textBtn','folder',14),
          control('收藏',()=>mutate(ids,()=>({star:true}),'已收藏所选资料'),'textBtn','star',14));
      }
      bar.append(control(m.nav==='trash'?'恢复':'移除',()=>discard(ids),m.nav==='trash'?'textBtn':'textBtn danger',m.nav==='trash'?'undo':'trash',14));
    }else{
      const hint=m.nav==='trash'?'原件保留，可恢复记录':m.view==='columns'?'先选客户，再选子类':'可多选并拖到左侧项目';
      bar.append(el('span','',hint));
      if(m.undo.length)bar.append(control('撤销上一步',undo,'textBtn','undo',14));
      else bar.append(el('span','rightCount',visibleRows.length+' 项'));
    }
  }
  function line(label,value){
    const row=el('div','detailLine');row.append(el('span','',label),el('b','',value));return row;
  }
  function drawPreview(){
    const dest=$('preview');
    dest.replaceChildren();
    const ids=activeSelection(), r=record(m.focus);
    const title=el('header','previewTop');
    title.append(el('b','',ids.length>1?'已选 '+ids.length+' 项':'资料详情'),tool('关闭详情','close',()=>{
      if(isSlim())m.drawer='';else m.inspector=false;
      layout();
    }));
    dest.append(title);
    const inside=el('div','previewScroll');
    dest.append(inside);
    if(!r||!ids.length){
      inside.append(el('p','empty','选择一条资料查看详情'));return;
    }
    if(ids.length>1){
      const stack=el('div','miniStack');
      m.rows.filter(r=>ids.includes(r.id)).slice(0,5).forEach(item=>stack.append(thumb(item)));
      inside.append(stack,el('h2','','已选择 '+ids.length+' 项'),el('p','muted','可批量整理本次选中的资料。'));
      const c=el('div','previewActions');
      if(m.nav!=='trash')c.append(control('移动到…',()=>chooseProject('移动到',ids),'pill','folder'));
      c.append(control(m.nav==='trash'?'恢复':'从闪记移除',()=>discard(ids),'pill',m.nav==='trash'?'undo':'trash'));
      inside.append(c);return;
    }
    const art=control('',()=>showDetail(r),'previewArt');
    art.title='放大查看';art.setAttribute('aria-label','放大查看 '+r.title);
    art.append(thumb(r,true),ico('expand',15,'zoomBadge'));
    const badges=el('div','detailBadges');
    if(r.star)badges.append(el('span','starBadge','已收藏'));
    if(r.task)badges.append(el('span','taskBadge',r.done?'已完成':'待办'));
    if(r.file)badges.append(el('span','fileBadge','关联原件'));
    inside.append(art,el('h2','recordTitle',r.title));
    if(badges.children.length)inside.append(badges);
    const fields=el('div','details');
    fields.append(line('所属项目',categoryLabel(m,r.projectId)),line('来源',r.origin+' · '+r.from),line('收集时间',stamp(r.time,true)));
    inside.append(fields);
    if(r.body&&r.raw!==r.body&&r.kind!=='note')inside.append(el('p','detailText',r.body));
    if(r.note)inside.append(el('p','detailNote',r.note));
    if(r.file)inside.append(el('p','linkHint','模拟关联 · 保留原文件'));
    const buttons=el('div','previewActions');
    if(!r.deleted){
      buttons.append(control('移动',()=>chooseProject('移动到',[r.id]),'pill','folder'),
        control('编辑',()=>editItem(r),'pill','pencil'));
      const more=tool('更多操作','more',()=>rowMenu(pointOn(more)));buttons.append(more);
    }else buttons.append(control('恢复资料',()=>discard([r.id]),'pill','undo'));
    dest.append(buttons);
  }
  function columns(){
    const host=$('columns');
    host.hidden=m.view!=='columns';host.replaceChildren();
    if(host.hidden)return;
    const current=category(m.nav);
    const root=current?.path[0]||null;
    const level=current&&(branch(current).length || !current.parent)?current:current?.parent;
    const clients=el('div','columnPane'), children=el('div','columnPane childPane');
    clients.append(el('b','columnLabel','客户'));
    function catRow(parent,p,active){
      const b=control('',()=>navigate(p.id),'columnRow');
      b.dataset.columnId=p.id;b.append(folderArt(p),el('span','trim',p.name));
      b.title=p.label;
      if(branch(p).length)b.append(ico('next',12));
      down(b,active);dropTarget(b,p.id);parent.append(b);
    }
    const entire=control('所有客户',()=>navigate('all'),'columnRow','library',16);
    down(entire,!root);clients.append(entire);
    for(const p of branch())catRow(clients,p,root===p);
    host.append(clients);
    if(root){
      children.append(el('b','columnLabel',level.name));
      const parent=control('本级及下属',()=>navigate(level.id),'columnRow','layers',16);
      down(parent,current===level);children.append(parent);
      if(level.parent)children.append(control('上一级',()=>navigate(level.parent.id),'columnRow','prev',14));
      for(const p of branch(level))catRow(children,p,current===p);
      host.append(children);
    }
    items.parentElement.classList.toggle('nested',!!root);
  }
  function drawItems(resetScroll){
    const top=items.scrollTop;
    visibleRows=filteredRows(m,finder.value);
    const ids=visibleRows.map(r=>r.id);
    m.selected=m.selected.filter(id=>ids.includes(id));
    if(!m.multi&&!m.selected.length&&ids.length)m.selected=[ids[0]];
    if(!m.selected.includes(m.focus))m.focus=m.selected[0]||null;
    if(!ids.includes(m.rangeBase))m.rangeBase=m.focus;
    items.replaceChildren();
    if(!visibleRows.length){
      const empty=el('div','empty');
      empty.append(ico(finder.value?'search':'tray',33),el('b','',finder.value?'没找到匹配的资料':m.nav==='trash'?'回收站为空':'这里还没有资料'));
      if(finder.value||m.source!=='全部来源')empty.append(control('清除筛选',()=>{finder.value='';m.source='全部来源';render('fresh')},'pill'));
      items.append(empty);
    }else for(const r of visibleRows)items.append(createRow(r));
    $('quantity').textContent=visibleRows.length+' 项';
    drawHead();drawPreview();drawStatus();
    if(m.focus)items.setAttribute('aria-activedescendant','item-'+m.focus);else items.removeAttribute('aria-activedescendant');
    items.scrollTop=resetScroll?0:top;
  }
  function render(reason='preserve'){
    const hold=reason==='preserve',old=m.focus,top=$('preview').querySelector('.previewScroll')?.scrollTop||0;
    setBody();smartButtons();makeTree();navCrumb();searchLine();
    $('viewTitle').textContent=rowLabels();$('viewTitle').title=rowLabels();
    for(const b of all('#manager [data-view]'))down(b,b.dataset.view===m.view);
    columns();drawItems(!hold);layout();
    if(hold&&m.focus===old)$('preview').querySelector('.previewScroll').scrollTop=top;
  }
  function setSort(field,dir){
    m.direction=dir||(m.sort===field?-m.direction:(field==='time'?-1:1));m.sort=field;render('fresh');
  }
  function mutate(ids,fn,message){
    if(!changeRows(m,ids,fn))return;
    render();notice(message,true);
  }
  function discard(ids){
    const restore=m.nav==='trash';
    if(changeRows(m,ids,()=>({deleted:!restore}))){
      m.multi=false;m.drawer='';render();
      notice(restore?'已恢复 '+ids.length+' 项':'已移到回收站，原件保留',true);
    }
  }
  function move(ids,id){
    if(id!==null&&!category(id))return;
    const different=ids.filter(i=>record(i)&&record(i).projectId!==id);
    if(!different.length){notice('已经在这个分类里');return;}
    if(changeRows(m,different,()=>({projectId:id}))){
      m.multi=false;m.drawer='';render();
      notice('已移动 '+different.length+' 项至 '+categoryLabel(m,id),true);
    }
  }
  function hideMenu(){
    $('popupMenu').hidden=true;lastMenu=null;
    $('filter').setAttribute('aria-expanded','false');
  }
  function menuAt(x,y,commands){
    hideMenu();quiet();
    const menu=$('popupMenu');menu.replaceChildren();menu.hidden=false;
    for(const row of commands){
      if(!row){menu.append(el('hr'));continue;}
      const [symbol,label,fn,style]=row;
      const b=control(label,()=>{hideMenu();fn();},'cmd '+(style||''),symbol,16);
      menu.append(b);
    }
    const bounds=win.getBoundingClientRect();
    const left=x-bounds.left,top=y-bounds.top;
    menu.style.left=Math.max(5,Math.min(left,win.clientWidth-menu.offsetWidth-7))+'px';
    menu.style.top=Math.max(5,Math.min(top,win.clientHeight-menu.offsetHeight-6))+'px';
    menu.querySelector('button')?.focus({preventScroll:true});
  }
  function rowMenu(point){
    const ids=activeSelection();if(!ids.length)return;
    const one=ids.length===1?record(ids[0]):null;
    const commands=[];
    if(one)commands.push(['expand','放大预览',()=>showDetail(one)]);
    if(m.nav==='trash')commands.push(['undo','恢复资料',()=>discard(ids)]);
    else{
      if(one)commands.push(['pencil','编辑标题与备注',()=>editItem(one)]);
      const allStar=ids.every(id=>record(id).star),allTask=ids.every(id=>record(id).task);
      commands.push(['folder','移动到…',()=>chooseProject('移动到',ids)],
        ['star',allStar?'取消收藏':'加入收藏',()=>mutate(ids,()=>({star:!allStar}),allStar?'已取消收藏':'已收藏')],
        ['circ',allTask?'移出待办':'加入待办',()=>mutate(ids,r=>allTask?{task:false,done:false}:r.task?{}:{task:true,done:false},allTask?'已移出待办':'已加入待办')],
        null,['trash','从闪记移除',()=>discard(ids),'danger']);
    }
    menuAt(point.x,point.y,commands);
  }
  function filterMenu(){
    const p=pointOn($('filter'));
    menuAt(p.x-60,p.y,[
      ...originNames.map(name=>[m.source===name?'done':'',name,()=>{m.source=name;render('fresh')},m.source===name?'current':'']),
      null,...[['time','最近收集',-1],['title','按名称排列',1],['projectId','按项目排列',1]].map(([key,name,dir])=>
        [m.sort===key&&m.direction===dir?'done':'',name,()=>setSort(key,dir),m.sort===key&&m.direction===dir?'current':''])
    ]);
    lastMenu='filter';$('filter').setAttribute('aria-expanded','true');
  }
  function closeForm(refocus=true){
    m.dialog='';$('formSheet').hidden=true;$('managerShade').hidden=true;
    $('formSheet').replaceChildren();
    if(refocus&&formReturn?.isConnected)formReturn.focus({preventScroll:true});
    formReturn=null;
  }
  function form(title,type='detail'){
    quiet();hideMenu();m.dialog=type;
    formReturn=document.activeElement;
    const panel=$('formSheet');
    panel.replaceChildren();panel.hidden=false;
    panel.dataset.form=type;panel.setAttribute('aria-label',title);
    $('managerShade').hidden=false;
    const h=el('header','formTop');
    h.append(el('h2','',title),tool('关闭','close',()=>closeForm()));
    const content=el('div','formContent');
    panel.append(h,content);return content;
  }
  function showDetail(r){
    const box=form('资料预览');
    box.append(thumb(r,true),el('h2','recordTitle',r.title),el('p','muted',categoryLabel(m,r.projectId)+' · '+r.origin+' · '+r.from));
    if(r.body && r.kind!=='note' && r.body!==r.raw)box.append(el('p','detailText',r.body));
    if(r.file)box.append(el('p','linkHint','示例文件 · 仅展示关联信息，未打开本地原件'));
    if(r.note)box.append(el('p','detailNote',r.note));
    if(!r.deleted)box.append(control('编辑备注',()=>editItem(r),'pill','pencil'));
    $('formSheet').querySelector('button').focus();
  }
  function editItem(r){
    const box=form('编辑资料','edit');
    const f=el('form','fields'),title=el('input'),note=el('textarea');
    title.id='editTitle';title.value=r.title;title.maxLength=120;title.required=true;
    note.id='editNote';note.value=r.note;note.rows=4;note.maxLength=1000;note.placeholder='补充项目背景或后续安排';
    const save=el('button','primary','保存');save.type='submit';
    f.onsubmit=e=>{
      e.preventDefault();if(!title.value.trim())return;
      const changes={title:title.value.trim(),note:note.value.trim()};
      closeForm(false);mutate([r.id],()=>changes,'已更新标题与备注');
    };
    for(const [labelText,n] of [['显示标题',title],['备注',note]]){
      const wrap=el('label','',labelText);wrap.append(n);f.append(wrap);
    }
    if(r.file)f.append(el('small','muted','修改标题不会重命名原文件。'));
    f.append(save);box.append(f);title.focus();title.select();
  }

function projectButtons(box,selected,allowRoot=true){
    const select=el('select','');select.setAttribute('aria-label','上级分类');
    if(allowRoot)select.append(new Option('顶层客户',''));
    for(const p of m.projects)select.append(new Option(p.label,String(p.id)));
    select.value=selected?String(selected.id):'';
    box.append(select);return select;
  }
  function nameForm(p,parent,initial='',ids=[]){
    const box=form(p?'重命名分类':'新建分类','folder');
    const f=el('form','fields'),field=el('input'),error=el('p','danger');
    let select;
    if(!p){
      const parentLabel=el('label','','上级分类');
      select=projectButtons(parentLabel,parent);f.append(parentLabel);
    }
    const label=el('label','','分类名称');
    field.id='folderTitle';field.maxLength=60;field.required=true;
    field.value=p?p.name:initial;field.placeholder='输入客户或项目名称';
    const submit=el('button','primary',p?'保存':ids.length?'新建并移动':'新建分类');
    submit.type='submit';error.setAttribute('role','status');
    label.append(field);f.append(label,el('small','muted','仅改变演示资料库，不操作电脑上的目录。'),error,submit);
    f.onsubmit=e=>{
      e.preventDefault();
      const ptr=p?p.parent:select.value===''?null:category(+select.value);
      const name=field.value.trim(),norm=ProjectSearch.compact(name);
      if(!norm){error.textContent='请填写分类名称';return;}
      if(/[\\/›>]/.test(name)){error.textContent='请用上级分类区分层级';return;}
      if(m.projects.some(t=>t!==p&&t.parent===ptr&&ProjectSearch.compact(t.name)===norm)){
        error.textContent='同级已经有这个名字';return;
      }
      checkpoint(m);
      let next;
      if(p){
        const cache=new Map();
        function rebuild(item){
          if(!item)return null;
          if(!cache.has(item.id)){
            const root=rebuild(item.parent);
            const fresh=ProjectSearch.project(item.id,root,item===p?name:item.name,item.number,item.color);
            cache.set(item.id,fresh);
          }
          return cache.get(item.id);
        }
        m.projects=m.projects.map(rebuild);next=category(p.id);
      }else next=addProject(m,name,ptr);
      if(ids.length)m.rows=m.rows.map(row=>ids.includes(row.id)?{...row,projectId:next.id}:row);
      closeForm(false);
      if(p||ids.length)render();else navigate(next.id);
      notice(p?'分类已改名':ids.length?'已移动至 '+next.label:'已新建 '+next.name,true);
    };
    box.append(f);field.focus();field.select();
  }
  function createFolder(parent=null){nameForm(null,parent);}
  function renameFolder(p){nameForm(p,p.parent);}
  function chooseProject(title,ids=[]){
    const box=form(title,'choose');
    const q=el('input','dialogSearch');q.type='search';q.maxLength=80;
    q.placeholder='搜索 '+m.projects.length+' 个分类 · 名称、首拼或编号';
    q.setAttribute('aria-label','选择目标分类');
    const list=el('div','locationList');
    let targets=[],cursor=0;
    const choose=id=>{closeForm(false);if(ids.length)move(ids,id);else navigate(id)};
    const highlight=()=>{
      targets.forEach((b,i)=>down(b,cursor===i));
      targets[cursor]?.scrollIntoView({block:'nearest'});
    };
    const redraw=()=>{
      list.replaceChildren();targets=[];cursor=0;
      const tree=p=>branch(p).flatMap(c=>[c,...tree(c)]);
      const hits=q.value.trim()?ProjectSearch.search(m.projects,q.value,null,m.recent).matches.map(t=>t.p):tree(null);
      if(!hits.length)list.append(el('p','empty','没有匹配的分类'));
      for(const p of hits){
        const b=control('',()=>choose(p.id),'location');
        b.dataset.dest=p.id;b.append(folderArt(p),el('span','',p.label),el('code','',p.number));
        list.append(b);targets.push(b);
      }
      highlight();
    };
    q.oninput=redraw;
    q.onkeydown=e=>{
      if(e.isComposing||e.keyCode===229||!targets.length)return;
      if(['ArrowDown','ArrowUp'].includes(e.key)){
        e.preventDefault();
        cursor=(cursor+targets.length+(e.key==='ArrowDown'?1:-1))%targets.length;highlight();
      }else if(e.key==='Enter'&&!e.repeat){e.preventDefault();targets[cursor]?.click();}
    };
    const bottom=el('div','chooseFooter');
    bottom.append(control('新建分类',()=>nameForm(null,category(m.nav),q.value,ids),'textBtn','plus'),
      control('待整理',()=>choose(ids.length?null:'inbox'),'textBtn','tray'));
    box.append(q,list,bottom);redraw();q.focus();
  }
  function setupPins(proposed=null){
    const box=form('快投设置','pins');
    const slots=m.pins.slice(),labels=['左上','右上','右侧'];
    const explanation=el('p','muted','前三个方向是固定项目。其余方向显示最近使用的分类，并排除重复项。');
    const fields=el('div','fields');
    const choices=[];
    function set(i,id){
      const j=slots.indexOf(id);
      if(j>=0)slots[j]=slots[i];
      slots[i]=id;
      choices.forEach((select,k)=>select.value=String(slots[k]));
    }
    for(let i=0;i<slots.length;i++){
      const label=el('label','',labels[i]);
      const select=projectButtons(label,category(slots[i]),false);
      select.id='slot-'+i;select.setAttribute('aria-label',labels[i]+'固定项目');
      select.onchange=()=>set(i,+select.value);
      fields.append(label);choices.push(select);
    }
    if(proposed)set(0,proposed.id);
    const save=control('保存位置',()=>{
      checkpoint(m);m.pins=slots.slice();
      // Keep the original recency order. listFor omits pinned destinations.
      closeForm(false);render();notice('已更新固定导入目标',true);
    },'primary');
    save.id='savePins';
    fields.append(save);
    box.append(explanation,fields);
    choices[0].focus();
  }
  $('pinChoices').onclick=()=>setupPins();
  $('newFolder').onclick=()=>createFolder(category(m.nav));
  $('findProject').onclick=()=>chooseProject('查找分类');
  $('back').onclick=()=>travel(m.past,m.future);
  $('forward').onclick=()=>travel(m.future,m.past);
  $('filter').onclick=()=>lastMenu==='filter'?hideMenu():filterMenu();
  $('togglePreview').onclick=()=>{
    if(isSlim())m.drawer=m.drawer==='preview'?'':'preview';
    else m.inspector=!m.inspector;
    layout();
  };
  $('sidebarToggle').onclick=()=>{
    if(isTiny())m.drawer=m.drawer==='side'?'':'side';
    else m.side=(win.classList.contains('noSide')?'yes':'no');
    layout();
  };
  $('railShade').onclick=()=>{m.drawer='';layout()};
  $('selectMode').onclick=()=>{
    if(m.multi||m.selected.length>1){m.multi=false;if(visibleRows.length)selectSingle(m.focus||visibleRows[0].id);else refreshSelection();}
    else{m.multi=true;m.selected=[];m.focus=null;refreshSelection();}
  };
  $('managerShade').onclick=()=>{if(!['edit','folder'].includes(m.dialog))closeForm()};
  finder.oninput=()=>{m.multi=false;m.selected=[];m.focus=null;render('fresh')};
  finder.onkeydown=e=>{
    if(e.isComposing||e.keyCode===229||!visibleRows.length)return;
    if(e.key==='Enter'||e.key==='ArrowDown'){
      e.preventDefault();selectSingle(visibleRows[0].id);escapeFocus();
    }
  };
  $('clearSearch').onclick=()=>{finder.value='';finder.dispatchEvent(new Event('input'));finder.focus()};
  for(const b of all('#manager [data-view]'))b.onclick=()=>{
    m.view=b.dataset.view;m.drawer='';m.side='auto';render();
    if(m.focus)items.querySelector('[aria-selected=true]')?.scrollIntoView({block:'nearest'});
  };
  items.onkeydown=e=>{
    if(e.isComposing||floating()||modal()||m.review)return;
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='a'){e.preventDefault();allSelected();return;}
    if(e.key==='Delete'&&!e.repeat&&m.nav!=='trash'){e.preventDefault();discard(activeSelection());return;}
    const current=record(m.focus);
    if((e.key===' '||e.key==='Enter')&&current&&!e.repeat){e.preventDefault();showDetail(current);return;}
    if(!visibleRows.length)return;
    const n=Math.max(0,visibleRows.findIndex(r=>r.id===m.focus));
    const line=m.view==='grid'?Math.max(1,getComputedStyle(items).gridTemplateColumns.split(' ').length):1;
    const steps={ArrowUp:-line,ArrowDown:line,ArrowLeft:-1,ArrowRight:1,Home:-n,End:visibleRows.length-1-n};
    if(!Object.hasOwn(steps,e.key))return;
    e.preventDefault();
    const i=Math.max(0,Math.min(visibleRows.length-1,n+steps[e.key]));
    if(e.shiftKey)selectItem(visibleRows[i].id,false,true);else selectSingle(visibleRows[i].id);
    items.querySelector('[data-item="'+m.focus+'"]')?.scrollIntoView({block:'nearest'});
  };
  document.addEventListener('pointerdown',e=>{
    if(!$('popupMenu').hidden && !m.review&&!e.target.closest('#popupMenu,#filter'))hideMenu();
  });
