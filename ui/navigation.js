// Project navigation and search in the desktop panel.
window.mountNavigation = function () {
  const form = document.querySelector('#search');
  const clear = form.querySelector('button');
  const expand = document.createElement('button');
  expand.id = 'searchAllProjects';
  expand.type = 'button';
  expand.textContent = '搜全部项目';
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
    render();
    list.scrollTop = 0;
    open();
  }
  expand.onclick = () => { switchScope(-1); search.focus(); };
  clear.onclick = () => { search.value = ''; render(); search.focus(); };
  window.addEventListener('keydown', event => {
    if (event.isComposing || !isOpen() || quickActive || !menu.hidden || !popup.hidden || !drop.hidden) return;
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
      (popup.hidden || !popup.querySelector('#titleTask'));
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

  picker = item => {
    dialog(item ? '移动到项目' : '切换项目', '<div id="projectChooser"></div>');
    renderChooser(document.querySelector('#projectChooser'), false, next => {
      popup.hidden = true;
      if (!item) {
        switchScope(next);
        return;
      }
      const previous = item.p ?? -2;
      if (previous === next) return;
      item.p = next;
      recentP(next);
      log(item.t, '归入' + projectName(next), item);
      render();
      const move = lastMove = {item, previous, next};
      updateUndo();
      msg('已归入' + projectName(next), () => restore(move));
      move.notice = document.querySelector('#toast button');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { document.querySelector('#toast').hidden = true; }, 8000);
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
