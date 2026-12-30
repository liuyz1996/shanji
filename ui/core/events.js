for (const [el, i] of Object.entries({
  '#logo': 'Zap',
  '#pin': 'Ellipsis',
  '#hide': 'Minus',
  '#find': 'Search',
  '#help': 'CircleHelp',
  '#quick button': 'ArrowUp',
  '#search button': 'X'
})) {
  $(el).innerHTML = ic(i, el == '#logo' ? 21 : 18);
  if ($(el).title) {
    $(el).setAttribute('aria-label', $(el).title);
  }
}
$('#help').append(' 使用说明');
$('#hide').onclick = () => close();
$('#pin').onclick = () => {
  menu.hidden = !menu.hidden;
  $('#origin').value = origin;
};
$('#origin').onchange = e => {
  origin = e.target.value;
  menu.hidden = true;
  render();
  list.scrollTop = 0;
};
document.addEventListener('pointerdown', e => {
  if (!menu.contains(e.target) && !$('#pin').contains(e.target)) {
    menu.hidden = true;
  }
}, true);
$('nav').onclick = e => {
  const b = e.target.closest('button');
  if (b) {
    go(+b.dataset.tab);
  }
};
list.onclick = e => {
  const n = e.target.closest('[data-new]');
  if (n) {
    return editTask({
      id: serial++,
      k: 'text',
      src: '手动',
      time: now(),
      todo: true,
      t: '',
      p: project == -1 ? -2 : project,
      later: n.dataset.new == '1'
    }, true);
  }
  const a = e.target.closest('article');
  if (!a) {
    return;
  }
  const m = e.target.closest('button')?.dataset.act;
  if (a.dataset.h != null) {
    const record = history[a.dataset.h], v = record.value || {...asText(record.t), p: record.p};
    if (m) {
      add(v, 1);
    } else {
      clip(v);
    }
    return;
  }
  act(items.find(v => v.id == a.dataset.id), m);
};
list.oncontextmenu = e => {
  const a = e.target.closest('[data-id]');
  if (a) {
    e.preventDefault();
    detail(items.find(v => v.id == a.dataset.id));
  }
};
list.onkeydown = e => {
  if (e.key == 'Enter' && e.target.matches('article')) {
    e.target.click();
  }
};
$('#quick').onsubmit = e => {
  e.preventDefault();
  const t = q.value.trim();
  if (!t) {
    return;
  }
  if (desktopStages.submit?.(t)) return;
  q.value = '';
  if (tab == 3) {
    log(t, '手动记录');
    go(3);
  } else {
    add(asText(t), tab);
  }
  q.focus();
};
$('#find').onclick = () => {
  $('#search').hidden = !$('#search').hidden;
  search.value = '';
  render();
  if (!$('#search').hidden) {
    search.focus();
  }
};
search.oninput = render;
$('#search button').onclick = () => $('#find').click();
$('#search').onsubmit = e => e.preventDefault();
document.addEventListener('keydown', e => {
  if (e.isComposing) {
    return;
  }
  if (quickActive && e.key == 'Escape' && popup.hidden) {
    e.preventDefault();
    e.stopImmediatePropagation();
    close();
  }
}, true);

function switchShortcut(e) {
  const p = activeProjects[+e.code.slice(-1) - 1];
  if (p == null) {
    return;
  }
  e.preventDefault();
  if (!selected) {
    return selectP(p);
  }
  const rows = queued || [selected];
  stop();
  putMany(rows, e.shiftKey ? 1 : 0, p);
}
document.onkeydown = e => {
  if (e.isComposing) {
    return;
  }
  if (e.key === 'Escape') {
    if ($('#taskChooser')) {
      return $('#taskChooser').remove();
    }
    if (!menu.hidden) {
      menu.hidden = true;
      return;
    }
    if (!popup.hidden) {
      popup.hidden = true;
      if (quickActive) {
        close();
      }
      return;
    }
    if (!drop.hidden) {
      stop();
    } else {
      close();
    }
    return;
  }
  if (!e.altKey) {
    return;
  }
  if (e.code === 'KeyC') {
    e.preventDefault();
    if (isOpen()) {
      close();
    } else {
      open();
    }
  } else if (popup.hidden && !e.target.matches('input,textarea,select') && /^Digit[123]$/.test(e.code)) {
    switchShortcut(e);
  }
};
close();
render();
