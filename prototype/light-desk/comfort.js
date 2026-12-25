// Size is local to this prototype. No operating system or client settings
// are involved, and the preference contains no user-entered content.
const fontSteps=Object.freeze({
  standard:{label:'标准',pixels:15,panel:504,width:384},
  comfort:{label:'舒适',pixels:17,panel:548,width:410},
  large:{label:'大字',pixels:19,panel:584,width:438}
});
const sizeStore='shanji.light.type.v1';
const sizeName=()=>document.documentElement.dataset.reading||'comfort';
const readingMetrics=()=>fontSteps[sizeName()]||fontSteps.comfort;
const typeButton=()=>`<button type="button" class="ico type-button" data-act="text-size" title="调整字号"
   aria-label="调整字号" aria-expanded="false">A<span>a</span></button>`;
function sizeSelector(){
  return `<div class="text-size" role="group" aria-label="文字大小">${Object.entries(fontSteps).map(([key,val])=>
    `<button type="button" data-act="set-reading" data-id="${key}" aria-pressed="${key===sizeName()}" title="正文 ${val.pixels} 像素">
      <span>${val.label}</span><small>${val.pixels}</small></button>`).join('')}</div>`;
}
function dismissSizes(restore=false){
  const pop=$('.size-pop');if(!pop)return;
  pop.remove();
  const btn=$('.type-button');btn?.setAttribute('aria-expanded','false');
  if(restore)btn?.focus({preventScroll:true});
}
function showSizes(button){
  if($('.size-pop')){dismissSizes(true);return}
  $('.filter-popover')?.remove();disposePreview();
  const pop=document.createElement('section');pop.className='size-pop';
  pop.innerHTML='<b>文字大小</b>'+sizeSelector();
  button.setAttribute('aria-expanded','true');
  $('.light-library .window-bar').append(pop);
  $('[aria-pressed=true]',pop).focus({preventScroll:true});
}
function setReading(id,store=true){
  if(!Object.hasOwn(fontSteps,id))id='comfort';
  const html=document.documentElement;
  html.dataset.reading=id;
  for(const b of $$('.text-size [data-act=set-reading]'))b.setAttribute('aria-pressed',String(b.dataset.id===id));
  if(store){try{localStorage.setItem(sizeStore,id)}catch{}}
  if(!layout)return;
  // No rebuilding the window here. Editors, selections and unfinished
  // searches need to survive sizing changes.
  offsetWindow();
  if(activePeek?.locked)fitPinnedPreview();
  else disposePreview();
}
function preferencesPage(){
  return `<div class="settings-form reading-prefs">
   <section><h3>文字大小</h3>${sizeSelector()}</section>
   <section class="hover-settings"><h3>显示与预览</h3>
    <label>悬停预览<input type="checkbox" id="hoverEnabled" ${preferences.active?'checked':''}></label>
    <label>轻微跟随鼠标<input type="checkbox" id="hoverFollows" ${preferences.follow?'checked':''}></label>
    <label>展开延迟<select id="hoverTime">${[[120,'灵敏 · 0.12 秒'],[210,'默认 · 0.21 秒'],[420,'从容 · 0.42 秒']].map(([v,t])=>option(v,v,t,preferences.delay)).join('')}</select></label>
    <label>背景透明度 <span id="alphaValue">${100-state.alpha}%</span></label>
    <input type="range" id="transparency" min="0" max="75" value="${100-state.alpha}" aria-label="背景透明度">
   </section>
   <section><h3>快捷收取</h3>
    <label>收取键<select id="new-key" aria-label="收取键">${['Alt','Control','Shift','F2','F4','F7','F8','F9','F10','F13','F14','F15','F16','F17','F18','F19','F20','F21','F22','F23','F24'].map(k=>option(k,k,k==='Control'?'Ctrl':k,state.key)).join('')}</select></label>
    <label>收取剪贴板<select id="new-trigger">${option('double','double','连按两次',state.trigger)}${option('hold','hold','长按松开',state.trigger)}</select></label>
    <button type="button" id="trial" data-act="test-hotkey">${icon('key',18)}试按收取键</button>
    <small id="trial-hint">按住收取键，右击文件或选中文字。仅在当前页试用。</small>
   </section>
   <button class="action-row" data-act="reset-pos">${icon('reset',18)}恢复默认窗口位置与大小</button>
  </div>`;
}
function actionMenu(){
  return `<div class="actions operation-menu">
    <section>${menuLine('scratch','pencil','随手写') }${menuLine('select-file','clip','关联示例文件')}</section>
    <section>${menuLine('change-frame',state.compact?'maximize':'dockPill',state.compact?'展开管理窗':'缩为悬浮窗口')}
      ${menuLine('to-edge','dockRight','贴边隐藏')}</section>
    <section>${menuLine('preferences','control','偏好设置') }${menuLine('logs','log','日志管理') }${menuLine('help','help','使用说明')}</section>
    <section>${menuLine('exit','power','退出闪记')}</section>
    </div>`;
}
function exitPrompt(){
  return `<p class="fine">将关闭本页中的闪记界面和收取快捷键。重新打开后可继续本次试用。</p>
    <div class="edit-actions">${cap('close-sheet','x','取消') }${cap('end-session','power','退出闪记','','blue-btn')}</div>`;
}
function exitSimulation(){
  closeSheet();disposePreview();hideToast();trigger.reset();
  saveManagerPlacement();
  const dialog=document.createElement('dialog');dialog.className='exit-screen';
  dialog.innerHTML=`${lightSymbol(46)}<h2>闪记已退出</h2><p>本页保留了本次试用的资料和草稿。</p>
    <button type="button" class="blue-btn">重新打开闪记</button>`;
  const oldMode=state.compact;
  document.body.append(dialog);
  document.body.classList.add('stopped');
  const blockKeys=e=>{e.stopImmediatePropagation();if(e.key==='Escape')e.preventDefault()};
  window.addEventListener('keydown',blockKeys,true);
  window.addEventListener('keyup',blockKeys,true);
  dialog.addEventListener('cancel',e=>e.preventDefault());
  $('button',dialog).onclick=e=>{
    e.stopPropagation();window.removeEventListener('keydown',blockKeys,true);
    window.removeEventListener('keyup',blockKeys,true);
    document.body.classList.remove('stopped');dialog.close();dialog.remove();
    switchManager(oldMode);
  };
  dialog.showModal();
}
function showProjects(create){
  openSheet('switch');
  if(!modalPicker||modal?.type!=='switch')return;
  modalPicker.revive({creating:create,all:!create,cursor:-1});
  $('#sheetHeading').textContent=create?'新建项目':'全部项目';
  modalPicker.focus();
}
const standardAction=actOn;
actOn=function(a,id,b){
  switch(a){
    case 'text-size':return showSizes(b);
    case 'set-reading':return setReading(id);
    case 'clear-filters':
      state.search='';state.searching=false;state.origin='all';return renderWorkspace();
    case 'preferences':return openSheet('preferences');
    case 'new-project':return showProjects(true);
    case 'browse-projects':return showProjects(false);
    case 'change-frame':closeSheet();return switchManager(!state.compact);
    case 'to-edge':
      closeSheet();saveManagerPlacement();
      state.dock=nearestEdge();
      return navigate('desk');
    case 'end-session':return exitSimulation();
    default:return standardAction(a,id,b);
  }
};
const usualList=listHTML;
listHTML=function(){
  const query=state.search.trim(),limited=state.section!=='history'&&state.origin!=='all';
  if((query||limited)&&!listFor().length){
    const scope=[limited?sources[state.origin]:'',query?'“'+query+'”':''].filter(Boolean).join(' · ');
    return `<div class="zero filtered-empty">${icon('search',28)}<b>没有符合条件的${sectionLabel()}</b>
      <span>${escapeHTML(scope)}</span><button type="button" data-act="clear-filters">清除筛选与搜索</button></div>`;
  }
  return usualList();
};
function initComfort(){
  let size='comfort';
  if(!movie){try{size=localStorage.getItem(sizeStore)||size}catch{}}
  setReading(size,false);
  window.addEventListener('pointerdown',e=>{
    if(!e.target.closest('.size-pop,.type-button'))dismissSizes();
  },true);
  window.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&$('.size-pop')){
      e.stopImmediatePropagation();e.preventDefault();dismissSizes(true);
    }
  },true);
  window.addEventListener('resize',()=>dismissSizes());
  document.addEventListener('focusin',e=>{
    if(!e.target.closest('.size-pop,.type-button'))dismissSizes();
  });
}
function previewExtent(s,rect,desktop){
  return desktop?rect:boxFor(deskManager);
}
// On wide desktops a detached preview fits next to the small window,
// below the active paragraph. Leave both the source and the editor usable.
function readingSpace(anchor,proposed,rect){
  if(!state.compact||layout.stack||!anchor.closest('#library'))return null;
  const frame=boxFor(deskManager),source=boxFor($('#sourceApp'));
  const draft=$('#draft'),active=draft&&visibleTarget(draft);
  const left=frame.left-source.right-28,right=stage.clientWidth-frame.right-25;
  if(Math.max(left,right)<304)return null;
  const side=left>=right?'left':'right';
  const width=Math.floor(Math.min(proposed.width,side==='left'?left:right));
  const x=side==='left'?frame.left-14-width:frame.right+14;
  const text=active?boxFor(draft):null;
  const besideText=text&&x<text.right+10&&x+width>text.left-10;
  const edge=besideText?text.bottom+12:10;
  const room=stage.clientHeight-edge-10;
  if(room<210)return null;
  peek.style.width=width+'px';
  peek.classList.toggle('tight',width<350);
  peek.style.setProperty('--page-limit',Math.max(120,Math.floor(room-68))+'px');
  peek.style.setProperty('--image-limit',Math.max(86,Math.floor(room-139))+'px');
  const height=peek.offsetHeight;
  if(height>room+1)return null;
  const y=clamp(rect.cy-height/2,edge,stage.clientHeight-height-10);
  return {width,x:Math.round(x),y:Math.round(y),place:side};
}
function avoidWorkArea(s,b,rect){
  const separated=readingSpace(s.anchor,b,rect);
  if(separated)return separated;
  const w=stage.clientWidth,h=stage.clientHeight;
  const pad=12,margin=10;
  const overlap=(a,x,y,width,height)=>x<a.right+pad && x+width>a.left-pad &&
    y<a.bottom+pad && y+height>a.top-pad;
  const work=[$('#sourceApp'),$('#draftPage')].filter(visibleTarget).map(boxFor);
  const heightNow=peek.offsetHeight;
  const proposedY=clamp(b.y??(rect.cy-heightNow*.49),margin,h-margin-heightNow);
  if(!work.some(r=>overlap(r,b.x,proposedY,b.width,heightNow)))return b;
  const group=rect;
  const freeLeft=layout.stack?margin:Math.min(w-276-margin,Math.max(margin,...work.map(r=>r.right+pad)));
  const freeTop=layout.stack?Math.min(h-210,boxFor($('#sourceApp')).bottom+pad):margin;
  const {top,bottom}=group;
  const insideRow=!!s.anchor.closest('#library');
  const footer=insideRow&&$('#compose')?boxFor($('#compose')).top-margin:h-margin;
  const topEdge=insideRow&&$('.window-bar')?Math.max(freeTop,boxFor($('.window-bar')).bottom):freeTop;
  const left=group.left-freeLeft-pad,right=w-group.right-pad-margin;
  const above=top-topEdge-pad,below=footer-bottom-pad;
  const preferSide=Math.max(left,right)>=Math.min(283,b.width);
  let width=Math.min(b.width,w-margin-freeLeft),x,y,place,room;
  if(preferSide){
    const onRight=right>=left;
    width=Math.min(width,onRight?right:left);
    x=onRight?group.right+pad:group.left-width-pad;
    room=h-freeTop-margin;
    place=onRight?'right':'left';
  }else{
    // Keep the row and all buttons on the left-hand work surface exposed.
    place=below>=above?'below':'above';
    room=Math.max(172,place==='below'?below:above);
    if(insideRow)width=Math.min(width,Math.max(276,group.width*.69));
    x=insideRow?group.right-width:freeLeft;
  }
  width=Math.round(width);
  peek.style.width=width+'px';
  peek.classList.toggle('tight',width<350);
  peek.style.setProperty('--page-limit',Math.max(118,Math.floor(room-62))+'px');
  peek.style.setProperty('--image-limit',Math.max(80,Math.floor(room-217))+'px');
  const height=peek.offsetHeight;
  if(preferSide)y=rect.cy-height/2;
  else y=place==='above'?top-height-pad:bottom+pad;
  return {x:Math.round(clamp(x,freeLeft,w-width-margin)),y:Math.round(clamp(y,freeTop,h-height-margin)),place,width};
}
