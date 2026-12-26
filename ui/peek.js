// Hover reads only labels and already-decoded thumbnails in this list.
// No clipboard reads, file opens, or application inspection on pointer motion.
window.mountPeek = function (host, panel) {
  let active = window.sjWindowConfig.previews !== false;
  let timer, candidate, visible=false;
  const query='article[data-id],#libraryRail .sj-folder';
  const toggle=document.createElement('button');
  const tool=document.createElement('button');
  tool.id='sjPeek';
  tool.type=toggle.type='button';
  tool.className='ic';
  toggle.id='sjTogglePeek';
  toggle.dataset.cmd=tool.dataset.cmd='preview';
  tool.innerHTML=ic('PanelLeftClose',18);
  const settings=$('#sjView');
  settings.after(toggle);
  const picker=$('#pickP');
  if (picker) picker.setAttribute('aria-haspopup','dialog');
  panel.querySelector('header .sp').after(tool);
  function paint() {
    const label=active?'暂停悬停预览':'开启悬停预览';
    toggle.innerHTML=ic('PanelLeftClose')+label;
    tool.title=label;tool.setAttribute('aria-label',label);
    tool.setAttribute('aria-pressed',String(active));
    toggle.setAttribute('aria-pressed',String(active));
  }
  toggle.onclick=tool.onclick=()=>{
    active=!active;
    host.allowPreview(active);
    paint();
  };
  paint();
  function thumbnail(el) {
    const image=el.querySelector('img.photo,img.sj-task-thumb');
    if(!image?.naturalWidth || !image.complete || !/^(blob:|data:image\/)/.test(image.src)) return '';
    const scale=Math.min(1,530/image.naturalWidth,320/image.naturalHeight);
    const c=document.createElement('canvas');
    c.width=Math.max(1,Math.round(image.naturalWidth*scale));
    c.height=Math.max(1,Math.round(image.naturalHeight*scale));
    const ctx=c.getContext('2d');
    ctx.drawImage(image,0,0,c.width,c.height);
    try{
      const data=c.toDataURL('image/png').split(',')[1];
      return data.length<380000?data:'';
    }catch{return '';}
  }
  function summary(row) {
    if (row.hasAttribute('data-project')) {
      const id=Number(row.dataset.project), related=items.filter(v=>v.p===id);
      if(id<0 || !projects[id]) return null;
      const tasks=related.filter(v=>v.todo&&!v.done);
      const display=tasks.length?tasks:related;
      const intro=tasks.length?tasks.length+' 项待办':related.length?'最近收下':'还没有资料';
      return {id,project:true,caption:projectName(id),
        text:[intro,...display.slice(0,4).map(v=>'· '+v.t.slice(0,46))].join('\n\n')};
    }
    const id=Number(row.dataset.id),item=items.find(v=>v.id===id);
    if(!item)return null;
    const extra=[item.captureNote,item.due,item.memo,item.sub].filter(Boolean);
    return {id,caption:[source(item),item.time].filter(Boolean).join(' · '),
      text:[item.t,...extra].join('\n\n').slice(0,400),thumbnail:thumbnail(row),
      todo:!!item.todo,star:!!item.star};
  }
  function ready(){
    return active && isOpen() && !quickActive && drop.hidden && popup.hidden && menu.hidden &&
      !panel.classList.contains('resizing') && !drag;
  }
  function present(row) {
    if (!row?.isConnected || row!==candidate || !ready()) return;
    const data=summary(row);
    if(!data) return;
    const base=panel.getBoundingClientRect(),r=row.getBoundingClientRect();
    data.row=[r.x-base.x,r.y-base.y,r.width,r.height].map(Math.round);
    host.showPreview(JSON.stringify(data));
  }
  function leave(immediate=false) {
    clearTimeout(timer);
    candidate=null;
    host.hidePreview(immediate);
  }
  panel.addEventListener('pointermove',event=>{
    if (event.buttons || event.pointerType==='touch' || !ready()) return;
    const row=event.target.closest(query);
    if (row===candidate) return;
    if (!row || event.target.closest('article button')) {if(candidate) leave();return;}
    candidate=row;
    clearTimeout(timer);
    timer=setTimeout(()=>present(row),265);
  });
  panel.addEventListener('pointerleave',()=>{if(candidate) leave();});
  list.addEventListener('scroll',()=>{if(candidate) leave();},{passive:true});
  panel.addEventListener('pointerdown',event=>{
    clearTimeout(timer);
    if (event.target.closest(query+',nav,#pin,#sjSwitch,#sjView,#sjCollect,#pickP')) leave(true);
  },true);
  host.previewVisible.connect(value=>{visible=value;});
  window.sjClosePreview=()=>{
    if (!visible) return false;
    leave(true);
    return true;
  };
  document.addEventListener('keydown',e=>{
    if (e.code==='Space' && !e.isComposing && ready() && e.target.matches(query)) {
      e.preventDefault();
      candidate=e.target;present(candidate);
    }
  },true);
  host.previewAction.connect((id,action)=>{
    if (!ready()) return;
    if (action==='project') {
      if(projects[id]) selectP(id);
      return;
    }
    const entry=items.find(v=>v.id===id);
    if (!entry) return;
    if (action==='open') detail(entry);
    else if (action==='star') act(entry,'star');
    else if (action==='todo') changeUse([entry],entry.todo?0:1,entry.p);
  });
};
