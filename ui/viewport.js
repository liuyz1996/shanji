// Desktop list windowing. Keep distant rows in coarse blocks until needed.
// Only the visible rows need their thumbnails, action buttons and SVG elements.
window.mountRecordViewport = function () {
  // Keep a full short list or a screenful plus a few rows ready without scrolling.
  const shortList = 16, pageSize = 8, buffer = 180, minRowHeight = 50;
  const ahead = 760, blockSize = pageSize * 64;
  let firstRows = shortList, warmTimer = 0;
  const original = card, show = reveal;
  const pages = [], active = new Set(), eagerRows = new Map(), owners = new WeakMap(), events = new Map();
  let planning = false, count = 0, frame = 0, annotate = null;
  let prepare, release, searchRecords, tasks, unfiled;
  function reset() {
    clearTimeout(warmTimer);
    if (frame) cancelAnimationFrame(frame);
    frame = count = 0;
    pages.length = 0;
    active.clear();
    eagerRows.clear();
    events.clear();
    annotate = null;
  }

  function reserve(item, index, length, historical = false) {
    const page = pages[pages.length - 1];
    // The first item in a section always starts a new page.
    if (index && page && page.entries.length < page.limit) {
      page.entries.push(item);
      return '';
    }
    // Keep both keyboard entry points and nearby preview pages small.
    const remaining = length - index;
    const limit = count <= shortList + 3*pageSize || remaining <= 2*pageSize ?
      pageSize : Math.min(blockSize,remaining-pageSize);
    const entry = {entries:[item], historical, limit};
    pages.push(entry);
    return '<div class="sj-page" data-page="' + pages.length + '" tabindex="0"></div>';
  }

  function drawCard(value) {
    const item=desktopStages.previewItem?.(value) ?? value;
    // Older edits could leave plain text with a stale link type.
    if (!item.todo && item.k==='link' && window.sjChanges.textKind(item.t)==='text') {
      return original({...item,k:'text'});
    }
    return original(item);
  }
  card = function (item, index, group) {
    if (!planning || !Array.isArray(group)) return drawCard(item);
    count++;
    // Preserve short sections in full. Once a page starts, keep all the
    // remaining sections in display order, even for sparse favorite groups.
    const eager = count <= firstRows || (!pages.length && count + group.length - index - 1 <= shortList);
    if (!eager) return reserve(group[index], index, group.length);
    eagerRows.set(item.id, group[index]);
    return drawCard(item);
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

    for (const button of nav.querySelectorAll('button[data-tab]')) {
      const id = Number(button.dataset.tab);
      button.classList.toggle('sel',id === tab);
      if (id === 1) button.innerHTML = '<small>' + tasks + '</small>';
    }
  }
  // Use the same empty-state markup in the paged and the simple list.
  const noResults = emptyState(true);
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
      html.push(++count <= firstRows ? eventRow(entry) : reserve(entry, count, history.length, true));
    });
    list.innerHTML = query && !count ? noResults : html.join('');
  }
  function setSearch(handler) {
    searchRecords = handler;
  }
  const pinsFirst = (a,b) => Number(!!b.pin) - Number(!!a.pin);
  // Count and filter from the same snapshot. Edits, undo and moves can all
  // mutate records in place without changing the array or its length.
  function candidates() {
    tasks = unfiled = 0;
    const rows = [];
    for (const item of items) {
      if (item.p === -2) unfiled++;
      if (!scope(item)) continue;
      if (item.todo && !item.done) tasks++;
      if (tab === 3) continue;
      if (tab === 2 ? item.star : !!item.todo === (tab === 1)) rows.push(item);
    }
    return rows;
  }
  function section(title, rows) {
    return rows.length ? '<div class="head">'+title+'</div>'+rows.map(card).join('') : '';
  }
  function renderSections(rows) {
    if (tab === 1) {
      list.innerHTML = taskView(rows);
    } else if (!rows.length) {
      // Keep the original empty state, including source-specific guidance.
      renderBasic();
    } else if (tab === 2) {
      rows.sort(pinsFirst);
      list.innerHTML=section('收藏的待办',rows.filter(item=>item.todo))+
        section('收藏的资料',rows.filter(item=>!item.todo));
    } else {
      list.innerHTML=section('已置顶',rows.filter(item=>item.pin))+
        section('最近收纳',rows.filter(item=>!item.pin));
    }
  }
  function renderMatches(query, candidates) {
    const result = searchRecords(query, candidates);
    const rows = result.matches;
    if (tab===2) rows.sort(pinsFirst);
    list.innerHTML = section('搜索结果', rows) || noResults;
    annotate = result.annotate;
    if (!annotate) return;
    const visible = list.querySelectorAll('article[data-id]');
    for (let i = 0; i < visible.length; i++) annotate(visible[i], rows[i]);
  }
  desktopStages.rows = (...args) => plan(() => {
    const query = search.value.trim().toLowerCase();
    const rows = candidates();
    if (query && !searchRecords && tab !== 3) return renderBasic(...args);
    renderToolbar();
    if (tab === 3) return renderHistory(query);
    if (query) return renderMatches(query, rows);
    return renderSections(rows);
  });

  function bind(page, el) {
    page.el = el;
    owners.set(el, page);
    el.style.setProperty('--rows', String(page.entries.length));
  }
  // A long range takes one layout box. Subdivide only when scrolling,
  // restoring an anchor, focusing with Tab, or revealing a specific row.
  function subdivide(page, keepFocus = true) {
    if (page.entries.length <= pageSize) return [page];
    const {entries, historical, el, heading, previous} = page;
    const children = [], fragment = document.createDocumentFragment();
    for (let i=0; i<entries.length; i+=pageSize) {
      const child = {entries:entries.slice(i,i+pageSize), historical, heading,
        previous:i ? entries[i-1] : previous};
      const node = i ? el.cloneNode(false) : el;
      node.removeAttribute('data-lines');
      bind(child,node);
      children.push(child);
      if (i) fragment.append(node);
    }
    pages.splice(pages.indexOf(page),1,...children);
    el.after(fragment);
    if (keepFocus && document.activeElement === el) fill(children[0]);
    return children;
  }
  function pageFor(key) {
    if (eagerRows.has(key)) return;
    const matches = entry => (entry.record ?? entry.id) === key;
    const page = pages.find(candidate => candidate.entries.some(matches));
    if (page) return subdivide(page).find(child => child.entries.some(matches));
  }

  function fill(page, backwards = false, focus = false) {
    const {el, entries, heading, previous} = page;
    if (!el || active.has(page) || !list.contains(el)) return;
    const template = document.createElement('template');
    template.innerHTML = entries.map(page.historical ? eventRow : item => card(item)).join('');
    const rows = template.content.querySelectorAll('article[data-id]');
    for (let i = 0; i < rows.length; i++) {
      const item = entries[i], row = rows[i];
      if (annotate) annotate(row, item);
      prepare(row, item);
      if (heading) heading(row, i ? entries[i-1] : previous, item);
    }
    // A background window can receive focus before its focusin event.
    const hadFocus = focus || document.activeElement === el;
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
      if (pages[i].entries.length > pageSize) {
        subdivide(pages[i]);
        i = locate(box.top - buffer) - 1;
        continue;
      }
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
      if (page.entries.length > pageSize) continue;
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
    const page = owners.get(row);
    if (!page) return;
    const focused = subdivide(page, false);
    const target = focused.at(backwards ? -1 : 0);
    fill(target, backwards, true);
  });
  reveal = item => {
    const page = pageFor(item.id);
    if (page) fill(page);
    show(item);
  };
  function watch(decorate, cleanup) {
    if (!pages.length) return;
    prepare = decorate;
    release = cleanup;
    for (const el of list.querySelectorAll('.sj-page')) {
      const page = pages[Number(el.dataset.page) - 1];
      bind(page, el);
    }
    schedule();
  }
  function deferredDays(el, previous, heading) {
    const page = owners.get(el);
    if (!page) return null;
    page.heading = heading;
    page.previous = previous;
    return page.entries;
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
      const page = pageFor(entry.record ?? entry.id);
      if (page) fill(page);
      const selector = entry.record ? 'data-h="' + history.indexOf(entry.record) + '"' : 'data-id="' + entry.id + '"';
      const row = list.querySelector('article[' + selector + ']');
      if (!row || sectionOf(row) !== entry.group) continue;
      list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top - entry.offset;
      break;
    }
  }
  return {watch, deferredDays, setSearch, remember, restore, eagerRows,
    taskCount:() => tasks, unfiledCount:() => unfiled, total:() => pages.length ? count : null};
};
