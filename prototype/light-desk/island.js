// A floating manager is a normal, permanently visible view of the library.
// Only the explicit minimize button or edge docking can put it away.
const mayFloat=()=>state.compact&&folderIsOpen();
function islandName(id){
  const p=getP(id),parts=p?.path||[];
  const branch=parts.slice(1).map(n=>n.name).join(' › ');
  return `<span class="mini-project"><b>${escapeHTML(parts[0]?.name||activeText())}</b>
    ${branch?`<small>${escapeHTML(branch)}</small>`:''}</span>`;
}
function islandHTML(){
  const path=escapeHTML(activeText());
  const placeholder={data:'记一句…',todo:'添加待办…',star:'写下并收藏…',history:'补一条记录…'}[state.section];
  const compose=writeBar().replace(/placeholder="[^"]*"/,'placeholder="'+placeholder+'"');
  const search=queryBar().replaceAll('查找资料','查找'+sectionLabel());
  return `<div class="manager-shell">
    <section class="island-shelf sheet-paper" aria-label="悬浮窗口">
      <header class="window-bar island-core" data-drag="window">
        <span class="window-handle" title="拖动窗口" aria-hidden="true"></span>
        <button id="islandToggle" data-act="switch" title="${path} · 切换项目" aria-label="切换项目，${path}">
          ${lightSymbol(37)}${islandName(state.active)}${icon('littleArrow',16)}
        </button>
        <div class="tools">
          ${act('pin-window','pin',state.lock?'取消固定':'固定窗口','',18,state.lock?'fixed':'')}
          ${act('menu','dotMore','更多操作','',19)}
          ${act('manager-big','maximize','打开资料管理','',18)}
          ${act('min','minus','贴边隐藏','',19)}
        </div>
      </header>
      ${lightNavigation(true)}
      <div class="list-title island-head">
        ${search}<em id="counter" aria-label="结果数"></em>
        ${sourceFilterButton()}
      </div>
      <section id="library" class="scroll" aria-label="${sectionLabel()}"></section>
      <footer class="mini-compose">
        ${compose}
        <button class="orb-receive" type="button" data-act="island-receive" title="收取选中文字或剪贴板">
          ${icon('plus',21)}<span>收取</span>
        </button>
      </footer>
      <span class="size-grip" title="调整窗口大小" data-drag="resize" aria-hidden="true"></span>
    </section>
  </div>`;
}
// Resolve explicit selections only in this page's simulated work area.
function islandSelection(){
  const draft=$('#draft');
  if(draft&&document.activeElement===draft&&draft.selectionEnd>draft.selectionStart&&
     draft.value.slice(draft.selectionStart,draft.selectionEnd).trim())return {key:'doc',node:draft};
  const sel=window.getSelection();
  if(sel?.rangeCount&&!sel.isCollapsed&&sel.toString().trim()){
    const sample=sel.anchorNode?.parentElement?.closest('#samples .sample-text.can-select');
    if(sample?.contains(sel.focusNode)){
      const row=sample.closest('.source-row');
      return {key:row.dataset.source,node:row};
    }
  }
  const selected=$('#samples .source-row.pointed-source:not(.was-saved)');
  return selected?{key:selected.dataset.source,node:selected}:null;
}
function nearestEdge(){
  return boxFor(deskManager).cx<stage.clientWidth/2?'left':'right';
}
function takeFromIsland(button){
  if(!mayFloat()||capture||modal)return;
  originHint={...centerAt(button),time:performance.now()};
  if(choosing&&selectedSources.size){openBatch(batchValues());return}
  const selection=islandSelection();
  if(selection)fromSource(selection.key,selection.node);
  else fromSource(state.clip);
}
const refreshFeedForIsland=syncFeed;
syncFeed=function(){
  refreshFeedForIsland();
  const button=$('.orb-receive');
  if(!button)return;
  button.title=choosing&&selectedSources.size?'收取已选 '+selectedSources.size+' 条':'收取选中内容或模拟剪贴板';
  button.setAttribute('aria-label',button.title);
};
function hookIsland(){
  // Keep the selection in the simulated document until click consumes it.
  window.addEventListener('pointerdown',e=>{
    if(e.button!==0||capture||playing||reviewing()||modal)return;
    if(e.target.closest('.orb-receive,[data-act=manager-quick]')){
      if(islandSelection())e.preventDefault();
      return;
    }
    $('.pointed-source')?.classList.remove('pointed-source');
  },true);
}
function floatDimensions(L){
  const f=readingMetrics(),{w,h,folderWidth,topH,stack}=L;
  const limitX=Math.max(1,w-20),limitY=Math.max(1,h-20);
  const minX=Math.min(326,limitX),minY=Math.min(294,limitY);
  const standardX=Math.min(f.width,folderWidth);
  const standardY=stack?Math.min(f.panel,topH):Math.min(f.panel,h-42);
  const width=Math.round(clamp(state.width||standardX,minX,Math.min(limitX,664)));
  const height=Math.round(clamp(state.height||standardY,minY,Math.min(limitY,842)));
  return {width,height};
}
measureFloating=function(L){
  stage.classList.toggle('compact-manager',!!state.compact);
  const {width,height}=floatDimensions(L);
  const gap=Math.max(20,L.gap);
  const space=Math.min(680,L.folderWidth-width-gap);
  L.hasDocument=!!(state.compact&&!L.stack&&space>=288);
  const style=stage.style;
  if(state.compact&&L.stack){
    L.sourceH=Math.min(L.sourceH,Math.max(102,L.h-height-32));
    style.setProperty('--desk-sourceH',L.sourceH+'px');
  }
  style.setProperty('--compact-width',width+'px');
  style.setProperty('--compact-height',height+'px');
  style.setProperty('--doc-width',Math.max(0,space)+'px');
  style.setProperty('--doc-start',(L.inset+L.side+L.gap)+'px');
  if($('#draftPage'))$('#draftPage').hidden=folderIsOpen()&&!L.hasDocument;
};
const plainFit=placeFolder;
placeFolder=function(x,y){
  if(!state.compact){
    if(dragging?.resize)state.sizedAt=layout.w;
    const narrower=state.width>layout.folderWidth&&layout.w<state.sizedAt;
    deskManager.classList.toggle('fit-sources',narrower);
    return plainFit(x,y);
  }
  // Position the floating window independently from the manager. No changes
  // of anchor or size on hover, focus, selection, or approach to an edge.
  const {w,h,stack,inset}=layout;
  const halfX=Math.max(0,(w-deskManager.offsetWidth)/2);
  const halfY=Math.max(0,(h-deskManager.offsetHeight)/2);
  const homeX=stack?0:Math.max(0,halfX-inset);
  const homeY=stack?halfY-10:0;
  const px=userPlaced?clamp(x||0,-halfX,halfX):homeX;
  const py=userPlaced?clamp(y||0,-halfY,halfY):homeY;
  deskManager.style.setProperty('--move-x',px+'px');
  deskManager.style.setProperty('--move-y',py+'px');
  return [px,py];
};
function resizeFloating(d,dx,dy){
  const r=d.resize,w=stage.clientWidth,h=stage.clientHeight;
  const left=(w-r.w)/2+d.x,top=(h-r.h)/2+d.y;
  const availableW=Math.round(w-left),availableH=Math.round(h-top);
  state.width=clamp(r.w+dx,Math.min(326,w-20),Math.min(664,w-20,availableW));
  state.height=clamp(r.h+dy,Math.min(294,h-20),Math.min(842,h-20,availableH));
  state.x=d.x+(state.width-r.w)/2;
  state.y=d.y+(state.height-r.h)/2;
  offsetWindow();
}
// A long row often loses pointer focus vertically while the pointer is still
// far from its left edge. Use actual progress toward the detached sheet.
travelling=function(s,last,p){
  if(!last||!s?.box)return false;
  const b=s.box;
  const distance=q=>Math.hypot(q.x-clamp(q.x,b.x,b.x+b.w),q.y-clamp(q.y,b.y,b.y+b.h));
  const from=s.pointer||{x:b.rect.cx,y:b.rect.cy};
  const approach=distance(last)-distance(p);
  if(approach<.35)return false;
  if(b.place==='right'||b.place==='left'){
    const to=b.place==='right'?b.x:b.x+b.w;
    const f=clamp((p.x-from.x)/(to-from.x||1),0,1);
    return p.y>=from.y*(1-f)+b.y*f-60&&p.y<=from.y*(1-f)+(b.y+b.h)*f+60;
  }
  return p.x>=Math.min(from.x,b.x)-42&&p.x<=Math.max(from.x,b.x+b.w)+42;
};
