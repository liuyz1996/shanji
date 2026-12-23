// Three presentations share one data set and one selected customer. A quick
// capture is a transient palette, never a replacement for the two managers.
Object.assign(ICONS,{
  shrink:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16M7 8h4v4m-4 0 4-4"/>',
  maximize:'<path d="M14 4h6v6m0-6-7 7M4 14v6h6m-6 0 7-7"/>',
  dockRight:'<rect x="3" y="4" width="18" height="16" rx="3"/><rect x="12" y="7" width="6" height="10" rx="1" fill="currentColor" stroke="none"/>'
});
const keyForMode=()=>state.compact?'small':'large';
function saveManagerPlacement(){
  const anchor=capture?pendingReturn:state;
  state.locations[keyForMode()]={x:anchor.x,y:anchor.y,manual:userPlaced,width:state.width,height:state.height,
    scroll:$('#library')?.scrollTop||0};
}
function recallManagerPlacement(){
  const pos=state.locations[keyForMode()];
  userPlaced=!!pos?.manual;
  state.x=pos?.x||0;state.y=pos?.y||0;state.width=pos?.width||0;state.height=pos?.height||0;
}
function restoreManagerMode(view){
  state.compact=!!view.compact;
  stage.classList.toggle('compact-manager',state.compact);
}
function switchManager(compact){
  if(playing||reviewing())return;
  // Keep editor nodes mounted when moving between the two managers.
  if(modal&&capture){inform('请先完成当前输入');return}
  if(capture)endCapture();
  if(!isPane())state.scene='folder';
  else saveManagerPlacement();
  const change=state.compact!==compact||deskManager.hidden;
  const section=state.section,customer=state.active;
  const focus=deskFocus?.field==='quick'&&deskFocus.context==='folder'?{...deskFocus}:null;
  state.compact=compact;
  recallManagerPlacement();
  paintScene();
  const pos=state.locations[keyForMode()];
  if(pos&&section===state.section&&customer===state.active)$('#library').scrollTop=pos.scroll;
  if(focus&&!modal){
    const input=$('#quick');
    input.focus({preventScroll:true});input.setSelectionRange(focus.start,focus.end);
  }
  const contents=$('.manager-shell');
  if(change&&!reduced.matches&&contents)contents.animate([
    {opacity:.65,transform:'translateX('+(compact?'-14px':'10px')+') scale(.982)'},
    {opacity:1,transform:'translateX(0) scale(1)'}
  ],{duration:205,easing:'cubic-bezier(.22,.72,.27,1)'});
}
function measureFloating(L){
  stage.classList.toggle('compact-manager',!!state.compact);
  const width=L.stack?L.folderWidth:clamp(Math.round(L.w*.259),344,396);
  const gap=clamp(Math.round(L.gap*.78),17,36);
  const available=L.folderWidth-Math.min(state.width||width,L.folderWidth)-gap;
  L.hasDocument=state.compact&&!L.stack&&available>=326;
  const style=stage.style;
  style.setProperty('--compact-width',width+'px');
  style.setProperty('--doc-width',Math.max(0,available)+'px');
  style.setProperty('--doc-start',(L.inset+L.side+L.gap)+'px');
  if($('#draftPage'))$('#draftPage').hidden=folderIsOpen()&&!L.hasDocument;
}
function compactMaterial(v){
  const iconArt=v.image?`<img draggable="false" src="${images[v.image]}" alt="缩略图">`:sampleArt(v);
  const caption=v.linked?'关联原件 · '+v.size:sources[v.source]+(v.person?' · '+v.person:'');
  return `<article class="material mini-item" data-record="${v.id}" data-id="${v.id}" data-act="detail" role="group" tabindex="0" aria-label="${escapeHTML(v.name)}">
    <div class="mini-graphic">${iconArt}</div>
    <div class="mini-copy"><b>${itemTitle(v)}</b><span>${escapeHTML(caption)}<time>${escapeHTML(v.time)}</time></span></div>
    ${cardButtons(v)}</article>`;
}
const defaultTabs=ribbon;
ribbon=function(){
  const html=defaultTabs();
  if(!state.compact&&layout?.folderWidth>757)return html;
  const root=document.createElement('div');root.innerHTML=html;
  const tabs=$$('.file-tab',root);
  for(const tab of tabs){
    const p=getP(tab.dataset.id);
    if(!p)continue;
    const repeated=tabs.filter(other=>cust(getP(other.dataset.id))===cust(p)).length>1;
    if(repeated&&p.parent){
      const short=cust(p).slice(0,2)+p.name;
      $('b',tab).textContent=short.length<=4?short:p.name;
    }
    tab.title=pathName(p.id);
  }
  return root.innerHTML;
};
const expandedTools=windowTools;
windowTools=function(){
  if(!state.compact)return expandedTools().replaceAll('收起到边缘','缩为悬浮管理窗');
  return `<div class="tools">${queryBar()}
    ${act('pin-window','pin',state.lock?'取消固定':'固定展开','',16,state.lock?'fixed':'')}
    ${act('menu','more','更多设置','',17)}
    ${act('manager-big','maximize','展开为大管理窗','',16)}
    ${act('min','minus','收起到屏幕边缘','',17)}</div>`;
};
function managerControls(){
  const opened=folderIsOpen();
  const button=(action,sym,head,smallName,active,hint='')=>`<button type="button" data-act="${action}" aria-label="${head}"
    aria-pressed="${active}" title="${head}${hint?' · '+hint:''}">${icon(sym,17)}<span class="mode-long">${head}</span><span class="mode-short">${smallName}</span>
    ${hint?`<kbd>${hint}</kbd>`:''}</button>`;
  $('#scenes').innerHTML=
    button('manager-big','folderOpen','完整管理窗','大窗',!capture&&opened&&!state.compact)+
    button('manager-mini','dockRight','悬浮管理窗','悬浮窗',!capture&&opened&&state.compact)+
    button('manager-quick','bolt','快速导入','导入',!!capture,shownKey()+' + 左键');
  deskManager.setAttribute('aria-label',state.compact?'悬浮管理窗':'完整管理窗');
  collector.setAttribute('aria-label','快速导入');
}
let originHint=null;
function markOrigin(e){
  originHint=null;
  if(e.button!==0||!e.target.closest('[data-source]'))return;
  if(e.altKey||e.ctrlKey||e.shiftKey||e.metaKey||!['Alt','Control','Shift','Meta'].includes(state.key)){
    originHint={...viewPoint(e),time:performance.now()};
  }
}
function consumeOrigin(){
  const p=originHint;
  originHint=null;
  return p&&performance.now()-p.time<350?{x:p.x,y:p.y}:null;
}
function importOffset(L){
  if(L.stack)return {x:0,y:0};
  if(!capture?.anchor)return {x:L.inset+L.side/2-L.w/2,y:0};
  const {x,y}=capture.anchor,half=collector.offsetWidth/2;
  const aside=x+half*2+26<=L.w?1:-1;
  return {x:x-L.w/2+aside*(half+14),y:y-L.h/2+collector.offsetHeight/2-100};
}
function openHotkeyExample(){
  if(capture){endCapture();return}
  const list=boxFor($('#samples'));
  const node=$$('.source-row').find(n=>{
    const r=boxFor(n);return r.cy>list.top&&r.cy<list.bottom&&!n.classList.contains('was-saved');
  })||$('.source-row');
  originHint={...centerAt(node,.65,.57),time:performance.now()};
  fromSource(node.dataset.source,node);
}
const defaultFinish=finishMove;
finishMove=function(){
  const d=dragging;
  if(d?.node===deskManager&&!d.resize&&d.dist>=4&&!capture&&!state.lock&&innerWidth>=1010){
    const b=deskManager.getBoundingClientRect();
    if(b.left<9||innerWidth-b.right<9){
      saveManagerPlacement();
      const saved=state.locations[keyForMode()];
      saved.manual=true;
      saved.x=(b.left<9?-1:1)*Math.max(0,(stage.clientWidth-b.width)/2-18);
    }
  }
  defaultFinish();
};
function wireManagers(){
  document.addEventListener('change',e=>{
    if(e.target.id==='new-key')managerControls();
  });
  window.addEventListener('click',e=>{
    if(playing||reviewing()||!capture)return;
    const button=e.target.closest('#scenes button');
    if(!button)return;
    e.preventDefault();e.stopImmediatePropagation();actOn(button.dataset.act);
  },true);
}

const archivedFileSample=fileSample;
fileSample=function(v){
  if(v.feedKey==='pdf'){
    return `<div class="peek-doc paired-document"><div><span>宏达科技 · 研发部</span><small>图纸预览</small></div>
      <b>12V 电源原理图</b><img src="${images.diagram}" alt="输入保护电路示意图">
      <p>硬件组　 /　 样机评审版</p></div>`;
  }
  if(v.feedKey==='explain'){
    return `<div class="peek-doc paired-document word-doc"><div><span>青禾电器 · 产品设计部</span><small>设计说明</small></div>
     <b>智能照明设计方案</b><p>01　方案概述</p><div class="body-copy">${escapeHTML(initialDraft)}</div>
     <p>02　调光控制</p><div class="body-copy">核对低亮度下的稳定性和色温偏差。</div></div>`;
  }
  if(v.feedKey==='bom'||v.feedKey==='quote'){
    const parts=v.feedKey==='bom'?[['01','调光驱动器','10','260'],['02','LED 灯组','10','420'],['03','光敏探头','10','85']]:
      [['01','门禁控制板','5','310'],['02','线束组件','5','45'],['03','外壳加工','5','120']];
    return `<div class="peek-spreadsheet"><div>${icon('sheet',17)}样机报价单 <small>示例</small></div>
      <table><thead><tr><th>序号</th><th>名称</th><th>数量</th><th>金额（元）</th></tr></thead><tbody>
      ${parts.map(cols=>'<tr>'+cols.map(value=>'<td>'+value+'</td>').join('')+'</tr>').join('')}
      <tr><td colspan="3">合计</td><td>${parts.reduce((n,r)=>n+Number(r[3]),0)}</td></tr></tbody></table></div>`;
  }
  return archivedFileSample(v);
};
