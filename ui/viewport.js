// Desktop list windowing. The prototype owns filtering, sorting and grouping.
// Only the visible rows need their thumbnails, action buttons and SVG elements.
window.mountRecordViewport = function () {
  // Keep a full short list or a screenful plus a few rows ready without scrolling.
  const shortList = 16, pageSize = 8, buffer = 180, minRowHeight = 50;
  const ahead = 760;
  let firstRows = shortList, warmTimer = 0;
  const draw = render, original = card, show = reveal;
  const pages = [], active = new Set(), byKey = new Map(), events = new Map();
  let planning = false, count = 0, frame = 0, annotate = null;
  let prepare, release, searchRecords;
  function reset() {
    clearTimeout(warmTimer);
    if (frame) cancelAnimationFrame(frame);
    frame = count = 0;
    pages.length = 0;
    active.clear();
    byKey.clear();
    events.clear();
    annotate = null;
  }

  function reserve(item, index, historical = false) {
    const page = pages[pages.length - 1];
    const key = historical ? item.record : item.id;
    // The first item in a section always starts a new page.
    if (index && page && page.entries.length < pageSize) {
      page.entries.push(item);
      byKey.set(key, page);
      return '';
    }
    const entry = {entries:[item], headers:new Map(), historical};
    pages.push(entry);
    byKey.set(key, entry);
    return '<div class="sj-page" data-page="' + pages.length + '" tabindex="0"></div>';
  }

  card = function (item, index, group) {
    if (!planning || !Array.isArray(group)) return original(item);
    count++;
    // Preserve short sections in full. Once a page starts, keep all the
    // remaining sections in display order, even for sparse favorite groups.
    const eager = count <= firstRows || (!pages.length && count + group.length - index - 1 <= shortList);
    return eager ? original(item) : reserve(group[index], index);
  };
  function plan(action) {
    reset();
    planning = true;
    try { return action(); }
    finally { planning = false; }
  }
  // History is not built by card(). Keep its original array index so the
  // existing detail and "转待办" commands still address exactly that entry.
  function eventRow({record, index}) {
    events.set(index,record);
    return '<article class="item" data-h="' + index + '"><div class="meta">' +
      ic('Clock3',14) + esc(record.time) + ' · ' + esc(record.src) +
      '<span class="sp"></span><button data-act="history" title="转待办">' +
      ic('ListPlus') + '</button></div><p>' + esc(record.t) + '</p></article>';
  }
  function renderToolbar() {
    barUI();
    const nav = document.querySelector('#shelf nav');
    const tasks = items.filter(v => v.todo && !v.done && scope(v)).length;
    for (const button of nav.querySelectorAll('button[data-tab]')) {
      const id = Number(button.dataset.tab);
      button.classList.toggle('sel',id === tab);
      if (id === 1) button.innerHTML = '<small>' + tasks + '</small>';
    }
  }
  const noResults = '<div id="blank">' + ic('Search',32) +
    '<b>没有找到相关记录</b><span>试试其他关键词</span></div>';
  function renderHistory(query) {
    const html = ['<div class="head">' + (query ? '搜索结果' : '操作记录') + '</div>'];
    history.forEach((record, index) => {
      if (project !== -1 && record.p !== project) return;
      // Search a snapshot even if its live card was moved, renamed, or removed.
      const copy = record.value;
      // Plain-text history searches the wording at this point in time.
      // Its first version is already represented by a separate snapshot.
      const fileName=copy?.k==='text' ? '' : copy?.original;
      if (query && ![record.t, copy?.t, copy?.sub, fileName,
          copy?.captureNote, copy?.memo, projectName(record.p)].join(' ').toLowerCase().includes(query)) return;
      const entry = {record, index};
      html.push(++count <= firstRows ? eventRow(entry) : reserve(entry, count, true));
    });
    list.innerHTML = query && !count ? noResults : html.join('');
  }
  function setSearch(handler) {
    searchRecords = handler;
  }
  function renderMatches(query) {
    const result = searchRecords(query, tab);
    const rows = result.matches;
    list.innerHTML = rows.length ? '<div class="head">搜索结果</div>' + rows.map(card).join('') : noResults;
    annotate = result.annotate;
    if (!annotate) return;
    const visible = list.querySelectorAll('article[data-id]');
    for (let i = 0; i < visible.length; i++) annotate(visible[i], rows[i]);
  }
  render = (...args) => plan(() => {
    const query = search.value.trim().toLowerCase();
    if (tab !== 3 && (!query || !searchRecords)) return draw(...args);
    renderToolbar();
    if (tab === 3) return renderHistory(query);
    return renderMatches(query);
  });

  function fill(page, backwards = false) {
    const {el, entries, headers} = page;
    if (!el || active.has(page) || !list.contains(el)) return;
    const template = document.createElement('template');
    template.innerHTML = entries.map(page.historical ? eventRow : item => card(item)).join('');
    const rows = template.content.querySelectorAll('article[data-id]');
    for (let i = 0; i < rows.length; i++) {
      const item = entries[i], row = rows[i];
      if (annotate) annotate(row, item);
      prepare(row, item);
      if (headers.has(item.id)) row.before(headers.get(item.id));
    }
    // A background window can receive focus before its focusin event.
    const hadFocus = document.activeElement === el;
    el.removeAttribute('tabindex');
    el.style.removeProperty('height');
    el.style.removeProperty('--preview-line');
    el.replaceChildren(template.content);
    active.add(page);
    if (hadFocus) {
      const targets = [...el.querySelectorAll('article[tabindex], button:not([disabled])')]
        .filter(node => node.getClientRects().length);
      targets[backwards ? targets.length-1 : 0]?.focus();
    }
  }

  function recycle(page, height) {
    const el = page.el;
    if (!height || drag || el.contains(document.activeElement) || el.contains(getSelection()?.anchorNode)) return;
    release(el);
    el.style.height = height + 'px';
    el.style.setProperty('--preview-line', (height / page.entries.length) + 'px');
    el.tabIndex = 0;
    el.replaceChildren();
    active.delete(page);
  }

  function locate(top) {
    let lo = 0, hi = pages.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (pages[mid].el.getBoundingClientRect().bottom < top) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }
  function visiblePages(box) {
    const visible = new Set();
    let first, stable;
    for (let i = locate(box.top - buffer); i < pages.length; i++) {
      const bounds = pages[i].el.getBoundingClientRect();
      if (bounds.top > box.bottom + buffer) break;
      // If a taller, earlier page enters the buffer, keep the visible page steady.
      if (!stable && bounds.bottom > box.top && bounds.top < box.bottom) {
        const anchor = {el:pages[i].el, y:bounds.top};
        first ??= anchor;
        if (active.has(pages[i])) stable = anchor;
      }
      visible.add(pages[i]);
    }
    // An already materialized page can hold the item targeted by reveal().
    // Prefer it over a still-empty, estimated page just above it.
    return {visible, pivot:stable || first};
  }

  function retireOutside(box, visible) {
    const retired = [];
    for (const page of active) {
      if (visible.has(page)) continue;
      const bounds = page.el.getBoundingClientRect();
      if (bounds.bottom < box.top - ahead || bounds.top > box.bottom + ahead) {
        retired.push([page, bounds.height]);
      }
    }
    return retired;
  }

  // Prepare just one page ahead when the user has paused. A new render
  // invalidates the timer before it can populate a different project.
  function warmNext() {
    if (document.hidden || !popup.hidden || !drop.hidden || !menu.hidden || drag) return;
    const box = list.getBoundingClientRect();
    if (!box.height) return;
    let next;
    const margin = ahead * 3;
    for (let i=locate(box.top - margin); i<pages.length; i++) {
      const page = pages[i];
      const y = page.el.getBoundingClientRect().top;
      if (y > box.bottom + margin) break;
      if (!next && !active.has(page) && y >= box.bottom && y <= box.bottom + ahead) next = page;
      // During a compositor jump, short titles can be painted before the
      // scroll event arrives. Prepare these only for nearby ranges.
      if (page.el.dataset.lines === undefined) {
        page.el.dataset.lines = page.entries.map(item => {
          const value = page.historical ? item.record : item;
          return value.t.slice(0, 42).replace(/[\r\n\t]/g,' ');
        }).join('\n');
      }
    }
    if (next) fill(next);
  }
  function update() {
    if (!pages[0]?.el || !list.contains(pages[0].el)) return;
    const box = list.getBoundingClientRect();
    if (!box.height) return;
    const {visible,pivot} = visiblePages(box);
    clearTimeout(warmTimer);
    warmTimer = setTimeout(warmNext, 230);
    const retired = retireOutside(box,visible);
    const atBottom = list.scrollTop > 0 && list.scrollHeight - list.clientHeight - list.scrollTop < 2;
    for (const pair of retired) recycle(...pair);
    let changed = false;
    for (const page of visible) {
      if (!active.has(page)) { fill(page); changed = true; }
    }
    if (!changed) return;
    if (atBottom) list.scrollTop = list.scrollHeight;
    else if (pivot && list.scrollTop) list.scrollTop += pivot.el.getBoundingClientRect().top - pivot.y;
    schedule();
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(() => {frame=0; update();});
  }
  list.addEventListener('scroll', update, {passive:true});
  new ResizeObserver(entries => {
    const height = entries[0]?.contentRect.height;
    if (height) firstRows = Math.min(shortList, Math.ceil((height + buffer) / minRowHeight));
    update();
  }).observe(list);
  list.addEventListener('focusin', event => {
    const row = event.target;
    if (!row.matches('.sj-page[tabindex]')) return;
    const prev = event.relatedTarget;
    const backwards = prev && (row.compareDocumentPosition(prev) & Node.DOCUMENT_POSITION_FOLLOWING);
    const page = pages[Number(row.dataset.page) - 1];
    if (page?.el !== row) return;
    fill(page, backwards);
  });
  reveal = item => {
    const page = byKey.get(item.id);
    if (page) fill(page);
    show(item);
  };
  function watch(decorate, cleanup) {
    if (!pages.length) return;
    prepare = decorate;
    release = cleanup;
    for (const el of list.querySelectorAll('.sj-page')) {
      const page = pages[Number(el.dataset.page) - 1];
      page.el = el;
      el.style.setProperty('--rows',String(page.entries.length));
    }
    schedule();
  }
  function deferredDays(el, visit) {
    if (!el.matches('.sj-page')) return false;
    const page = pages[Number(el.dataset.page)-1];
    for (const item of page.entries) {
      visit(item, heading => page.headers.set(item.id, heading));
    }
    return true;
  }
  // Capture the section from the rendered row. The model can already
  // contain a new pin or task state when a command triggers a redraw.
  function sectionOf(row, category = tab) {
    if (category === 0 && row.querySelector('.sj-pinned')) return 'pinned';
    if (category === 2 && row.classList.contains('sj-task')) return 'task';
    return row.closest('[data-group]')?.dataset.group;
  }
  function remember(category = tab, preferFull = false) {
    if (!list.scrollTop) return null;
    const box = list.getBoundingClientRect(), visible = [];
    for (const row of list.querySelectorAll('article[data-id], article[data-h]')) {
      const r = row.getBoundingClientRect();
      if (r.top >= box.bottom) break;
      if (r.bottom > box.top) {
        const record = events.get(Number(row.dataset.h));
        visible.push({id:Number(row.dataset.id), record, offset:r.top-box.top,
          group:sectionOf(row,category)});
      }
    }
    // Text wrapping can change in another window. Keep the first complete
    // line stable instead of preserving the clipped tail of the previous row.
    if (preferFull && visible.length > 1 && visible[0].offset < 0) visible.push(visible.shift());
    return visible;
  }
  function restore(anchor) {
    // Heights of earlier pages may still be estimates. Save the row, not
    // just its pixel offset. If it moved sections, try its old neighbor.
    for (const entry of anchor || []) {
      // New events are prepended. Only the object identifies the same event.
      const page = byKey.get(entry.record ?? entry.id);
      if (page) fill(page);
      const selector = entry.record ? 'data-h="' + history.indexOf(entry.record) + '"' : 'data-id="' + entry.id + '"';
      const row = list.querySelector('article[' + selector + ']');
      if (!row || sectionOf(row) !== entry.group) continue;
      list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top - entry.offset;
      break;
    }
  }
  return {watch, deferredDays, setSearch, remember, restore, total:() => pages.length ? count : null};
};
