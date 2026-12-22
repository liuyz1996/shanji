// Only the host can turn directory IDs into paths. Search stays local to the page.
(() => {
  let bridge;
  let refs;
  const IME_KEY = 229;
  let session;
  let request = 0;
  let cache = null;
  const maxRows = 60;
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

  function submit(s, row, child = '') {
    if (!current(s) || s.busy || !row) {return;}
    if (!selected) {
      s.state.textContent = '请先输入内容或选择原件';
      return;
    }
    const batch = queued || [selected];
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
      if (s.copy.checked) {
        for (const item of batch) {
          if (s.copyIds.has(item.sourceRef)) {window.sjKeepSmall(item);}
        }
      }
      if (child) {cache = null;}
      const p = assignFolder(target);
      stop();
      putMany(batch, s.mode, p);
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

  function create(s) {
    if (!current(s) || s.busy) {return;}
    if (!s.rows.length) {
      s.state.textContent = '请先添加一个本地搜索目录';
      return;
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
    s.footer.replaceChildren(action('返回搜索', () => draw(s)), ok);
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
      if (norm(row.path) === q || norm(row.name) === q) {return EXACT;}
      if (norm(row.name).startsWith(q)) {return PREFIX;}
      if (norm(row.name).includes(q) || row.initials.startsWith(q)) {return BY_NAME;}
      if (q && (row.joined.startsWith(q) || row.abbreviation.startsWith(q))) {return BY_NAME;}
      return norm(row.path).includes(q) ? -1 : Infinity;
    };
    return s.rows.map(row => ({row, score:rank(row)})).filter(v => Number.isFinite(v.score))
      .sort((a,b) => a.score - b.score || a.row.recent - b.row.recent).map(v => v.row);
  }

  function draw(s) {
    s.input.hidden = false;
    s.input.focus({preventScroll:true});
    s.cursor = 0;
    const matches = matchFolders(s);
    s.visible = matches.slice(0, maxRows);
    s.list.replaceChildren();
    for (const item of s.visible) {
      const button = action('', () => submit(s, item), 'folderLink');
      button.className = 'folder-choice';
      button.title = item.path;
      const symbol = ui('span', 'folder-glyph');
      symbol.innerHTML = ic('FolderOpen', SYMBOL);
      const description = ui('span', 'folder-desc');
      description.append(ui('strong', '', item.name), ui('small', '', item.path));
      button.append(symbol, description, ui('span', 'folder-enter', '↵'));
      s.list.append(button);
    }
    if (matches.length) {
      s.state.textContent = (s.partial ? '部分目录未列出 · ' : '') +
        (matches.length > maxRows ? '仅显示前 60 项，请细化搜索' : '↑↓ 选择 · 回车关联 · 不移动原件');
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
    s.list.scrollTop = 0;
    highlight(s);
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
    s.rows = data.rows.map(row => {
      const order = ids.indexOf(Number(indexFor(row)));
      const parent = row.path.split('\\').at(PARENT_SEGMENT) || '';
      const joined = norm(parent + row.name);
      return {...row, recent:order < 0 ? ids.length : order, initials:initials(row.name),
        joined, abbreviation:initials(joined)};
    });
    s.loading = false;
    draw(s);
  }

  function navigate(s, e) {
    if (s.composing || e.isComposing || e.keyCode === IME_KEY || s.loading) {return;}
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const step = e.key === 'ArrowDown' ? 1 : -1;
      s.cursor = Math.max(0, Math.min(s.cursor + step, s.visible.length - 1));
      highlight(s);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (e.repeat) {return;}
      if (s.visible.length) {submit(s, s.visible[s.cursor]);}
      else if (s.rows.length) {create(s);}
      else {browse(s);}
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
    const panel = ui('div','folder-panel');
    drop.querySelector('.folder-panel')?.remove();
    const input = ui('input','folder-input');
    input.id = 'folderSearch';
    input.autocomplete = 'off';
    input.placeholder = '搜本地文件夹 · 名称、首字母或路径';
    input.setAttribute('aria-label','搜索本地文件夹');
    input.value = query;
    const state = ui('div','folder-status');
    state.setAttribute('role','status');
    const list = ui('div','folder-results');
    const footer = ui('div','folder-foot');
    const options = ui('div', 'folder-modes');
    const copy = ui('input', '');
    copy.type = 'checkbox';
    copy.id = 'keepSmall';
    const s = {input, panel, state, list, footer, copy, rows:[], visible:[], roots:[], mode:0};
    session = s;
    const sources = (queued || [selected]).filter(v => v.sourceRef);
    s.mode = prior?.mode ?? 0;
    const ids = sources.filter(v => v.canCopy).map(v => v.sourceRef);
    const previous = prior?.copy.checked ? ids.filter(id => prior.copyIds.has(id)) : [];
    s.copyIds = new Set(previous.length ? previous : ids);
    copy.checked = previous.length > 0;
    copy.onchange = () => { if (copy.checked) {s.copyIds = new Set(ids);} };
    for (const [i, label] of ['资料','待办','收藏'].entries()) {
      const purpose = action(label, () => {
        s.mode = i;
        for (const button of options.querySelectorAll('button')) {
          button.setAttribute('aria-pressed', String(button === purpose));
        }
      });
      purpose.setAttribute('aria-pressed', String(i === s.mode));
      options.append(purpose);
    }
    if (sources.length) {
      const choice = ui('label','folder-copy');
      if (ids.length) {choice.append(copy, ids.length === sources.length && !previous.length ? '另存小副本' : '另存小副本 ' + s.copyIds.size);}
      else {choice.textContent = '仅关联原件';}
      choice.title = '默认仅关联 · 只有不超过 1 MB 的纯文本、图片可另存至闪记';
      options.append(choice);
    }
    panel.append(input,options,state,list,footer);
    drop.querySelector('.finderMount').after(panel);
    drop.classList.add('folder-mode');
    const toggle = drop.querySelector('#switchFolders');
    toggle.textContent = '项目';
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
        panel.remove();
        drop.classList.remove('folder-mode');
        toggle.textContent = '文件夹';
        drop.querySelector('.fsearch input').focus();
      } else {openFolders();}
    });
    toggle.id = 'switchFolders';
    const cancel = drop.querySelector('.lead .cancel');
    cancel.before(toggle);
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
