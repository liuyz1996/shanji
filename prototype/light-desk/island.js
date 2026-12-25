// The folded state is genuinely 288 × 56. All transient content is outside
// that hit rectangle, and removed from hit testing when closed.
let shelfOpen=false,shelfHeld=false,warmIsland=0,coolIsland=0;
const mayFloat=()=>state.compact&&folderIsOpen();
function islandName(id){
  const label=conciseProject(id),parts=label.split(' · ');
  if(parts.length!==2||label.replace(' · ','·').length<=5)return escapeHTML(label.replace(' · ','·'));
  return `<small>${escapeHTML(parts[0])}</small><span>${escapeHTML(parts[1])}</span>`;
}
function islandHTML(){
  const path=activeText();
  const remain=countOf(state.active,'todo');
  return `<div class="manager-shell">
    <header class="window-bar island-core" data-drag="window">
      <button class="orb-logo" type="button" data-act="switch" aria-label="切换项目" title="切换项目">${lightSymbol(37)}</button>
      <button id="islandToggle" data-drag="window" data-act="island-toggle" aria-expanded="${shelfOpen}" aria-label="查看项目内容" title="${escapeHTML(path)}"><b>${islandName(state.active)}</b>${icon('littleArrow',13)}</button>
      <span class="orb-spacer" title="拖动悬浮条">${icon('dots',15)}${icon('lock',15)}</span>
      <button class="orb-tasks" title="待办" data-act="island-section" data-id="todo">${icon('circ',16)}<span>${remain}</span></button>
      <button class="orb-receive" type="button" data-act="island-receive" title="收取剪贴板" aria-label="收取剪贴板">${icon('plus',22)}</button>
      <div class="tools">${act('manager-big','maximize','展开管理窗','',16)}</div>
    </header>
    <div class="island-shelf" hidden>
      ${lightNavigation(true)}
      <section class="sheet-paper">
        <div class="island-head"><b>${state.section==='data'?'最近收下':sectionLabel()}</b><em id="counter"></em>
          ${state.origin!=='all'&&state.section!=='history'?`<button class="clear-origin" data-act="clear-origin" title="清除来源筛选">${escapeHTML(sources[state.origin])} ${icon('x',11)}</button>`:''}
          <div class="tools">${queryBar()}${act('pin-window','pin',state.lock?'取消固定':'固定展开','',16,state.lock?'fixed':'')}
            ${act('menu','dotMore','更多设置','',16)}${act('min','minus','收至屏幕边缘','',17)}</div></div>
        ${surfaceContents()}
      </section>
    </div></div>`;
}
function dockShelf(){
  if(!state.compact||!deskManager.querySelector('.island-shelf'))return;
  const b=boxFor(deskManager),w=stage.clientWidth,h=stage.clientHeight;
  // Change sides only when the other side offers appreciably more usable
  // space. A single threshold made the entire list jump on a 2 px reversal.
  const limit=readingMetrics().shelf,gap=11;
  const top=clamp(b.top-gap,0,limit),bottom=clamp(h-b.bottom-gap,0,limit);
  const gain=top-bottom;
  const above=Math.abs(gain)>40?gain>0:deskManager.classList.contains('above');
  const width=Math.min(readingMetrics().width,w-18);
  const height=Math.round(above?top:bottom);
  const x=clamp(b.cx-width/2,9,w-width-9)-b.left;
  deskManager.style.setProperty('--shelf-left',x+'px');
  deskManager.style.setProperty('--shelf-height',height+'px');
  deskManager.style.setProperty('--shelf-width',width+'px');
  deskManager.classList.toggle('above',above);
  const wasShort=deskManager.classList.contains('short-shelf');
  deskManager.classList.toggle('short-shelf',height<(wasShort?265:257));
}
function refreshIsland(){
  const shelf=$('.island-shelf');
  if(!shelf)return;
  const visible=mayFloat()&&shelfOpen&&!capture;
  shelf.hidden=!visible;
  const toggle=$('#islandToggle');
  toggle.setAttribute('aria-expanded',String(visible));
  toggle.setAttribute('aria-pressed',String(shelfHeld));
  toggle.setAttribute('aria-label',activeText()+(shelfHeld?'，取消保持展开':'，保持展开'));
  toggle.title=activeText()+(shelfHeld?' · 已保持展开，点击收回':' · 点击保持展开');
  deskManager.classList.toggle('expanded-island',visible);
  deskManager.classList.toggle('fixed-island',shelfHeld);
  if(visible)dockShelf();
}
function expandIsland(sticky=true){
  clearTimeout(warmIsland);clearTimeout(coolIsland);coolIsland=0;
  if(!mayFloat()||capture||modal)return;
  shelfOpen=true;shelfHeld=!!sticky||shelfHeld;refreshIsland();
}
function closeIsland(force=false){
  clearTimeout(warmIsland);clearTimeout(coolIsland);coolIsland=0;
  if(!force&&(shelfHeld||activePeek||dragging||modal||capture||reviewing()))return;
  if(shelfOpen&&state.compact&&activePeek)disposePreview();
  shelfOpen=false;shelfHeld=false;refreshIsland();
}
function flipIsland(){
  if(shelfHeld)closeIsland(true);
  else expandIsland();
}
function deferFold(){
  clearTimeout(warmIsland);clearTimeout(coolIsland);coolIsland=0;
  coolIsland=setTimeout(()=>{
    coolIsland=0;
    if(!mayFloat()||!shelfOpen||shelfHeld||modal||playing||reviewing())return;
    if(activePeek){if(!activePeek.locked)deferFold();return}
    closeIsland();
  },330);
}
// Resolve explicit selections only in this page's simulated work area.
function islandSelection(){
  const draft=$('#draft');
  if(draft&&document.activeElement===draft&&draft.selectionEnd>draft.selectionStart&&
     draft.value.slice(draft.selectionStart,draft.selectionEnd).trim())return {key:'doc',node:draft};
  const sel=window.getSelection();
  if(!sel?.rangeCount||sel.isCollapsed||!sel.toString().trim())return null;
  const sample=sel.anchorNode?.parentElement?.closest('#samples .sample-text.can-select');
  if(!sample?.contains(sel.focusNode))return null;
  const row=sample.closest('.source-row');
  return {key:row.dataset.source,node:row};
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
  button.title=choosing&&selectedSources.size?'收取已选 '+selectedSources.size+' 条':'收取选中文字或剪贴板';
  button.setAttribute('aria-label',button.title);
};
function hookIsland(){
  const inSystem=e=>e.target instanceof Element&&e.target.closest('#manager,#peek');
  deskManager.addEventListener('pointerenter',e=>{
    if(!mayFloat()||e.pointerType==='touch'||e.buttons||playing||reviewing()||notReady())return;
    clearTimeout(coolIsland);
    if(!shelfOpen){
      clearTimeout(warmIsland);
      warmIsland=setTimeout(()=>{if(!playing&&!reviewing()&&!notReady())expandIsland(false)},165);
    }
  });
  deskManager.addEventListener('pointerleave',()=>{if(mayFloat()&&!playing)deferFold()});
  // Entering by Tab must protect the editor just like clicking into it.
  deskManager.addEventListener('focusin',e=>{
    if(shelfOpen&&!shelfHeld&&e.target.matches('#quick,#find'))expandIsland();
  });
  peek.addEventListener('pointerenter',()=>clearTimeout(coolIsland));
  peek.addEventListener('pointerleave',()=>{if(mayFloat()&&!playing)deferFold()});
  window.addEventListener('pointerdown',e=>{
    if(!mayFloat()||capture||playing||reviewing()||modal)return;
    if(e.target.closest('.orb-receive')&&islandSelection()){
      e.preventDefault();return;
    }
    if(e.target.closest('.island-shelf')){shelfHeld=true;refreshIsland();return}
    if(inSystem(e)||e.target.closest('[data-form-review],#annotate,#notes,#play,#toast,#scenes'))return;
    // An outside click can be an edit in the document being compared.
    if(activePeek?.locked&&!activePeek.exiting)return;
    if(e.target.closest('#sourceApp,[data-source]')&&(shelfHeld||document.activeElement?.id==='quick')){
      shelfHeld=true;return;
    }
    closeIsland(true);
  },true);
  window.addEventListener('keydown',e=>{
    if(pendingDrag||carrying||!mayFloat()||capture||modal||playing||reviewing()||e.isComposing||!$('#loupe').hidden)return;
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f')expandIsland();
    if(e.key==='Escape'&&!activePeek&&shelfOpen&&!state.searching){
      e.stopImmediatePropagation();e.preventDefault();closeIsland(true);
      $('#islandToggle')?.focus({preventScroll:true});
    }
  },true);
  window.addEventListener('blur',()=>{if(!playing&&!reviewing())closeIsland()});
  window.addEventListener('pointermove',e=>{
    if(!mayFloat()||!shelfOpen||playing||reviewing())return;
    if(dragging)return; // placeFolder already positioned the shelf on this move.
    if(!inSystem(e)&&!shelfHeld&&!activePeek&&!coolIsland)deferFold();
  });
}
measureFloating=function(L){
  stage.classList.toggle('compact-manager',!!state.compact);
  const width=Math.min(288,L.w-28);
  const reserve=L.folderWidth>=637?readingMetrics().width:width;
  const space=Math.min(680,L.folderWidth-reserve-Math.max(20,L.gap));
  L.hasDocument=!!(state.compact&&!L.stack&&space>=288);
  const style=stage.style;
  style.setProperty('--compact-width',width+'px');
  style.setProperty('--doc-width',space+'px');
  style.setProperty('--doc-start',(L.inset+L.side+L.gap)+'px');
  if($('#draftPage'))$('#draftPage').hidden=folderIsOpen()&&!L.hasDocument;
};
const plainFit=placeFolder;
placeFolder=function(x,y){
  if(!state.compact){
    // A board resized on a large desktop must not cover the drag sources
    // when the viewport later shrinks. Keep the user's original width.
    if(dragging?.resize)state.sizedAt=layout.w;
    const narrower=state.width>layout.folderWidth&&layout.w<state.sizedAt;
    deskManager.classList.toggle('fit-sources',narrower);
    return plainFit(x,y);
  }
  // The stacked layout anchors the full manager only. Its compact strip can
  // still be moved within the visible stage, including on a narrow screen.
  const {w,h,stack,inset,folderWidth}=layout;
  const maxX=Math.max(0,(w-deskManager.offsetWidth)/2);
  const maxY=Math.max(0,(h-deskManager.offsetHeight)/2);
  const margin=stack?16:inset+(folderWidth>=637?(readingMetrics().width-deskManager.offsetWidth)/2:0);
  const px=userPlaced?clamp(x||0,-maxX,maxX):Math.max(0,maxX-margin);
  const py=clamp(userPlaced?y||0:stack?maxY-27:Math.round(-h*.095),-maxY,maxY);
  deskManager.style.setProperty('--move-x',px+'px');deskManager.style.setProperty('--move-y',py+'px');
  if(shelfOpen)dockShelf();
  return [px,py];
};
const readBaseFeed=readFeedView,restoreBaseFeed=restoreFeedView;
readFeedView=function(view){readBaseFeed(view);view.shelf=!!(state.compact&&shelfOpen)};
restoreFeedView=function(view){
  restoreBaseFeed(view);
  if(view.shelf&&mayFloat()&&!capture)expandIsland();
};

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
