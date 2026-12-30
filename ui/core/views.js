/* exported go, desktopStages, renderBasic, emptyState */
// Each module fills its own slot once during bootstrap. Presentation and
// persistence have an explicit order, independent of the order of assignment.
const desktopStages = Object.seal({
  prepare:null, rows:null, persist:null, discover:null, paint:null,
  previewItem:null, fileDetail:null, sourceDetail:null, editor:null, submit:null
});
const file = t => '<span class="file" data-ext="' + (/\.docx?$/i.test(t) ? 'W' : /\.pdf$/i.test(t) ?
  'PDF' : 'F') + '"></span>';

function cardBody(v) {
  const title = esc(v.t);
  if (v.todo) {
    const fileName = v.k === 'file' && v.original && !v.t.includes(v.original) ?
      '<div class="filename">' + esc(v.original) + '</div>' : '';
    return '<button class="check" aria-label="切换完成状态" data-act="check">' +
      (v.done ? ic('Check', 15) : '') + '</button><div class="bodytext">' +
      '<b style="white-space:normal">' + title + '</b>' + fileName +
      (v.sub ? '<div class="sub">' + esc(v.sub) + '</div>' : '') + '</div>';
  }
  if (v.k === 'img') {
    return '<img class="photo" draggable="false" alt="' + title + '" src="' + esc(v.img) + '">';
  }
  if (v.k === 'file') {
    return file(v.t) + '<div class="bodytext"><b>' + title + '</b><div class="sub">' +
      esc(v.sub) + '</div></div>';
  }
  if (v.k === 'link') {
    return '<span class="type">' + ic('Globe', 22) + '</span><div class="bodytext"><b>' +
      esc(v.t.split('/')[2] || v.t) + '</b><div class="sub" ' +
      'style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + title + '</div></div>';
  }
  return '<p>' + title + '</p>';
}

function card(v) {
  const main = cardBody(v);
  return '<article draggable="true" tabindex="0" class="item ' + (v.done ? 'done' : '') +
    '" data-id="' + v.id + '"><div class="meta">' + (v.pin ? ic('Pin', 12) : '') + esc(v.src) + ' · ' +
    esc(v.time) + '<span class="sp"></span>' + (!v.todo && project == -1 ?
    '<button class="labelP" data-act="project">' + dot(v.p) + '<span>' + esc(projectName(v.p)) +
      '</span></button>' : '') + '<button data-act="star" class="' + (v.star ? 'starred' : '') +
      '" title="' + (v.star ? '取消收藏' : '加入收藏') + '">' + ic('Star', 15) +
      '</button><button title="更多操作" data-act="options">' + ic('Ellipsis', 16) +
      '</button></div><div class="row">' + main + '</div>' + (v.todo ? taskTags(v) + fileActions(v) : '') +
      '</article>';
}

function render(...args) {
  const context=desktopStages.prepare?.();
  (desktopStages.rows || renderBasic)(...args);
  if (!args[0]?.filterOnly) desktopStages.persist?.();
  desktopStages.discover?.();
  desktopStages.paint?.(context);
}

function renderBasic() {
  barUI();
  $('nav').innerHTML = ['资料', '待办', '收藏', '记忆'].map((t, i) => '<button data-tab="' + i + '" class="' +
    (tab == i ? 'sel' : '') + '">' + t + (i == 1 ? '<small>' + items.filter(v => v.todo && !v.done &&
    scope(v)).length + '</small>' : '') + '</button>').join('');

  const key = search.value.trim().toLowerCase();
  const a = items.filter(v => scope(v) && matchesTab(v, key));
  q.placeholder = ['记一句，或粘贴内容…', '添加待办，回车保存…', '写下并收藏…', '补一条工作记录…'][tab];
  list.innerHTML = sections(a, key) || emptyState(key);
}

function matchesTab(v, key) {
  if (key) {
    return [v.t, v.sub, v.original, projectName(v.p)].join(" ").toLowerCase().includes(key);
  }
  return tab === 2 ? !!v.star : !!v.todo === (tab === 1);
}

function sections(rows, key) {
  // Keep Array.map's index and group for the host's virtualized list.
  const block = (title, group) => group.length ?
    '<div class="head">' + title + '</div>' + group.map(card).join('') : '';
  if (key) {
    return block('搜索结果', rows);
  }
  if (tab === 0) {
    return block('已置顶', rows.filter(v => v.pin)) + block('最近收纳', rows.filter(v => !v.pin));
  }
  if (tab === 1) {
    return taskView(rows);
  }
  if (tab === 2) {
    return block('收藏的待办', rows.filter(v => v.todo)) + block('收藏的资料', rows.filter(v => !v.todo));
  }
  // The desktop viewport renders history from snapshots, not the live list.
  return '';
}

function emptyState(key) {
  return '<div id="blank">' + ic(key ? 'Search' : tab == 2 ? 'Star' : 'Inbox', 32) + '<b>' + (key ?
    '没有找到相关记录' : origin ? '没有匹配的内容' : tab == 2 ? '还没有收藏' : '暂无资料') + '</b><span class="sj-empty-advice">' + (key ? '试试其他关键词' : origin ?
    '清除来源筛选后查看全部' : tab == 2 ? '点星标，把常用内容留在这里' : '拖入文件，或直接粘贴') + '</span></div>';
}

function go(i) {
  tab = i;
  search.value = '';
  $('#search').hidden = true;
  render();
  list.scrollTop = 0;
  open();
}
