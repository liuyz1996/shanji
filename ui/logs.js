// Lazy, read-only log viewer. The native side only accepts recognized log sessions.
window.mountLogs = function (controls) {
  const names = {
    DEBUG:'调试', INFO:'信息', WARNING:'警告', ERROR:'错误', CRITICAL:'严重'
  };
  let current = null, serial = 0;

  function collapseEntry(restoreFocus = false) {
    const v = current;
    if (!v?.expanded) return;
    const {row, scroll} = v.expanded;
    v.expanded = null;
    row.open = false;
    v.list.scrollTop = scroll;
    if (restoreFocus) row.querySelector('summary').focus({preventScroll:true});
  }

  function rowView(row) {
    const details = document.createElement('details');
    details.className = 'logEntry';
    const summary = document.createElement('summary');
    const level = document.createElement('span');
    level.className = 'logLevel ' + row.level;
    level.textContent = names[row.level] || '信息';
    const title = document.createElement('span');
    title.className = 'logTitle';
    title.textContent = row.title || row.text;
    const time = document.createElement('time');
    time.textContent = row.time;
    summary.append(level, title, time);
    summary.insertAdjacentHTML('beforeend', ic('Forward', 13));
    summary.onclick = event => {
      event.preventDefault();
      if (details.open) { collapseEntry(true); return; }
      const v = current;
      const scroll = v.list.scrollTop;
      if (v.expanded) v.expanded.row.open = false;
      v.expanded = {row:details, scroll};
      details.open = true;
      // Reveal the beginning of a long entry, or just enough of a short one.
      const box = details.getBoundingClientRect(), list = v.list.getBoundingClientRect();
      if (box.top < list.top) {
        v.list.scrollTop += box.top - list.top;
      } else if (box.bottom > list.bottom) {
        v.list.scrollTop += Math.min(box.top - list.top, box.bottom - list.bottom);
      }
    };
    const text = document.createElement('pre');
    // File contents must never be interpreted as HTML or as controls.
    text.textContent = row.text;
    text.tabIndex = 0;
    const actions = document.createElement('div');
    actions.className = 'entryActions';
    const related = row.text.match(/\bop=([a-z]+-[0-9]+)\b/);
    if (related) {
      const follow = document.createElement('button');
      follow.textContent = '查看同次操作';
      follow.title = related[0];
      follow.onclick = () => {
        current.search.value = related[0];
        current.root.querySelector('[data-level="all"]').click();
        current.search.focus();
      };
      actions.append(follow);
    }
    const copy = document.createElement('button');
    copy.textContent = '复制此条';
    copy.onclick = () => {
      // Select the plain text only. Do not read the user's clipboard.
      const selection = window.getSelection();
      selection.selectAllChildren(text);
      if (document.execCommand('copy')) {
        selection.removeAllRanges();
        copy.textContent = '已复制';
        setTimeout(() => { copy.textContent = '复制此条'; }, 1400);
      } else {
        current.status.textContent = '已选中原文，请按 Ctrl+C 复制';
      }
    };
    actions.append(copy);
    details.append(summary, actions, text);
    return details;
  }

  function lengthLabel(bytes) {
    if (bytes < 1024) return bytes + ' B';
    return bytes < 1048576 ? Math.ceil(bytes / 1024) + ' KB' : (bytes / 1048576).toFixed(1) + ' MB';
  }

  function closeView() {
    if (!current) return;
    const previous = current.root.isConnected && current.previous;
    clearTimeout(current.timer);
    current.root.remove();
    current.detail.remove();
    popup.removeAttribute('role');
    popup.removeAttribute('aria-modal');
    popup.removeAttribute('aria-label');
    shelf.inert = !isOpen();
    current = null;
    if (previous && isOpen() && !quickActive) {
      popup.replaceChildren(...previous.nodes);
      popup.hidden = false;
      popup.scrollTop = previous.scroll;
      previous.focus?.focus({preventScroll:true});
    } else if (popup.hidden && isOpen() && !quickActive) {
      $('#pin').focus({preventScroll:true});
    }
  }
  new MutationObserver(() => {
    if (current && (popup.hidden || !current.root.isConnected)) closeView();
  }).observe(popup, {attributeFilter:['hidden'], childList:true});

  // The reference page collects copies and drops as cards. Reading diagnostics
  // must not cause a new card, an attachment upload, or more clipboard events.
  for (const type of ['copy', 'paste', 'dragenter', 'dragover', 'drop']) {
    window.addEventListener(type, event => {
      if (!current || popup.hidden || !current.root.isConnected) return;
      event.stopImmediatePropagation();
      const textPaste = type === 'paste' && event.target === current.search && !event.clipboardData?.files.length;
      if (type !== 'copy' && !textPaste) event.preventDefault();
    }, true);
  }

  window.addEventListener('keydown', e => {
    if (!current || popup.hidden || e.isComposing || quickActive) return;
    const search = current.search;
    if (e.ctrlKey && e.key.toLowerCase() === 'f') {
      e.preventDefault();
      e.stopImmediatePropagation();
      collapseEntry();
      search.focus();
      search.select();
    } else if (e.key === 'Escape' && current.expanded) {
      e.preventDefault();
      e.stopImmediatePropagation();
      collapseEntry(true);
    } else if (e.key === 'Escape' && search.value) {
      e.preventDefault();
      e.stopImmediatePropagation();
      search.value = '';
      search.focus();
      load();
    }
  }, true);

  function load(refresh = false, next = false) {
    const v = current;
    if (!v || popup.hidden) return;
    if (!next) collapseEntry();
    clearTimeout(v.timer);
    v.request = ++serial;
    v.next = next;
    v.list.setAttribute('aria-busy','true');
    v.more.disabled = true;
    controls.requestLogs(v.request, v.session.value, v.level, v.search.value,
                         next ? v.count : 0, refresh);
  }

  controls.logResult.connect((request, data) => {
    const v = current;
    if (!v || request !== v.request || popup.hidden || !v.root.isConnected) return;
    const result = JSON.parse(data);
    v.list.setAttribute('aria-busy','false');
    if (result.sessions) {
      const choices = result.sessions.map(s => {
        const title = (s.current ? '本次运行 · ' : '') + s.stamp;
        return new Option(title, s.id);
      });
      v.session.replaceChildren(...choices);
      v.sessions = result.sessions;
      if (!choices.length) v.session.append(new Option('暂无运行日志', ''));
      v.session.value = result.session;
      v.session.disabled = choices.length < 2;
    }
    const session = v.sessions.find(s => s.id === v.session.value);
    v.size.textContent = session ? lengthLabel(session.size) : '';
    v.file.disabled = !session;
    v.clean.disabled = !v.sessions.some(s => !s.current);
    if (!v.next || result.error) {
      v.list.replaceChildren();
      v.list.scrollTop = 0;
      v.count = 0;
    }
    v.more.remove();
    v.hint.hidden = !result.truncated;
    for (const row of result.rows || []) v.list.append(rowView(row));
    v.count += result.rows?.length || 0;
    if (!v.count) {
      const empty = document.createElement('div');
      empty.className = 'logsEmpty';
      empty.textContent = result.error ? '日志不可用，请刷新后重试' :
        !session ? '暂无可查看的日志' : v.search.value.trim() ? '没有匹配的记录' :
        v.level === 'error' ? '没有错误记录' : v.level === 'warning' ? '没有警告记录' : '暂无记录';
      v.list.append(empty);
    }
    if (result.more) { v.more.disabled = false; v.list.append(v.more); }
  });
  function syncDetail(enabled) {
    if (!current) return;
    current.detail.setAttribute('aria-checked', String(enabled));
    current.detail.disabled = false;
    current.detail.removeAttribute('aria-busy');
  }
  controls.detailChanged.connect(enabled => {
    syncDetail(enabled);
    if (current?.sessions.find(s => s.id === current.session.value)?.current) load(true);
  });
  controls.notice.connect(text => {
    if (!current) return;
    current.status.textContent = text;
    load(true);
  });

  function showLogs() {
    closeView();
    // A wide panel can expose the menu beside a task or project editor.
    // Retain its actual DOM nodes so unsaved fields and save handlers survive.
    const previous = popup.hidden ? null : {
      nodes:[...popup.childNodes], scroll:popup.scrollTop,
      focus:popup.querySelector('#titleTask,#edit,#projectName,#localNote')
    };
    dialog('日志管理', `
      <section id="logManager">
        <button id="backToLogs">${ic('Forward',14)}返回列表</button>
        <div class="logRun">
          <select id="logSession" aria-label="选择运行时间"><option value="">读取中…</option></select>
          <span id="logSize"></span>
          <button id="refreshLogs" aria-label="刷新日志" title="刷新日志">${ic('Refresh',16)}</button>
        </div>
        <div class="logSearchBox">${ic('Search',15)}
          <input id="logSearch" type="search" placeholder="搜索事件、函数或操作编号" aria-label="搜索日志" maxlength="120" autocomplete="off">
        </div>
        <div class="logLevels" role="group" aria-label="日志级别">
          <button data-level="all" aria-pressed="true">全部</button>
          <button data-level="warning" aria-pressed="false">警告</button>
          <button data-level="error" aria-pressed="false">错误</button>
        </div>
        <div id="logRows" tabindex="0" aria-label="日志记录"></div>
        <div id="logHint" hidden>仅显示部分内容，可打开原文件查看</div>
        <div id="logStatus" role="status"></div>
        <div class="logTools">
          <button id="openLogFile">查看原文件</button>
          <button id="openLogFolder">打开目录</button>
          <button id="cleanOldLogs" title="仅清理 30 天前的历史日志">清理旧日志</button>
        </div>
      </section>`);
    $('#dismiss').insertAdjacentHTML('beforebegin',
      '<button id="logDetail" role="switch" disabled aria-busy="true" aria-checked="false" ' +
      'title="仅影响本次运行，重启后恢复默认设置">详细记录<span></span></button>');
    shelf.inert = true;
    popup.setAttribute('role', 'dialog');
    popup.setAttribute('aria-label', '日志管理');
    popup.setAttribute('aria-modal', 'true');
    const v = current = {
      root:$('#logManager'), session:$('#logSession'), size:$('#logSize'), list:$('#logRows'),
      detail:$('#logDetail'), search:$('#logSearch'), status:$('#logStatus'), hint:$('#logHint'),
      file:$('#openLogFile'), clean:$('#cleanOldLogs'), more:document.createElement('button'),
      level:'all', sessions:[], count:0, previous
    };
    v.more.className = 'logsMore';
    $('#backToLogs').onclick = () => collapseEntry(true);
    v.file.disabled = v.clean.disabled = true;
    v.search.focus({preventScroll:true});
    v.more.textContent = '加载更早记录';
    v.more.onclick = () => load(false, true);
    v.session.onchange = () => { v.status.textContent = ''; load(); };
    v.detail.onclick = () => controls.setDetail(v.detail.getAttribute('aria-checked') !== 'true');
    // A newer tray signal may have already supplied the current level.
    controls.detailed(enabled => { if (current === v && v.detail.disabled) syncDetail(enabled); });
    $('#refreshLogs').onclick = () => { v.status.textContent = ''; load(true); };
    v.search.oninput = e => {
      collapseEntry();
      clearTimeout(v.timer);
      // Never apply a stale response or a previous offset to a new search.
      v.request = ++serial;
      v.more.disabled = true;
      if (e.isComposing) return;
      v.timer = setTimeout(() => { if (current === v) load(); }, 180);
    };
    v.search.onkeydown = e => {
      if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); load(); }
    };
    const filters = [...v.root.querySelectorAll('[data-level]')];
    for (const button of filters) button.onclick = () => {
      v.level = button.dataset.level;
      for (const node of filters) node.setAttribute('aria-pressed', String(node === button));
      load();
    };
    const opened = ok => { v.status.textContent = ok ? '' : '打开失败，请刷新后重试'; };
    v.file.onclick = () => controls.openLog(v.session.value, opened);
    $('#openLogFolder').onclick = () => controls.openLog('', opened);
    v.clean.onclick = () => controls.cleanOldLogs();
    load(true);
  }
  return {
    open:showLogs,
    close() {
      if (!current) return;
      popup.hidden = true;
      closeView();
    }
  };
};
