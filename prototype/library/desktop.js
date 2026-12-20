const demoSources=samples.map(s=>({...s,kind:s.scene==='files'?(s.icon==='picture'?'image':'file'):s.scene}));
  const draft=$('draft');
  const baskets=new Map();
  let chosenSource=demoSources[0], currentBatch=[], restoreFocus=null, heldPointer=false;
  draft.value=draftText;
  draft.onfocus=()=>{m.editingDocument=true;};
  function trackCursor(){
    editorState=[draft.selectionStart,draft.selectionEnd,draft.scrollTop];
    $('grabText').disabled=editorState[0]===editorState[1];
  }
  ['input','pointerup','blur','keyup','select','scroll'].forEach(event=>draft.addEventListener(event,trackCursor));
  trackCursor();
  function synchronizeMode(mode){
    m.mode=mode;document.body.dataset.mode=mode;
    for(const b of all('[data-capture-mode]'))down(b,b.dataset.captureMode===mode);
    $('deskTip').textContent={type:'点选内容后输入归属，回车收下',wheel:'按住 Alt 点击样本，向目标拖动再松手',columns:'点选内容，先选客户，再点子类'}[mode];
  }
  function submitImport(action){
    if(m.review||!currentBatch.length)return false;
    const result=importRows(m,currentBatch,action);
    if(!result)return false;
    const group=baskets.get(action.source.client);
    if(group)for(const item of result.items){
      for(const id of group)if(demoSources[id].text===item.raw)group.delete(id);
    }
    const retained=items.scrollTop;
    const before=items.getBoundingClientRect();
    const anchor=retained>0?all('#items [data-item]').find(n=>n.getBoundingClientRect().bottom>before.top+2):null;
    const baseline=anchor?.getBoundingClientRect().top;
    render();
    if(anchor){
      const next=$(anchor.id);
      if(next)items.scrollTop+=next.getBoundingClientRect().top-baseline;
    }
    const amount=result.items.length>1?result.items.length+' 项':'';
    const status=result.created?'已新建并收下':action.purpose==='待办'?'已加入待办':action.purpose==='收藏'?'已收藏':'已收下';
    notice(status+amount+' · '+categoryLabel(m,result.dest),true,()=>gotoItem(result.items[0].id));
    return true;
  }
  function closeCapture({mode,saved}){
    synchronizeMode(mode);
    currentBatch=[];document.body.classList.remove('capturing');
    for(const row of all('#samples .picked'))row.classList.remove('picked');
    if(saved)refreshBasket();
    if(!m.review&&m.editingDocument&&m.state!=='shown'&&restoreFocus?.closest('#sourceApp')){
      if(!draft.getClientRects().length)showSamples('doc');
      restoreFocus=draft;
    }
    if(!m.review && restoreFocus?.isConnected && !restoreFocus.closest('[hidden]')){
      restoreFocus.focus({preventScroll:true});
      if(restoreFocus===draft){
        draft.setSelectionRange(...editorState.slice(0,2));draft.scrollTop=editorState[2];
      }
    }
    restoreFocus=null;
  }
  ui=CaptureUI.mount({root:$('capture'),stage,getModel:()=>m,onSubmit:submitImport,onClose:closeCapture});
  $('capture').addEventListener('capturemodechange',e=>synchronizeMode(e.detail.mode));
  function launch(list,point=null,returnTo=null,replaying=false){
    if(!list.length || m.review&&!replaying||!$('guide').hidden)return;
    if(floating())ui.close();
    stopTimers();quiet();hideMenu();restoreFocus=returnTo;
    currentBatch=list.slice();
    const first=list[0];
    chosenSource=first;
    const source=list.length===1?first:{...first,kind:'mixed',title:list.length+' 项',text:'共 '+list.length+' 项 · '+list.map(t=>t.text).join('、')};
    document.body.classList.add('capturing');
    const targets=new Set(list.map(s=>s.id));
    for(const n of all('#samples [data-sample]'))n.classList.toggle('picked',targets.has(+n.dataset.sample));
    ui.open({source,mode:m.mode,point});
  }
  function captureOrigin(row,e){
    const r=row.getBoundingClientRect();
    if(m.mode==='wheel')return {x:e?.clientX||r.left+r.width/2,y:e?.clientY||r.top+r.height/2};
    const b=stage.getBoundingClientRect();
    if(r.left-b.left>411)return {x:r.left-211,y:r.top+54};
    if(b.right-r.right>411)return {x:r.right+211,y:r.top+54};
    return null;
  }
  function currentSelection(row){
    const sel=window.getSelection(),content=row.querySelector('.sampleText');
    if(!content || !sel?.rangeCount||!content.contains(sel.anchorNode)||!content.contains(sel.focusNode))return '';
    return sel.toString().trim();
  }
  function createSample(s){
    const row=el('div','sourceItem');row.tabIndex=0;row.dataset.sample=s.id;row.setAttribute('role','button');
    row.setAttribute('aria-label','导入示例 '+s.client+' '+s.text);
    labeled(row,'模拟'+sceneNames[s.scene]+'条目 '+(s.id+1));
    const leading=s.scene==='chat'?el('i','avatar',s.title[0]):ico(s.icon,22,'avatar');
    leading.style.setProperty('--av',folders[s.color]);
    const middle=el('div','sampleWords'),name=el('div','sender');
    name.append(el('b','trim',s.scene==='files'?s.text:s.title),el('small','trim',s.client),el('time','',s.time));
    middle.append(name,el('p','sampleText',s.scene==='files'?s.title:s.text));
    row.append(leading,middle);
    const check=tool('加入或移出本批','plus',e=>{
      e.stopPropagation();
      let group=baskets.get(s.client);
      if(!group){group=new Set();baskets.set(s.client,group);}
      if(group.has(s.id))group.delete(s.id);else group.add(s.id);
      refreshBasket();
    },'sampleAdd');
    row.append(check);
    row.onpointerdown=e=>{
      heldPointer=false;
      if(e.button!==0||!e.altKey||e.target.closest('button')||m.review)return;
      e.preventDefault();heldPointer=true;
      const fragment=s.scene==='files'?'':currentSelection(row);
      launch([fragment?{...s,text:fragment}:s],captureOrigin(row,e),row);
      if(m.mode==='wheel')ui.startGesture(e);
    };
    row.onclick=e=>{
      if(heldPointer||e.altKey||e.target.closest('button')){heldPointer=false;return;}
      const fragment=s.scene==='files'?'':currentSelection(row);
      launch([fragment?{...s,text:fragment}:s],captureOrigin(row,e),row);
    };
    row.onkeydown=e=>{
      if(e.target===row&&['Enter',' '].includes(e.key)){
        e.preventDefault();if(!e.repeat)launch([s],captureOrigin(row),row);
      }
    };
    return row;
  }
  function refreshBasket(){
    for(const n of all('#samples [data-sample]')){
      const s=demoSources[+n.dataset.sample],on=baskets.get(s.client)?.has(s.id);
      const b=n.querySelector('.sampleAdd');b.innerHTML=glyph(on?'done':'plus',15);down(b,on);
    }
    const foot=$('sourceFoot');foot.replaceChildren();
    const active=[...baskets].filter(([,set])=>set.size);
    if(!active.length){
      foot.append(el('span','',m.scene==='doc'?'划选正文，点「收下选区」':'点消息试用导入 · 右侧 + 可按客户暂存'));
      return;
    }
    for(const [name,set] of active){
      const b=control(name.slice(0,2)+' · '+set.size+' 项',()=>launch([...set].map(i=>demoSources[i]),null,b),'chip','tray',14);
      b.title='一起导入 '+name+' 的 '+set.size+' 项';foot.append(b);
    }
  }
  function showSamples(scene){
    m.scene=scene;$('desktop').dataset.scene=scene;
    for(const b of all('#sourceTabs button'))down(b,b.dataset.scene===scene);
    const group=$('samples');group.replaceChildren();
    if(scene==='doc'){
      group.append(el('p','samplePrompt','正在编辑青禾的方案。选一段话，或切到微信、邮件、文件试试临时收集。'));
    }else demoSources.filter(s=>s.scene===scene).forEach(s=>group.append(createSample(s)));
    refreshBasket();
  }
  function fromDoc(e){
    trackCursor();
    const text=draft.value.slice(editorState[0],editorState[1]).trim();
    if(!text){notice('请先选中一段文字');return;}
    launch([{...demoSources[11],text}],captureOrigin(draft,e),draft);
  }
  $('grabText').onclick=()=>fromDoc();
  draft.onpointerdown=e=>{
    if(e.altKey&&e.button===0&&draft.selectionEnd>draft.selectionStart){
      e.preventDefault();fromDoc(e);
      if(m.mode==='wheel')ui.startGesture(e);
    }
  };
  for(const b of all('#sourceTabs button'))b.onclick=()=>{
    showSamples(b.dataset.scene);
    if(m.scene==='doc'){draft.focus({preventScroll:true});draft.setSelectionRange(...editorState.slice(0,2));}
  };
  for(const b of all('[data-capture-mode]'))b.onclick=()=>{
    synchronizeMode(b.dataset.captureMode);
    if(floating())ui.setMode(m.mode);
  };
  let beforeLaunch=null;
  $('launchCapture').onpointerdown=()=>{beforeLaunch=document.activeElement};
  $('launchCapture').onclick=()=>{
    if(floating()){$('capQuery').focus({preventScroll:true});return;}
    const last=beforeLaunch||document.activeElement;
    beforeLaunch=null;
    launch([demoSources[0]],null,last);
  };
  document.addEventListener('dragover',e=>{if(!dragRows.length)e.preventDefault()});
  document.addEventListener('drop',e=>{
    e.preventDefault();if(dragRows.length){endDrag();return;}
    if(!m.review)notice('仅演示页面内的资料，不会读取外部文件');
  });
