// A file offer is unique and short-lived. Match only the opaque identities
// the native store verified for this offer, never the basename or a file hash.
window.mountIntake = function () {
  const peers=new Map();
  window.sjNoteOffer=file=>{
    if(file?.ref && Array.isArray(file.related)) peers.set(file.ref,new Set(file.related));
  };
  window.sjReleaseOffer=key=>peers.delete(key);

  function sameSource(a,b) {
    if(a.k!==b.k || source(a)!==source(b)) return false;
    if((a.captureNote||'')!==(b.captureNote||'')) return false;
    if(b.sourceRef) {
      // A request to keep a validated small copy is a distinct operation.
      if (b.upload || !a.sourceRef) return false;
      return a.sourceRef===b.sourceRef || peers.get(b.sourceRef)?.has(a.sourceRef) ||
        peers.get(a.sourceRef)?.has(b.sourceRef);
    }
    if(a.sourceRef || b.upload || a.attachment) return false;
    return (b.k==='text' || b.k==='link') && a.t===b.t;
  }
  function hasPurpose(v,mode) {
    if(mode===2) return v.star;
    return mode===1 ? v.todo : !v.todo && !v.star;
  }
  function viewRecord(v) {
    if (!items.includes(v) || quickActive || !popup.hidden) return;
    $('#toast').hidden=true;
    selectP(v.p);go(v.todo?1:v.star?2:0);reveal(v);
  }
  const commit=putMany;
  putMany=(values,mode,destination)=>{
    if(!values?.length || destination===-3 || values.some(v=>items.includes(v))){
      return commit(values,mode,destination);
    }
    const keep=[];
    let existing;
    for(const value of values){
      const match=items.find(v=>v.p===destination && hasPurpose(v,mode) && sameSource(v,value));
      if(match) existing=match;
      else if(!keep.some(v=>sameSource(v,value))) keep.push(value);
    }
    if(!keep.length && existing){
      if(quickActive) close();
      msg(projectName(destination)+' · 已有相同'+purposes[mode]+'，未重复收取');
      const see=document.createElement('button');
      see.textContent='查看';see.dataset.act='view-saved';
      see.onclick=()=>viewRecord(existing);
      $('#toast').append(see);
      return;
    }
    return commit(keep,mode,destination);
  };

  function redirect(rows,mode,undo) {
    if(!rows.every(row=>items.includes(row)))return;
    dialog('更改归属项目','<div id="projectChooser"></div>');
    renderChooser($('#projectChooser'),false,next=>{
      const previous=rows.map(row=>row.p);
      popup.hidden=true;
      if (previous.every(id=>id===next)) return;
      if (rows.some(row=>items.some(item=>!rows.includes(item)&&item.p===next&&
          hasPurpose(item,mode)&&sameSource(item,row)))) {
        msg('目标项目已有相同内容，未移动');
        return;
      }
      rows.forEach(row=>{ row.p=next;log(row.t,'改归属 · '+projectName(next),row); });
      recentP(next);render();
      putNotice(rows,mode,()=>{
        rows.forEach((row,i)=>{
          if(row.p===next && items.includes(row)){
            row.p=previous[i];log(row.t,'撤销改归属',row);
          }
        });
        render();
        putNotice(rows,mode,undo);
      });
    },false,rows[0].p);
  }
  window.sjCompleteReceipt=(rows,mode,undo)=>{
    const toast=$('#toast');
    if(!rows?.length || toast.hidden || toast.querySelector('[data-retry]'))return;
    const change=toast.querySelector('.doit');
    if(!change)return;
    const purpose=change.onclick;
    change.textContent='改归属';
    change.onclick=()=>{
      if(!popup.hidden || !rows.every(row=>items.includes(row)))return;
      purpose();
      const projectAction=document.createElement('button');
      projectAction.className='act';projectAction.dataset.cmd='correct';
      projectAction.textContent='更改归属项目';
      projectAction.onclick=()=>redirect(rows,mode,undo);
      popup.append(projectAction);
    };
    const see=document.createElement('button');
    see.dataset.act='view-saved';
    see.textContent='查看';
    see.onclick=()=>viewRecord(rows[0]);
    toast.append(see);
  };
};

// The management, move and task dialogs share this guard. The archived
// chooser used the first visible project even when the user had not chosen it.
window.guardProjectChoice = function (finder) {
  const field=finder.querySelector('.fsearch input');
  let chosen=null;
  function visibleRows() {
    return [...finder.querySelectorAll('.frow [data-to][data-mode="0"]')];
  }
  function ambiguous(rows) {
    const value=field.value.trim();
    if(!value)return true;
    if(rows.some(b=>norm(projectName(+b.dataset.to))===norm(value)))return false;
    return rows.length>1 || window.sjSuggestions.sharedCustomer(value);
  }
  function mark(rows,button){
    chosen=button;
    for(const b of rows)b.closest('.frow').classList.toggle('focus',b===button);
    button?.scrollIntoView({block:'nearest',behavior:'instant'});
  }
  field.addEventListener('input',()=>{
    chosen=null;field.removeAttribute('aria-invalid');
    const rows=visibleRows();
    if(ambiguous(rows))mark(rows,null);
  });
  function available(event){
    return event.target===field && !event.isComposing && event.keyCode!==229 &&
      !event.altKey && !event.metaKey && !event.shiftKey;
  }
  finder.addEventListener('keydown',e=>{
    if(!available(e))return;
    if(!['Enter','ArrowDown','ArrowUp','Tab'].includes(e.key))return;
    const rows=visibleRows();
    if(!rows.length || !ambiguous(rows))return;
    if(e.key==='Tab'&&!chosen)return;
    e.stopImmediatePropagation();e.preventDefault();
    if(e.repeat&&e.key==='Enter')return;
    if(e.key.startsWith('Arrow')){
      const step=e.key==='ArrowDown'?1:-1;
      const i=rows.indexOf(chosen);
      const next=i<0?(step===1?0:rows.length-1):(i+step+rows.length)%rows.length;
      mark(rows,rows[next]);field.removeAttribute('aria-invalid');
    } else if (!chosen || !rows.includes(chosen)) {
      field.setAttribute('aria-invalid','true');
      if(!field.value)field.placeholder='请输入名称或用方向键选择';
      const hint=finder.querySelector('.fgtitle');
      if(field.value && hint && !hint.querySelector('button'))hint.textContent='请点选项目或用方向键选择';
    } else if(e.key==='Tab'){
      field.value=projectName(+chosen.dataset.to);
      field.dispatchEvent(new Event('input'));
    } else chosen.click();
  },true);
};
