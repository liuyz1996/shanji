// Carry only the page's own fixtures. No operating-system drag data is read.
let pendingDrag=null,carrying=null,suppressRelease=false;
const ghost=$('#carryLabel');
function matchingButton(row){
  const path=$$('.file-tab').find(b=>Number(b.dataset.id)===row.p);
  if(!isPane())return $$('.etag').find(b=>Number(b.dataset.id)===row.p)||$('#edge');
  if(row.p!==state.active)return path||$('.all-projects');
  return $('.category [data-id="'+(row.star?'star':row.mode)+'"]');
}
function markArrival(row){
  const item=isPane()&&$('#library [data-record="'+row.id+'"]');
  const mark=item||matchingButton(row);
  if(item)item.scrollIntoView({block:'nearest',behavior:'instant'});
  if(!mark)return;
  mark.classList.add('just-in');
  setTimeout(()=>mark.classList.remove('just-in'),1850);
}
function commitIncoming(values,p,how){
  if(!values.length||(!getP(p)&&p!==-2))return;
  const wasSearch=!!capture;
  if(!wasSearch)rememberSelection();
  const rows=values.slice().reverse().map(v=>addRecord(v,p,how)).reverse();
  selectedSources.clear();choosing=false;
  closeSheet();
  if(wasSearch)endCapture();else {redraw();restoreSelection()}
  syncFeed();markArrival(rows[0]);
  const kind=modeName[how]||'资料';
  const label=rows.length===1?'已收为'+kind:'已收取 '+rows.length+' 条'+kind;
  inform(pathName(p)+' · '+label,{act:'view-saved',id:rows[0].id,label:'查看',image:rows[0].image,
    undo:()=>{
      state.rows=state.rows.filter(r=>!rows.includes(r));
      rows.forEach(r=>historyRow(r,'撤销收取'));
      redraw();syncFeed();inform(rows.length===1?'已撤销本次收取':'已撤销 '+rows.length+' 条收取');
    }});
}
finishCollect=function(p,how='data'){
  if(capture)commitIncoming(capture.bundle||[capture.value],p,how);
};
function startTransfer(values){
  if(!values.length)return;
  disposePreview();hideToast();
  carrying={values,target:null,hot:null};
  fileCarry='internal';
  const active=state.active<0?-2:state.active;
  const tabs=Array.from(new Set($$('.file-tab').map(b=>Number(b.dataset.id)).filter(id=>id>=0||id===-2)));
  if(!tabs.length)tabs.push(active);
  const options=[['data','layers'],['todo','checkSquare'],['star','star']];
  const panel=document.createElement('div');
  panel.id='transferTargets';
  panel.innerHTML=`<div class="drop-lead"><b>放到哪个项目？</b><span>拖到用途上松手</span></div>
    <div class="dest-grid" style="--dest-count:${tabs.length}">${tabs.map(id=>`
      <div class="dest-group" data-destination="${id}" data-use="data" style="--dest:${projectAccent(id)}">
        <div>${icon('folderOpen',19)}<strong>${escapeHTML(pathName(id))}</strong></div>
        ${options.map(([use,shape])=>`<div class="dest-zone" data-destination="${id}" data-use="${use}">${icon(shape,18)}<span>${modeName[use]}</span></div>`).join('')}
      </div>`).join('')}</div>
      <div class="dest-search" data-destination="search">${icon('search',17)}搜索其他项目或新建</div>`;
  if(isPane())$('.sheet-paper').append(panel);
  ghost.hidden=false;
  ghost.innerHTML=`${sampleArt(values[0])}<span>${escapeHTML(values.length>1?values.length+' 条资料':values[0].name)}</span>`;
  stage.classList.add('transferring');
}
function targetFor(node){
  if(!node)return null;
  const el=node.closest('[data-destination],.file-tab,.etag,.category button,.all-projects');
  if(el){
    if(el.matches('.all-projects,[data-destination=search]'))return {el,search:true};
    const current=el.closest('.category');
    if(current&&el.dataset.id==='history')return null;
    const id=current?state.active:Number(el.dataset.destination??el.dataset.id);
    if(id===-1)return {el,search:true};
    return {el,id,how:current?el.dataset.id:el.dataset.use||'data'};
  }
  if(node.closest('#manager')&&isPane()){
    const id=state.active;
    if(id===-1)return {el:$('#transferTargets'),search:true};
    const how=['todo','star'].includes(state.section)?state.section:'data';
    return {el:$('#transferTargets'),id,how};
  }
  return null;
}
function trackTransfer(point,forced){
  if(!carrying)return;
  const r=stage.getBoundingClientRect();
  const node=forced||document.elementFromPoint(r.left+point.x,r.top+point.y);
  const d=targetFor(node);
  if(carrying.hot!==d?.el){
    carrying.hot?.classList.remove('over-dest');
    d?.el.classList.add('over-dest');
    carrying.hot=d?.el;
  }
  carrying.target=d;
  const text=$(':scope > span:last-child',ghost);
  if(text&&text.parentNode===ghost){
    const entry=carrying.values[0];
    text.textContent=d?(d.search?'松开后选择项目':pathName(d.id)+' · '+modeName[d.how]):
        carrying.values.length>1?carrying.values.length+' 条资料':entry.name;
  }
  const x=point.x+ghost.offsetWidth+22>stage.clientWidth?point.x-ghost.offsetWidth-14:point.x+16;
  const y=point.y+ghost.offsetHeight+20>stage.clientHeight?point.y-ghost.offsetHeight-14:point.y+14;
  ghost.style.transform=`translate3d(${Math.max(2,Math.round(x))}px,${Math.max(2,Math.round(y))}px,0) rotate(-2deg)`;
}
function clearTransfer(){
  const p=pendingDrag;
  pendingDrag=null;fileCarry=null;
  carrying?.hot?.classList.remove('over-dest');
  carrying=null;stage.classList.remove('transferring');
  $('#transferTargets')?.remove();ghost.hidden=true;
  if(p&&p.node.hasPointerCapture?.(p.id))p.node.releasePointerCapture(p.id);
}
function dropHere(){
  const current=carrying;
  clearTransfer();if(!current?.target)return;
  const {values,target}=current;
  if(target.search){openBatch(values);return}
  commitIncoming(values,target.id,target.how);
}
function wireDesktop(){
  const forRow=e=>e.target.closest?.('.source-row');
  window.addEventListener('pointerdown',e=>{
    suppressRelease=false;
    if(playing||reviewing()||capture||modal||!$('#loupe').hidden)return;
    markOrigin(e);
    const node=forRow(e);
    if(!node||e.button!==0)return;
    keepWriting();
    if(e.target.closest('.take-source')){
      const sel=window.getSelection();
      if(sel?.toString()&&node.contains(sel.anchorNode))e.preventDefault();
      return;
    }
    if(e.target.closest('.can-select')||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
    if(e.pointerType==='touch'&&!e.target.closest('.src-grip'))return;
    pendingDrag={node,id:e.pointerId,start:viewPoint(e),key:node.dataset.source};
  },true);
  window.addEventListener('pointermove',e=>{
    const p=pendingDrag;
    if(!p||e.pointerId!==p.id||playing)return;
    if(!(e.buttons&1)||modal||capture){clearTransfer();return}
    const point=viewPoint(e);
    if(!carrying){
      if(Math.hypot(point.x-p.start.x,point.y-p.start.y)<6)return;
      if(choosing&&!selectedSources.has(p.key))toggleSource(p.key);
      const values=choosing?batchValues():[pickedValue(p.key,p.node)];
      if(!values[0]){clearTransfer();return}
      p.node.setPointerCapture(e.pointerId);
      startTransfer(values);
    }
    trackTransfer(point);
    e.preventDefault();
  },true);
  window.addEventListener('pointerup',e=>{
    if(!pendingDrag||e.pointerId!==pendingDrag.id)return;
    if(!carrying){pendingDrag=null;return}
    e.preventDefault();trackTransfer(viewPoint(e));suppressRelease=true;dropHere();
  },true);
  for(const name of ['blur','pointercancel','lostpointercapture','resize']){
    window.addEventListener(name,e=>{
      if(name==='blur'&&e.target!==window)return;
      if(pendingDrag&&(e.pointerId===undefined||pendingDrag.id===e.pointerId)){
        suppressRelease=!!carrying;clearTransfer();
      }
    },true);
  }
  window.addEventListener('keydown',e=>{
    if(playing||reviewing()||e.isComposing)return;
    if(e.key==='Escape'&&(carrying||choosing&&!capture&&!modal)){
      if(carrying){suppressRelease=true;clearTransfer()}
      else{selectedSources.clear();choosing=false;syncFeed()}
      e.preventDefault();e.stopImmediatePropagation();
    }
  },true);
  // Native drag data and drops from the rest of Windows are out of scope.
  window.addEventListener('dragstart',e=>{
    if(e.target.closest?.('#samples')){e.preventDefault();e.stopImmediatePropagation()}
  },true);
  window.addEventListener('click',e=>{
    if(suppressRelease&&e.detail>0){suppressRelease=false;e.preventDefault();e.stopImmediatePropagation();return}
    if(playing||reviewing()||capture||modal||!$('#loupe').hidden||blockClick&&e.detail>0)return;
    const row=forRow(e);
    if(!row&&!e.target.closest('#multi,#takeMany'))return;
    e.stopImmediatePropagation();
    if(e.target.closest('#multi')){choosing=!choosing;selectedSources.clear();syncFeed();return}
    if(e.target.closest('#takeMany')){openBatch(batchValues());return}
    const key=row.dataset.source,plus=e.target.closest('.take-source');
    if(choosing){toggleSource(key);return}
    const sel=window.getSelection();
    if(!plus&&sel?.toString()&&row.contains(sel.anchorNode))return;
    const saved=state.rows.find(v=>v.feedKey===key);
    if(saved&&plus){actOn('view-saved',saved.id,plus);return}
    fromSource(key,row);
  },true);
}
