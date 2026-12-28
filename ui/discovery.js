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
    const isOriginal = note === item.originalText || note === item.previousTaskText;
    button.title = isOriginal ? '查看原文' : note === item.memo ? '查看完整备注' : '查看完整导入备注';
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
    if (isOriginal) {
      text.prepend(note === item.previousTaskText ? '旧标题 · ' : '原文 · ');
    }
    button.append(text);
    button.onclick = event => {
      event.stopPropagation();
      if (popup.hidden && items.includes(item)) {
        detail(item);
        if (isOriginal) {
          for (const section of popup.querySelectorAll('.edit-origin')) {
            if (section.querySelector('div')?.textContent === note) {
              section.open = true;
              section.scrollIntoView({block:'nearest'});
            }
          }
        }
      }
    };
    return button;
  }

  // Use one candidate set for title and note hits so a matching note cannot
  // bypass the current category, source, or project.
  function contains(text, literal) {
    return typeof text === 'string' && text.toLowerCase().includes(literal);
  }
  function titleMatches(item, literal) {
    const name = projectName(item.p);
    // A phrase can span a field boundary. Avoid joining three strings for
    // every row on each keystroke when the query has no separator.
    if (literal.includes(' ')) {
      return contains([item.t, item.sub, name].join(' '), literal);
    }
    return contains(item.t, literal) || contains(item.sub, literal) || contains(name, literal);
  }
  function searchRecords(literal, candidates) {
    const matches = candidates.filter(item =>
      contains(item.memo, literal) || contains(item.captureNote, literal) ||
      titleMatches(item, literal) || contains(item.originalText, literal) ||
      contains(item.previousTaskText, literal) || contains(item.original, literal));
    // Compute UTF-16 hit offsets and excerpts only when a row is mounted.
    function annotate(row, item) {
      function appendHit(note) {
        const hit = typeof note === 'string' && findLiteral(note, literal);
        if (hit) {
          row.append(createHit(item, note, hit));
        }
        return !!hit;
      }
      if (appendHit(item.memo) || appendHit(item.captureNote) || titleMatches(item, literal)) {
        return;
      }
      if (!appendHit(item.originalText)) {
        appendHit(item.previousTaskText);
      }
    }
    return {matches, annotate};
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
    const plainAttachment = popup.querySelector('#edit:read-only') && !window.sjDirtyEditor?.();
    if (!drop.hidden || quickActive || (!popup.hidden && !plainAttachment &&
        popup.querySelector('#titleTask,#edit,#projectForm,#localNote,#logManager'))) {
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

  // Keep direct copy and location actions alongside the common editor.
  window.addAttachmentActions = function (value) {
    const secondary = popup.querySelector('#copy')?.closest('.row');
    if (!secondary || value.todo) {
      return;
    }
    const info = popup.querySelector(':scope > .sub');
    const localPrefix = '本地文件 · ';
    if (info && value.sub?.startsWith(localPrefix)) {
      const type = popup.querySelector('.attachmentIcon')?.dataset.label;
      const source = value.src === '文件' && type ? type : value.src;
      info.textContent = [projectName(value.p), source, value.sub.slice(localPrefix.length)]
        .filter(Boolean).join(' · ');
    }
    const caption = popup.querySelector('.capture-note');
    if (caption) {
      secondary.before(caption);
    }
    const locate = popup.querySelector('[data-cmd=locate]');
    if (locate) {
      secondary.querySelector('#remove').before(locate);
    }
    secondary.classList.add('sj-file-secondary');
    // The record editor adds a common project and purpose selector.
  };

  window.mountDiscovery = function (artwork, records) {
    records.setSearch(searchRecords);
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
    const menuEntry = document.createElement('button');
    menuEntry.id = 'menuInbox';
    menuEntry.type = 'button';
    menuEntry.dataset.cmd = 'inboxEntry';
    menuEntry.innerHTML = ic('Inbox', SYMBOL_SIZE) + '待整理<span class="sp"></span>';
    const total = document.createElement('span');
    menuEntry.append(total);
    menuEntry.onclick = button.onclick;
    menu.querySelector('#help').before(menuEntry);

    return function refreshDiscovery() {
      const count = records.unfiledCount();
      button.hidden = !count;
      menuEntry.hidden = !count;
      total.textContent = String(count);
      button.title = '待整理 · ' + count + ' 条未分类';
      button.setAttribute('aria-label', button.title);
      badge.textContent = count > MAX_BADGE ? '99+' : String(count);
    };
  };
})();
