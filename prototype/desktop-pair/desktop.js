// A single simulated desktop. Showing a chooser never changes the project folder.
const folderIsOpen=()=>capture?pendingReturn?.scene==='folder':isPane();
const narrow=()=>stage.clientWidth<760;
const minFolderWidth=()=>state.compact?326:stage.clientWidth<1150?Math.min(474,layout?.folderWidth||474):Math.min(750,layout?.folderWidth||750);
const deskManager=$('#manager'),deskRoot=$('#desk'),collector=$('#drop');
const baseRender=renderWorkspace,baseRedraw=redraw,baseDrop=showDrop,baseAction=actOn;
let layout=null,previousScroll=0;
function measureDesktop(){
  const w=stage.clientWidth,h=stage.clientHeight,stack=w<760;
  const gutter=stack?10:Math.round(clamp((w-1000)*.05+22,14,67));
  const gap=stack?12:Math.round(clamp(w*.024,16,43));
  const side=stack?Math.min(w-20,620):Math.round(clamp(w*.314,Math.min(328,w*.383),515));
  const folderWidth=stack?side:Math.min(978,w-gutter*2-gap-side);
  const inset=stack?(w-side)/2:(w-side-gap-folderWidth)/2;
  const topH=stack?Math.floor(h*.574)-gap/2:Math.max(286,Math.min(h-32,600));
  const sourceH=stack?h-topH-gap-20:Math.min(h-44,Math.max(402,Math.min(614,h*.82)));
  layout={w,h,gap,folderWidth,side,inset,sourceH,topH,stack};
  const style=stage.style;
  for(const [name,value] of Object.entries({folderWidth,side,inset,sourceH,topH,gap}))
    style.setProperty('--desk-'+name,value+'px');
  stage.classList.toggle('slim-desk',!stack&&folderWidth<740);
  stage.classList.toggle('stacked-desk',stack);
  measureFloating(layout);
  return layout;
}
function placeFolder(x,y){
  const {w,h,inset,folderWidth,stack,topH}=layout;
  const node=deskManager;
  const preferred=stack||!userPlaced;
  const cx=w/2-node.offsetWidth/2,cy=h/2-node.offsetHeight/2;
  const xx=preferred?(stack?0:w/2-inset-(state.compact?node.offsetWidth:folderWidth)/2):x||0;
  const yy=preferred?(stack?h/2-10-topH/2:0):y||0;
  const offsetX=clamp(xx,-Math.max(0,cx),Math.max(0,cx));
  const offsetY=clamp(yy,-Math.max(0,cy),Math.max(0,cy));
  node.style.setProperty('--move-x',offsetX+'px');
  node.style.setProperty('--move-y',offsetY+'px');
  return [offsetX,offsetY];
}
offsetWindow=function(){
  const L=measureDesktop();
  if(folderIsOpen()){
    const saved=capture?pendingReturn:state;
    [saved.x,saved.y]=placeFolder(saved.x,saved.y);
  }
  if(capture){
    const half=(L.w-collector.offsetWidth)/2-9;
    const height=(L.h-collector.offsetHeight)/2-6;
    const anchor=importOffset(L);
    const shift=anchor.x;
    const x=clamp(shift+state.x,-Math.max(0,half),Math.max(0,half));
    const y=clamp(state.y+anchor.y,-Math.max(0,height),Math.max(0,height));
    collector.style.setProperty('--move-x',x+'px');collector.style.setProperty('--move-y',y+'px');
  }
};
renderWorkspace=function(){
  baseRender();syncFeed();
  if(!capture&&isPane())offsetWindow();
};
redraw=function(){baseRedraw();syncFeed()};
paintScene=function(){
  disposePreview();
  measureDesktop();
  const folder=folderIsOpen(),using=!!capture;
  stage.dataset.scene=state.scene;stage.dataset.part=state.section;
  stage.classList.toggle('open-folder',folder);
  stage.classList.toggle('picking',using);
  document.body.dataset.view=state.scene;
  deskRoot.hidden=false;
  $('#draftPage').hidden=folder&&!(state.compact&&layout.hasDocument);
  $('#draftPage').inert=using||playing;
  deskManager.hidden=!folder;
  deskManager.inert=using||playing;
  $('#sourceApp').inert=using||playing;
  $('#edge').hidden=folder||using;
  $('#curtain').hidden=!using;
  collector.hidden=!using;
  if(folder){
    const keepTop=using?$('#library')?.scrollTop||0:0;
    renderWorkspace();
    if(using)$('#library').scrollTop=keepTop;
    if(!using&&previousScroll){$('#library').scrollTop=previousScroll;previousScroll=0}
  }else if(!using){renderEdge();decorate()}
  if(using)showDrop();else collector.replaceChildren();
  managerControls();
  syncFeed();offsetWindow();hint();
};
const baseCollect=collect;
collect=function(value,key,preset){
  if(!capture)previousScroll=$('#library')?.scrollTop||0;
  const point=consumeOrigin();
  baseCollect(value,key,preset);
  if(point&&capture){capture.anchor=point;offsetWindow()}
};
actOn=function(a,id,b){
  if(a==='min'){
    if(!state.compact){switchManager(true);return}
    if(!userPlaced)state.dock='right';
    saveManagerPlacement();
    return baseAction(a,id,b);
  }
  if(a==='manager-big'||a==='manager-mini'){switchManager(a==='manager-mini');return}
  if(a==='manager-quick'){openHotkeyExample();return}
  if(a==='edgeOpen'){
    enterFromDesk(Number(id));recallManagerPlacement();offsetWindow();
    const saved=state.locations[keyForMode()];
    if(saved&&$('#library'))$('#library').scrollTop=saved.scroll;
    return;
  }
  if(a==='reset-yes'){previousScroll=0;deskFocus=null;clearTransfer()}
  if(a==='reset-pos'){userPlaced=false;state.locations={}}
  return baseAction(a,id,b);
};
const oldBoard=boardGrid;
boardGrid=function(rows){
  if(state.compact)return '<div class="mini-rows">'+rows.map(compactMaterial).join('')+'</div>';
  if(state.active!==6||state.search||state.origin!=='all'||rows.length<4||narrow())return oldBoard(rows);
  const groups=[[],[],[]],at={1:0,6:0,2:1,3:1,4:2,5:2,19:2};
  for(const r of rows){
    const column=at[r.id]??(r.type==='image'?0:r.type==='file'?2:1);
    groups[column].push(r);
  }
  if(groups.some(g=>!g.length))return oldBoard(rows);
  return '<div class="tile-columns">'+groups.map(g=>'<div>'+g.map(v=>material(v)).join('')+'</div>').join('')+'</div>';
};
picturePane=function(v){
  const many=capture?.bundle?.length>1;
  const source=entryFor(v.feedKey);
  const title=many?'一起收取 '+capture.bundle.length+' 条资料':v.type==='text'?
    [sources[v.source],source?.title,source?.company].filter(Boolean).join(' · '):v.name;
  const sub=many?capture.bundle.map(item=>entryFor(item.feedKey)?.title).join('、'):
    v.type==='text'?v.name:summaryOf(v)+(v.linked?' · 仅关联原件':'');
  const media=many?`<div class="group-art">${capture.bundle.slice(0,3).map(item=>sampleArt(item)).join('')}</div>`:
    v.image?`<button class="polaroid" data-act="zoom" data-id="incoming" title="放大预览"><img draggable="false" src="${images[v.image]}" alt="${escapeHTML(v.name)}"><span>${icon('expand',14)}</span></button>`:sampleArt(v);
  return `<div class="incoming-summary" data-drag="window">${media}<div class="summary-body">
    <b>${escapeHTML(title)}</b><p>${escapeHTML(sub)}</p></div>
    ${!many&&v.image&&!v.linked?`<button class="kind-toggle" data-act="relabel" title="切换图片与截图">${v.source==='snap'?'改为图片':'标为截图'}</button>`:''}
    </div>`;
};
showDrop=function(){
  baseDrop();collector.className='paired-picker';reservePicker();
};
reservePicker=function(){
  if(!capture||!$('#capturePick .pick-field'))return;
  const root=$('#capturePick'),height=stage.clientHeight;
  const limit=clamp(height-($('#previewPane').offsetHeight||80)-162,92,capture.folders?366:349);
  const field=$('.pick-field',root),foot=$('.pick-foot',root);
  root.style.minHeight=(Math.floor(limit)+field.offsetHeight+foot.offsetHeight+20)+'px';
  root.style.setProperty('--pick-limit',Math.floor(limit)+'px');
};
helpHTML=()=>`<div class="help-content">
  <h3>三个界面</h3><p>大管理窗右上角的减号把它缩成悬浮管理窗，点展开图标回到大窗。悬浮窗可拖到顺手的位置，再点减号贴边。点击屏幕边签可回到悬浮窗。</p>
  <h3>从左边收，右边看结果</h3>
  <p>点击消息、图片、文件或右边的加号，输入「宏达门禁」按回车。按住 <kbd>${shownKey()}</kbd> 左击也可以收取。选中一段文字后点加号，只收选中的部分。</p>
  <p>输入「宏达商物」，按 Tab 采纳联想，再按回车收取。直接回车按原字新建。按 Ctrl 加回车可收为待办。</p>
  <h3>拖到项目夹</h3>
  <p>从图标、标题或文件行拖到客户页签，松手收为资料。拖到项目下的待办或收藏可直接指定用途。点「多选」可收取多条。点「撤销」能撤回最近一次收取。</p>
  <h3>悬浮查看</h3>
  <p>停在右侧卡片上看预览，直接拖预览标题或点图钉固定。Esc 关闭。缩成小窗后，原来的项目、资料和草稿都保留。</p>
  <h3>仅限本页</h3>
  <p>模拟截图只更新本页的模拟剪贴板。点击「收剪贴板」或连按两次同侧快捷键再选择去向。仅使用内置样例，不连接微信、系统剪贴板或磁盘。</p>
  <p>需要反馈时，在右下角点「批注」，拖框并填写。可在批注列表中导出 HTML 副本。</p></div>`;
