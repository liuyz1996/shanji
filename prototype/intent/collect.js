  // Only one virtual clipboard slot, owned by this page. A copy never starts an import.
  const receivedAt=['10:32','09:47','10:06','10:18','10:11','10:30','09:44','10:24','09:42','09:51','10:13'];
  const demoSources=samples.map(s=>({...s,time:receivedAt[s.id]||s.time,
    kind:s.scene==='files'?(s.icon==='picture'?'image':'file'):s.scene}));
  const feed=demoSources.filter(s=>s.scene!=='doc').sort((a,b)=>b.time.localeCompare(a.time));
  const draft=$('draft');
  let chosenSource=null,restoreFocus=null,draftPlace=null,clip=null,lastPointer=null;
  const currentPoint=()=>lastPointer || {x:stage.clientWidth*.54,y:stage.clientHeight*.47};
  const docItem=()=>{
    const text=draft.value.slice(draft.selectionStart,draft.selectionEnd).trim();
    return text?{...demoSources[11],text}:null;
  };
  function rowItem(row){
    const sample=demoSources[Number(row.dataset.sample)];
    if(!sample||sample.scene==='files')return sample;
    const selected=getSelection(),copy=row.querySelector('.sampleText');
    if(!selected?.rangeCount||!copy.contains(selected.anchorNode)||!copy.contains(selected.focusNode))return sample;
    const text=selected.toString().trim();
    return text?{...sample,text}:sample;
  }
  function setClipboard(item){
    clip=item;
    const art=$('clipArt'),label=$('clipLabel');
    art.replaceChildren();
    $('clipClear').hidden=!item;
    $('pasteClip').disabled=!item;
    $('clipTray').classList.toggle('hasClip',!!item);
    $('clipKind').textContent='模拟剪贴板'+(item?' · '+(item.shot?'微信截图':sceneNames[item.scene]):'');
    label.textContent=!item?'点上方复制，或完成一次微信截图':item.shot?item.shot.info:item.text;
    label.title=label.textContent;
    if(item?.shot){
      const pic=el('img');pic.src=item.shot.png;pic.alt='模拟剪贴板中的截图';art.append(pic);
    }else art.innerHTML=glyph(item?(item.scene==='chat'?'bubbles':item.icon||'doc'):'clipboard',19);
  }
  function receiveSnip(list){
    const item=list[0];
    if(item?.shot&&wechat.selecting()===false&&wechat.active()&&!m.review){
      setClipboard({...item,region:wechat.snapshot().rect});
      wechat.end();
    }
  }
  function trackCursor(){
    editorState=[draft.selectionStart,draft.selectionEnd,draft.scrollTop];
    $('grabText').disabled=!docItem();
  }
  draft.value=draftText;
  for(const event of ['input','select','keyup','blur','scroll','pointerup'])draft.addEventListener(event,trackCursor);
  draft.onfocus=()=>{m.editingDocument=true;};
  trackCursor();
  function expandDocument(expanded){
    $('desktop').classList.toggle('documentOpen',expanded);
    $('toggleDraft').textContent=expanded?'收起文档':'展开文档';
    $('toggleDraft').setAttribute('aria-expanded',String(expanded));
  }
  function showSamples(scene){
    m.scene=scene;expandDocument(scene==='doc');
    if(!$('samples').childElementCount)$('samples').append(...feed.map(sampleRow));
  }
  $('toggleDraft').onclick=()=>{
    showSamples(m.scene==='doc'?'chat':'doc');
    if(m.scene==='doc')draft.focus({preventScroll:true});
    else m.editingDocument=false;
  };
  function sampleRow(s){
    const row=el('div','sourceItem');
    row.setAttribute('role','listitem');row.dataset.sample=s.id;row.tabIndex=0;
    labeled(row,'模拟'+sceneNames[s.scene]+'条目 '+(s.id+1));
    const file=s.scene==='files';
    const kind=file?(s.kind==='image'?'image':s.icon==='sheet'?'sheet':'pdf'):s.scene;
    const leading=thumb({kind,asset:kind==='image'?'lamp':''});
    leading.title=sceneNames[s.scene];
    const middle=el('div','sampleWords'),name=el('div','sender');
    const title=file?s.text:s.title;
    const meta=file?({pdf:'PDF 文档',sheet:'Excel 表格',image:'PNG 图片'})[kind]+' · '+s.title.split(' · ').pop():s.text;
    const label=el('b','trim',title);label.title=title;
    name.append(label,el('small','trim',s.client),el('time','',s.time));
    middle.append(name,el('p','sampleText'+(file?' fileMeta':''),meta));
    const copy=control('复制',()=>setClipboard(rowItem(row)),'sampleCopy','copy',14);
    copy.title='复制到模拟剪贴板';copy.setAttribute('aria-label','复制 '+s.client+' '+title);
    copy.onpointerdown=e=>e.preventDefault();
    row.append(leading,middle,copy);
    return row;
  }
  $('clipClear').onclick=()=>setClipboard(null);
  $('grabText').onpointerdown=e=>e.preventDefault();
  $('grabText').onclick=()=>{const item=docItem();if(item)setClipboard(item);};
  function submitImport(action){
    if(m.review||!chosenSource)return false;
    const retained=items.scrollTop;
    const bounds=items.getBoundingClientRect();
    const anchor=retained>0?all('#items [data-item]').find(n=>n.getBoundingClientRect().bottom>bounds.top+2):null;
    const top=anchor?.getBoundingClientRect().top;
    const result=importRows(m,[chosenSource],action);
    if(!result)return false;
    render();
    const next=anchor&&$(anchor.id);
    if(next)items.scrollTop+=next.getBoundingClientRect().top-top;
    const status=result.created?'已新建并收下':action.purpose==='待办'?'已加入待办':action.purpose==='收藏'?'已收藏':'已收下';
    notice(status+' · '+categoryLabel(m,result.dest),true,()=>gotoItem(result.items[0].id));
    return true;
  }
  function closeCapture(){
    const target=restoreFocus,place=draftPlace;
    chosenSource=restoreFocus=draftPlace=null;
    document.body.classList.remove('capturing');
    for(const n of all('#samples .picked'))n.classList.remove('picked');
    if(!m.review&&target?.isConnected&&target.getClientRects().length&&!target.closest('[hidden]')){
      target.focus({preventScroll:true});
      if(target===draft&&place){
        draft.setSelectionRange(place[0],place[1]);draft.scrollTop=place[2];trackCursor();
      }
    }
  }
  ui=CaptureUI.mount({root:$('capture'),stage,getModel:()=>m,onSubmit:submitImport,onClose:closeCapture});
  function collect(item,point=null,replaying=false,target=null){
    if(!replaying&&(m.review||slider||floating()||wechat.active()||!$('guide').hidden||!$('keyPanel').hidden))return;
    if(!item){notice('模拟剪贴板是空的，请先复制内容或截图');return;}
    stopTimers();stopSlide();quiet();hideMenu();
    chosenSource=item;
    restoreFocus=target||document.activeElement;
    if(!replaying && m.state!=='shown' && m.editingDocument && draft.getClientRects().length)restoreFocus=draft;
    draftPlace=restoreFocus===draft?[draft.selectionStart,draft.selectionEnd,draft.scrollTop]:null;
    document.body.classList.add('capturing');
    for(const n of all('#samples [data-sample]'))n.classList.toggle('picked',Number(n.dataset.sample)===item.id);
    ui.open({source:item,mode:'type',point});
    if(!item.shot)$('capQuery').placeholder='搜索项目或文件夹，如 宏达商务';
  }
  function targetAt(event){
    const node=event.target;
    if(node.closest('#grabText,#draft')){
      const selected=docItem();
      if(!selected)notice('先选中想收下的正文');
      return selected;
    }
    const row=node.closest('#samples [data-sample]');
    if(row)return rowItem(row);
    if(node.closest('#clipTray')&&!node.closest('#clipClear'))return clip;
    return null;
  }
  // A deliberate paste affects only the simulated document and never opens the picker.
  function pasteDemo(){
    if(!clip||m.review||floating()||wechat.active())return;
    draft.focus({preventScroll:true});
    if(!clip.shot&&clip.scene!=='files'){
      draft.setRangeText(clip.text,draft.selectionStart,draft.selectionEnd,'end');
      draft.dispatchEvent(new Event('input',{bubbles:true}));return;
    }
    const dest=$('docInsert');
    let preview;
    if(clip.shot){
      preview=el('img');preview.src=clip.shot.png;preview.alt='模拟粘贴的电路图';
    }else preview=thumb({kind:clip.kind==='image'?'image':clip.icon==='sheet'?'sheet':'pdf',asset:'lamp'});
    const remove=tool('移除文档中的模拟粘贴', 'close',()=>{
      dest.hidden=true;dest.replaceChildren();draft.focus({preventScroll:true});
    });
    dest.replaceChildren(preview,el('span','trim',clip.shot?'微信截图 · '+clip.shot.info:clip.text),remove);
    dest.hidden=false;
    dest.scrollIntoView({block:'nearest'});
  }
  $('pasteClip').onpointerdown=e=>e.preventDefault();
  $('pasteClip').onclick=pasteDemo;
  draft.addEventListener('paste',e=>{e.preventDefault();pasteDemo();});
  function transferFocused(e){
    if(m.state==='shown'||e.altKey||e.shiftKey||!(e.ctrlKey||e.metaKey))return;
    if(e.key.toLowerCase()==='v'&&e.target===draft){
      e.preventDefault();
      if(!e.repeat)pasteDemo();
      return;
    }
    if(e.key.toLowerCase()!=='c')return;
    const selection=getSelection();
    const row=selection?.toString().trim()?selection.anchorNode?.parentElement?.closest('#samples [data-sample]'):null;
    const selected=e.target===draft?docItem():row||e.target.closest('#samples [data-sample]');
    if(!selected)return;
    e.preventDefault();
    if(!e.repeat)setClipboard(selected instanceof Element?rowItem(selected):selected);
  }
  document.addEventListener('dragover',e=>{if(!dragRows.length)e.preventDefault();});
  document.addEventListener('drop',e=>{e.preventDefault();if(dragRows.length)endDrag();});
  document.addEventListener('pointermove',e=>{
    if(e.pointerType==='mouse'&&e.target.closest('#stage'))lastPointer={x:e.clientX,y:e.clientY};
  },{passive:true});
