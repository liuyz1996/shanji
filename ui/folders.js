// Only the host can turn directory IDs into paths. Search stays local to the page.
(() => {
  let bridge;
  let refs;
  const IME_KEY = 229;
  let session;
  let request = 0;
  let cache = null;
  const maxRows = 60;
  const commonRows = 6;
  const MAX_LABEL = 24;
  const SYMBOL = 17;
  const BUTTON_SYMBOL = 16;
  const PARENT_SEGMENT = -2;
  const ui = (tag, cls, text = '') => {
    const node = document.createElement(tag);
    node.className = cls;
    node.textContent = text;
    return node;
  };
  function action(title, fn, cmd = 'folderPick') {
    const b = ui('button', 'folder-button', title);
    b.type = 'button';
    b.dataset.cmd = cmd;
    b.onclick = fn;
    return b;
  }
  const current = s => s === session && s.panel.isConnected && !drop.hidden &&
    !s.panel.hidden && popup.hidden;
  function indexFor(row) {
    return Object.keys(refs).find(k => refs[k].id === row.id && projects[k] !== undefined);
  }
  function assignFolder(row) {
    const linked = indexFor(row);
    if (linked !== undefined) {return Number(linked);}
    let label = row.name;
    const parent = row.path.split('\\').at(PARENT_SEGMENT);
    const collision = () => projects.some(name => norm(name) === norm(label));
    if (collision()) {label = row.name + ' · ' + parent;}
    const readable = label;
    for (let n = 2; collision(); n++) {label = readable + ' (' + n + ')';}
    const p = projects.length;
    projects.push(label);
    refs[p] = row;
    return p;
  }

  function lockSelection(s, batch) {
    const captured = batch.map(item => [item, item.sourceRef]);
    const controls = [s.panel, ...drop.querySelectorAll('.sj-review,.folder-copy,.sj-purpose,#batchBack')];
    const locked = controls.filter(node => !node.inert);
    for (const node of locked) {node.inert = true;}
    s.busy = true;
    function unlock() {
      for (const node of locked) {node.inert = false;}
      s.busy = false;
    }
    function valid() {
      const rows = queued || [selected];
      return current(s) && rows.length === captured.length &&
        captured.every(([item, key], i) => rows[i] === item && item.sourceRef === key);
    }
    return {valid, unlock};
  }

  let activeCheck = null;
  function cancelStaleCheck() {
    if (activeCheck && !activeCheck.lock.valid()) {
      const stale = activeCheck;
      activeCheck = null;
      stale.lock.unlock();
      bridge.cancelCheck(stale.id);
    }
  }

  function checked(id, ok) {
    if (!activeCheck || activeCheck.id !== id) {return;}
    const {lock, choose, s} = activeCheck;
    activeCheck = null;
    if (!lock.valid()) {lock.unlock();return;}
    if (ok) {choose();return;}
    lock.unlock();
    s.state.textContent = '原件已移动或被替换。可恢复后重试，或重选并移除旧项。';
    s.state.append(action('重选原件', pick, 'chooseFile'));
  }

  function submit(s, row, child = '', mode = window.sjPicker.mode(), next = null) {
    if (!current(s) || s.busy || !row) {return;}
    if (!selected) {
      s.state.textContent = '请先输入内容或选择原件';
      return;
    }
    const batch = queued || [selected];
    if (window.sjBatchLabels && !window.sjBatchLabels.confirm(batch)) {return;}
    cancelStaleCheck();
    const lock = lockSelection(s, batch);
    s.state.textContent = '正在核对文件夹…';
    const keys = batch.map(item => item.sourceRef).filter(Boolean);
    function choose() {
      if (!lock.valid()) {lock.unlock();return;}
      bridge.selectFolder(row.id, child, complete);
    }
    function complete(reply) {
      lock.unlock();
      const target = JSON.parse(reply);
      if (child && !target.error) {cache = null;}
      if (!lock.valid()) {return;}
      if (target.error) {
        s.state.textContent = target.error;
        return;
      }
      if (next) {next(target);return;}
      const p = assignFolder(target);
      stop();
      putMany(batch, mode, p);
    }
    if (!keys.length) {choose();return;}
    const id = ++request;
    activeCheck = {id, lock, choose, s};
    bridge.confirmOffers(id, JSON.stringify(keys));
  }

  function browse(s) {
    if (s.busy) {return;}
    s.busy = true;
    bridge.browseRoot(result => {
      s.busy = false;
      if (!current(s)) {return;}
      if (result === 'ok') {load(s);}
      else if (result) {s.state.textContent = result;}
      s.input.focus();
    });
  }

  function manage(s) {
    s.input.hidden = true;
    s.state.textContent = '只搜索已选目录和子目录。移出范围不会删除文件或历史关联。';
    s.list.replaceChildren();
    for (const root of s.roots) {
      const line = ui('div', 'scope-line');
      line.append(ui('span', '', root.path), action('移出', () => {
        bridge.forgetRoot(root.key, ok => {
          if (!current(s)) {return;}
          if (ok) {load(s);}
          else {s.state.textContent = '无法移出目录，请稍后重试';}
        });
      }));
      s.list.append(line);
    }
    s.footer.replaceChildren(action('添加搜索目录', () => browse(s)), action('返回', () => load(s)));
  }

  function restorePurpose(s) {
    if (s?.beforeTask == null) {return;}
    if (window.sjPicker.mode() === 1) {window.sjPicker.setMode(s.beforeTask);}
    delete s.beforeTask;
  }

  function create(s, task = false) {
    if (!current(s) || s.busy || s.loading || s.composing) {return;}
    if (!s.rows.length) {
      s.state.textContent = '请先添加一个本地搜索目录';
      return;
    }
    const raw = s.input.value.trim();
    const plan = window.sjSuggestions.folderPlan(s.directory, raw);
    if (plan.error) {
      s.state.textContent = plan.error;
      s.input.focus();
      return;
    }
    // Ctrl+Enter applies to this confirmation only. Keep the shared selector
    // visible and editable so the final selection is what submit() saves.
    if (task) {
      s.beforeTask = window.sjPicker.mode();
      window.sjPicker.setMode(1);
    }
    const active = !s.fuzzy && s.visible[s.cursor];
    const found = active && (active.path === raw || active.name === raw);
    createStep(s, found ? active : plan.parent, found ? [] : plan.levels);
  }

  function createStep(s, base, names, continuing = false) {
    const [first = '', ...remaining] = names;
    const field = ui('input', 'folder-input');
    field.id = 'childName';
    field.placeholder = '新文件夹名称';
    field.autocomplete = 'off';
    field.maxLength = 100;
    field.value = first;
    const parent = ui('select', 'folder-parent');
    parent.setAttribute('aria-label', '选择上级文件夹');
    const options = continuing ? [base] : s.rows;
    if (!base) {parent.add(new Option('请选择上级文件夹', ''));}
    for (const item of options) {parent.add(new Option(item.path, item.id));}
    if (base) {parent.value = base.id;}
    const preview = ui('div', 'folder-path');
    const ok = action(remaining.length ? '确认新建这一层' : '确认新建并关联', confirm, 'folderLink');
    ok.id = 'confirmChild';
    function update() {
      preview.textContent = parent.value ? parent.selectedOptions[0].text + '\\' + field.value.trim() : '';
      ok.disabled = !field.value.trim() || !parent.value;
    }
    field.oninput = parent.onchange = update;
    update();
    function confirm() {
      if (!field.isConnected || s.busy) {return;}
      const name = field.value.trim();
      if (!parent.value || !name) {
        (parent.value ? field : parent).focus();
        return;
      }
      // One explicit confirmation creates at most one real directory. Only
      // the final step can link originals and submit the staged records.
      const next = remaining.length ? target => createStep(s, target, remaining, true) : null;
      submit(s, options.find(item => item.id === parent.value), name, window.sjPicker.mode(), next);
    }
    field.onkeydown = event => {
      if (event.key === 'Enter' && !event.isComposing && event.keyCode !== IME_KEY) {
        event.preventDefault();
        event.stopPropagation();
        if (!event.repeat) {confirm();}
      }
    };
    s.input.hidden = true;
    s.state.textContent = remaining.length ? '仅新建当前目录，下一层需单独确认' :
      '确认后会在磁盘新建空文件夹，关联仅保存在闪记中';
    s.list.replaceChildren(ui('small', '', '上级文件夹'), parent, field, preview);
    s.footer.replaceChildren(action('返回搜索', () => {
      if (s.busy) {return;}
      restorePurpose(s);
      if (continuing) {load(s);}
      else {draw(s);}
    }), ok);
    field.focus();
    field.select();
  }

  function highlight(s) {
    for (const [i, el] of [...s.list.querySelectorAll('.folder-choice')].entries()) {
      el.classList.toggle('focused', i === s.cursor);
      if (i === s.cursor) {el.scrollIntoView({block:'nearest'});}
    }
  }

  function draw(s) {
    s.input.hidden = false;
    s.input.focus({preventScroll:true});
    const raw = s.input.value.trim();
    const query = window.sjSuggestions.composingQuery(raw, s.composing);
    const {matches, fuzzy, shared, exact} = window.sjSuggestions.folderSearch(s.directory, query);
    const limit = raw ? maxRows : commonRows;
    s.visible = matches.slice(0, limit);
    s.list.replaceChildren();
    s.shared = !!shared;
    s.fuzzy = !!fuzzy;
    // A recent folder is only a suggestion. A shared short name needs Tab
    // or an explicit choice even when only one customer has that child.
    const unique = !shared && (exact || matches.length === 1 || fuzzy);
    s.cursor = raw && !s.composing && unique ? 0 : -1;
    const long = s.visible.some(item => item.detail);
    s.list.classList.toggle('folder-detail', long);
    s.list.classList.toggle('folder-many', !!raw && matches.length > commonRows);
    for (const item of s.visible) {
      const button = action('', () => submit(s, item), 'folderLink');
      button.className = 'folder-choice';
      button.title = item.path;
      const symbol = ui('span', 'folder-glyph');
      const linked = indexFor(item);
      if (linked !== undefined && window.sjFolderStars.has(Number(linked))) {
        symbol.append(window.sjFolderStars.icon(Number(linked)));
      } else {symbol.innerHTML = ic('FolderOpen', SYMBOL);}
      const description = ui('span', 'folder-desc');
      description.append(ui('strong', '', item.label), ui('small', '', item.path));
      button.setAttribute('aria-label', item.path);
      button.append(symbol, description, ui('span', 'folder-enter', '↵'));
      s.list.append(button);
    }
    if (matches.length) {
      s.state.textContent = folderHint(s, raw, matches.length);
    } else if (!s.rows.length) {
      s.state.textContent = s.roots.length ? '搜索目录不可用，请重新选择' : '首次使用，请指定搜索范围';
      s.list.append(ui('p', 'folder-intro', '只检索你选择的本地文件夹及其子目录，不读取里面的文件内容。'));
      const choose = action('选择搜索目录', () => browse(s), 'folderScope');
      choose.classList.add('primary');
      s.list.append(choose);
    } else if (s.composing || s.shared) {
      s.state.textContent = folderHint(s, raw, 0);
    } else {
      s.state.textContent = '没有匹配项 · 回车可预览新建位置';
      const leaf = raw.split(/[\\/›>＞]/).filter(Boolean).pop() || raw;
      const title = leaf.length > MAX_LABEL ? leaf.slice(0, MAX_LABEL) + '…' : leaf;
      const add = action('新建「' + title + '」…', () => create(s));
      add.title = raw;
      s.list.append(add);
    }
    s.footer.replaceChildren(action('管理范围', () => manage(s), 'folderScope'),
      action('刷新', () => load(s)), action('＋ 新建文件夹', () => create(s)));
    s.footer.lastElementChild.disabled = !s.rows.length;
    s.list.scrollTop = 0;
    highlight(s);
  }

  function folderHint(s, raw, count) {
    const prefix = s.partial ? '部分目录未列出 · ' : '';
    if (s.composing) {return '输入中 · 选字后确认';}
    if (s.shared && s.cursor < 0) {
      return count === 1 ? '客户简称相同 · Tab 补全后回车确认' : '客户简称相同 · 请补全公司名或点选';
    }
    if (s.fuzzy) {return '相似目录 · Tab 采纳，回车按原字新建';}
    if (raw && count > maxRows) {return prefix + '仅显示前 60 项，请细化搜索';}
    if (raw && s.cursor < 0) {return prefix + count + ' 个匹配 · 点选或用 ↑ ↓ 选择后回车';}
    return s.partial ? '部分目录未列出，请检查搜索范围' : '';
  }

  function load(s) {
    cache = null;
    s.request = ++request;
    s.input.hidden = false;
    s.state.textContent = '查找文件夹…';
    s.loading = true;
    s.loadFailed = false;
    s.visible = [];
    s.list.replaceChildren();
    s.footer.replaceChildren();
    bridge.scan(request);
    s.input.focus();
  }

  function received(number, raw) {
    const s = session;
    if (!s || number !== s.request || !current(s)) {return;}
    const result = JSON.parse(raw);
    if (result.error) {
      s.loading = false;
      s.loadFailed = true;
      s.state.textContent = result.error;
      const retry = action('重试', () => load(s));
      retry.id = 'retryFolders';
      s.footer.replaceChildren(retry);
      return;
    }
    cache = result;
    fill(s, cache);
  }

  function fill(s, data) {
    const ids = [...pinnedIds, ...usedIds];
    s.roots = data.roots;
    s.partial = data.partial;
    s.directory = window.sjSuggestions.folderDirectory(data);
    s.rows = s.directory.rows;
    for (const row of s.rows) {
      const order = ids.indexOf(Number(indexFor(row)));
      row.recent = order < 0 ? ids.length : order;
    }
    s.loading = false;
    draw(s);
  }

  function canNavigate(s, e) {
    if (s.composing || e.isComposing || e.keyCode === IME_KEY || s.loading || s.busy) {return false;}
    return !e.altKey && !e.metaKey && !e.shiftKey && (!e.ctrlKey || e.key === 'Enter');
  }

  function navigate(s, e) {
    if (!canNavigate(s, e)) {return;}
    if (s.loadFailed) {
      if (e.key === 'Enter' && !e.repeat) {
        e.preventDefault();
        e.stopPropagation();
        load(s);
      }
      return;
    }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = s.visible.length;
      if (!n) {return;}
      const step = e.key === 'ArrowDown' ? 1 : -1;
      s.cursor = s.cursor < 0 ? (step > 0 ? 0 : n-1) : (s.cursor + n + step) % n;
      highlight(s);
    } else if (e.key === 'Tab' && s.input.value.trim() && (s.visible[s.cursor] || s.visible.length === 1)) {
      e.preventDefault();
      if (e.repeat) {return;}
      s.input.value = s.visible[Math.max(0, s.cursor)].path;
      draw(s);
      // Chromium can retain the old scroll offset after IME completion.
      // Keep the selected customer and leaf directory visible.
      const field = s.input;
      field.setSelectionRange(field.value.length, field.value.length);
      field.scrollLeft = field.scrollWidth;
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (!e.repeat) {acceptFolder(s, e.ctrlKey);}
    }
  }

  function acceptFolder(s, task) {
    const row = s.visible[s.cursor];
    if (s.fuzzy && !s.shared) {create(s, task);}
    else if (row) {submit(s, row, '', task ? 1 : window.sjPicker.mode());}
    else if (!s.input.value.trim()) {s.input.placeholder = '请先选择文件夹或输入名称';}
    else if (!s.shared && !s.visible.length && s.rows.length) {create(s, task);}
  }

  // Consent belongs to the exact row and offer, not its temporary visibility.
  // Switching groups or undoing a removal must not grant or erase consent.
  const approved = new WeakMap();
  const optedIn = item => item.sourceRef && item.canCopy && approved.get(item) === item.sourceRef;
  function startNextBatch(values) {
    // A completed split ends this confirmation. Start the other customer's
    // pending list in link-only mode even if it was previously in view.
    for (const item of values) {approved.delete(item);}
  }
  function stageCopies(values) {
    for (const item of values) {
      if (optedIn(item)) {window.sjKeepSmall(item);}
    }
  }

  function copyChoice(values, owner) {
    owner.querySelector('.folder-copy')?.remove();
    const sources = values.filter(item => item?.sourceRef);
    const eligible = sources.filter(item => item.canCopy);
    if (!sources.length) {return;}

    const choice = ui('label','folder-copy');
    if (eligible.length) {
      const copy = ui('input','');
      copy.type = 'checkbox';
      copy.id = owner === drop ? 'keepSmall' : 'keepSmallDraft';
      const text = ui('span','folder-copy-label');
      const explain = () => {
        const count = eligible.filter(optedIn).length;
        copy.checked = count > 0;
        copy.indeterminate = count > 0 && count < eligible.length;
        const amount = copy.indeterminate ? ' ' + count + '/' + eligible.length :
          eligible.length === sources.length ? '' : ' ' + eligible.length;
        text.textContent = '另存小副本' + amount;
      };
      copy.onchange = () => {
        if (!choice.isConnected || owner.closest('[hidden]')) {return;}
        for (const item of eligible) {
          if (copy.checked) {approved.set(item,item.sourceRef);}
          else {approved.delete(item);}
        }
        explain();
      };
      explain();
      choice.append(copy,text);
    } else {
      choice.innerHTML = ic('Link2',BUTTON_SYMBOL);
      choice.append('仅关联原件');
    }
    choice.title = '默认仅关联原件 · 可为不超过 1 MB 的文本和图片额外保留副本';
    if (owner === drop) {owner.querySelector('.lead .cancel').before(choice);}
    else {owner.append(choice);}
  }
  function selectionChanged() {
    if (!drop.hidden && !(session && current(session) && session.busy)) {
      copyChoice(queued || [selected],drop);
    }
  }

  function openFolders(query = '', prior = null) {
    if (!selected) {
      const field = drop.querySelector('.lead input');
      if (field) {
        field.placeholder = '先输入内容或点击选文件';
        field.focus();
      }
      return;
    }
    restorePurpose(prior);
    const panel = ui('div','folder-panel');
    const toggle = drop.querySelector('#switchFolders');
    drop.querySelector('.folder-panel')?.remove();
    const input = ui('input','folder-input');
    input.id = 'folderSearch';
    input.autocomplete = 'off';
    input.placeholder = '搜索文件夹、拼音或路径';
    input.setAttribute('aria-label','搜索本地文件夹');
    input.value = query;
    const state = ui('div','folder-status');
    state.setAttribute('role','status');
    const list = ui('div','folder-results');
    const footer = ui('div','folder-foot');
    const bar = ui('div', 'folder-bar');
    bar.innerHTML = ic('Search', SYMBOL);
    bar.append(input);
    const actions = ui('div', 'folder-actions');
    const s = {input, panel, state, list, footer, rows:[], visible:[], roots:[], cursor:-1};
    session = s;
    drop.querySelector('.sj-purpose').classList.add('folder-modes');
    actions.append(toggle, footer);
    panel.append(bar,state,list,actions);
    drop.querySelector('.finderMount').after(panel);
    drop.classList.add('folder-mode');
    toggle.innerHTML = ic('PanelsTopLeft', BUTTON_SYMBOL);
    toggle.append('切到项目');
    window.sjSuggestions.retainImeTarget(input, list, '.folder-choice', value => {s.composing = value;});
    input.oninput = () => { if (!s.loading && !s.loadFailed && !s.busy && current(s) && !s.input.hidden) {draw(s);} };
    input.onkeydown = e => navigate(s,e);
    if (cache) {fill(s,cache);}
    else {load(s);}
  }

  function setup() {
    drop.classList.remove('folder-mode');
    const toggle = action('文件夹', () => {
      const panel = drop.querySelector('.folder-panel');
      if (panel) {
        if (session?.busy) {return;}
        restorePurpose(session);
        const input = drop.querySelector('.fsearch input');
        input.value = panel.querySelector('#folderSearch').value;
        panel.remove();
        drop.classList.remove('folder-mode');
        drop.querySelector('.sj-purpose').classList.remove('folder-modes');
        toggle.innerHTML = ic('Folder', BUTTON_SYMBOL);
        toggle.append('文件夹');
        drop.querySelector('.ffoot').append(toggle);
        input.dispatchEvent(new Event('input'));
        input.focus();
      } else {openFolders(drop.querySelector('.fsearch input').value);}
    });
    toggle.id = 'switchFolders';
    toggle.innerHTML = ic('Folder', BUTTON_SYMBOL);
    toggle.append('文件夹');
    drop.querySelector('.ffoot').append(toggle);
  }

  function pick() {
    const owner = drop.querySelector('.lead');
    bridge.browseFile(raw => {
      if (raw && owner?.isConnected && !drop.hidden) {window.sjDesktop.importFiles(JSON.parse(raw));}
    });
  }

  const select = action('选文件',pick,'chooseFile');
  select.id = 'chooseFile';
  function manual(field) {
    field.after(select);
  }

  window.mountFolders = function (api) {
    if (!api) {return null;}
    bridge = api;
    window.sjStageCopies = stageCopies;
    refs = window.sjFolderRefs;
    bridge.listed.connect(received);
    bridge.offersChecked.connect(checked);
    const observer = new MutationObserver(cancelStaleCheck);
    observer.observe(drop, {childList:true, attributes:true, attributeFilter:['hidden']});
    observer.observe(popup, {attributes:true, attributeFilter:['hidden']});
    const toolbar = action('关联本地文件…', () => {
      menu.hidden = true;
      window.sjDesktop.importText('');
      pick();
    }, 'chooseFile');
    toolbar.id = 'collectFile';
    toolbar.innerHTML = ic('FolderOpen',BUTTON_SYMBOL) + '关联本地文件…';
    menu.querySelector('#help').before(toolbar);
    return {setup, openFolders, manual, sourceDetail, selectionChanged, copyChoice, startNextBatch, previous:() => session};
  };

  function sourceDetail(item) {
    const button = action('定位原件', () => {
      bridge.locateSource(item.sourceRef, ok => {
        if (!ok && button.isConnected) {button.textContent = '未能定位原件，请核对路径或重试';}
      });
    },'locateOriginal');
    button.classList.add('act');
    const secondary = popup.querySelector('#remove');
    if (secondary) {secondary.before(button);}
    else {popup.append(button);}
    const linked = refs[item.p];
    if (linked) {popup.append(ui('div','folder-origin','关联目录 · ' + linked.path));}
    const path = ui('div', 'folder-origin','正在检查原件…');
    popup.append(path);
    bridge.sourceInfo(item.sourceRef, value => {
      if (!path.isConnected) {return;}
      path.textContent = value ? '原件 · ' + value : '原件已移动、已替换或不可用';
      button.disabled = !value;
    });
  }
})();
