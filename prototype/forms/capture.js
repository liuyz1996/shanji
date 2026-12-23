function disposePickers(){
  pick?.destroy();pick=null;modalPicker?.destroy();modalPicker=null;
}
function switcher(root,kind,onChoose,onCancel,query=''){
  return mountPicker(root,{projects:state.projects, pinned:state.pinned,recent:state.recent,query,kind,icon,
    overview:kind==='switch'&&modal?.type==='switch',
    onPin:pin,onCancel,onChoose,onCreate(draft,mode){const p=createProject(draft);onChoose(p,mode)}});
}
function picturePane(v){
  if(v.type==='text'){
    return `<div class="original-bubble" data-drag="window"><div>${chip(v)}<span>${v.when||'刚刚'}</span></div>
      <p>${itemTitle(v)}</p></div>`;
  }
  const image=v.type==='image';
  const preview=image
    ?`<button data-act="zoom" data-id="incoming" class="polaroid" title="放大预览"><img src="${images[v.image]}" alt="${escapeHTML(v.name)}"><span>${icon('expand',17)}</span></button>`
    :`<div class="sample-file"><div class="sheet-title">${fileArt(v)}<b>物料清单</b></div>
      <div class="fake-table"><div>物料名称</div><div>规格</div><div>用量</div>
      <span>保险丝</span><span>2 A</span><span>1</span><span>输入电容</span><span>100 μF</span><span>2</span>
      <span>接线端子</span><span>2P</span><span>1</span><span>控制板</span><span>Rev.02</span><span>1</span></div></div>`;
  return `<div class="capture-stack">
      <div class="print" data-drag="window">${preview}
        <div class="caption"><div><b>${escapeHTML(v.name)}</b><small>${v.dim?v.dim+'　·　':''}${escapeHTML(v.size)}${v.linked?'　·　仅关联原件':''}</small></div>
          ${v.linked?icon('link',18):''}</div>
      </div>
      <div class="preview-badge">${icon(v.linked?'folder':v.source==='snap'?'focus':'picture',15)}
        ${v.linked?'文件':v.source==='snap'?'截图':'图片'}
        ${v.linked?'':`<i></i><button data-act="relabel">${v.source==='snap'?'改为图片':'标为截图'}</button>`}</div>
    </div>`;
}
function drawFolderPicker(){
  const root=$('#capturePick'),m=capture.mode;
  root.innerHTML=`<div class="pick-field">${icon('search',18)}<input aria-label="搜索文件夹" id="folderQuery" autocomplete="off" maxlength="64" placeholder="搜索文件夹 · 输入名称或首拼">
  ${act('close-pick','x','取消收取')}</div>
  <div class="pick-results dir-area"><div class="file-mode">${['data','todo','star'].map(s=>`<button data-act="file-mode" data-id="${s}" aria-pressed="${s===m}">${modeName[s]}</button>`).join('')}
    <span>${icon('link',14)}仅关联原件</span></div><div id="dirs" class="scroll"></div></div>
    <div class="pick-foot">${cap('by-project','grid','切到项目') }${cap('new-dir','plus','新建文件夹')}</div>`;
  let index=0,available=[],approximate=false;
  const listening=new AbortController();
  const inp=$('#folderQuery');
  const highlight=()=>$$('.dir').forEach((r,i)=>{
    r.classList.toggle('on',i===index);
    if(index===i)r.scrollIntoView({block:'nearest'});
  });
  function update(prefix,pending=false){
    const query=inp.value.trim();
    const found=prefix?ProjectSearch.search(state.projects,prefix,null,[...state.pinned,...state.recent]):null;
    approximate=!!found?.fuzzy;
    available=found?found.matches.map(r=>r.p):[...new Set([...state.pinned,...state.recent])].map(getP).filter(Boolean);
    const results=$('#dirs');index=0;
    results.innerHTML=`<div class="pick-heading">${approximate?'相似目录 · Tab 采纳，回车按原字新建':available.length?prefix?'匹配目录':'常用目录':'未找到匹配目录'}<small>模拟磁盘</small></div>`+
      available.map(p=>`<button class="dir" data-act="choose-dir" data-id="${p.id}">${icon('folder',18)}<span><b>${escapeHTML(p.name)}</b><small>项目资料 › ${escapeHTML(pathName(p.id))}</small></span>${icon('enter',14)}</button>`).join('')+
      (!available.length&&!pending?`<button class="pick-create" data-act="new-dir">${icon('plus',16)}新建「${escapeHTML(query)}」</button>`:'');
    results.scrollTop=0;highlight();
  }
  function keyboardDirectory(e){
    if(e.repeat)return;
    if(['ArrowDown','ArrowUp'].includes(e.key)&&available.length){
      e.preventDefault();index=(index+(e.key==='ArrowDown'?1:-1)+available.length)%available.length;highlight();
    }
    if(e.key==='Tab'&&!e.shiftKey&&!e.ctrlKey&&inp.value&&available[index]){
      e.preventDefault();inp.value=available[index].label;
      const selected=available[index].id;refresh();index=available.findIndex(p=>p.id===selected);
      if(index<0)index=0;highlight();return;
    }
    if(e.key==='Enter'){
      e.preventDefault();if(available[index]&&!approximate)finishCollect(available[index].id,capture.mode);
      else openSheet('create-folder');
    }
  }
  const refresh=window.connectProjectInput(inp,$('#dirs'),update,keyboardDirectory,listening.signal);
  pick={value:()=>inp.value,focus:()=>inp.focus({preventScroll:true}),destroy:()=>listening.abort()};
  inp.value=capture.fq||'';refresh();inp.focus({preventScroll:true});
}
function showDrop(){
  const v=capture.value,word=v.type==='text',el=$('#drop');
  pick?.destroy();pick=null;
  el.hidden=false;
  el.className='capture-'+(word?'text':v.linked?'file':'shot')+(word&&capture.context?' by-source':'');
  el.innerHTML=`<div id="previewPane">${picturePane(v)}</div>
    <div class="targets"><div class="capture-pick" id="capturePick"></div>
    ${!v.linked?`<button class="use-folder" data-act="by-${capture.folders?'project':'folder'}">${icon(capture.folders?'grid':'folder',14)}${capture.folders?'切回项目':'文件夹'}</button>`:''}
    ${v.linked&&!capture.folders?cap('by-folder','folder','切回文件夹','','use-folder'):''}</div>`;
  if(capture.folders)drawFolderPicker();
  else {
    pick=switcher($('#capturePick'),'capture',finishCollect,()=>endCapture(),capture.query||'');
    pick.focus();
  }
  reservePicker();
}
function reservePicker(){
  const root=$('#capturePick');
  if(!root||!capture)return;
  const isMobile=matchMedia('(max-width:760px)').matches;
  const field=$('.pick-field',root),foot=$('.pick-foot',root);
  const beside=$('#drop').classList.contains('by-source')&&innerWidth>=1000;
  const capH=isMobile?Math.max(128,Math.min(innerHeight-348,342)):
    capture.value.type==='text'&&!beside?181:capture.folders?366:347;
  const limit=Math.min(capH,innerHeight-(beside?370:innerHeight<=590?309:275));
  root.style.minHeight=Math.max(0,limit)+field.offsetHeight+foot.offsetHeight+(isMobile?16:22)+'px';
  root.style.setProperty('--pick-limit',Math.max(96,limit)+'px');
}
function collect(value,key='message',preset=false){
  const paused=pendingReturn?.paused||pauseForm();
  if(capture)endCapture(true);else rememberSelection();
  closeSheet();hideToast();
  pendingReturn={scene:state.scene,x:state.x||0,y:state.y||0,paused};
  const context=!preset && ['desk','strip'].includes(pendingReturn.scene);
  capture={value:{...value},key,mode:'data',folders:!!value.linked,query:'',fq:'',context};
  state.scene=value.linked?'file':value.type==='text'?'text':'shot';
  state.x=state.y=0;
  paintScene();trigger.reset();
}
function endCapture(silent=false){
  if(!capture)return;
  const saved=pendingReturn||{scene:'desk',x:0,y:0};
  state.scene=saved.scene;state.x=saved.x;state.y=saved.y;
  pendingReturn=null;pick?.destroy();pick=null;capture=null;
  if(!silent){paintScene();restoreSelection();restoreForm(saved.paused)}
}
function finishCollect(p,how){
  if(!capture || !getP(p)&&p!==-2)return;
  const value=capture.value;
  const row=addRecord(value,p,how);
  closeSheet();endCapture();
  receipt(row);
}
function receipt(row){
  const name=row.mode==='todo'?'待办':row.star?'收藏':'资料';
  inform(pathName(row.p)+' · 已收为'+name,{act:'view-saved',label:'查看',id:row.id,image:row.image,undo:()=>{
    state.rows=state.rows.filter(r=>r!==row);
    historyRow(row,'撤销收取');redraw();inform('已撤销本次收取');
  }});
}
function openImage(id){
  const live=id==='incoming'?capture?.value:getItem(id);
  if(!live?.image)return;
  const root=$('#loupe');
  root.dataset.ref=id;
  root.innerHTML=`<button class="zoom-out" data-act="unzoom" aria-label="返回上一层">
   <img src="${images[live.image]}" alt="${escapeHTML(live.name)}">
   <span>${escapeHTML(live.name)}　 ·　 单击或按 Esc 返回</span></button>`;
  root.hidden=false;$('.zoom-out').focus({preventScroll:true});
}
function closeImage(){
  $('#loupe').hidden=true;$('#loupe').innerHTML='';
  if(capture){
    if(capture.folders)$('#folderQuery')?.focus({preventScroll:true});else pick?.focus();
  }else if(modal)$('#sheet [data-act="zoom"]')?.focus({preventScroll:true});
}
