// Build display state from existing records. Only the established picker moves a card.
(() => {
  const UNFILED = -2;
  const MAX_BADGE = 99;
  const CONTEXT_BEFORE = 6;
  const CONTEXT_AFTER = 60;
  const SHORT_NOTE = 18;
  const MAX_HIGHLIGHT = 80;
  const SYMBOL_SIZE = 18;
  const ARROW_SIZE = 13;

  // Fold case like the main title search. A pasted paragraph must not be
  // compiled into a regular expression. Map expanding characters such as İ
  // back to their original UTF-16 offsets for the highlighted excerpt.
  function findLiteral(note, needle) {
    const folded = note.toLowerCase();
    const start = folded.indexOf(needle);
    if (start < 0) {
      return null;
    }
    const end = start + needle.length;
    if (folded.length === note.length) {
      return {start, end};
    }
    let offset = 0;
    let source = 0;
    let first = 0;
    for (const character of note) {
      if (offset <= start) {
        first = source;
      }
      source += character.length;
      offset += character.toLowerCase().length;
      if (offset >= end) {
        return {start:first, end:source};
      }
    }
    return null;
  }

  function createHit(item, note, match) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'sj-hit';
    button.dataset.cmd = 'noteHit';
    button.title = '查看完整导入备注';
    const text = document.createElement('span');
    const mark = document.createElement('mark');
    const {start, end} = match;
    const sample = Array.from(note.slice(start, Math.min(start + 2 * MAX_HIGHLIGHT, end)));
    mark.textContent = sample.slice(0, MAX_HIGHLIGHT).join('');
    const before = note.length <= SHORT_NOTE ? SHORT_NOTE : CONTEXT_BEFORE;
    const prefix = Array.from(note.slice(Math.max(0, start - 2 * (before + 1)), start));
    const suffix = Array.from(note.slice(end, end + 2 * (CONTEXT_AFTER + 1)));
    text.append(prefix.length > before ? '…' : '',
      prefix.slice(-before).join(''), mark,
      sample.length > MAX_HIGHLIGHT || end - start > 2 * MAX_HIGHLIGHT ? '…' : '',
      suffix.slice(0, CONTEXT_AFTER).join(''),
      suffix.length > CONTEXT_AFTER ? '…' : '');
    button.append(text);
    button.onclick = event => {
      event.stopPropagation();
      if (popup.hidden && items.includes(item)) {
        detail(item);
      }
    };
    return button;
  }

  function addNoteMatches() {
    const query = search.value.trim();
    if (!query) {
      return;
    }
    const literal = query.toLowerCase();
    const hits = new Map();
    for (const item of items) {
      if (typeof item.captureNote !== 'string' || !scope(item)) {
        continue;
      }
      const match = findLiteral(item.captureNote, literal);
      if (match) {
        hits.set(item.id, createHit(item, item.captureNote, match));
      }
    }
    if (!hits.size) {
      return;
    }
    const existing = new Map();
    for (const node of list.querySelectorAll('article[data-id]')) {
      existing.set(Number(node.dataset.id), node);
    }
    const results = document.createDocumentFragment();
    const header = document.createElement('div');
    header.className = 'head';
    header.textContent = '搜索结果';
    results.append(header);
    const template = document.createElement('template');
    for (const item of items) {
      let node = existing.get(item.id);
      const hit = hits.get(item.id);
      if (!node && hit) {
        template.innerHTML = card(item);
        node = template.content.firstElementChild;
      }
      if (node) {
        if (hit) {
          node.append(hit);
        }
        results.append(node);
      }
    }
    list.replaceChildren(results);
  }

  function createRoute(item, artwork) {
    const route = document.createElement('button');
    route.className = 'sj-route';
    route.type = 'button';
    route.dataset.cmd = 'assignProject';
    route.dataset.id = String(item.id);
    if (item.k === 'file' || item.k === 'img') {
      route.append(artwork.mark(item));
    } else {
      const thumbnail = document.createElement('span');
      thumbnail.className = 'sj-type';
      const symbol = item.todo ? 'SquareCheckBig' : item.k === 'link' ? 'Globe' : 'TextQuote';
      thumbnail.innerHTML = ic(symbol, SYMBOL_SIZE);
      route.append(thumbnail);
    }
    const label = document.createElement('span');
    const title = document.createElement('span');
    const info = document.createElement('small');
    label.className = 'sj-label';
    title.textContent = item.t;
    title.title = item.t;
    info.textContent = [item.todo ? '待办' : '资料', item.src || '手动', item.star ? '收藏' : '']
      .filter(Boolean).join(' · ');
    label.append(title, info);
    const action = document.createElement('span');
    action.className = 'sj-action';
    action.innerHTML = '归入项目' + ic('ChevronDown', ARROW_SIZE);
    route.append(label, action);
    return route;
  }

  function showQueue(artwork) {
    if (!popup.hidden || !drop.hidden || quickActive) {
      return;
    }
    const unfiled = items.filter(value => value.p === UNFILED);
    if (!unfiled.length) {
      return;
    }
    menu.hidden = true;
    dialog('待整理 · ' + unfiled.length, '<div class="sj-queue"></div>');
    const queue = popup.querySelector('.sj-queue');
    for (const item of unfiled) {
      queue.append(createRoute(item, artwork));
    }
    queue.onclick = event => {
      const row = event.target.closest('.sj-route');
      if (!row) {
        return;
      }
      const value = items.find(item => item.id === Number(row.dataset.id) && item.p === UNFILED);
      if (value) {
        picker(value);
      }
    };
    popup.scrollTop = 0;
    queue.firstElementChild.focus({preventScroll:true});
  }

  window.mountDiscovery = function (artwork) {
    const button = document.createElement('button');
    button.id = 'inboxEntry';
    button.className = 'sj-inbox ic';
    button.type = 'button';
    button.innerHTML = ic('Inbox', SYMBOL_SIZE);
    const badge = document.createElement('span');
    badge.className = 'sj-badge';
    badge.setAttribute('aria-hidden', 'true');
    button.append(badge);
    button.onclick = () => showQueue(artwork);
    shelf.querySelector('#find').before(button);

    return function refreshDiscovery() {
      const count = items.reduce((sum, item) => sum + Number(item.p === UNFILED), 0);
      button.hidden = !count;
      button.title = '待整理 · ' + count + ' 条未分类';
      button.setAttribute('aria-label', button.title);
      badge.textContent = count > MAX_BADGE ? '99+' : String(count);
      addNoteMatches();
    };
  };
})();
