/* exported list, q, search, origin, tab, serial, items, usedIds, pinnedIds, activeProjects,
   queued, selected, drag, autoHide, modName, isOpen, open, quickImport, append, msg, log,
   projectName, dot, groupName, purposes, asText, dialog */
// Global lexical bindings are shared by the ordered desktop scripts.
// Keep native history out of the record list and don't persist before workspace.load.
const list = $('#list'), shelf = $('#shelf'), menu = $('#panelMenu');
const drop = $('#drop'), popup = $('#popup'), q = $('#quick input'), search = $('#search input');
const paper = {value: ''};
let project = -1, origin = '', tab = 0, serial = 1;
let projects = [], items = [], history = [];
let usedIds = [], pinnedIds = [], activeProjects = [];
let queued = null, selected = null, drag = null, quickActive = false;
let toastTimer, autoHide = false, mod = 'Alt';
const modName = () => mod === 'Control' ? 'Ctrl' : mod;
const isOpen = () => document.body.classList.contains('open');

function open() {
  document.body.classList.add('open');
  shelf.inert = false;
}

function endQuick() {
  quickActive = false;
  document.body.classList.remove('importing');
}

function close() {
  endQuick();
  if (!drop.hidden) {
    stop();
  }
  menu.hidden = true;
  popup.hidden = true;
  document.body.classList.remove('open');
  shelf.inert = true;
  document.activeElement?.blur();
}

function quickImport(value) {
  if (!value) {
    return;
  }
  quickActive = true;
  document.body.classList.add('importing');
  zones(value);
  const title = $('#drop .lead b');
  title.title = title.textContent = value.t;
}

function append(value) {
  paper.value += (paper.value ? '\n' : '') + value.t;
}

function msg(t, undo) {
  const a = $('#toast');
  clearTimeout(toastTimer);
  a.hidden = false;
  a.textContent = t;
  if (undo) {
    const b = document.createElement('button');
    b.textContent = '撤销';
    b.onclick = () => {
      undo();
      a.hidden = true;
      render();
    };
    a.append(b);
  }
  toastTimer = setTimeout(() => a.hidden = true, undo ? 4200 : 2100);
}
const now = () => new Date().toTimeString().slice(0, 5);

function log(t, src, v) {
  history.unshift({
    t,
    src,
    p: v?.p ?? (project == -1 ? -2 : project),
    origin: v ? source(v) : '手动',
    value: v ? {...v} : null,
    time: now()
  });
}
const colors = ['#577af0', '#19a58a', '#eb8b3b', '#a772de', '#db6296', '#3988b9', '#8aa33d',
  '#d26850', '#bd9648', '#6977b5'];
const projectName = p => projects[p] || '未分类', dot = p => '<i class="dot" style="background:' +
  (p >= 0 ? colors[p % colors.length] : '#9aa7b7') + '"></i>', groupName = v => v.done ?
    '已完成' : v.later ? '稍后' : '今天';
const purposes = ['资料', '待办', '收藏'];
const asText = t => ({t: t.trim(), k: /^https?:\/\/\S+$/i.test(t.trim()) ? 'link' : 'text'});

function dialog(title, body) {
  popup.hidden = false;
  popup.innerHTML = '<div class="row"><strong>' + title +
    '</strong><span class="sp"></span><button class="ic" id="dismiss" aria-label="关闭">' + ic('X') +
    '</button></div>' + body;
  $('#dismiss').onclick = () => {
    popup.hidden = true;
    if (quickActive) {
      close();
    }
  };
}
