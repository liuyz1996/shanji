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
    input.maxLength = 180;
    const body = finder.querySelector('.fbody');

    let composing = false, fuzzy = false, rows = [], cursor = 0;
    function highlight() {
      rows.forEach((r,i) => r.classList.toggle('focus', i === cursor));
      rows[cursor]?.scrollIntoView({block:'nearest'});
    }
    function creationButton(query, pending) {
      const create = body.querySelector('[data-cmd=create]');
      if (!create) return null;
      const draft = pending ? null : projectPlan(query);
      if (!draft || draft.error || draft.id >= 0) {
        create.remove();
        return null;
      }
      if (draft.preview) create.textContent = '新建「' + draft.label + '」';
      return create;
    }
    function suggest(event) {
      rows = [];
      cursor = 0;
      const pending = composing || event.isComposing;
      const query = composingQuery(input.value.trim(),pending);
      const create = creationButton(query, pending);
      // Keep the standard picker, pagination and pinned slots for ordinary hits.
      if (!query || body.querySelector('.frow') || !body.querySelector('.fnothing')) return;
      const result = projectMatches(query,pending);
      const ids = result.ids;
      fuzzy = result.fuzzy;
      if (!ids.length) {
        if (result.conflict) body.querySelector('.fnothing').textContent='客户简称相同，请补全客户名称';
        return;
      }
      const heading = document.createElement('div');
      heading.className = 'fgtitle';
      if (pending) heading.textContent = '输入中 · 选字后确认';
      else if (result.conflict) heading.textContent = '客户简称相同 · Tab 补全或点选';
      else if (fuzzy) heading.textContent = '相似项目 · Tab 采纳，回车按原字新建';
      else heading.textContent = '匹配项目 · 回车选择';
      rows = ids.slice(0,limit).map(id => suggestion(id, importing));
      body.replaceChildren(heading, ...rows);
      if (create) body.append(create);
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
    function newProjectRequested(event) {
      return event.key === 'Enter' && input.value.trim() &&
        body.querySelector('.fnothing') && !body.querySelector('.frow');
    }
    input.addEventListener('keydown', event => {
      if (intercept(event)) return;
      if (event.altKey || event.metaKey || event.shiftKey) return;
      if (newProjectRequested(event)) {
        event.stopImmediatePropagation();
        event.preventDefault();
        createTyped(0);
        return;
      }
      if (!rows[cursor]?.isConnected) return;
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
    const draft = projectPlan(query);
    const conflict = sharedCustomer(query) && draft.id < 0;
    const parts = route(query);
    // Explicit paths refer to siblings of the selected parent. An unrelated
    // customer with the same product must never consume another owner's input.
    if (parts.length > 1 && draft.id >= 0) return {ids:[draft.id],exact:draft.id,draft};
    const direct = pendingOrder(query);
    const result = match(query);
    const ranked = result.matches.map(hit => hit.p.id);
    const fuzzy = !direct.length && !!result.fuzzy && draft.id < 0 && !conflict;
    let ids = [...new Set(direct.length && result.fuzzy ? direct : [...direct, ...ranked])];
    if (conflict) {
      ids = ids.filter(id=>key(parts[0]).startsWith(key(clientStem(route(projects[id])[0] || ''))));
    } else if (parts.length > 1 && draft.parts) {
      const parent = pathKey(draft.parts.slice(0,-1));
      ids = ids.filter(id=>pathKey(route(projects[id]).slice(0,-1))===parent);
    }
    if (draft.id >= 0) ids = [draft.id,...ids.filter(id=>id!==draft.id)];
    return {ids, exact:draft.id, fuzzy, conflict, draft};
  }
  // Short labels are purely visual. Every button routes by the original id
  // and keeps the full project name or path as its accessible description.
  const clientStem = name => name.replace(fullSuffix, '') || name;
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
  const route = text => text.split(/\s*[/\\›>＞／]\s*/).map(s=>s.trim()).filter(Boolean);
  const key = text => text.normalize('NFKC').toLowerCase().replace(/\s+/g,'');
  const pathKey = segments => segments.map(key).join('/');
  const fullSuffix = /(?:科技|电子|电器|制造|光电|电气|技术|实业|智能|照明|集团|有限公司|股份公司)$/;
  // Retain the exact user-entered punctuation. Two siblings can have names
  // whose pinyin or compact search keys coincide without being the same item.
  const conflicts = new WeakMap();
  function ownerConflict(owners, query) {
    const first = route(query)[0];
    if (!first || fullSuffix.test(first)) return false;
    if (!conflicts.has(owners)) {
      const names = new Set(), stems = new Set(), repeated = new Set();
      for (const name of owners) {
        const stem = ProjectSearch.compact(clientStem(name));
        names.add(ProjectSearch.compact(name));
        if (stem.length >= 2 && stems.has(stem)) repeated.add(stem);
        stems.add(stem);
      }
      conflicts.set(owners, {names:[...names], repeated:[...repeated]});
    }
    const q = ProjectSearch.compact(first);
    const {names,repeated} = conflicts.get(owners);
    return repeated.some(s=>q.startsWith(s)) && !names.some(s=>q.startsWith(s));
  }
  let book;
  function directory() {
    if (book && book.names.length === projects.length &&
      projects.every((name,i)=>book.names[i]===name)) return book;
    const roots = new Map(), paths = new Map(), joined = new Map();
    function register(label,entry) {
      const k = key(label);
      if (!joined.has(k)) joined.set(k,entry);
      else if (joined.get(k) !== entry) joined.set(k,null);
    }
    for (const [id, name] of projects.entries()) {
      const parts = route(name);
      if (!parts.length) continue;
      const root = key(parts[0]);
      if (!roots.has(root)) roots.set(root,{name:parts[0],children:false});
      if (parts.length > 1) roots.get(root).children = true;
      const entry = {id,parts};
      paths.set(pathKey(parts),entry);
      if (parts.length > 1) {
        register(parts.join(''),entry);
        register(clientStem(parts[0]) + parts.slice(1).join(''),entry);
      }
    }
    const owners = new Set([...roots.values()].map(r=>r.name));
    book = {names:projects.slice(),roots,paths,owners,joined};
    return book;
  }
  function sharedCustomer(query) {
    return ownerConflict(directory().owners, query);
  }
  function resolveRoot(parts, roots) {
    const first = key(parts[0]);
    if (roots.has(first)) return [roots.get(first).name,...parts.slice(1)];
    if (fullSuffix.test(parts[0])) return parts;
    let best = null;
    for (const {name,children} of roots.values()) {
      const short = clientStem(name);
      if (!children && short === name) continue;
      for (const prefix of [name,short]) {
        const label = key(prefix);
        if (label.length < 2 || !first.startsWith(label)) continue;
        if (parts.length > 1 && label !== first) continue;
        if (!best || best.length < label.length) best = {name,length:label.length};
      }
    }
    if (!best) return parts;
    let end = 0;
    for (const c of parts[0]) {
      end += c.length;
      if (key(parts[0].slice(0,end)).length >= best.length) break;
    }
    const rest = parts[0].slice(end).trim();
    return [best.name, ...(rest ? [rest] : []), ...parts.slice(1)];
  }
  // The workspace stores project IDs as array offsets. Only append missing
  // virtual levels, never reorder a prior ID or turn a label into a disk path.
  function projectPlan(raw) {
    const value = raw.trim(), input = route(value);
    if (!input.length) return {id:-1, error:value ? '请输入项目名称' : '', preview:''};
    if (/^(?:[a-z]:[\\/]|[\\/]{2})/i.test(value)) return {id:-1,error:'这是本机路径，请切到文件夹确认'};
    const {paths,roots,owners,joined} = directory();
    const literal = paths.get(pathKey(input));
    if (!literal && ownerConflict(owners,value)) return {id:-1, error:'客户简称相同，请补全客户名称'};
    const compressed = input.length === 1 ? joined.get(key(value)) : null;
    const parts = literal?.parts || compressed?.parts || resolveRoot(input,roots);
    const existing = paths.get(pathKey(parts));
    const additions = [];
    let prefix = [];
    for (const part of parts) {
      prefix.push(part);
      const hit = paths.get(pathKey(prefix));
      if (hit) prefix = hit.parts.slice();
      else additions.push(prefix.join(' / '));
    }
    const label = prefix.join(' / ');
    return {id:existing?.id ?? -1, label, additions, parts:prefix,
      preview:prefix.length > 1 ? (existing ? '已有项目 · ' : '将归入 · ') + label : ''};
  }
  function ensureProject(raw) {
    const plan = projectPlan(raw);
    if (plan.id >= 0) return plan.id;
    if (!plan.additions?.length) return -1;
    projects.push(...plan.additions);
    return projects.length - 1;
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
  // Only index rows from the user's approved search roots. Keep IDs supplied
  // by Qt. Display names and approximate spelling never become file paths.
  const folderCache = new WeakMap();
  function folderDirectory(data) {
    if (folderCache.has(data)) return folderCache.get(data);
    const roots = new Set(data.roots.map(row=>row.path));
    const paths = new Map(data.rows.map(row=>[row.path,row]));
    const owners = new Set();
    const rows = data.rows.map((row,index)=>{
      const names = [row.name];
      let parent = row.path;
      while (!roots.has(parent)) {
        parent = parent.slice(0,parent.lastIndexOf('\\'));
        const owner = paths.get(parent);
        if (!owner) break;
        if (roots.has(parent) && !fullSuffix.test(owner.name) && names.length>1) break;
        names.unshift(owner.name);
      }
      owners.add(names[0]);
      const top = roots.has(row.path.slice(0,row.path.lastIndexOf('\\')));
      if (top) owners.add(row.name);
      const alias = [clientStem(names[0]), ...names.slice(1)];
      const tokens = [...new Set([row.name,names.join(''),alias.join('')].map(key))];
      const codes = tokens.map(initials);
      return {...row,index,names,alias,tokens,codes,top,root:roots.has(row.path)};
    });
    const shorten = ownerAliases(owners);
    const counts = new Map();
    for (const row of rows) {
      const [customer,...parts] = row.names;
      const standalone = row.top && roots.size === 1 && !fullSuffix.test(customer);
      row.label = standalone ? row.name : [parts.length ? shorten(customer) : customer,...parts].join(' › ');
      counts.set(row.label,(counts.get(row.label)||0)+1);
    }
    for (const row of rows) row.detail = counts.get(row.label)>1 || wideLabel(row.label);
    const clients = new Map();
    for (const row of rows) {
      if (row.root || row.top) clients.set(key(row.name),{name:row.name,children:false});
    }
    for (const row of rows) {
      const parent = clients.get(key(row.names[0]));
      if (parent && !row.top && row.names.length>1) parent.children = true;
    }
    const result = {rows,owners,clients,sounds:new Map()};
    folderCache.set(data,result);
    return result;
  }
  function folderCandidate(row) {
    if (!row.candidate) {
      let entry = null;
      for (const name of row.names) entry = ProjectSearch.project(row.index,entry,name,'','');
      entry.number = '';
      row.candidate = entry;
    }
    return row.candidate;
  }
  // On a large scan, avoid running the full edit-distance matcher on
  // every unrelated directory for each keystroke. Each glyph contributes
  // all possible readings. The offline matcher still decides every result.
  function plausibleFolders(directory, pool, raw) {
    if (pool.length < 150 || !globalThis.pinyinPro) return pool;
    const word = Array.from(ProjectSearch.compact(raw));
    const han = c=>/\p{Script=Han}/u.test(c);
    const normalize = s=>s.replace(/l/g,'n');
    function readings(c) {
      if (!han(c)) return [normalize(c)];
      if (!directory.sounds.has(c)) {
        const variants = pinyinPro.pinyin(c,{multiple:true,type:'array',toneType:'none',v:true});
        directory.sounds.set(c,variants.map(normalize));
      }
      return directory.sounds.get(c);
    }
    function collect(row) {
      const starts = new Set(), all = new Set(['h','g']);
      for (const c of key(row.names.join(''))) {
        for (const py of readings(c)) {
          starts.add(py[0]);
          for (const letter of py) all.add(letter);
        }
      }
      return {starts,all};
    }
    const allowance = Number((word.length>=3 && word.every(han)) || /^[a-z]{5,}$/.test(raw));
    const needs = word.map((c,i)=>({start:i===0 || han(c), keys:readings(c).map(py=>py[0])}));
    return pool.filter(row=>{
      row.phonetics ??= collect(row);
      let misses = 0;
      for (const need of needs) {
        const set = need.start ? row.phonetics.starts : row.phonetics.all;
        if (!need.keys.some(c=>set.has(c)) && ++misses > allowance) return false;
      }
      return true;
    });
  }
  function folderSearch(directory, raw) {
    const {rows,owners} = directory;
    const sort = (a,b)=>a.recent-b.recent;
    if (!raw) return {matches:rows.slice().sort(sort)};
    const path = raw.replace(/\//g,'\\').toLowerCase();
    const absolute = rows.find(row=>row.path.toLowerCase()===path);
    if (absolute) return {matches:[absolute],exact:absolute};
    const parts = route(raw);
    const shared = ownerConflict(owners, raw);
    const q = key(parts.join(''));
    const prefix = pathKey(parts.slice(0,-1));
    const pool = parts.length > 1 ? rows.filter(row=>{
      return [row.names,row.alias].some(levels=>pathKey(levels.slice(0,-1))===prefix);
    }) : rows;
    if (!q || !pool.length) return {matches:[],shared};
    const exact = pool.filter(row=>row.tokens.includes(q));
    const prefixes = pool.filter(row=>!row.tokens.includes(q) &&
      (row.tokens.some(t=>t.includes(q)) || row.codes.some(t=>t.startsWith(q))));
    if (exact.length || prefixes.length) {
      return {matches:exact.sort(sort).concat(prefixes.sort(sort)),shared,
        exact:exact.length===1 ? exact[0] : null};
    }
    // Full/mixed pinyin and close spellings share the offline prototype
    // matcher. Construct pronunciation data only after a simple lookup misses.
    const possible = plausibleFolders(directory,pool,q);
    const result = ProjectSearch.search(possible.map(folderCandidate),parts.join(''),null,[]);
    const matches = result.matches.map(hit=>rows[hit.p.id]);
    return {matches,shared,fuzzy:!!result.fuzzy};
  }
  function folderPlan(directory,raw) {
    const {rows,owners} = directory;
    if (ownerConflict(owners,raw)) return {error:'客户简称相同，请先补全客户名称'};
    let parts = route(raw);
    const error = '请在搜索范围内选定上级目录，输入新文件夹名称';
    if (parts.some(name=>name==='.'||name==='..')) return {error};
    if (/^[a-z]:/i.test(raw)) {
      const text = raw.replace(/\//g,'\\'), lower = text.toLowerCase();
      const parent = rows.filter(row=>lower===row.path.toLowerCase() ||
        lower.startsWith(row.path.toLowerCase()+'\\')).sort((a,b)=>b.path.length-a.path.length)[0];
      return parent ? {parent, levels:route(text.slice(parent.path.length))} : {error};
    }
    if (/^[\\/]/.test(raw)) {
      return {error};
    }
    // A known customer prefix may only suggest a parent. The rendered
    // confirmation still names the full directory and preserves the literal suffix.
    if (parts.length) parts = resolveRoot(parts,directory.clients);
    for (let i=parts.length-1; i>0; i--) {
      const prefix = pathKey(parts.slice(0,i));
      const parents = rows.filter(row=>pathKey(row.names)===prefix || pathKey(row.alias)===prefix ||
        (row.top && [key(row.name),key(clientStem(row.name))].includes(prefix)));
      if (parents.length>1) return {error:'上级文件夹重名，请先选定完整目录'};
      if (parents.length) return {parent:parents[0],levels:parts.slice(i)};
    }
    const roots = rows.filter(row=>row.root);
    return {parent:roots.length===1 ? roots[0] : null, levels:parts};
  }
  window.sjSuggestions = {folderDirectory, folderSearch, folderPlan, projectPlan, ensureProject, install, composingQuery, retainImeTarget, projectMatches, projectLabels, ownerAliases, wideLabel, sharedCustomer, ownerConflict};
})();
