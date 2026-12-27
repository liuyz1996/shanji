// Additional project matches use the same offline dictionary and ranking as the
// approved prototype. Leave the live input (and Windows IME) in charge of its text.
(() => {
  const limit = 6;
  const composingQuery = (text, composing) =>
    composing ? text.replace(/([a-z])['’](?=[a-z])/gi, '$1') : text;

  function index() {
    let cached = [];
    return query => {
      cached = projects.map((name, id) => {
        if (cached[id]?.fullName === name) return cached[id];
        // The desktop still stores a flat, stable project id. Recognize explicit
        // path separators for matching without changing names in the workspace.
        const parts = name.split(/\s*[/\\›>]\s*/).filter(Boolean);
        let entry = null;
        for (const part of parts.length ? parts.slice(0, 3) : [name]) {
          entry = ProjectSearch.project(id, entry, part, '', '');
        }
        if (parts.length > 3) entry = ProjectSearch.project(id, entry, parts.slice(3).join(' / '), '', '');
        entry.fullName = name;
        // The desktop database has no stable, user-visible project numbers.
        entry.number = '';
        return entry;
      });
      return ProjectSearch.search(cached, query, null, [...pinnedIds, ...usedIds]);
    };
  }

  function suggestion(id, importing) {
    const row = document.createElement('div');
    row.className = 'frow';
    row.dataset.pid = id;
    const button = (mode, html) => {
      const item = document.createElement('button');
      item.type = 'button';
      item.dataset.to = id;
      item.dataset.mode = mode;
      item.setAttribute('aria-label', projectName(id) + ' · ' + purposes[mode]);
      item.innerHTML = html;
      row.append(item);
    };
    button(0,dot(id) + '<span>' + esc(projectName(id)) + '</span>' +
      (importing ? '<small>资料</small>' : ''));
    if (importing) {
      button(1, ic('SquareCheckBig',14) + '待办');
      button(2, ic('Star',14) + '收藏');
    }
    return row;
  }

  // When the IME adds syllable separators, preview the same order the
  // normal picker will show on commit. Never replace the actual input value.
  function pendingOrder(text) {
    const q = norm(text);
    if (!q) return [];
    const rank = (name, id) => {
      const n = norm(name), key = seedProjects[id]?.[1] || initials(n);
      if (n === q) return 0;
      if (n.startsWith(q)) return 1;
      if (key === q) return 2;
      if (n.includes(q)) return 3;
      if (key.startsWith(q)) return 4;
      return key.includes(q) ? 5 : 9;
    };
    return projects.map((name,id) => ({id, rank:rank(name,id)}))
      .filter(item => item.rank < 9).sort((a,b) => a.rank - b.rank).map(item => item.id);
  }

  // Windows can commit the preedit *before* Chromium delivers pointerdown.
  // Coalesce the last input with compositionend. Keep the displayed rows alive
  // for the incoming click. A normal keystroke always sees the committed query.
  function retainImeTarget(input, body, selector, setComposing) {
    let timer = 0, holding = false, composing = false;
    const clear = () => { clearTimeout(timer); timer = 0; };
    const refresh = () => {
      clear();
      if (input.isConnected && !input.closest('[hidden]')) {
        input.dispatchEvent(new Event('input'));
      }
    };
    function defer(delay) {
      clear();
      timer = setTimeout(refresh,delay);
    }
    input.addEventListener('compositionstart', () => {
      composing = true;
      setComposing(true);
    });
    input.addEventListener('input', event => {
      if (holding) {
        event.stopImmediatePropagation();
        return;
      }
      const finalInput = timer && !composing && event.inputType?.startsWith('insert');
      if ((event.isComposing || finalInput) && body.querySelector(selector)) {
        event.stopImmediatePropagation();
        defer(composing ? 36 : 160);
      } else clear();
    },true);
    input.addEventListener('compositionend', () => {
      composing = false;
      setComposing(false);
      if (holding) return;
      if (timer) defer(160);
      else refresh();
    });
    input.addEventListener('keydown', event => {
      if (timer && !composing && !event.isComposing && event.keyCode !== 229) refresh();
    },true);
    body.addEventListener('pointerdown', event => {
      if ((!timer && !composing) || holding || event.button !== 0 || !event.target.closest(selector)) return;
      clear();
      holding = true;
      const release = () => {
        holding = false;
        window.removeEventListener('pointerup',release,true);
        window.removeEventListener('pointercancel',release,true);
        window.removeEventListener('blur',release);
        defer(0);
      };
      window.addEventListener('pointerup',release,true);
      window.addEventListener('pointercancel',release,true);
      window.addEventListener('blur',release);
    },true);
    body.addEventListener('mousedown', event => {
      if ((holding || composing) && event.button === 0 && event.target.closest(selector)) {
        event.preventDefault();
      }
    });
  }

  function install(finder, importing, choose, createTyped) {
    const input = finder.querySelector('.fsearch input');
    const body = finder.querySelector('.fbody');
    // Reuse the same name-index cache as quick capture. The lookup rechecks
    // every name and refreshes priorities on each invocation.
    const search = match;
    let composing = false, fuzzy = false, rows = [], cursor = 0;
    function highlight() {
      rows.forEach((r,i) => r.classList.toggle('focus', i === cursor));
      rows[cursor]?.scrollIntoView({block:'nearest'});
    }
    function suggest(event) {
      rows = [];
      cursor = 0;
      const pending = composing || event.isComposing;
      const create = body.querySelector('[data-cmd=create]');
      if (pending) create?.remove();
      const query = composingQuery(input.value.trim(),pending);
      // Keep the standard picker, pagination and pinned slots for ordinary hits.
      if (!query || body.querySelector('.frow') || !body.querySelector('.fnothing')) return;
      let ids = pending ? pendingOrder(query) : [];
      fuzzy = false;
      if (!ids.length) {
        const result = search(query);
        if (!result.matches.length) return;
        ids = result.matches.map(m => m.p.id);
        fuzzy = result.fuzzy;
      }
      const heading = document.createElement('div');
      heading.className = 'fgtitle';
      if (pending) heading.textContent = '输入中 · 选字后确认';
      else if (fuzzy) heading.textContent = '相似项目 · Tab 采纳，回车按原字新建';
      else heading.textContent = '匹配项目 · 回车选择';
      rows = ids.slice(0,limit).map(id => suggestion(id, importing));
      body.replaceChildren(heading, ...rows);
      if (create && !pending) body.append(create);
      highlight();
    }
    retainImeTarget(input,body,'button[data-to]', value => { composing = value; });
    input.addEventListener('input', suggest);
    function intercept(event) {
      if (composing || event.isComposing || event.keyCode === 229) {
        event.stopImmediatePropagation();
        return true;
      }
      if (event.key === 'Enter' && (event.repeat || event.altKey || event.metaKey || event.shiftKey)) {
        event.preventDefault();
        event.stopImmediatePropagation();
        return true;
      }
      return false;
    }
    input.addEventListener('keydown', event => {
      if (intercept(event)) return;
      if (!rows[cursor]?.isConnected || event.altKey || event.metaKey || event.shiftKey) return;
      if (event.ctrlKey && event.key !== 'Enter') return;
      if (!['Tab','Enter','ArrowDown','ArrowUp'].includes(event.key)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const id = Number(rows[cursor].dataset.pid);
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        cursor = (cursor + (event.key === 'ArrowDown' ? 1 : -1) + rows.length) % rows.length;
        highlight();
      } else if (event.key === 'Tab') {
        input.value = projectName(id);
        input.dispatchEvent(new Event('input'));
      } else if (!event.repeat) {
        const mode = importing && event.ctrlKey ? 1 : 0;
        if (fuzzy) createTyped(mode);
        else choose(id,mode);
      }
    },true);
  }
  const match = index();
  function projectMatches(raw, composing) {
    const query = composingQuery(raw, composing);
    // Prefer direct names and initials consistently both before and after
    // the Windows IME commits a syllable sequence. Never reshuffle the
    // candidate under a pending click when the spelling has not changed.
    const direct = pendingOrder(query);
    const result = match(query);
    const ranked = result.matches.map(hit => hit.p.id);
    const ids = [...new Set(direct.length && result.fuzzy ? direct : [...direct, ...ranked])];
    // Preserve intentionally distinct punctuation and customer labels.
    const literal = projects.findIndex(name => norm(name) === norm(query));
    if (literal >= 0) return {ids:[literal, ...ids.filter(id => id !== literal)], fuzzy:false};
    return {ids, fuzzy:!direct.length && result.fuzzy};
  }
  // Short labels are purely visual. Every button routes by the original id
  // and keeps the full project name or path as its accessible description.
  const clientStem = name => name.replace(/(科技|电子|电器|制造|光电|电气|技术|实业|智能|照明)$/, '');
  function ownerAliases(owners) {
    const short = new Map(), count = new Map();
    for (const name of new Set(owners)) {
      const stem = clientStem(name);
      const alias = stem.length >= 2 ? stem : name;
      short.set(name, alias);
      count.set(alias, (count.get(alias) || 0) + 1);
    }
    return name => count.get(short.get(name)) === 1 ? short.get(name) : name;
  }
  const route = text => text.split(/\s*[/\\›>＞]\s*/).filter(Boolean);
  // Even when just one of two customers has the requested child folder,
  // a shared short name must not silently route a new piece of information.
  function ownerConflict(owners, query) {
    const q = ProjectSearch.compact(query);
    const stems = new Set();
    for (const name of owners) {
      const stem = ProjectSearch.compact(clientStem(name));
      if (name && q.startsWith(ProjectSearch.compact(name))) return false;
      if (stem.length < 2 || !q.startsWith(stem)) continue;
      if (stems.has(stem)) return true;
      stems.add(stem);
    }
    return false;
  }
  function sharedCustomer(query) {
    const roots = new Set(projects.map(route).filter(parts => parts.length > 1).map(parts => parts[0]));
    return ownerConflict(roots, query);
  }
  function projectLabels() {
    const paths = projects.map(route);
    const shorten = ownerAliases(paths.filter(parts => parts.length > 0).map(parts => parts[0]));
    return paths.map((parts, i) => parts.length > 1
      ? [shorten(parts[0]), ...parts.slice(1)].join(' › ') : projects[i]);
  }
  function wideLabel(text) {
    const width = Array.from(text).reduce((total, c) =>
      total + (/\s/.test(c) ? 0.28 : /[›A-Za-z0-9]/.test(c) ? 0.64 : 1), 0);
    return width > 7.7;
  }
  window.sjSuggestions = {install, composingQuery, retainImeTarget, projectMatches, projectLabels, ownerAliases, wideLabel, sharedCustomer, ownerConflict};
})();
