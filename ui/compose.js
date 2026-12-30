// A quick note in the overview has a destination of its own. It must never
// borrow the last open project, or redirect the list/search behind the form.
window.mountQuickDestination = function (drafts, currentKey, refreshLimit) {
  const targets=new Map();
  const pending=new Map();
  const chip=document.createElement('button');
  chip.id='quickTarget';
  chip.type='button';
  chip.setAttribute('aria-haspopup','dialog');
  chip.hidden=true;
  q.after(chip);
  const globalNote=()=>project===-1 && tab!==3;
  const unfiled=Object.freeze({id:-2,name:projectName(-2)});
  const selection=()=>targets.get(currentKey()) || unfiled;
  // Project numbers are positions in the version 1 workspace. Validate the
  // exact path again rather than resolving a stale index through fuzzy search.
  function destination() {
    if (!globalNote()) return project===-1 ? -2 : project;
    const {id,name}=selection();
    return id===-2 || projects[id]===name ? id : null;
  }
  function waiting() {
    const entry=pending.get(currentKey());
    return !!entry && entry.raw===q.value && items.includes(entry.row);
  }
  function paint() {
    chip.hidden=!globalNote();
    if (chip.hidden) return;
    const id=destination();
    let label='重新选择';
    if (id!==null) {
      const name=id===-2 ? projectName(id) : window.sjSuggestions.projectLabels()[id];
      label='存到'+name;
    }
    chip.textContent=label;
    chip.disabled=waiting();
    chip.title=id===null ? '保存位置已变更，请重新选择' : '存到'+projectName(id)+'，点击更换项目';
    if (chip.disabled) chip.title='待保存到'+projectName(id)+'，保存成功后可从回执改归属';
    chip.toggleAttribute('data-stale',id===null);
    chip.setAttribute('aria-label',chip.title);
  }
  function warn() {
    paint();
    if (!$('#toast [data-retry]')) msg('保存位置已变更，请重新选择');
    if (menu.hidden) chip.focus({preventScroll:true});
  }
  chip.onclick=()=>{
    if (!globalNote() || waiting() || !popup.hidden || !drop.hidden || quickActive) return;
    const slot=currentKey(), names=projects.slice();
    const start=q.selectionStart, end=q.selectionEnd;
    dialog('选择保存位置','<div id="projectChooser"></div>');
    const host=$('#projectChooser');
    renderChooser(host,false,id=>{
      if (!globalNote() || currentKey()!==slot || popup.hidden || waiting() || !popup.contains(host)) return;
      if (id!==-2 && (!projects[id] || (id<names.length && projects[id]!==names[id]))) {
        popup.hidden=true;
        warn();
        return;
      }
      targets.set(slot,{id,name:projectName(id)});
      popup.hidden=true;
      paint();
      q.focus({preventScroll:true});
      q.setSelectionRange(start,end);
    },false,destination() ?? -2);
  };

  function submit(text) {
    if (!globalNote()) return false;
    const id=destination(), slot=currentKey();
    if (id===null) {warn();return true;}
    if (waiting()) {
      // The row already exists in the unsaved workspace. Retrying must not
      // allocate a second ID or silently redirect the pending write.
      window.flushWorkspace();
      return true;
    }
    const target=selection(), raw=q.value;
    add({...asText(text),p:id,explicit:true},tab,false,true);
    pending.set(slot,{raw,target,row:items[0]});
    paint();
    q.focus({preventScroll:true});
    q.select();
    return true;
  }
  q.addEventListener('input',()=>{
    const slot=currentKey(), sent=pending.get(slot);
    if (!sent || sent.raw===q.value) return;
    // Typing into the selected text starts a new draft. Its destination is
    // independent, even if an earlier save finishes during this keystroke.
    pending.delete(slot);
    targets.delete(slot);
    paint();
  });
  function acknowledged() {
    for (const [slot,sent] of pending) {
      pending.delete(slot);
      if (!items.includes(sent.row)) continue;
      const active=currentKey()===slot;
      if ((active ? q.value : drafts.get(slot))!==sent.raw) continue;
      if ((targets.get(slot)||unfiled)!==sent.target) continue;
      drafts.delete(slot);
      targets.delete(slot);
      if (active) {
        q.value='';
        refreshLimit();
        paint();
      }
    }
  }
  window.sjAfterWorkspaceSave=acknowledged;
  desktopStages.submit=submit;
  return {paint,destination};
};
