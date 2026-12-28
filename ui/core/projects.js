/* exported barUI */
const norm = s => s.normalize('NFKC').toLowerCase().replace(/[\s·_-]/g, '');
const col = new Intl.Collator('zh-CN-u-co-pinyin'), bands = Array.from('阿八嚓搭蛾发旮哈击喀垃妈拿哦啪期然撒塌挖昔压匝'),
  letters = 'abcdefghjklmnopqrstwxyz';

function initials(s) {
  return Array.from(norm(s)).map(c => {
    if (!/[\u4e00-\u9fff]/.test(c)) {
      return c;
    }
    const i = bands.findLastIndex(b => col.compare(c, b) >= 0);
    return letters[Math.max(0, i)];
  }).join('');
}

function syncKeys() {
  activeProjects = [...pinnedIds, ...usedIds.filter(p => !pinnedIds.includes(p))].slice(0, 3);
}

function recentP(p) {
  if (p >= 0) {
    usedIds = [p, ...usedIds.filter(x => x != p)];
  }
  syncKeys();
}

function recentList() {
  return usedIds.filter(p => !pinnedIds.includes(p)).slice(0, 3);
}

function selectP(p) {
  project = p;
  origin = '';
  recentP(p);
  search.value = '';
  render();
  list.scrollTop = 0;
  open();
}

// Project switching, moving a card, and assigning a task use this chooser.
// The quick import flow installs its own picker through mountImporting.
function projectRow(id, current, importing) {
  const pinned = pinnedIds.includes(id);
  const name = esc(projectName(id));
  const label = pinned ? '取消置顶' : '置顶';
  const action = (mode, text) =>
    '<button type="button" data-to="' + id + '" data-mode="' + mode +
    '" aria-label="' + name + ' · ' + purposes[mode] + '">' + text + '</button>';
  const item = dot(id) + '<span title="' + name + '">' + name + '</span>';
  const mark = importing ? '<small>资料</small>' : current === id ? ic('Check', 15) : '';
  const options = importing ?
    action(1, ic('SquareCheckBig', 14) + '待办') + action(2, ic('Star', 14) + '收藏') : '';
  return '<div class="frow ' + (id === current ? 'current' : '') + '" data-pid="' + id + '">' +
    '<button type="button" class="fpin ' + (pinned ? 'filled' : '') + '" data-pin="' + id +
    '" aria-label="' + label + name + '" title="' + label + '">' + ic('Pin', 13) + '</button>' +
    action(0, item + mark) + options + '</div>';
}

function matchProjects(raw) {
  const query = norm(raw);
  function rank(name) {
    if (!raw) {
      return 0;
    }
    const text = norm(name);
    if (text === query) {
      return 0;
    }
    if (text.startsWith(query)) {
      return 1;
    }
    const key = initials(text);
    if (key === query) {
      return 2;
    }
    if (text.includes(query)) {
      return 3;
    }
    if (key.startsWith(query)) {
      return 4;
    }
    return key.includes(query) ? 5 : 9;
  }
  return projects.map((name, id) => ({id, score: rank(name)}))
    .filter(entry => entry.score < 9).sort((a, b) => a.score - b.score);
}

function chooserPage(state, raw, group) {
  const matches = matchProjects(raw);
  const size = 6;
  const pages = Math.max(1, Math.ceil(matches.length / size));
  state.page = Math.min(state.page, pages - 1);
  const start = state.page * size;
  const pager = pages > 1 ?
    '<span class="pager"><button data-cmd="prev" aria-label="上一页" ' +
    (!state.page ? 'disabled' : '') + '>‹</button>' + (state.page + 1) + ' / ' + pages +
    '<button data-cmd="next" aria-label="下一页" ' +
    (state.page + 1 >= pages ? 'disabled' : '') + '>›</button></span>' : '';
  const heading = (raw ? '匹配项目' : '全部项目') + ' · ' + matches.length + pager;
  let html = group(heading, matches.slice(start, start + size).map(entry => entry.id));
  if (!matches.length) {
    html += '<div class="fnothing">没有匹配的项目</div>';
  }
  if (raw && matches[0]?.score !== 0) {
    html += '<button class="fcreate" data-cmd="create">' + ic('Plus', 15) +
      '新建「' + esc(raw.slice(0, 24)) + '」</button>';
  }
  return html;
}

function frequentProjects(group) {
  const recent = recentList();
  return group('置顶 <span>' + pinnedIds.length + ' / 3</span>', pinnedIds) +
    (!pinnedIds.length ? '<div class="fnothing">点项目旁的图钉置顶</div>' : '') +
    group('最近使用', recent) +
    (!recent.length ? '<div class="fnothing">使用其他项目后会显示在这里</div>' : '');
}

function chooserKeyboard(state, choose, importing, make, highlight) {
  return event => {
    if (event.isComposing || event.keyCode === 229) {
      return;
    }
    const key = event.key;
    if (event.altKey && /^[123]$/.test(key)) {
      event.preventDefault();
      event.stopPropagation();
      const id = activeProjects[Number(key) - 1];
      if (id != null) {
        choose(id, event.shiftKey ? 1 : 0);
      }
      return;
    }
    const count = state.rows.length;
    if (key === 'ArrowDown' || key === 'ArrowUp') {
      event.preventDefault();
      if (!count) {
        return;
      }
      const step = key === 'ArrowDown' ? 1 : -1;
      if (state.cursor < 0) {
        state.cursor = step > 0 ? 0 : count - 1;
      } else {
        state.cursor = (state.cursor + step + count) % count;
      }
      highlight();
    }
    if (key !== 'Enter' || state.conflict >= 0) {
      return;
    }
    event.preventDefault();
    const active = state.rows[Math.max(0, state.cursor)];
    if (active) {
      choose(Number(active.dataset.pid), importing && event.ctrlKey ? 1 : 0);
    } else if (event.target.value.trim()) {
      make();
    }
  };
}

function chooserCommand(state, input, choose, importing, make, draw) {
  return event => {
    const button = event.target.closest('button');
    if (!button || button.disabled) {
      return;
    }
    event.stopPropagation();
    const {pin, swap, to, mode, cmd} = button.dataset;
    if (pin != null || swap != null) {
      const id = Number(pin);
      if (swap != null) {
        pinnedIds = pinnedIds.map(p => p === Number(swap) ? state.conflict : p);
        state.conflict = -1;
      } else if (pinnedIds.includes(id)) {
        pinnedIds = pinnedIds.filter(p => p !== id);
      } else if (pinnedIds.length < 3) {
        pinnedIds.push(id);
      } else {
        state.conflict = id;
      }
      syncKeys();
      draw();
      return;
    }
    if (to != null) {
      return choose(Number(to), Number(mode));
    }
    if (cmd === 'overview') {
      return choose(-1, 0);
    }
    if (cmd === 'none') {
      return choose(-2, 0);
    }
    if (cmd === 'create') {
      return make();
    }
    if (cmd === 'new') {
      if (input.value.trim()) {
        return make();
      }
      if (importing) {
        return choose(-3, 0);
      }
      input.placeholder = '输入新项目名称，按回车创建';
      input.focus();
      return;
    }
    if (state.conflict >= 0) {
      state.conflict = -1;
    } else if (cmd === 'prev' || cmd === 'next') {
      state.page += cmd === 'next' ? 1 : -1;
    } else {
      state.browse = cmd === 'all';
      input.value = '';
      state.page = 0;
    }
    draw();
    input.focus();
  };
}

function renderChooser(root, importing, choose, allowAll = true, current = project) {
  const state = {page: 0, browse: false, cursor: -1, conflict: -1, rows: []};
  root.innerHTML = '<div class="finder"><div class="fsearch">' + ic('Search', 16) +
    '<input type="text" autocomplete="off" maxlength="32" aria-label="搜索项目" placeholder="搜索 ' +
    projects.length + ' 个项目 · 名称或首字母"><button type="button" data-cmd="clear" aria-label="清除搜索" hidden>' +
    ic('X', 15) + '</button></div><div class="fbody dgrid"></div><div class="ffoot"></div></div>';
  const box = root.querySelector('.finder'), input = box.querySelector('input');
  const out = box.querySelector('.fbody'), foot = box.querySelector('.ffoot');

  function group(title, ids) {
    return '<div class="fgtitle">' + title + '</div>' +
      ids.map(id => projectRow(id, current, importing)).join('');
  }
  function highlight() {
    state.rows.forEach((row, i) => row.classList.toggle('focus', i === state.cursor));
    state.rows[state.cursor]?.scrollIntoView({block: 'nearest'});
  }
  function draw() {
    const raw = input.value.trim();
    box.querySelector('[data-cmd=clear]').hidden = !raw;
    out.scrollTop = 0;
    if (state.conflict >= 0) {
      out.innerHTML = '<div class="fprompt"><strong>替换哪个置顶项目？</strong><div>将「' +
        esc(projectName(state.conflict)) + '」放在它的位置。</div></div>' +
        pinnedIds.map(p => '<button class="swap" data-swap="' + p + '">' + dot(p) +
          esc(projectName(p)) + '</button>').join('');
      foot.innerHTML = '<button data-cmd="back">取消替换</button>';
      state.rows = [];
      return;
    }
    const expanded = raw || state.browse;
    out.innerHTML = expanded ? chooserPage(state, raw, group) : frequentProjects(group);
    foot.innerHTML = '<button data-cmd="' + (expanded ? 'back' : 'all') + '">' +
      (expanded ? '返回常用' : '全部项目 ' + projects.length) + '</button><button data-cmd="new">' +
      ic('Plus', 14) + '新建项目</button><button data-cmd="none">未分类</button>';
    if (allowAll && !importing) {
      foot.insertAdjacentHTML('afterbegin', '<button data-cmd="overview">总览</button>');
    }
    state.rows = Array.from(out.querySelectorAll('.frow'));
    state.cursor = raw && state.rows.length ? 0 : -1;
    highlight();
  }
  function make() {
    const name = input.value.trim();
    if (!name) {
      return input.focus();
    }
    const id = projects.findIndex(t => norm(t) === norm(name));
    choose(id >= 0 ? id : projects.push(name) - 1, 0);
  }
  input.oninput = () => {
    Object.assign(state, {conflict: -1, browse: false, page: 0});
    draw();
  };
  box.onclick = chooserCommand(state, input, choose, importing, make, draw);
  input.onkeydown = chooserKeyboard(state, choose, importing, make, highlight);
  draw();
  if (!drag) {
    input.focus({preventScroll: true});
  }
}

function picker(v) {
  dialog(v ? '移动到项目' : '切换项目', '<div id="projectChooser"></div>');
  renderChooser($('#projectChooser'), false, p => {
    if (v) {
      v.p = p;
      recentP(p);
      log(v.t, '归入' + projectName(p), v);
    } else {
      selectP(p);
    }
    popup.hidden = true;
    render();
    list.scrollTop = 0;
    if (v) {
      msg('已归入' + projectName(p));
    }
  }, !v, v ? v.p : project);
}

function barUI() {
  $('#bar').innerHTML = '<button id="pickP" title="切换项目">' + (project >= 0 ? dot(project) : '') +
    '<span>' + esc(project == -1 ? '全部项目' : projectName(project)) + '</span>' + ic('ChevronDown', 15) +
    '</button>';
  $('#pickP').onclick = () => picker();
  $('#pin').classList.toggle('on', !!origin || autoHide);
  $('#filterChip').hidden = !origin;
  $('#filterChip').textContent = origin + '  ×';
  $('#filterChip').onclick = () => {
    origin = '';
    render();
  };
}
