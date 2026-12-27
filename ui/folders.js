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
  const EXACT = -4;
  const PREFIX = -3;
  const BY_NAME = -2;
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

  function submit(s, row, child = '', mode = window.sjPicker.mode()) {
    if (!current(s) || s.busy || !row) {return;}
    if (!selected) {
      s.state.textContent = '请先输入内容或选择原件';
      return;
    }
    const batch = queued || [selected];
    const keep = s.copy.checked;
    s.busy = true;
    s.state.textContent = '正在核对文件夹…';
    bridge.selectFolder(row.id, child, reply => {
      s.busy = false;
      if (!current(s)) {return;}
      const target = JSON.parse(reply);
      if (target.error) {
        s.state.textContent = target.error;
        return;
      }
      if (keep) {
        for (const item of batch) {
          if (s.copyIds.has(item.sourceRef)) {window.sjKeepSmall(item);}
        }
      }
      if (child) {cache = null;}
      const p = assignFolder(target);
      stop();
      putMany(batch, mode, p);
    });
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
        bridge.forgetRoot(root.key, () => { if (current(s)) {load(s);} });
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
    if (!current(s) || s.busy) {return;}
    if (!s.rows.length) {
      s.state.textContent = '请先添加一个本地搜索目录';
      return;
    }
    // Ctrl+Enter applies to this confirmation only. Keep the shared selector
    // visible and editable so the final selection is what submit() saves.
    if (task) {
      s.beforeTask = window.sjPicker.mode();
      window.sjPicker.setMode(1);
    }
    const field = ui('input', 'folder-input');
    field.id = 'childName';
    field.placeholder = '新文件夹名称';
    field.autocomplete = 'off';
    field.maxLength = 100;
    field.value = s.input.value.trim();
    const parent = ui('select', 'folder-parent');
    parent.setAttribute('aria-label', '选择上级文件夹');
    for (const item of s.rows) {parent.add(new Option(item.path, item.id));}
    if (s.visible[s.cursor]) {parent.value = s.visible[s.cursor].id;}
    const preview = ui('div', 'folder-path');
    const update = () => {
      preview.textContent = parent.selectedOptions[0].text + '\\' + field.value.trim();
    };
    field.oninput = parent.onchange = update;
    update();
    const confirm = () => {
      const name = field.value.trim();
      if (!name) {
        field.focus();
        return;
      }
      submit(s, s.rows.find(item => item.id === parent.value), name);
    };
    field.onkeydown = event => {
      if (event.key === 'Enter' && !event.isComposing && event.keyCode !== IME_KEY) {
        event.preventDefault();
        if (!event.repeat) {confirm();}
      }
    };
    s.input.hidden = true;
    s.state.textContent = '确认后会在磁盘新建空文件夹，关联仅保存在闪记中';
    const ok = action('确认新建并关联', confirm, 'folderLink');
    ok.id = 'confirmChild';
    s.list.replaceChildren(ui('small', '', '上级文件夹'), parent, field, preview);
    s.footer.replaceChildren(action('返回搜索', () => {
      if (s.busy) {return;}
      restorePurpose(s);
      draw(s);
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

  function matchFolders(s) {
    const q = norm(window.sjSuggestions.composingQuery(s.input.value, s.composing));
    const rank = row => {
      if (!q) {return row.recent;}
      if (norm(row.path) === q || norm(row.name) === q || row.joined === q) {return EXACT;}
      if (norm(row.name).startsWith(q)) {return PREFIX;}
      if (norm(row.name).includes(q) || row.initials.startsWith(q)) {return BY_NAME;}
      if (row.joined.startsWith(q) || row.abbreviation.startsWith(q) ||
          row.alias.startsWith(q) || row.shortKey.startsWith(q)) {return BY_NAME;}
      return norm(row.path).includes(q) ? -1 : Infinity;
    };
    return s.rows.map(row => ({row, score:rank(row)})).filter(v => Number.isFinite(v.score))
      .sort((a,b) => a.score - b.score || a.row.recent - b.row.recent).map(v => v.row);
  }

  function draw(s) {
    s.input.hidden = false;
    s.input.focus({preventScroll:true});
    const raw = s.input.value.trim();
    const matches = matchFolders(s);
    const limit = raw ? maxRows : commonRows;
    s.visible = matches.slice(0, limit);
    s.list.replaceChildren();
    const exact = matches.filter(row => norm(row.name) === norm(raw) ||
      norm(row.path) === norm(raw) || row.joined === norm(raw));
    // A recent folder is a hint, not authorisation to use it. Ambiguous
    // names also require a direction key or pointer selection.
    s.shared = !!raw && window.sjSuggestions.ownerConflict(s.owners, raw);
    const unique = exact.length === 1 || (!s.shared && matches.length === 1);
    s.cursor = raw && !s.composing && unique ? 0 : -1;
    const long = s.visible.some(item => item.detail);
    s.list.classList.toggle('folder-detail', long);
    s.list.classList.toggle('folder-many', !!raw && matches.length > commonRows);
    for (const item of s.visible) {
      const button = action('', () => submit(s, item), 'folderLink');
      button.className = 'folder-choice';
      button.title = item.path;
      const symbol = ui('span', 'folder-glyph');
      symbol.innerHTML = ic('FolderOpen', SYMBOL);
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
    } else if (s.composing) {
      s.state.textContent = '正在输入 · 选字后确认';
    } else {
      s.state.textContent = '没有匹配项 · 回车可预览新建位置';
      s.list.append(action('新建「' + s.input.value.trim().slice(0,MAX_LABEL) + '」…', () => create(s)));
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
    if (s.shared && s.cursor < 0) {return '客户简称相同 · 请补全公司名或点选';}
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
    s.list.replaceChildren();
    s.footer.replaceChildren();
    bridge.scan(request);
    s.input.focus();
  }

  function received(number, raw) {
    const s = session;
    if (!s || number !== s.request || !current(s)) {return;}
    cache = JSON.parse(raw);
    fill(s, cache);
  }

  function fill(s, data) {
    const ids = [...pinnedIds, ...usedIds];
    s.roots = data.roots;
    s.partial = data.partial;
    const roots = new Set(s.roots.map(folder => folder.path));
    s.owners = new Set(data.rows.map(row => row.path.split('\\').at(PARENT_SEGMENT) || ''));
    const shorten = window.sjSuggestions.ownerAliases(s.owners);
    const counts = new Map();
    s.rows = data.rows.map(row => {
      const order = ids.indexOf(Number(indexFor(row)));
      const parent = row.path.split('\\').at(PARENT_SEGMENT) || '';
      const joined = norm(parent + row.name);
      const alias = norm(parent.replace(/(科技|电子|电器|制造|光电|电气|技术|实业|智能|照明)$/, '') + row.name);
      const owner = row.path.slice(0, row.path.lastIndexOf('\\'));
      const label = !parent || roots.has(owner) || roots.has(row.path)
        ? row.name : shorten(parent) + ' › ' + row.name;
      counts.set(label, (counts.get(label) || 0) + 1);
      return {...row, recent:order < 0 ? ids.length : order, initials:initials(row.name), label,
        joined, abbreviation:initials(joined), alias, shortKey:initials(alias)};
    });
    for (const row of s.rows) {
      row.detail = counts.get(row.label) > 1 || window.sjSuggestions.wideLabel(row.label);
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
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = s.visible.length;
      if (!n) {return;}
      const step = e.key === 'ArrowDown' ? 1 : -1;
      s.cursor = s.cursor < 0 ? (step > 0 ? 0 : n-1) : (s.cursor + n + step) % n;
      highlight(s);
    } else if (e.key === 'Tab' && s.input.value.trim() && s.visible[s.cursor]) {
      e.preventDefault();
      s.input.value = s.visible[s.cursor].path;
      draw(s);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (!e.repeat) {acceptFolder(s, e.ctrlKey);}
    }
  }

  function acceptFolder(s, task) {
    const row = s.visible[s.cursor];
    if (row) {submit(s, row, '', task ? 1 : window.sjPicker.mode());}
    else if (!s.input.value.trim()) {s.input.placeholder = '请先选择文件夹或输入名称';}
    else if (!s.visible.length && s.rows.length) {create(s, task);}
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
    drop.querySelector('.folder-copy')?.remove();
    const input = ui('input','folder-input');
    input.id = 'folderSearch';
    input.autocomplete = 'off';
    input.placeholder = '搜索文件夹或首拼';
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
    const copy = ui('input', '');
    copy.type = 'checkbox';
    copy.id = 'keepSmall';
    const s = {input, panel, state, list, footer, copy, rows:[], visible:[], roots:[], cursor:-1};
    session = s;
    const sources = (queued || [selected]).filter(v => v.sourceRef);
    const ids = sources.filter(v => v.canCopy).map(v => v.sourceRef);
    const previous = prior?.copy.checked ? ids.filter(id => prior.copyIds.has(id)) : [];
    s.copyIds = new Set(previous.length ? previous : ids);
    copy.checked = previous.length > 0;
    copy.onchange = () => { if (copy.checked) {s.copyIds = new Set(ids);} };
    drop.querySelector('.sj-purpose').classList.add('folder-modes');
    if (sources.length) {
      const choice = ui('label','folder-copy');
      if (ids.length) {choice.append(copy, ids.length === sources.length && !previous.length ? '另存小副本' : '另存小副本 ' + s.copyIds.size);}
      else {
        choice.innerHTML = ic('Link2', BUTTON_SYMBOL);
        choice.append('仅关联原件');
      }
      choice.title = '默认仅关联 · 只有不超过 1 MB 的纯文本、图片可另存至闪记';
      drop.querySelector('.lead .cancel').before(choice);
    }
    actions.append(toggle, footer);
    panel.append(bar,state,list,actions);
    drop.querySelector('.finderMount').after(panel);
    drop.classList.add('folder-mode');
    toggle.innerHTML = ic('PanelsTopLeft', BUTTON_SYMBOL);
    toggle.append('切到项目');
    window.sjSuggestions.retainImeTarget(input, list, '.folder-choice', value => {s.composing = value;});
    input.oninput = () => { if (!s.loading && !s.busy && current(s) && !s.input.hidden) {draw(s);} };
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
        drop.querySelector('.folder-copy')?.remove();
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
    refs = window.sjFolderRefs;
    bridge.listed.connect(received);
    const toolbar = action('关联本地文件…', () => {
      menu.hidden = true;
      window.sjDesktop.importText('');
      pick();
    }, 'chooseFile');
    toolbar.id = 'collectFile';
    toolbar.innerHTML = ic('FolderOpen',BUTTON_SYMBOL) + '关联本地文件…';
    menu.querySelector('#help').before(toolbar);
    return {setup, openFolders, manual, sourceDetail, previous:() => session};
  };

  function sourceDetail(item) {
    const button = action('定位原件', () => {
      bridge.locateSource(item.sourceRef, ok => {
        if (!ok && button.isConnected) {button.textContent = '原件已移动或不可用';}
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
