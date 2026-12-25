// A record has one current value. References to the source remain immutable.
function editorText(value){
  return escapeHTML(value).replace(/\b\d+(?:\.\d+)?\s?(?:m|k)?v\b/gi,unit=>'<b>'+unit+'</b>');
}
function sourceDisclosure(row){
  if(row.type!=='text'||!row.original||row.name===row.original)return '';
  return `<details class="edit-origin">
    <summary>${row.source==='manual'?'初始内容':'来源原文'}</summary>
    <div>${escapeHTML(row.original)}</div>
  </details>`;
}
function editableTitle(row){
  const task=row.mode==='todo',hidden=!task&&row.type!=='text';
  const value=hidden?row.taskName||row.name:row.name;
  return `<textarea id="edit-title" aria-label="${task?'任务名称':'内容'}" rows="${task?2:4}" maxlength="1400"
    ${hidden?'hidden disabled':''} required>${escapeHTML(value)}</textarea>`;
}
function historyView(rows){
  return `<div class="timeline">${rows.map(log=>{
    const current=getItem(log.id);
    const live=current&&current.p===log.p&&current.name===log.title;
    const label=log.id<0?'查看记录':live?'查看详情':'查看快照';
    return `<button data-act="${live?'detail':'history-note'}" data-id="${live?log.id:state.logs.indexOf(log)}" title="${label}">
      <time>${escapeHTML(log.time)}</time><i></i>
      <div><small>${escapeHTML(log.action)} · ${escapeHTML(pathName(log.p))}</small><b>${escapeHTML(log.title)}</b></div>
      ${icon('chevron',16)}</button>`;
  }).join('')}</div>`;
}
function historySnapshot(log){
  const current=getItem(log.id);
  return `<article class="history-note">
    <small>${escapeHTML(log.time)} · ${escapeHTML(pathName(log.p))}</small>
    <p>${escapeHTML(log.title)}</p>
    ${current?cap('detail','external','查看当前记录',current.id):log.id>=0?'<small>原记录已移除，此处保留当时的内容。</small>':''}
  </article>`;
}

function updateEditorMode(form,mode){
  const row=getItem(form.dataset.editor),task=mode==='todo';
  form.dataset.mode=mode;
  const title=$('#edit-title',form);
  title.hidden=title.disabled=!task&&row.type!=='text';
  title.rows=task?2:4;
  title.setAttribute('aria-label',task?'任务名称':'内容');
  $('.task-fields',form).hidden=!task;
  $('button[type=submit]',form).textContent=task?'保存任务':'保存';
  $('#sheetHeading').textContent=task?'任务详情':'资料详情';
  const status=$('.mode-status',form);
  status.hidden=mode===row.mode;
  status.textContent=status.hidden?'':'保存后转为'+modeName[mode]+'。';
}
function purposeMenu(form,show){
  const panel=$('.edit-purpose',form),button=$('[data-act=purpose]',form);
  panel.hidden=!show;
  button.setAttribute('aria-expanded',String(show));
  if(!show){button.focus({preventScroll:true});return}
  const row=getItem(form.dataset.editor);
  const choice=(kind,glyph,text)=>`<button type="button" data-act="as-${kind}" data-id="${row.id}"
    aria-pressed="${kind==='star'?row.star:form.dataset.mode===kind}">${icon(glyph,16)}${text}</button>`;
  panel.innerHTML=choice('data','inboxFlow','资料')+choice('todo','circ','待办')+
    choice('star','star',row.star?'取消收藏':'加入收藏')+
    act('back-purpose','x','返回编辑','',16);
  panel.scrollIntoView({block:'nearest',behavior:'instant'});
  $('button[aria-pressed=true]',panel)?.focus({preventScroll:true});
}
function formIsDirty(form){
  if(form.id==='editor'){
    const row=getItem(form.dataset.editor);
    if(!row||form.dataset.mode!==row.mode||(form.dataset.route!=null&&Number(form.dataset.route)!==row.p))return true;
  }
  return $$('input,textarea,select',form).some(field=>{
    if(field.disabled||field.closest('[hidden]'))return false;
    if(field.tagName!=='SELECT')return field.value!==field.defaultValue;
    const original=[...field.options].find(option=>option.defaultSelected)||field.options[0];
    return original?.value!==field.value;
  });
}
// The title of a follow-up task must never replace a linked file's name.
function setRecordMode(row,mode,typed){
  if(row.type==='text'){
    if(typed){row.original??=row.name;row.name=typed}
  }else{
    row.original??=row.name;
    if(row.mode==='todo')row.taskName=row.name;
    if(mode==='todo')row.taskName=typed||row.taskName||row.name;
    row.name=mode==='todo'?row.taskName:row.original;
  }
  row.mode=mode;
}
function commitEditor(form){
  const row=getItem(form.dataset.editor);if(!row)return;
  const before={original:row.original,taskName:row.taskName,...row};
  const title=$('#edit-title',form);
  const name=title.value.trim();
  if(!title.disabled&&!name){title.focus();inform('请输入内容再保存');return}
  setRecordMode(row,form.dataset.mode,title.disabled?null:name);
  if(row.mode==='todo'){
    const timing=$('#timing',form).value;
    row.priority=$('#priority',form).value==='1';
    row.due=$('#due',form).value.trim();
    if(timing!=='2')row.later=timing==='1';
    row.done=timing==='2';
  }
  if(form.dataset.route!=null){row.p=Number(form.dataset.route);remember(row.p)}
  if($('#memo',form))row.note=$('#memo',form).value;
  const result=before.mode===row.mode?'已保存修改':'已保存并转为'+modeName[row.mode];
  historyRow(row,result);closeSheet();redraw();
  inform(result,{undo:()=>{
    Object.assign(row,before);historyRow(row,'撤销编辑');redraw();inform('已撤销编辑');
  }});
}
function applyExistingPurpose(row,how){
  if(!row)return;
  closeSheet();
  if(how==='star')return toggleRecord(row.id,'star');
  if(row.mode===how){inform('当前已是'+modeName[how]);return}
  const before=row.mode;
  setRecordMode(row,how);
  historyRow(row,'转为'+modeName[how]);redraw();
  inform('已转为'+modeName[how],{undo:()=>{
    setRecordMode(row,before);historyRow(row,'撤销更改');redraw();inform('已恢复为'+modeName[before]);
  }});
}

// The confirmation is a sibling of the form. No draft, DOM selection or
// nested project choice is reconstructed when the user decides to continue.
function protectDraft(form,removing=false){
  if($('#draftGuard'))return;
  const guard=document.createElement('section');
  guard.id='draftGuard';guard.setAttribute('role','alertdialog');
  guard.setAttribute('aria-labelledby','draftQuestion');
  guard.innerHTML=`<h2 id="draftQuestion">${removing?'放弃修改并移除记录？':'有尚未保存的修改'}</h2>
    <div>${cap('draft-continue','pencil','继续编辑')}
      ${removing?'':cap('draft-save','done','保存','','blue-btn')}
      ${cap('draft-discard','trash',removing?'放弃并移除':'放弃修改','','danger')}</div>`;
  guard.dataset.removing=String(removing);
  $('#sheet').append(guard);$('button',guard).focus({preventScroll:true});
}
function resumeEditor(){
  $('#draftGuard')?.remove();
  ($('#edit-title:not([disabled])')||$('#taskTitle')||$('#memo')||$('#sheet .route'))?.focus({preventScroll:true});
}
const cancelOutsideEditor=cancelSheet,delegateEditorAction=actOn;
cancelSheet=function(){
  if(modal?.route)return cancelOutsideEditor();
  if($('#draftGuard'))return resumeEditor();
  const form=$('#editor,#newTask');
  if(form){
    if($('.edit-purpose:not([hidden])',form)){purposeMenu(form,false);return}
    if(formIsDirty(form)){protectDraft(form);return}
  }
  cancelOutsideEditor();
};
actOn=function(action,id,button){
  if(modal?.route&&['manager-quick','reroute'].includes(action)){
    inform('请先选好归属项目，或按 Esc 返回编辑');return;
  }
  if(modal?.route&&['reset','help','exit','menu','view-saved'].includes(action))return returnEditor();
  const form=$('#editor,#newTask');
  if(action==='history-note')return openSheet('history-note',Number(id));
  if(form&&$('#draftGuard')){
    if(action==='draft-continue'||action==='close-sheet')return resumeEditor();
    if(action==='draft-save'){resumeEditor();form.requestSubmit();return}
    if(action==='draft-discard'){
      if($('#draftGuard').dataset.removing==='true')removeRow(getItem(form.dataset.editor));
      else cancelOutsideEditor();
    }
    return;
  }
  if(form&&['reset','help','exit','menu','view-saved'].includes(action)&&formIsDirty(form)){
    protectDraft(form);return;
  }
  if(form?.id==='editor'){
    if(action==='remove'&&formIsDirty(form)){protectDraft(form,true);return}
    if(action==='purpose'||action==='back-purpose'){
      purposeMenu(form,action==='purpose'&&$('.edit-purpose',form).hidden);return;
    }
    if(action==='as-star'){
      purposeMenu(form,false);
      return actOn('star',id,$('.detail-meta [data-act=star]'));
    }
    if(action==='as-data'||action==='as-todo'){
      purposeMenu(form,false);
      updateEditorMode(form,action.slice(3));
      $('.edit-actions',form).scrollIntoView({block:'nearest',behavior:'instant'});
      return;
    }
    if(action==='star'&&Number(id)===Number(form.dataset.editor)){
      if(!$('.edit-purpose',form).hidden)purposeMenu(form,false);
      delegateEditorAction(action,id,button);
      inform(getItem(id).star?'已加入收藏':'已取消收藏');return;
    }
  }
  return delegateEditorAction(action,id,button);
};
document.addEventListener('toggle',e=>{
  if(!activePeek||activePeek.exiting||!e.target.matches?.('.edit-origin')||!peek.contains(e.target))return;
  const b=activePeek.box;b.h=peek.offsetHeight;place(activePeek,b.x,b.y);
},true);
