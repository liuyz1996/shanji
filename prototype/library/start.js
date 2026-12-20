  const cleanDocument='<!doctype html>\n'+document.documentElement.outerHTML;
  const $=id=>document.getElementById(id), all=s=>[...document.querySelectorAll(s)];
  const stage=$('stage'),win=$('manager'),finder=$('librarySearch'),items=$('items');
  const down=(b,v)=>b.setAttribute('aria-pressed',String(!!v));
  const pointOn=(b)=>{const r=b.getBoundingClientRect();return {x:r.left+r.width/2,y:r.bottom+5}};
  const actions={type:'打字搜索',wheel:'方向快投',columns:'分栏点选'};
  const viewLabels={list:'列表',grid:'卡片',columns:'分栏'};
  const record=id=>m.rows.find(r=>r.id===id);
  const category=id=>catById(m,id);
  const branch=(p=null)=>m.projects.filter(q=>q.parent===p);
  const rowLabels=()=>typeof m.nav==='number'?category(m.nav)?.name||'全部资料':paneNames[m.nav];
  const onList=(m,id)=>m.selected.includes(id);
  const escapeFocus=()=>{if(!win.hidden && !m.review && $('capture').hidden)items.focus({preventScroll:true})};
  const floating=()=>!$('capture').hidden;
  const modal=()=>!$('guide').hidden||!$('formSheet').hidden||!$('popupMenu').hidden;
  const isSlim=()=>win.clientWidth<936;
  const isTiny=()=>win.clientWidth<695;
  let m=newLibrary(),visibleRows=[],dragRows=[],ui,slider=null,review,timer,auxTimer,hoverTimer,messageTimer;
  let lastMenu=null,formReturn=null,editorState=[0,0,0],savedFrame=null,dragSource=null;
  const navIcons={all:'library',inbox:'tray',tasks:'circ',stars:'star'};
  for(const n of all('[data-logo]'))n.innerHTML=mark();
  for(const n of all('[data-icon]'))n.innerHTML=glyph(n.dataset.icon,n.closest('.square')?17:16);
  function setBody(){
    Object.assign(document.body.dataset,{state:m.state,total:m.rows.filter(r=>!r.deleted).length,mode:m.mode,view:m.view,edge:m.dock});
    down($('showManager'),m.state==='shown');
    down($('workScene'),m.state!=='shown');
    down($('pinManager'),m.pin);
    down($('maxManager'),m.max);
    win.classList.toggle('pinned',m.pin);
    win.dataset.panel=m.view;
    $('pinManager').title=m.pin?'取消固定，恢复自动收起':'固定主窗，暂停自动收起';
    $('maxManager').title=m.max?'还原窗口':'最大化';
    $('dockManager').title=m.pin?'先取消固定再使用贴边隐藏':'贴边收起，悬停短条展开';
    $('edgeTab').dataset.edge=m.dock||'right';
    for(const b of all('[data-capture-mode]'))down(b,b.dataset.captureMode===m.mode);
  }
  function quiet(){
    clearTimeout(messageTimer);
    $('message').hidden=true;
  }
  function notice(text,undo=false,reveal=null){
    quiet();
    $('notice').textContent=text;$('undo').hidden=!undo;
    $('jump').hidden=!reveal;
    $('jump').onclick=()=>{quiet();reveal?.()};
    $('message').hidden=false;
    messageTimer=setTimeout(quiet,undo?9000:3400);
  }
  function undo(){
    if(m.review||floating()||modal()||!revert(m))return;
    render('preserve');notice('已撤销上一步');
  }
  $('undo').onclick=undo;
  function gotoItem(id){
    const r=record(id);if(!r)return;
    showManager();
    navigate(r.deleted?'trash':'all');
    selectSingle(id,true);
    items.querySelector('[data-item="'+id+'"]')?.scrollIntoView({block:'nearest'});
  }
  function activeSelection(){
    return visibleRows.filter(r=>m.selected.includes(r.id)).map(r=>r.id);
  }
  function dropTarget(b,destination){
    b.addEventListener('dragover',e=>{
      if(!dragRows.length||m.nav==='trash')return;
      e.preventDefault();e.dataTransfer.dropEffect='move';b.classList.add('target');
    });
    b.addEventListener('dragleave',e=>{if(!b.contains(e.relatedTarget))b.classList.remove('target')});
    b.ondrop=e=>{
      if(!dragRows.length||m.nav==='trash')return;
      e.preventDefault();e.stopPropagation();
      const ids=dragRows.slice();endDrag();move(ids,destination);
    };
  }
  function endDrag(){
    dragRows=[];win.classList.remove('dragging');
    for(const node of all('#manager .target'))node.classList.remove('target');
    scheduleHide();
  }
