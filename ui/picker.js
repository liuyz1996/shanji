// The project and directory screens share exactly one purpose selector.
// Each destination has one click target. Do not infer a save from focus alone.
window.mountPicker = function () {
  const labels = ['资料', '待办', '收藏'];
  const symbols = ['Library', 'Task', 'Star'];
  const pageSize = 6;
  const shortcuts = new WeakMap();
  function commitSlot(id, event) {
    const finder=drop.querySelector('.finder');
    if(finder && !finder.closest('[hidden]'))shortcuts.get(finder)?.(id,event);
  }
  function element(tag, className, text = '') {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    return node;
  }
  function button(label, command, glyph = '') {
    const b = element('button', '', label);
    b.type = 'button';
    if (command) b.dataset.cmd = command;
    if (glyph) b.insertAdjacentHTML('afterbegin', ic(glyph, 15));
    return b;
  }
  const mode = () => Number(drop.querySelector('.sj-purpose [aria-pressed=true]')?.dataset.purpose || 0);
  function setMode(next) {
    const active = labels[next] ? Number(next) : 0;
    for (const b of drop.querySelectorAll('.sj-purpose button')) {
      b.setAttribute('aria-pressed', String(Number(b.dataset.purpose) === active));
    }
    for (const b of drop.querySelectorAll('.frow [data-to]')) {
      b.setAttribute('aria-label', projectName(b.dataset.to) + ' · ' + labels[active]);
    }
  }
  function focusField() {
    const field = drop.classList.contains('folder-mode')
      ? drop.querySelector('#childName, #folderSearch:not([hidden])')
      : drop.querySelector('.fsearch input');
    field?.focus({preventScroll:true});
  }
  function purposesBar() {
    const group = element('div', 'sj-purpose');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', '收取用途');
    labels.forEach((label, i) => {
      const choice = button('', 'purpose');
      choice.dataset.purpose = i;
      choice.setAttribute('aria-pressed', String(i === 0));
      choice.innerHTML = ic(symbols[i], 20);
      choice.append(element('span', '', label));
      choice.onmousedown = e => e.preventDefault();
      choice.onclick = () => { setMode(i); focusField(); };
      group.append(choice);
    });
    group.onkeydown = e => {
      if (e.isComposing || e.keyCode === 229 || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      const step = e.key === 'ArrowRight' ? 1 : -1;
      const next = (Number(e.target.dataset.purpose) + step + labels.length) % labels.length;
      setMode(next);
      group.querySelector('[data-purpose="'+next+'"]').focus({preventScroll:true});
    };
    return group;
  }
  function row(id, caption) {
    const name = projectName(id);
    const line = element('div', 'frow');
    line.dataset.pid = id;
    const pin = button('', '', 'Pin');
    pin.className = 'fpin';
    pin.dataset.pin = id;
    pin.classList.toggle('filled', pinnedIds.includes(id));
    pin.title = pinnedIds.includes(id) ? '取消置顶' : '置顶';
    pin.setAttribute('aria-label', pin.title + ' ' + name);
    pin.insertAdjacentHTML('afterbegin', dot(id));
    window.sjFolderStars.placeMarker(pin,id);
    const pick = button('');
    pick.dataset.to = id;
    pick.dataset.mode = '0';
    pick.title = name;
    pick.setAttribute('aria-label', name + ' · ' + labels[mode()]);
    pick.append(element('span', '', caption));
    line.append(pin, pick);
    return line;
  }
  function notice(body, label) {
    const heading = element('div', 'fgtitle', label);
    heading.setAttribute('role', 'status');
    body.append(heading);
    return heading;
  }
  function common(body, ids, glyph, title, hint, projectRow) {
    const section = element('section', 'sj-pick-row');
    section.setAttribute('aria-label', title);
    const mark = element('span', 'sj-list-mark');
    mark.title = title;
    mark.innerHTML = ic(glyph, 16);
    section.append(mark, ...ids.map(projectRow));
    if (!ids.length) section.append(element('span', 'fnothing', hint));
    body.append(section);
  }
  function render(root, choose, create, createTyped) {
    const finder = element('div', 'finder');
    const searchBar = element('div', 'fsearch');
    const input = element('input', '');
    input.type = 'text';
    input.autocomplete = 'off';
    input.maxLength = 180;
    input.placeholder = '输入项目名、首拼或客户 / 子项目';
    input.setAttribute('aria-label', '搜索项目');
    const clear = button('', 'clear', 'X');
    clear.setAttribute('aria-label', '清除搜索');
    searchBar.innerHTML = ic('Search', 18);
    searchBar.append(input, clear);
    const body = element('div', 'fbody dgrid');
    const foot = element('div', 'ffoot');
    const toggle = button('', 'all');
    const add = button('新建项目', 'new', 'Plus');
    const unspecified = button('未分类', 'none');
    foot.append(toggle, add, unspecified);
    finder.append(searchBar, body, foot);
    root.replaceChildren(finder);
    root.before(purposesBar());
    const cancel = drop.querySelector('.lead .cancel');
    cancel.innerHTML = ic('X', 16);
    cancel.title = '取消收取';
    cancel.setAttribute('aria-label', cancel.title);

    let captions = [];
    const projectRow = id => row(id, captions[id]);
    let page = 0, browse = false, conflict = null, composing = false;
    let ids = [], cursor = -1, fuzzy = false, conflictName = false, single = false;
    function highlight() {
      const buttons = [...body.querySelectorAll('.frow [data-to]')];
      window.sjSuggestions.markCandidate(input,body,buttons,buttons[cursor]);
    }
    function replacement() {
      notice(body, '替换一个置顶项目，将「' + projectName(conflict) + '」放在它的位置');
      for (const id of pinnedIds) {
        const swap = button(projectName(id));
        swap.dataset.swap = id;
        swap.className = 'swap';
        body.append(swap);
      }
    }
    function resultTitle(raw, pending, count) {
      if (pending) return '输入中 · 选字后确认';
      if (conflictName) return single ? '客户简称相同 · Tab 补全后回车确认' : '客户简称相同 · 请补全公司名或点选';
      if (fuzzy) return '相似项目 · Tab 采纳，回车按原字新建';
      if (!count) return raw ? '没有匹配的项目 · 回车按原字新建' : '还没有项目';
      if (!raw) return '全部项目 · ' + count;
      return cursor < 0 ? count + ' 个匹配 · 点选或用 ↑ ↓ 选择后回车' : '';
    }
    function matches(raw, pending) {
      const result = raw ? window.sjSuggestions.projectMatches(raw, pending) :
        {ids:projects.map((_, id) => id), fuzzy:false};
      const count = result.ids.length;
      fuzzy = !!result.fuzzy;
      conflictName = !!result.conflict;
      single = count === 1;
      const pages = Math.max(1, Math.ceil(count / pageSize));
      page = Math.min(page, pages - 1);
      ids = result.ids.slice(page * pageSize, (page + 1) * pageSize);
      const exact = raw ? ids.indexOf(result.exact) : -1;
      if (raw && !pending) cursor = exact >= 0 ? exact : (single || fuzzy) && !conflictName ? 0 : -1;
      const issue = !pending && !conflictName && result.draft?.error;
      const label = issue || resultTitle(raw, pending, count);
      if (label || pages > 1) {
        const heading = notice(body, label || '匹配项目 · ' + count);
        if (pages > 1) {
          const pager = element('span', 'pager');
          const prev = button('‹', 'prev'), next = button('›', 'next');
          prev.setAttribute('aria-label', '上一页');
          next.setAttribute('aria-label', '下一页');
          prev.disabled = !page;
          next.disabled = page + 1 >= pages;
          pager.append(prev, (page + 1) + ' / ' + pages, next);
          heading.append(pager);
        }
      }
      body.append(...ids.map(projectRow));
      if (raw && !pending && result.exact < 0 && !result.draft.error) {
        const createButton = button('新建「' + result.draft.label + '」', 'create', 'Plus');
        createButton.className = 'fcreate';
        body.append(createButton);
      }
    }
    function draw(event) {
      const raw = input.value.trim();
      ids = []; cursor = -1; fuzzy = false; conflictName = false; single = false;
      input.removeAttribute('aria-invalid');
      captions = window.sjSuggestions.projectLabels();
      clear.hidden = !raw;
      body.replaceChildren();
      body.scrollTop = 0;
      const full = browse || !!raw || conflict !== null;
      toggle.dataset.cmd = full ? 'back' : 'all';
      toggle.textContent = conflict !== null ? '取消替换' : full ? '返回常用' : '全部项目 ' + projects.length;
      if (!full) toggle.insertAdjacentHTML('afterbegin', ic('AllProjects', 15));
      add.hidden = unspecified.hidden = conflict !== null;
      if (conflict !== null) replacement();
      else if (full) matches(raw, composing || event?.isComposing);
      else if (!projects.length) {
        notice(body, '还没有项目 · 输入项目名后按回车创建');
        body.append(element('span', 'fnothing', '也可以先收进「未分类」，稍后再整理'));
      } else {
        const pins = pinnedIds.slice(0, 3), recent = recentList();
        ids = [...pins, ...recent];
        common(body, pins, 'Pin', '置顶', '点项目前的文件夹可置顶',projectRow);
        common(body, recent, 'Clock3', '最近使用', '最近使用的项目会显示在这里',projectRow);
      }
      body.classList.toggle('many', full && ids.length > 3);
      body.classList.toggle('long-names', ids.some(id => window.sjSuggestions.wideLabel(captions[id])));
      highlight();
    }
    function pin(id) {
      if (pinnedIds.includes(id)) pinnedIds = pinnedIds.filter(p => p !== id);
      else if (pinnedIds.length < 3) pinnedIds.push(id);
      else conflict = id;
      syncKeys();
    }
    finder.onclick = e => {
      const b = e.target.closest('button');
      if (!b || b.disabled || !finder.contains(b)) return;
      e.stopPropagation();
      const {cmd, to, pin:target, swap} = b.dataset;
      if (to != null) return choose(Number(to), mode());
      if (cmd === 'none') return choose(-2, mode());
      if (cmd === 'new' || cmd === 'create') return create(mode());
      if (target != null) pin(Number(target));
      else if (swap != null && conflict !== null) {
        pinnedIds = pinnedIds.map(id => id === Number(swap) ? conflict : id);
        conflict = null;
        syncKeys();
      } else if (conflict !== null) conflict = null;
      else if (cmd === 'prev' || cmd === 'next') page += cmd === 'prev' ? -1 : 1;
      else if (cmd === 'all' || cmd === 'back' || cmd === 'clear') {
        browse = cmd === 'all'; page = 0; input.value = '';
      } else return;
      draw(); input.focus({preventScroll:true});
    };
    window.sjSuggestions.retainImeTarget(input, body, 'button[data-to]', flag => { composing = flag; });
    input.oninput = e => { browse = false; conflict = null; page = 0; draw(e); };
    shortcuts.set(finder,(id,e)=>{
      if(composing || conflict!==null || !popup.hidden || e.repeat)return;
      choose(id,e.shiftKey ? 1 : mode());
    });
    function handledShortcut(e) {
      if (composing || e.isComposing || e.keyCode === 229) {e.stopPropagation();return true;}
      if (conflict !== null || !popup.hidden) return true;
      if (e.altKey && !e.ctrlKey && !e.metaKey && /^[123]$/.test(e.key)) {
        e.preventDefault();e.stopPropagation();
        const id = activeProjects[Number(e.key)-1];
        if (id != null) commitSlot(id,e);
        return true;
      }
      return e.altKey || e.shiftKey || e.metaKey || (e.ctrlKey && e.key !== 'Enter');
    }
    function moveCursor(direction) {
      if (!ids.length) return;
      cursor = cursor < 0 ? (direction > 0 ? 0 : ids.length-1) : (cursor+ids.length+direction)%ids.length;
      highlight();
    }
    input.onkeydown = e => {
      if (handledShortcut(e)) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        moveCursor(e.key === 'ArrowDown' ? 1 : -1);
      } else if (e.key === 'Tab' && input.value.trim() && (cursor >= 0 || single)) {
        e.preventDefault();
        if (e.repeat) return;
        input.value = projectName(ids[cursor < 0 ? 0 : cursor]);
        input.dispatchEvent(new Event('input'));
      } else if (e.key === 'Enter') {
        e.preventDefault();e.stopPropagation();
        if (e.repeat) return;
        const purpose = e.ctrlKey ? 1 : mode();
        if (!conflictName && input.value.trim() && (!ids.length || fuzzy)) return createTyped(purpose);
        if (cursor >= 0) return choose(ids[cursor], purpose);
        input.placeholder = '请先选择项目或输入名称';
      }
    };
    draw();
    if (!drag) input.focus({preventScroll:true});
  }
  window.sjPicker = {render, mode, setMode, commitSlot};
};
