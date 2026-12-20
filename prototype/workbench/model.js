'use strict';
// All state is per page. ProjectSearch is the previous prototype's read-only dependency.
function workModel(){
  const projects=makeProjects();
  return {projects, pins:[7,1,2], recent:[3,4,5], records:[],nextId:1, nextProject:projects.length,
    queue:[],held:[],undoStack:[],variant:'A',scene:'chat',purpose:'资料', filter:'全部',
    picking:false,folded:false,menuId:null,editing:null,last:samples[0],focusDoc:false,
    scope:null,active:0,options:[],raw:null,approx:false,conflict:null,all:false,
    composing:false,expanded:false,overlay:null,compareFrom:null,annotation:false};
}
function listFor(m,value){
  const scope=m.scope;
  if(value.trim()){
    const found=ProjectSearch.search(m.projects,value.trim(),scope,[...m.pins,...m.recent]);
    return {...found,kind:'results'};
  }
  const toHit=p=>({p,hits:new Set()});
  if(scope)return {matches:[scope,...m.projects.filter(p=>p.parent===scope)].map(toHit),kind:'branch'};
  if(m.all){
    const tree=parent=>m.projects.filter(p=>p.parent===parent).flatMap(p=>[p,...tree(p)]);
    return {matches:tree(null).map(toHit),kind:'all'};
  }
  const recent=m.recent.filter(id=>!m.pins.includes(id)).slice(0,3);
  const matches=[...m.pins,...recent].map(id=>m.projects.find(p=>p.id===id)).filter(Boolean).map(toHit);
  return {matches,kind:'start',pins:m.pins.length};
}
function enqueue(m,s){
  if(m.variant!=='C'||m.editing!==null){
    m.queue=[s];
    return 'set';
  }
  if(m.queue.some(row=>row.id===s.id&&row.text===s.text))return 'duplicate';
  if(m.queue.length && s.client!==m.queue[0].client)return 'different';
  m.queue.push(s);
  return 'added';
}
function newBatch(m,destination,draft){
  if(m.queue.length===0)return null;
  const original=m.editing===null?null:m.records.find(r=>r.key===m.editing);
  if(m.editing!==null&&!original)return null;
  let created=null;
  if(draft){
    const id=m.nextProject++;
    created=ProjectSearch.project(id,draft.parent,draft.name,id+1,draft.parent?.color??(id%folders.length));
    m.projects.push(created);destination=created;
  }
  if(!destination || !m.projects.includes(destination))return null;
  m.undoStack.push({records:m.records,recent:m.recent,created});
  if(original){
    m.records=m.records.map(r=>r!==original?r:{...r,destination,purpose:m.purpose,done:r.purpose===m.purpose && r.done});
  }else{
    const time=new Date().toTimeString().slice(0,5);
    const added=m.queue.map(source=>({source,destination,key:m.nextId++,time,purpose:m.purpose,done:false}));
    m.records=added.concat(m.records);
  }
  m.recent=[destination.id,...m.recent.filter(id=>id!==destination.id)];
  const outcome={count:m.queue.length,created:!!created,moved:!!original,destination};
  m.queue=[];m.editing=null;
  return outcome;
}
function changeRecord(m,id,action){
  const item=m.records.find(x=>x.key===id);
  if(!item)return;
  m.undoStack.push({records:m.records,recent:m.recent});
  if(action==='remove')m.records=m.records.filter(r=>r.key!==id);
  else m.records=m.records.map(r=>{
    if(r.key!==id)return r;
    return action==='done'?{...r,done:!r.done}:{...r,purpose:action,done:false};
  });
}
function undoLast(m){
  const step=m.undoStack.pop();
  if(!step)return false;
  m.records=step.records;m.recent=step.recent;
  if(step.created){
    m.projects=m.projects.filter(p=>p!==step.created);
    if(m.scope===step.created)m.scope=null;
  }
  return true;
}
