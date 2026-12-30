// Project navigation and search in the desktop panel.
window.mountNavigation = function (browse) {
  guardPopupFocus();
  const form = document.querySelector('#search');
  const clear = form.querySelector('button');
  const expand = document.createElement('button');
  expand.id = 'searchAllProjects';
  expand.type = 'button';
  expand.textContent = '搜全部项目';
  expand.setAttribute('aria-label',expand.textContent);
  clear.before(expand);

  function updateScope() {
    const all = project === -1;
    const currentName = all ? '全部项目' : projectName(project);
    const projectButton = document.querySelector('#pickP');
    projectButton.title = '切换项目 · ' + currentName;
    projectButton.setAttribute('aria-label', projectButton.title);
    search.placeholder = all ? '搜索全部项目' : '搜索当前项目';
    search.setAttribute('aria-label', all ? search.placeholder : '搜索项目「' + currentName + '」');
    expand.hidden = all;
  }
  const drawBar = barUI;
  barUI = () => { drawBar(); updateScope(); };
  updateScope();

  function switchScope(next) {
    if (form.hidden) {
      selectP(next);
      return;
    }
    // A search stays active, including its source filter, while changing projects.
    project = next;
    recentP(next);
    // The manager restores an existing reading position for the same query.
    render();
    open();
  }
  // Opening an empty search field changes focus, not the collection.
  document.querySelector('#find').onclick = () => {
    form.hidden = !form.hidden;
    if (search.value) {
      search.value = '';
      render({filterOnly:true});
    } else if (!form.hidden) {
      updateScope();
    }
    if (!form.hidden) search.focus();
  };
  expand.onclick = () => { browse(() => switchScope(-1)); search.focus(); };
  clear.onclick = () => { search.value = ''; render({filterOnly:true}); search.focus(); };

  // Protect an editor even on a wide panel where the underlying header and
  // list are still clickable. Window, log and exit commands remain available.
  const editing = '#titleTask, #edit, #projectForm, #localNote, #receiptRoute';
  const replacesDraft = '#quickTarget, #pickP, #list, #inboxEntry, #menuInbox, #notes, #help, #libraryRail, #sjCollect, #sjSwitch';
  let hintTimer;
  function guardDraft(event) {
    if (popup.hidden || popup.contains(event.target)) {
      return;
    }
    // An already visible undo could remove the very record being edited.
    // Retry belongs to storage and must remain available while a dialog is up.
    if (event.target.closest?.('#toast button:not([data-retry]), #starReceipt button')) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (!event.target.closest?.(replacesDraft)) {
      return;
    }
    const field = popup.querySelector(editing);
    if (field?.matches('#edit:read-only') && !window.sjDirtyEditor?.()) return;
    if (!field) {
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    menu.hidden = true;
    const hint = popup.querySelector('.sj-edit-hint') || document.createElement('span');
    hint.className = 'sj-edit-hint';
    hint.setAttribute('role', 'status');
    hint.textContent = '请先保存或关闭当前编辑';
    popup.querySelector('#dismiss').before(hint);
    (field.querySelector('input') || field).focus({preventScroll:true});
    clearTimeout(hintTimer);
    hintTimer = setTimeout(() => hint.remove(), 2400);
  }
  for (const type of ['click','contextmenu']) {
    window.addEventListener(type, guardDraft, true);
  }

  // The original non-input branch assumes all three numbered slots exist.
  // Never let an absent destination clear a draft or persist an invalid view.
  let shortcutTimer;
  window.addEventListener('keydown', event => {
    if (!event.altKey || !popup.hidden) return;
    const digit=/^Digit[123]$/.test(event.code) ? event.code.slice(-1) : event.key;
    if (!/^[123]$/.test(digit)) return;
    if (!drop.hidden && drop.classList.contains('folder-mode')) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (drop.hidden && event.target.matches?.('input,textarea,select')) return;
    if (event.isComposing || event.keyCode === 229 || event.ctrlKey || event.metaKey || event.repeat) {
      event.stopImmediatePropagation();
      return;
    }
    const slot = Number(digit) - 1;
    const destination = activeProjects[slot];
    if (Number.isInteger(destination) && destination >= 0 && destination < projects.length) {
      if (!drop.hidden) {
        event.preventDefault();
        event.stopImmediatePropagation();
        window.sjPicker.commitSlot(destination,event);
      }
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    const hint = shelf.querySelector('.sj-slot-hint') || document.createElement('div');
    hint.className = 'sj-slot-hint';
    hint.setAttribute('role','status');
    hint.textContent = '第 ' + (slot + 1) + ' 个位置还没有项目';
    shelf.append(hint);
    clearTimeout(shortcutTimer);
    shortcutTimer = setTimeout(() => hint.remove(), 2000);
  }, true);
  window.addEventListener('keydown', event => {
    if (event.isComposing || !isOpen() || quickActive || !menu.hidden || !popup.hidden || !drop.hidden) return;
    if (event.key==='Escape' && window.sjClosePreview?.()) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (event.ctrlKey && !event.altKey && event.key.toLowerCase() === 'f') {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (form.hidden) document.querySelector('#find').click();
      search.focus();
      search.select();
    } else if (event.key === 'Escape' && !form.hidden) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (search.value) clear.click();
      else document.querySelector('#find').click();
    }
  }, true);

  // The short notification should not be the only way to undo a move.
  // Keep just the most recent project change, not a snapshot of the card.
  const undoMove = document.createElement('button');
  undoMove.id = 'undoMove';
  undoMove.innerHTML = ic('Undo2') + '撤销上次移动';
  undoMove.hidden = true;
  document.querySelector('#notes, #help').before(undoMove);
  let lastMove = null;
  function available(move) {
    // The task editor holds its own copy of the project. Do not undo under
    // that form: saving it would silently restore the old destination.
    return move && move === lastMove && items.includes(move.item) && move.item.p === move.next &&
      (popup.hidden || !popup.querySelector('#titleTask,#recordFields'));
  }
  function updateUndo() {
    undoMove.hidden = !available(lastMove);
    undoMove.title = undoMove.hidden ? '' : '移回「' + projectName(lastMove.previous) + '」';
    if (lastMove?.notice?.isConnected) lastMove.notice.hidden = undoMove.hidden;
  }
  new MutationObserver(updateUndo).observe(menu, {attributeFilter:['hidden']});
  new MutationObserver(updateUndo).observe(popup, {attributeFilter:['hidden'], childList:true});
  function restore(move) {
    if (!available(move)) return false;
    move.item.p = move.previous;
    log(move.item.t, '撤销移动 · ' + projectName(move.previous), move.item);
    lastMove = null;
    updateUndo();
    return true;
  }
  undoMove.onclick = () => {
    menu.hidden = true;
    const move = lastMove;
    if (!restore(move)) return;
    render();
    msg('已移回' + projectName(move.previous));
  };

  function moveItem(item, next) {
      if (!items.includes(item) || (next !== -2 && !projects[next])) return;
      const previous = item.p ?? -2;
      if (previous === next) return;
      item.p = next;
      recentP(next);
      log(item.t, '归入' + projectName(next), item);
      render();
      const move = lastMove = {item, previous, next};
      updateUndo();
      msg('已归入' + projectName(next), () => restore(move));
      move.notice = document.querySelector('#toast button:not([data-retry])');
      if (!move.notice) return;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { document.querySelector('#toast').hidden = true; }, 8000);
  }
  window.sjMoveRecord = moveItem;
  picker = item => {
    const previousCount = projects.length;
    dialog(item ? '移动到项目' : '切换项目', '<div id="projectChooser"></div>');
    renderChooser(document.querySelector('#projectChooser'), false, next => {
      popup.hidden = true;
      if (item) moveItem(item, next);
      else if (projects.length !== previousCount) switchScope(next);
      else browse(() => switchScope(next));
    }, !item, item ? item.p : project);
  };

  const style = document.createElement('style');
  style.textContent = `
    #shelf #search #searchAllProjects {
      width:auto;flex:none;padding:0 6px;font-size:12px;white-space:nowrap;color:#2367bd;
    }
    #drop .finder .frow button[data-mode], #popup .finder .frow button[data-mode] {
      height:auto;min-height:34px;align-self:stretch;
    }
    .finder .frow button[data-mode="0"] span {
      white-space:normal;overflow-wrap:anywhere;text-align:left;line-height:1.35;
      padding-block:3px;
    }
    .finder .frow .dot { flex-shrink:0; }
    #drop .finder .fpin, #popup .finder .fpin {width:26px;min-height:32px}
  `;
  document.head.append(style);
};

// Leave save retry and quit confirmation reachable. Only wrap at the ends so
// input-specific Tab completion, native controls and editor guards run first.
function guardPopupFocus() {
  let opener;
  const original=dialog;
  dialog=(title,body)=>{
    if(popup.hidden)opener=document.activeElement;
    original(title,body);
  };
  const visible=node=>node.getClientRects().length && getComputedStyle(node).visibility==='visible';
  const available=()=>!popup.hidden && menu.hidden && visible(popup);
  const controls=()=>{
    const scope=popup.querySelector('#taskChooser') || popup;
    const focusable='input,button,textarea,select,a[href],[tabindex],[contenteditable=true]';
    return [...scope.querySelectorAll(focusable),...document.querySelectorAll('#toast [data-retry]')]
      .filter(node=>node.tabIndex>=0 && !node.disabled && !node.closest('[inert]') && visible(node));
  };
  document.querySelector('#quick').addEventListener('submit',event=>{
    if(popup.hidden)return;
    event.preventDefault();
    event.stopImmediatePropagation();
  },true);
  document.addEventListener('keydown',event=>{
    if(event.key!=='Tab' || event.defaultPrevented || event.isComposing || !available())return;
    const list=controls(), index=list.indexOf(document.activeElement);
    if(!list.length)return;
    event.preventDefault();
    const step=event.shiftKey ? -1 : 1;
    const next=index<0 ? (event.shiftKey ? list.length-1 : 0) : (index+step+list.length)%list.length;
    list[next].focus();
  });
  window.addEventListener('keydown',event=>{
    if(event.key!=='Escape' || event.isComposing || event.keyCode===229 || !available())return;
    const back=popup.querySelector('#taskChooser #backTask');
    if(!back)return;
    event.stopImmediatePropagation();
    event.preventDefault();
    if(!event.repeat)back.click();
  },true);
  new MutationObserver(()=>{
    if(!popup.hidden){
      if(available() && !popup.contains(document.activeElement))controls()[0]?.focus({preventScroll:true});
      return;
    }
    const target=opener;
    opener=null;
    if(!drop.hidden || !menu.hidden || quickActive || !isOpen())return;
    if(document.activeElement!==document.body && !popup.contains(document.activeElement))return;
    if(target?.isConnected && target!==document.body && visible(target))target.focus({preventScroll:true});
    else document.querySelector('#pickP').focus({preventScroll:true});
  }).observe(popup,{attributeFilter:['hidden']});
}
