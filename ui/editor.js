// A single unsaved draft covers content, filing, favorite status and timing.
// Reuse the native file actions, image zoom and original task date control.
window.sjEditor = (() => {
  function make(tag, id, text = '') {
    const node = document.createElement(tag);
    if (id) node.id = id;
    node.textContent = text;
    return node;
  }
  function button(id, text) {
    const node = make('button', id, text);
    node.type = 'button';
    return node;
  }
  function hidden(id, value) {
    const input = make('input', id);
    input.type = 'hidden';
    input.value = value;
    return input;
  }
  function statusFields(item) {
    const fields = make('div');
    fields.className = 'opts';
    fields.innerHTML = '<label>处理状态<select id="ew"></select></label>' +
      '<label>优先级<select id="ei"></select></label>' +
      '<label>截止时间<input id="ed" placeholder="可不填"></label>';
    const status = fields.querySelector('#ew'), priority = fields.querySelector('#ei');
    for (const label of ['今天','稍后','已完成']) status.add(new Option(label,label));
    for (const label of ['普通','重要']) priority.add(new Option(label,label));
    status.value = groupName(item);
    priority.value = item.priority || '普通';
    fields.querySelector('#ed').value = item.due || '';
    return fields;
  }

  function addRoute(root, item, file) {
    const field = hidden('ep', item.p ?? -2);
    const pick = button(file ? 'moveAttachment' : 'epPick','');
    pick.className = 'record-project';
    bindRoute(field,pick);
    root.append(field,pick);
    return pick;
  }
  const DRAFT='new:';
  function commitRoute() {
    const field=popup.querySelector('#ep');
    if (!field.value.startsWith(DRAFT)) return true;
    const id=window.sjSuggestions.ensureProject(field.value.slice(DRAFT.length));
    if (id<0) {
      const pick=popup.querySelector('#epPick,#moveAttachment');
      pick.title='项目名称有冲突，请重新选择';
      pick.textContent=pick.title;
      pick.focus();
      return false;
    }
    field.value=id;
    return true;
  }
  function bindRoute(field,pick) {
    function show() {
      const name = field.value.startsWith(DRAFT)
        ? '保存时新建 · '+field.value.slice(DRAFT.length) : projectName(Number(field.value));
      const projectId=Number(field.value);
      if (window.sjFolderStars?.has(projectId)) pick.replaceChildren(window.sjFolderStars.icon(projectId));
      else pick.innerHTML = ic('Folder',17);
      pick.append(make('span','',name));
      pick.insertAdjacentHTML('beforeend',ic('ChevronDown',15));
      pick.title = '归属项目 · ' + name;
      pick.setAttribute('aria-label',pick.title);
    }
    pick.onclick = () => {
      if (popup.querySelector('#taskChooser')) return;
      const chooser = make('div','taskChooser');
      chooser.innerHTML = '<div class="row"><strong>归属项目</strong><span class="sp"></span>' +
        '<button id="backTask" class="act" type="button">返回</button></div><div id="taskFind"></div>';
      const scroll = popup.scrollTop;
      popup.append(chooser);
      popup.scrollTop = 0;
      function done() {
        chooser.remove();
        popup.scrollTop = scroll;
        pick.focus({preventScroll:true});
      }
      chooser.querySelector('#backTask').onclick = done;
      const root=chooser.querySelector('#taskFind');
      function choose(id) {
        field.value=id;
        show();
        done();
      }
      root.proposeProject=title=>choose(DRAFT+title);
      renderChooser(root,false,choose,false,Number(field.value));
    };
    show();
  }
  function addStar(item, root) {
    const value=hidden('recordFavorite',Number(!!item.star));
    const star=button('recordStar','');
    star.innerHTML=ic('Star',19);
    const paint=()=>{
      star.setAttribute('aria-pressed',String(value.value==='1'));
      star.title=value.value==='1'?'取消收藏':'加入收藏';
      star.setAttribute('aria-label',star.title);
      for (const mark of popup.querySelectorAll('.attachmentIcon, .sj-detail-picture')) {
        window.sjArtwork?.saved(mark,value.value==='1',true);
      }
    };
    star.onclick=()=>{value.value=value.value==='1'?'0':'1';paint();};
    paint();
    root.append(value);
    popup.querySelector('#dismiss').before(star);
  }

  // For attachments retain separate, local drafts for the name and the
  // task title even while toggling purpose several times before Save.
  function addPurpose(form) {
    const {item,root,title,save,fields,pick,file}=form;
    const kind=hidden('recordMode',Number(!!item.todo));
    const choices=make('div');
    choices.className='record-purpose';
    choices.setAttribute('role','group');
    choices.setAttribute('aria-label','用途');
    const data=button('','资料'), task=button('','待办');
    data.dataset.purpose='0';
    task.dataset.purpose='1';
    choices.append(data,task);
    pick.after(kind,choices);
    let current=!!item.todo;
    const titles=[item.todo ? item.original || item.t : item.t,
      item.todo ? item.t : item.savedTitle || item.task || (item.k==='file'?'处理 '+item.t:item.t)];
    function switchMode(next) {
      if (current!==next && !window.sjChanges.editable(item)) {
        titles[Number(current)]=title.value;
        title.value=titles[Number(next)];
      }
      current=next;
      const heading=popup.querySelector(':scope > .row strong');
      if (heading?.lastChild?.nodeType===3) heading.lastChild.textContent=next?'任务详情':'资料详情';
      kind.value=Number(next);
      task.setAttribute('aria-pressed',String(next));
      data.setAttribute('aria-pressed',String(!next));
      title.id=next?'titleTask':'edit';
      title.readOnly=file && !next;
      title.setAttribute('aria-label',next?'任务标题':file?'原件名称':'资料内容');
      title.placeholder=next?'准备做什么？':'输入内容';
      title.removeAttribute('aria-invalid');
      fields.hidden=!next;
      root.querySelector('.sj-dates').hidden=!next;
      save.id=next?'saveT':'update';
      save.textContent=next?'保存任务':'保存';
      if (file) {
        pick.id=next?'epPick':'moveAttachment';
        task.id=next?'':'taskAttachment';
        data.tabIndex=next?0:-1;
      }
    }
    data.onclick=()=>switchMode(false);
    task.onclick=()=>{
      switchMode(true);
      if (file) title.focus();
    };
    switchMode(current);
    form.titles=titles;
  }

  function describeSource(item) {
    const hint=popup.querySelector(':scope > .sub');
    if (hint) {
      const caption = [item.src,item.sub].filter(Boolean);
      if (item.sub && (item.sub===item.src || item.sub.startsWith(item.src+' · '))) caption.shift();
      hint.textContent=[...caption,item.time].filter(Boolean).join('　');
    }
    const sourceBox=popup.querySelector('.srcbox');
    if (sourceBox && item.sub?.startsWith(item.src+' · ') && sourceBox.firstChild?.nodeType===3) {
      sourceBox.firstChild.textContent=item.sub+'　'+item.time;
    }
  }
  function prepare(item,task) {
    const file=item.k==='file'||item.k==='img';
    const root=make('div','recordFields');
    const head=popup.querySelector(':scope > .row');
    describeSource(item);
    const actions=popup.querySelector('#saveT,#copy').closest('.row');
    const title=popup.querySelector('#titleTask,#edit')||make('textarea','edit');
    if (!task && file) {
      popup.querySelector(':scope > p')?.remove();
      title.value=item.t;
    }
    const save=popup.querySelector('#update,#saveT')||button('update','保存');
    save.classList.add('act','primary');
    actions.classList.add('record-actions');
    actions.prepend(save);
    const copy=actions.querySelector('#copy'), write=actions.querySelector('#write');
    for (const [control,label] of [[copy,'复制'],[write,'随手写']]) {
      if (!control) continue;
      control.title=control.textContent;
      control.setAttribute('aria-label',control.title);
      control.dataset.compact=label;
    }
    const fields=task ? popup.querySelector('.opts') : statusFields(item);
    if (task) {
      fields.querySelector('#ep').closest('label').remove();
      // Preserve keyboard order from status to due, priority and shortcuts.
    }
    fields.classList.add('record-timing');
    const dates=popup.querySelector('.sj-dates');
    const memo=make('textarea','memo');
    memo.rows=2;
    memo.value=item.memo || '';
    memo.placeholder=item.sourceRef?'补充备注，不改动关联原件':'添加备注（可选）';
    memo.setAttribute('aria-label','备注');
    root.append(title);
    const pick=addRoute(root,item,file);
    root.append(fields);
    actions.before(root);
    if (dates) root.append(dates);
    else window.sjAttachDates(fields.querySelector('#ed'));
    root.append(memo);
    addStar(item,root);
    const form={root,title,item,fields,file,save,memo,pick};
    addPurpose(form);
    head.classList.add('record-heading');
    if (file && !task) pick.focus({preventScroll:true});
    else if (task) title.focus({preventScroll:true});
    popup.scrollTop=0;
    return form;
  }

  function setTiming(row,root) {
    const when=root.querySelector('#ew').value;
    row.done=when==='已完成';
    row.later=when==='稍后'||(row.done&&!!row.later);
    row.priority=root.querySelector('#ei').value;
    row.due=root.querySelector('#ed').value.trim();
  }

  function switchKind(row,next,name,titles) {
    if (row.k==='link') {
      if (next) row.t=titles[0].trim() || row.t;
      else row.original=name;
    }
    if (row.todo && !window.sjChanges.editable(row)) row.t=titles[1].trim() || row.t;
    asPurpose(row,next);
  }
  function readChanges(form) {
    const {root,item,title,memo,titles}=form;
    const next=Number(root.querySelector('#recordMode').value);
    const name=title.value.trim(), row={...item};
    window.sjChanges.retireLegacyTitle(row);
    if ((item.k==='text'||item.k==='link') && name!==item.t) {
      row.originalText ??=(item.todo && item.original)||item.t;
    }
    if (next!==Number(!!item.todo)) switchKind(row,next,name,titles);
    row.t=name;
    // A link task may have a separate title. Only classify the actual body.
    if (!next && (item.k==='link' || window.sjChanges.editable(item))) {
      row.k=window.sjChanges.textKind(name);
    }
    if (name!==item.t && item.verb) row.verb='';
    row.p=Number(root.querySelector('#ep').value);
    const starred=root.querySelector('#recordFavorite').value==='1';
    if (starred || item.star) row.star=starred;
    if (memo.value || item.memo) row.memo=memo.value;
    if (next) setTiming(row,root);
    return row;
  }

  function saveRecord(form) {
    const {item}=form;
    if (!items.includes(item)) return;
    const before={...item}, after=readChanges(form);
    if (after.p!==-2 && !projects[after.p]) return;
    for (const key of Object.keys(item)) if (!Object.hasOwn(after,key)) delete item[key];
    Object.assign(item,after);
    const moved=before.p!==item.p, converted=!!before.todo!==!!item.todo;
    const label=converted?'已保存并转为'+role(item):item.todo?'更新待办':'保存修改';
    popup.hidden=true;
    log(item.t,label,item);
    if (moved) recentP(item.p);
    // Keep another project's interrupted draft and the current reading
    // position intact. Only explicit route/mode changes need a new view.
    if (!q.value.trim() && $('#search').hidden && (moved || converted)) {
      if (moved && project!==-1) selectP(item.p);
      go(item.todo?1:0);
      reveal(item);
    } else render();
    if (!!before.star!==!!item.star) window.sjFavoriteAction?.(item);
    window.sjChanges.notify(item,before,'edit',moved?label+' · '+projectName(item.p):label);
  }

  function removeAction(item,remove) {
    if (!remove) return;
    remove.onclick=()=>{
      const index=items.indexOf(item);
      if (index<0) return;
      popup.hidden=true;
      items.splice(index,1);
      const kind=item.todo?'待办':'资料';
      log(item.t,'移除'+kind,item);
      render();
      msg('已移除'+kind,()=>{
        if (items.some(row=>row.id===item.id)) return;
        items.splice(index,0,item);
        log(item.t,'撤销移除',item);
      });
    };
  }

  function mount(item, task) {
    const toast=document.querySelector('#toast');
    if (!toast.querySelector('button')) toast.hidden=true;
    const form=prepare(item,task);
    form.save.onclick=()=>saveRecord(form);
    removeAction(item,popup.querySelector('#remove,#delT'));
    return form;
  }
  return {mount,bindRoute,commitRoute};
})();
