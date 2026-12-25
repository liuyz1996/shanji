// Partial captures are snippets, not a dismissal of the entire source.
// They can have different destinations even when they share one feed key.
const baseIntakeFeed=syncFeed;
syncFeed=function(){
  baseIntakeFeed();
  for(const node of $$('.source-row')){
    const key=node.dataset.source;
    const snippets=state.rows.filter(row=>row.feedKey===key&&row.excerpt);
    const time=$('.src-heading time',node);
    if(!time)continue;
    const partial=snippets.length&&!node.classList.contains('was-saved');
    time.classList.toggle('snippet-count',!!partial);
    time.textContent=partial?'已摘录 '+snippets.length+' 段':entryFor(key).time;
    time.title=partial?snippets.map(v=>pathName(v.p)).join('、'):'';
    if(partial&&!choosing)$('.take-source',node).title='可再选一段，或收下全文';
  }
};
function taskDestinations(){
  const dest=getP(state.active)?state.active:-2;
  return [option(-2,-2,'未分类',dest),...state.projects.map(p=>option(p.id,p.id,p.label,dest))].join('');
}
function receiptUndo(change){
  const rows=change.rows;
  if(change.previous){
    rows.forEach((row,i)=>{
      Object.assign(row,change.previous[i]);
      historyRow(row,'撤销改归属');
    });
    redraw();syncFeed();
    showIntake(change.prior,'已恢复原归属');
    return;
  }
  state.rows=state.rows.filter(r=>!rows.includes(r));
  rows.forEach(r=>historyRow(r,'撤销收取'));
  redraw();syncFeed();inform(rows.length===1?'已撤销本次收取':'已撤销 '+rows.length+' 条收取');
}
function showIntake(change,label){
  const {rows,how}=change;
  const first=rows[0],kind=modeName[how];
  const result=label||(rows.length===1?'已收为'+kind:'已收取 '+rows.length+' 条'+kind);
  inform(pathName(first.p)+' · '+result,
    {act:'view-saved',id:first.id,label:'查看',image:first.image,change,undo:()=>receiptUndo(change)});
  const bar=$('#toast');
  const move=document.createElement('button');
  move.type='button';move.textContent='改归属';move.dataset.act='reroute';
  move.title=rows.length===1?'更改刚收资料的项目或用途':'一起更改这 '+rows.length+' 条的项目或用途';
  const undo=bar.querySelector('[data-act=undo]');
  undo.before(move);
  undo.textContent=change.previous?'撤销改动':'撤销';
  undo.title=change.previous?'恢复上一次的项目与用途':'撤销本次收取';
  // The action stays reachable while the user is considering the receipt.
  const keep=()=>{if(notice?.change===change)clearTimeout(toastTimer)};
  const resume=()=>{
    if(notice?.change!==change)return;
    clearTimeout(toastTimer);toastTimer=setTimeout(hideToast,6400);
  };
  bar.onpointerenter=bar.onfocusin=keep;
  if(bar.matches(':hover'))keep();
  bar.onpointerleave=bar.onfocusout=resume;
}
function beginCorrection(change){
  if(!change?.rows?.length||!change.rows.every(row=>state.rows.includes(row)))return;
  const values=change.rows.map(r=>({...r,name:r.original||r.name}));
  const main=values.find(v=>v.linked)||values[0];
  collect(main,main.feedKey||'message');
  capture.correction=change;
  capture.mode=change.how;
  capture.folders=false;
  if(values.length>1)capture.bundle=values;
  showDrop();offsetWindow();syncFeed();
}
function redirect(change,project,how){
  if(!getP(project)&&project!==-2)return;
  const rows=change.rows;
  if(rows[0].p===project&&change.how===how){closeSheet();endCapture();return}
  const before=rows.map(({p,mode,star,done,name})=>({p,mode,star,done,name}));
  for(const r of rows){
    r.p=project;
    if(how!==change.how){
      r.star=how==='star';r.mode=how==='todo'?'todo':'data';r.done=false;
      if(r.type==='image')r.name=how==='todo'?'核对'+(r.source==='snap'?'截图':'图片')+' · '+r.time:r.original;
    }
    historyRow(r,'改归属');
  }
  remember(project);
  delete capture.correction;
  closeSheet();endCapture();syncFeed();markArrival(rows[0]);
  showIntake({rows,how,previous:before,prior:change},
    '已改为'+(rows.length>1?rows.length+' 条':'')+modeName[how]);
}
const acceptNewIntake=finishCollect,cancelIntake=endCapture,receiptAction=actOn;
finishCollect=function(p,how='data'){
  if(capture?.correction)return redirect(capture.correction,p,how);
  return acceptNewIntake(p,how);
};
endCapture=function(silent=false){
  const prior=capture?.correction;
  cancelIntake(silent);
  if(prior&&!silent)showIntake(prior,'保留原归属');
};
actOn=function(a,id,b){
  if(a==='reroute'){beginCorrection(notice?.change);return}
  return receiptAction(a,id,b);
};

// A review copy can remember a marker, never the contents or the live
// transaction. A stale marker must not turn a correction into a new import.
const revisions=new Map(),revisionSession=Date.now().toString(36);
let nextRevision=0;
const snapshotSource=readFeedView,restoreSource=restoreFeedView;
readFeedView=function(view){
  snapshotSource(view);
  if(!capture?.correction)return;
  const change=capture.correction;
  view.revision=revisionSession+'-'+String(++nextRevision);
  revisions.set(view.revision,{change,source:change.rows.map(v=>[v.p,v.mode,v.star,v.done,v.name])});
  if(revisions.size>64)revisions.delete(revisions.keys().next().value);
};
function liveCorrection(view){
  const saved=revisions.get(view.revision);
  if(!saved)return null;
  const valid=saved.change.rows.every((r,i)=>{
    const [p,mode,star,done,name]=saved.source[i];
    return state.rows.includes(r)&&r.p===p&&r.mode===mode&&r.star===star&&r.done===done&&r.name===name;
  });
  return valid?saved.change:null;
}
restoreFeedView=function(view){
  if(view.revision&&capture){
    const change=liveCorrection(view);
    if(!change){
      closeSheet();endCapture();
      restoreFeed(view.feed);
      inform('原记录已变化或不在此页，无法继续改归属');
      return;
    }
    const items=change.rows.map(row=>({...row,name:row.original||row.name}));
    capture.value=items.find(r=>r.linked)||items[0];capture.correction=change;
    if(items.length>1)capture.bundle=items;
    view={...view,bundle:[]};
    if(!view.showFolder){showDrop();offsetWindow()}
  }
  restoreSource(view);
};
