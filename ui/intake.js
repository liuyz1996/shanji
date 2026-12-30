// A file offer is unique and short-lived. Match only the opaque identities
// the native store verified for this offer, never the basename or a file hash.
window.mountIntake = function (recordIntent) {
  const peers=new Map();
  window.sjNoteOffer=file=>{
    if(file?.ref && Array.isArray(file.related)) peers.set(file.ref,new Set(file.related));
  };
  window.sjReleaseOffer=key=>peers.delete(key);

  function sameSource(a,b,inBatch=false) {
    if(a.k!==b.k || source(a)!==source(b)) return false;
    if((a.captureNote||'')!==(b.captureNote||'')) return false;
    if(b.sourceRef) {
      // A request to keep a validated small copy is a distinct operation.
      if (!a.sourceRef || (inBatch ? !!a.upload!==!!b.upload : !!b.upload)) return false;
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
  // For a batch of new files, the host already supplied every matching
  // original token. Filter existing records once, not once per attachment.
  function candidates(values,destination,mode) {
    const keys=new Set();
    for (const row of values) {
      if (!row.sourceRef || row.upload) continue;
      keys.add(row.sourceRef);
      for (const id of peers.get(row.sourceRef)||[]) keys.add(id);
    }
    if (!keys.size) return [];
    return items.filter(row=>row.p===destination && hasPurpose(row,mode) &&
      (keys.has(row.sourceRef) || peers.get(row.sourceRef)?.size));
  }
  const commit=putMany, notice=putNotice;
  let batchInfo;
  putNotice=(rows,mode,undo,info)=>notice(rows,mode,undo,info ?? batchInfo);
  putMany=(values,mode,destination)=>{
    if(!values?.length || destination===-3 || values.some(v=>items.includes(v))){
      return commit(values,mode,destination);
    }
    window.sjStageCopies?.(values);
    const keep=[];
    const files=candidates(values,destination,mode);
    let existing;
    for(const value of values){
      const match=value.sourceRef ? files.find(v=>sameSource(v,value)) :
        items.find(v=>v.p===destination && hasPurpose(v,mode) && sameSource(v,value));
      if(match) existing=match;
      else if(!keep.some(v=>sameSource(v,value,true))) keep.push(value);
    }
    const advance=window.sjNextCustomer?.(values);
    const skipped=values.length-keep.length;
    const omissions=window.sjFileBatch.summary(values);
    if(!keep.length && existing){
      if (advance) {
        advance()(0,skipped,0,true,omissions?' · '+omissions:'');
        return;
      }
      if(quickActive) close();
      // Duplicate input does not trigger another save. Leave the previous
      // failure actionable instead of replacing its only retry command.
      if ($('#toast [data-retry]')) {
        $('#toast').hidden=false;
        return;
      }
      msg(projectName(destination)+' · 已有相同'+purposes[mode]+'，未重复收取'+
        (skipped>1?' · 跳过重复 '+skipped+' 条':'')+(omissions?' · '+omissions:''));
      const see=document.createElement('button');
      see.textContent='查看';see.dataset.act='view-saved';
      see.onclick=()=>viewRecord(existing);
      $('#toast').append(see);
      return;
    }
    const report=recordIntent(mode), first=serial;
    const previous=batchInfo, protectedView=window.sjLibrarySaving;
    batchInfo={skipped,advance,omissions};
    if (advance) window.sjLibrarySaving=true;
    try {
      const result=commit(keep,mode,destination);
      if (serial>first) report?.(first,serial);
      return result;
    } finally {
      window.sjLibrarySaving=protectedView;
      batchInfo=previous;
    }
  };

  function conflict(rows, next, mode) {
    const moving=new Set(rows);
    return rows.some(row=>items.some(item=>!moving.has(item)&&item.p===next&&
      hasPurpose(item,mode)&&sameSource(item,row)));
  }
  function setDestination(row, from, mode, next) {
    row.p=next;
    if (mode!==from) {
      asPurpose(row,mode===1?1:0);
      row.star=mode===2;
    }
    log(row.t,'改归属 · '+projectName(next),row);
  }
  function changeRoute(receipt, next, mode) {
    const {rows}=receipt;
    const before=rows.map(row=>({...row}));
    for (const row of rows) setDestination(row,receipt.mode,mode,next);
    const undo=window.sjChanges.reversal(rows,before,'撤销改归属');
    recentP(next);
    render();
    putNotice(rows,mode,()=>{
      if (!undo()) {
        queueMicrotask(()=>msg('记录已变化，保留后续修改'));
        return;
      }
      render();
      if (receipt.unchanged()) putNotice(rows,receipt.mode,receipt.undo,receipt.info);
    },{correction:true});
  }
  // In the default view the same six destinations are arranged in two rows
  // as in quick capture. Keep the complete list for searches and paging.
  function compactRoutes(form) {
    const list=form.querySelector('.fbody');
    function layout() {
      const common=!!form.querySelector('[data-cmd=all]') && !list.querySelector('.swap');
      list.classList.toggle('route-common',common);
      if (!common) return;
      const labels=window.sjSuggestions.projectLabels();
      list.querySelectorAll('.fgtitle').forEach((heading,i)=>{
        heading.title=i?'最近使用':'置顶';
        heading.setAttribute('aria-label',heading.title);
        heading.innerHTML=ic(i?'Clock3':'Pin',16);
      });
      for (const b of list.querySelectorAll('.frow [data-to]')) {
        const title=b.querySelector('span[title]');
        if (title) title.textContent=labels[Number(b.dataset.to)];
      }
    }
    new MutationObserver(layout).observe(list,{childList:true});
    layout();
  }

  function routeForm(receipt, cancel) {
    const {rows}=receipt;
    let mode=receipt.mode;
    const name=projectName(rows[0].p);
    const heading=rows.length>1?'一起更改 '+rows.length+' 条的归属':'改归属';
    const title=rows[0].original && rows[0].sourceRef ? rows[0].original : rows[0].t;
    dialog(heading,'<div id="receiptRoute"><div class="sj-excerpt"></div>'+
      '<div class="intentrow" role="group" aria-label="收取用途"></div>'+
      '<button type="button" id="confirmRoute" class="act primary" data-cmd="correct"></button>'+
      '<div class="route-status" role="status">选择其他项目后直接保存</div>'+
      '<div id="projectChooser"></div></div>');
    const form=$('#receiptRoute'), stay=$('#confirmRoute');
    const excerpt=form.querySelector('.sj-excerpt');
    excerpt.textContent=name+' · '+title.slice(0,150);
    excerpt.title=excerpt.textContent;
    popup.querySelector(':scope > .row .sp').replaceWith(excerpt);
    const current=()=>!popup.hidden && form.isConnected;
    const stop=()=>{
      if (!current()) return;
      popup.hidden=true;
      cancel();
    };
    function commit(next) {
      if (!current() || (next!==-2 && !projects[next])) return;
      if (!receipt.unchanged()) return stop();
      if (mode===receipt.mode && rows.every(row=>row.p===next)) return stop();
      if (conflict(rows,next,mode)) {
        form.querySelector('.route-status').textContent='目标项目已有相同内容，请重新选择';
        return;
      }
      popup.hidden=true;
      changeRoute(receipt,next,mode);
    }
    const actions=purposes.map((label,id)=>{
      const choice=document.createElement('button');
      choice.type='button';
      choice.dataset.purpose=id;
      choice.innerHTML=ic(['Library','Task','Star'][id],20);
      choice.append(label);
      choice.onclick=()=>selectMode(id);
      form.querySelector('.intentrow').append(choice);
      return choice;
    });
    function selectMode(id) {
      mode=id;
      actions.forEach((choice,i)=>choice.setAttribute('aria-pressed',String(i===id)));
      stay.textContent='确认 · '+name+' / '+purposes[id];
      stay.title=stay.textContent;
    }
    form.querySelector('.intentrow').onkeydown=event=>{
      if (event.isComposing || event.keyCode===229 || event.ctrlKey || event.altKey || event.metaKey) return;
      const start=actions.indexOf(event.target);
      if (start===-1) return;
      const keys={ArrowLeft:(start+2)%3,ArrowRight:(start+1)%3,Home:0,End:2};
      if (!Object.hasOwn(keys,event.key)) return;
      event.preventDefault();
      event.stopPropagation();
      const next=keys[event.key];
      selectMode(next);
      actions[next].focus({preventScroll:true});
    };
    selectMode(mode);
    stay.onclick=()=>commit(rows[0].p);
    $('#dismiss').onclick=stop;
    renderChooser($('#projectChooser'),false,commit,false,rows[0].p);
    compactRoutes(form);
    popup.scrollTop=0;
  }
  window.addEventListener('keydown',event=>{
    if (event.key!=='Escape' || popup.hidden || !$('#receiptRoute') || !menu.hidden) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (event.isComposing || event.keyCode===229 || event.repeat) return;
    if ($('#receiptRoute #projectForm')) {
      $('#receiptRoute #backPick')?.click();
      return;
    }
    $('#dismiss').click();
  },true);

  // Pause only this receipt. A retry or a newer import owns its own lifetime.
  function holdReceipt(toast,change,receipt) {
    const active=()=>toast.contains(change);
    const pause=()=>{if(active())clearTimeout(toastTimer);};
    function resume() {
      if (!active() || toast.hidden) return;
      pause();
      if (!toast.matches(':hover, :focus-within')) {
        toastTimer=setTimeout(()=>{if(active())toast.hidden=true;},6400);
      }
    }
    toast.onpointerenter=toast.onfocusin=pause;
    toast.onpointerleave=toast.onfocusout=()=>queueMicrotask(resume);
    change.onclick=()=>{
      if (!active() || toast.hidden || !popup.hidden || !receipt.unchanged())return;
      pause();
      toast.hidden=true;
      routeForm(receipt,()=>{
        if (!receipt.unchanged()) return;
        if (!active()) {
          if (!toast.querySelector('[data-retry]')) {
            putNotice(receipt.rows,receipt.mode,receipt.undo,receipt.info);
          }
          return;
        }
        toast.hidden=false;
        resume();
      });
    };
    resume();
  }
  // The toolbar is allocated by the workbench. It never floats above the
  // list, and the button owns the actual revision-specific undo command.
  const starBox=$('#starReceipt');
  let starTimer;
  function clearStar() {
    clearTimeout(starTimer);
    if (!starBox || (starBox.hidden && !starBox.childNodes.length)) return;
    starBox.onpointerenter=starBox.onpointerleave=starBox.onfocusin=starBox.onfocusout=null;
    starBox.hidden=true;
    delete starBox.dataset.recordId;
    starBox.replaceChildren();
  }
  window.sjClearStarReceipt=clearStar;
  function showStar(row,undo,receipt) {
    if (!starBox || !undo || !receipt) return;
    clearStar();
    const button=document.createElement('button');
    button.type='button';
    button.dataset.act='undo-favorite';
    button.textContent='撤销';
    button.setAttribute('aria-label',row.star?'撤销收藏':'撤销取消收藏');
    starBox.dataset.recordId=String(row.id);
    starBox.setAttribute('aria-atomic','true');
    starBox.hidden=false;
    starBox.replaceChildren(row.star?'已收藏':'已取消收藏',button);
    const active=()=>!starBox.hidden && starBox.contains(button);
    const pause=()=>clearTimeout(starTimer);
    function resume() {
      if (!active()) return;
      pause();
      if (!starBox.matches(':hover,:focus-within')) starTimer=setTimeout(clearStar,4200);
    }
    button.onclick=()=>{
      if (!active() || !popup.hidden || !drop.hidden || !menu.hidden || quickActive) return;
      const valid=window.sjPriorReceipt([row])===receipt && receipt.unchanged();
      clearStar();
      if (valid) undo();
      else msg('记录已变化，保留后续修改');
    };
    starBox.onpointerenter=starBox.onfocusin=pause;
    starBox.onpointerleave=starBox.onfocusout=()=>queueMicrotask(resume);
    resume();
  }
  window.sjCompleteReceipt=(rows,mode,undo,info={},receipt)=>{
    const toast=$('#toast');
    if (!rows?.length || toast.querySelector('[data-retry]')) return;
    if (info.starOnly) return showStar(rows[0],undo,receipt);
    if (toast.hidden) return;
    const change=toast.querySelector('.doit');
    if(!change)return;
    const revert=toast.querySelector('button:not(.doit)');
    if (revert) {
      if (info.correction) revert.textContent='撤销改动';
      const run=revert.onclick;
      revert.onclick=()=>{
        if (toast.hidden || !toast.contains(revert) || !popup.hidden || quickActive) return;
        if (!receipt.unchanged()) return msg('记录已变化，保留后续修改');
        run();
      };
    }
    if (info.skipped) {
      const label=toast.firstChild;
      label.textContent=projectName(rows[0].p)+' · 已收 '+rows.length+' 条'+purposes[mode]+
        ' · 跳过重复 '+info.skipped+' 条';
    }
    change.textContent='改归属';
    change.dataset.act='reroute';
    holdReceipt(toast,change,receipt);
    const see=document.createElement('button');
    see.dataset.act='view-saved';
    see.textContent='查看';
    see.onclick=()=>viewRecord(rows[0]);
    toast.append(see);
  };
};

// The management, move and task dialogs share this guard. The archived
// chooser used the first visible project even when the user had not chosen it.
window.guardProjectChoice = function (finder,choose,createTyped) {
  const field=finder.querySelector('.fsearch input');
  const body=finder.querySelector('.fbody');
  const state=finder.routeState;
  state.createTyped=createTyped;
  field.maxLength=180;
  window.sjSuggestions.retainImeTarget(field,body,'button[data-to]',v=>{ state.composing=v; });
  // Size once per opening, never from the changing number of search hits.
  finder.parentElement.closest('#popup')?.style.setProperty('--route-height',
    Math.min(460,276+Math.max(1,projects.length)*40)+'px');
  let chosen=null;
  function visibleRows() {
    return [...body.querySelectorAll('.frow [data-to][data-mode="0"]')];
  }
  function mark(rows,button){
    chosen=button;
    window.sjSuggestions.markCandidate(field,body,rows,button);
  }
  function reset() {
    field.removeAttribute('aria-invalid');
    const rows=visibleRows();
    for(const b of rows)b.setAttribute('aria-label',projectName(+b.dataset.to));
    const result=state.result;
    const exact=rows.find(b=>Number(b.dataset.to)===result?.exact);
    const single=result?.ids.length===1 && !result.conflict;
    const implicit=field.value.trim() && (single || result?.fuzzy);
    mark(rows,state.composing?null:exact || (implicit ? rows[0] : null));
  }
  field.addEventListener('input',reset);
  finder.addEventListener('click',e=>{
    if(e.target.closest('[data-pin],[data-swap],[data-cmd]') && finder.isConnected) reset();
  });
  function moveResult(rows,direction) {
    const index=rows.indexOf(chosen);
    const start=direction===1?0:rows.length-1;
    const next=index<0?start:(index+direction+rows.length)%rows.length;
    mark(rows,rows[next]);
    field.removeAttribute('aria-invalid');
  }
  function confirm(rows){
    if (field.value.trim() && (!rows.length || state.result?.fuzzy)) return createTyped(0);
    if (chosen && rows.includes(chosen)) return chosen.click();
    field.setAttribute('aria-invalid','true');
    if(!field.value)field.placeholder='请输入名称或用方向键选择';
    const hint=finder.querySelector('.fgtitle');
    if(field.value && hint && !hint.querySelector('button'))hint.textContent='请点选项目或用方向键选择';
  }
  function intercept(e){
    if(state.composing || e.isComposing || e.keyCode===229){
      e.stopImmediatePropagation();
      return true;
    }
    if(e.altKey && !e.ctrlKey && !e.metaKey && /^[123]$/.test(e.key)){
      e.preventDefault();e.stopImmediatePropagation();
      const id=activeProjects[Number(e.key)-1];
      if(!e.repeat && id!=null && state.conflict<0)choose(id,0);
      return true;
    }
    if(!['Enter','ArrowDown','ArrowUp','Tab'].includes(e.key))return true;
    if(e.altKey || e.metaKey || e.shiftKey || (e.ctrlKey && e.key!=='Enter')){
      if(e.key!=='Tab')e.stopImmediatePropagation();
      return true;
    }
    return false;
  }
  field.addEventListener('keydown',e=>{
    if(intercept(e))return;
    const rows=visibleRows();
    const complete=chosen || (rows.length===1 && !body.querySelector('.pager') && rows[0]);
    if(e.key==='Tab' && (!complete || !field.value.trim() || field.value===projectName(+complete.dataset.to)))return;
    e.stopImmediatePropagation();e.preventDefault();
    if(e.key.startsWith('Arrow')){
      if(rows.length)moveResult(rows,e.key==='ArrowDown'?1:-1);
    } else if(!e.repeat && e.key==='Tab'){
      field.value=projectName(+complete.dataset.to);
      field.dispatchEvent(new Event('input'));
    } else if(!e.repeat && !body.querySelector('.swap'))confirm(rows);
  },true);
  reset();
};
