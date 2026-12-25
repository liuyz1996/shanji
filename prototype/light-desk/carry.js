// Keep the folder tree and contents in place. A project is a destination,
// while the floating strip is an invitation to choose one.
function startTransfer(values,record=null){
  if(!values?.length)return;
  disposePreview();
  carrying={values,record,target:null,hot:null};fileCarry='internal';
  ghost.innerHTML=sampleArt(values[0])+(values.length>1?`<b>${values.length}</b>`:'');
  ghost.hidden=false;
  stage.classList.add('transferring');
}
function targetFor(node){
  if(!node?.closest||!isPane())return null;
  if(state.compact){
    const el=node.closest('#manager .island-core');
    return el?{el,choose:true}:null;
  }
  const folder=node.closest('#manager .project-tree .file-tab');
  if(folder){
    const id=Number(folder.dataset.id);
    return getP(id)||id===-2?{el:folder,id}:null;
  }
  if(carrying.record||state.section!=='data'||state.active===-1||node.closest('button,.item-tools'))return null;
  const list=node.closest('#manager.light-library #library');
  return list&&(getP(state.active)||state.active===-2)?{el:list,id:state.active}:null;
}
function trackTransfer(point){
  if(!carrying)return;
  const stageRect=stage.getBoundingClientRect();
  let node=document.elementFromPoint(stageRect.left+point.x,stageRect.top+point.y);
  if(playing){
    // The film is inert. Resolve its pointer against the visible hit areas.
    node=$$('#manager .island-core,#manager .file-tab').find(n=>{
      const b=boxFor(n);
      return point.x>=b.left&&point.x<b.right&&point.y>=b.top&&point.y<b.bottom;
    });
  }
  const d=targetFor(node);
  if(carrying.hot!==d?.el){
    carrying.hot?.classList.remove('over-dest');
    d?.el.classList.add('over-dest');
    carrying.hot=d?.el;
  }
  carrying.target=d;
  // Show only the source icon in flight. The destination remains readable.
  ghost.style.visibility=d?'hidden':'visible';
  const x=clamp(point.x+14,5,stage.clientWidth-ghost.offsetWidth-5);
  const y=clamp(point.y+13,5,stage.clientHeight-ghost.offsetHeight-5);
  ghost.style.transform=`translate3d(${Math.round(x)}px,${Math.round(y)}px,0)`;
}
function moveRecordToFolder(record,id){
  if(record.p===id||!state.rows.includes(record))return;
  const previous=record.p;
  const setFolder=(p,action)=>{
    rememberSelection();
    const position=$('#library')?.scrollTop;
    record.p=p;remember(p);
    historyRow(record,action);redraw();syncFeed();restoreSelection();
    if(position&&$('#library'))$('#library').scrollTop=position;
    markArrival(record);
  };
  setFolder(id,'移动到项目');
  inform('已移至 '+pathName(id),{act:'view-saved',id:record.id,label:'查看',undo:()=>{
    setFolder(previous,'撤销移动');inform('已移回 '+pathName(previous));
  }});
}
function dropHere(){
  const current=carrying;
  clearTransfer();
  if(!current?.target)return;
  const {values,record,target}=current;
  if(record){moveRecordToFolder(record,target.id);return}
  const mixed=new Set(values.map(v=>entryFor(v.feedKey)?.company).filter(Boolean)).size>1;
  if(target.choose||mixed){
    originHint={...centerAt(target.el),time:performance.now()};
    openBatch(values);
    if(mixed&&capture){
      const chosen=getP(target.id);
      if(chosen){
        capture.suggestedFolder=chosen.id;
        capture.query=chosen.label;
      }
      capture.reviewOpen=true;showDrop();offsetWindow();pick?.focus();
    }
    return;
  }
  commitIncoming(values,target.id,'data');
}
const normalArrival=markArrival;
markArrival=function(row){
  if(!mayFloat()||shelfOpen){normalArrival(row);return}
  const orb=$('.orb-logo');
  if(orb&&!reduced.matches&&!playing)orb.animate([{scale:.92},{scale:1.17},{scale:1}],{duration:370,easing:'ease-out'});
};
