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
      msg('已归入' + projectName(next), () => {
        item.p = previous;
        log(item.t, '撤销移动 · ' + projectName(previous), item);
      });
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
