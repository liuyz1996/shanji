/* exported newWithFiles, fileSizeLabel */
// The import module supplies creation and validation before the window is shown.
let newWithFiles;

function zones(v) {
  menu.hidden = true;
  queued = null;
  open();
  selected = v;
  drop.hidden = false;
  const logo = window.sjMark?.() || ic('FolderOpen', 15);
  drop.innerHTML = '<div class="lead">' + logo + '<b>' + esc(v?.t || '选择项目和用途') +
    '</b><span class="sp"></span><button class="cancel">取消</button></div><div class="finderMount"></div>';
  renderChooser(drop.querySelector('.finderMount'), true, (p, m) => {
    const vs = queued || [selected];
    if (!vs[0]) {
      return;
    }
    stop();
    putMany(vs, m, p);
  }, false);
}

function fileSizeLabel(bytes) {
  // A rounded KB label alone hides which side of the copy boundary a file is on.
  const exact = bytes < 1024 || Math.abs(bytes - 1000000) <= 1024;
  return exact ? bytes + ' B' : Math.round(bytes / 1024) + ' KB';
}

function readDrop(dt) {
  const files = Array.from(dt.files);
  if (files.length) {
    return files.map(f => {
      const img = /^image\/(jpeg|png|webp|gif|bmp)$/.test(f.type);
      return {
        k: img ? 'img' : 'file',
        img: img ? URL.createObjectURL(f) : null,
        t: f.name,
        sub: '本地文件 · ' + fileSizeLabel(f.size)
      };
    });
  }
  const t = dt.getData('text/plain') || dt.getData('text/uri-list');
  return t ? [asText(t)] : [];
}

function containsPoint(rect, event, gap = 0) {
  return event.clientX >= rect.left - gap && event.clientX <= rect.right + gap &&
        event.clientY >= rect.top - gap && event.clientY <= rect.bottom + gap;
}

function atShelf(event) {
  return isOpen() && containsPoint(shelf.getBoundingClientRect(), event, 8);
}

function dropTarget(event) {
  const direct = event.target.closest('[data-to]');
  if (direct || drop.hidden) {
    return direct;
  }
  for (const button of drop.querySelectorAll('[data-mode]')) {
    if (containsPoint(button.getBoundingClientRect(), event)) {
      return button;
    }
  }
  return null;
}

function commitDrop(event, button, values, row) {
  const mode = button?.dataset.mode ?? event.target.closest('[data-tab]')?.dataset.tab;
  const projectId = button?.dataset.to ?? event.target.closest('[data-fast]')?.dataset.fast;
  if (mode === '3') {
    values.forEach(value => log(value.t, '手动记录', value));
    go(3);
    return;
  }
  const fallback = project === -1 ? row?.p ?? -2 : project;
  putMany(values, Number(mode ?? (row?.todo ? 1 : 0)), Number(projectId ?? fallback));
}

function routeDrop(event) {
  event.preventDefault();
  const row = drag;
  const group = event.target.closest('[data-group]');
  if (row?.todo && group && drop.hidden) {
    stop();
    shift(row, Number(group.dataset.group));
    return;
  }
  const button = dropTarget(event);
  const pending = !drop.hidden && !button;
  const valid = button || atShelf(event) || shelf.contains(event.target);
  const values = row ? [row] : readDrop(event.dataTransfer);
  stop();
  if (!valid || !values.length || event.target.closest('.cancel')) {
    return;
  }
  if (pending) {
    zones(values[0]);
    queued = values;
    return;
  }
  commitDrop(event, button, values, row);
}

function stop() {
  if (drop.contains(document.activeElement)) {
    document.activeElement.blur();
  }
  queued = null;
  drop.hidden = true;
  selected = null;
  drag = null;
}
drop.onclick = e => {
  const b = e.target.closest('button');
  if (!b) {
    return;
  }
  const vs = queued || [selected];
  if (!b.matches('.cancel')) {
    return;
  }
  stop();
  if (b.dataset.mode != null && vs[0]) {
    putMany(vs, +b.dataset.mode, +b.dataset.to);
  } else if (quickActive) {
    close();
  }
};
document.ondragstart = event => {
  const article = event.target.closest('article[data-id]');
  if (!article) {
    return;
  }
  drag = items.find(row => row.id === Number(article.dataset.id));
  if (!drag) {
    return;
  }
  event.dataTransfer.setData('text/plain', drag.t);
  event.dataTransfer.effectAllowed = 'copyMove';
};

function enterShelf(event) {
  event.preventDefault();
  if (drop.hidden && atShelf(event) && (!drag?.id || event.target.closest('header'))) {
    zones(drag);
  }
}
document.ondragenter = enterShelf;
document.ondragover = e => {
  enterShelf(e);
  e.dataTransfer.dropEffect = 'copy';
  const gr = e.target.closest('[data-group]');
  list.querySelectorAll('.group').forEach(g => g.classList.toggle('over', drag?.todo && gr === g));
  if (!drop.hidden) {
    const grid = drop.querySelector('.dgrid'), rect = grid?.getBoundingClientRect();
    if (!rect) {
      return;
    }
    if (e.clientY > rect.bottom - 22 && e.clientY < rect.bottom) {
      grid.scrollTop += 12;
    }
    if (e.clientY < rect.top + 22 && e.clientY > rect.top) {
      grid.scrollTop -= 12;
    }
    drop.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('over', b.contains(e.target)));
  }
  if (drag?.id && e.target.closest('[data-tab]')) {
    document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.contains(e.target)));
  }
};
document.addEventListener('dragend', () => {
  stop();
  render();
});

function ingest(dt, mode, p = project == -1 ? -2 : project) {
  putMany(readDrop(dt), mode, p);
}
document.ondrop = routeDrop;
document.onpaste = e => {
  if (e.target.matches('textarea,input') && !e.clipboardData.files.length) {
    return;
  }
  e.preventDefault();
  ingest(e.clipboardData, tab == 1 || tab == 2 ? tab : 0);
};
document.addEventListener('dragleave', e => {
  if (!e.relatedTarget && !selected && !drag && (e.clientX <= 0 || e.clientX >= innerWidth ||
    e.clientY <= 0 || e.clientY >= innerHeight)) {
    stop();
  }
});
