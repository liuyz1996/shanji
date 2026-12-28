// The order in this in-memory draft is authoritative. Names are not identifiers.
(() => {
  const REMOVE_ICON_SIZE = 14;

  // Draft-only identities. Folder hints are never serialized with the record.
  const locations = new WeakMap();
  const labelled = new WeakSet();
  function location(value, name) {
    if (typeof name === 'string' && name.trim()) {
      locations.set(value, name.trim());
    }
    return value;
  }
  function tagged(value) {
    return labelled.has(value) || Boolean(clientOf(value));
  }
  function mixed(values) {
    return new Set(values.map(clientOf).filter(Boolean)).size > 1;
  }
  function confirm(values) {
    const review=drop.querySelector('.sj-review.by-client');
    if (!review || !values || !mixed(values)) {
      return true;
    }
    review.open=true;
    const text=review.querySelector('.sj-client-groups');
    if (text && !text.querySelector('[role="status"]')) {
      const hint=document.createElement('span');
      hint.setAttribute('role','status');
      hint.textContent='含不同客户，请先选一组或明确合收整批';
      text.prepend(hint);
    }
    return false;
  }
  window.sjBatchLabels = {location, tagged, mixed, confirm};
  function disambiguate(values,rows,artwork) {
    if (!artwork.parentHints) {
      return;
    }
    const groups=new Map();
    values.forEach((item,index)=>{
      if (!item.sourceRef) {
        return;
      }
      const key=item.t.toLowerCase();
      if (!groups.has(key)) {
        groups.set(key,[]);
      }
      groups.get(key).push({item,node:rows.children[index]});
    });
    for (const entries of groups.values()) {
      if (entries.length<2 || new Set(entries.map(e=>locations.get(e.item))).size===entries.length) {
        continue;
      }
      artwork.parentHints(entries.map(e=>e.item.sourceRef)).then(names=>{
        if (entries.length!==names.length) {
          return;
        }
        entries.forEach(({item,node},index)=>{
          if (!names[index] || !node.isConnected) {
            return;
          }
          location(item,names[index]);
          const span=node.querySelector('.sj-label');
          span.title=names[index]+' › '+item.t;
          span.textContent=span.title;
          node.querySelector('.sj-remove').setAttribute('aria-label','移出 '+span.title);
        });
      });
    }
  }
  function makeEntry(value, index, count, artwork, duplicate) {
    const row = document.createElement('li');
    row.className = 'sj-entry';
    row.dataset.order = String(index + 1);

    const file = value.k === 'file' || value.k === 'img';
    if (file) {
      row.append(window.sjMedia?.isImage(value) ? window.sjMedia.thumbnail(value) : artwork.mark(value));
    }
    const title = document.createElement('span');
    title.className = 'sj-label';
    const parent = duplicate && locations.get(value);
    title.textContent = parent ? parent + ' › ' + value.t : value.t;
    title.title = title.textContent;
    row.append(title);

    const size = document.createElement('span');
    size.className = 'sj-size';
    const unit = file && value.sub?.match(/\d+(?:\.\d+)? (?:KB|MB|GB|B)$/);
    size.dataset.size = file ? (unit ? unit[0] : '文件') : value.k === 'link' ? '链接' : '文字';
    row.append(size);

    const remove = document.createElement('button');
    remove.className = 'sj-remove';
    remove.dataset.cmd = 'reviewRemove';
    remove.dataset.index = String(index);
    remove.type = 'button';
    remove.disabled = count <= 1;
    remove.setAttribute('aria-label', '移除第 ' + (index + 1) + ' 项 ' + title.title);
    remove.title = remove.disabled ? '只剩一项，可取消整批' : '仅移出本次清单，保留原件';
    remove.innerHTML = ic('X', REMOVE_ICON_SIZE);
    row.append(remove);
    return row;
  }

  // Labels exist only in the current import session. Never derive them
  // from a chat, a window title, a file name or an attachment's contents.
  const labels = new WeakMap();
  function clientOf(row) {
    return labels.get(row) ?? (typeof row.customer === 'string' ? row.customer.trim() : '');
  }

  function addClient(row, value, index, hints, options, update) {
    const field = document.createElement('input');
    field.type = 'text';
    field.autocomplete = 'off';
    field.className = 'sj-client';
    field.placeholder = '客户（选填）';
    field.setAttribute('list', hints.id);
    field.setAttribute('aria-label', '第 ' + (index + 1) + ' 项客户');
    field.value = clientOf(value);
    const suggest = () => {
      const matches = options.clientHints(field.value.trim());
      hints.replaceChildren(...matches.map(name => new Option(name, name)));
      return matches;
    };
    // A blur-triggered change can occur between pointerdown and click.
    // Preserve the actual group button when its label has not changed.
    function storeLabel() {
      const name = field.value.trim();
      if (clientOf(value) === name) {
        return;
      }
      if (name) {
        labelled.add(value);
      }
      labels.set(value, name);
      update();
    }
    field.onfocus = suggest;
    field.oninput = event => {
      if (event.isComposing) {
        return;
      }
      suggest();
      storeLabel();
    };
    field.onchange = field.oncompositionend = storeLabel;
    field.onkeydown = event => {
      if (event.isComposing || event.repeat || event.shiftKey || event.ctrlKey || event.altKey) {
        return;
      }
      if (event.key === 'Tab' && field.value.trim()) {
        const names = suggest();
        if (names.length === 1 && field.value !== names[0]) {
          event.preventDefault();
          field.value = names[0];
          field.onchange();
        }
      }
      if (event.key === 'Enter') {
        event.preventDefault();
        event.stopPropagation();
        field.onchange();
        drop.querySelector('.fsearch input:not([hidden])')?.focus();
      }
    };
    row.querySelector('.sj-remove').before(field);
  }
  function addCheck(row, value, index, marked, update) {
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.className = 'sj-pick-entry';
    check.checked = marked.has(value);
    check.setAttribute('aria-label', '只选第 ' + (index + 1) + ' 项 ' + value.t);
    check.onchange = () => {
      if (check.checked) {
        marked.add(value);
      } else {
        marked.delete(value);
      }
      update();
    };
    row.prepend(check);
  }

  function clientTools(review, rows, values, options) {
    if (!options) {
      return () => {};
    }
    const toggle = document.createElement('button');
    const groups = document.createElement('div');
    const hints = document.createElement('datalist');
    hints.id = 'sjClientHints';
    const marked = new WeakSet();
    toggle.type = 'button';
    toggle.className = 'sj-clients';
    toggle.textContent = '按客户分';
    groups.className = 'sj-client-groups';
    groups.setAttribute('aria-label', '选一组收取，保留其他资料');
    review.append(toggle, groups, hints);
    let enabled = values.some(clientOf);

    function updateGroups() {
      const owners = new Map();
      for (const row of values) {
        const key = clientOf(row);
        if (!owners.has(key)) {
          owners.set(key, []);
        }
        owners.get(key).push(row);
      }
      groups.replaceChildren();
      groups.hidden = !enabled;
      const chosen = enabled ? values.filter(row => marked.has(row)) : [];
      options.selectGroup(chosen);
      if (!enabled) {
        return;
      }
      if (chosen.length) {
        groups.textContent = '已选 ' + chosen.length + ' 条，直接选择项目收取';
        return;
      }
      if (owners.size < 2) {
        groups.textContent = '勾选要一起收的资料，或输入客户标签';
        return;
      }
      for (const [name, members] of owners) {
        const only = document.createElement('button');
        only.type = 'button';
        only.className = 'batch-only';
        const who = name || '未标记';
        only.textContent = who + ' · ' + members.length + (name ? '　只收这家' : '　只收此组');
        only.title = '只收「' + who + '」的 ' + members.length + ' 条，保留其他勾选';
        only.onclick = () => options.take(members, who);
        groups.append(only);
      }
    }
    function showLabels() {
      review.classList.toggle('by-client', enabled);
      toggle.textContent = enabled ? '合收整批' : '按客户分';
      toggle.setAttribute('aria-pressed', String(enabled));
      toggle.hidden = values.length < 2;
      if (enabled) {
        hints.replaceChildren(...options.clientHints('').map(name => new Option(name, name)));
      }
      values.forEach((value, index) => {
        const row = rows.children[index];
        row.querySelector('.sj-client')?.remove();
        row.querySelector('.sj-pick-entry')?.remove();
        if (!enabled) {
          return;
        }
        addCheck(row, value, index, marked, updateGroups);
        addClient(row, value, index, hints, options, updateGroups);
      });
      updateGroups();
    }
    toggle.onclick = () => {
      enabled = !enabled;
      showLabels();
    };
    return showLabels;
  }

  window.createBatchReview = function (values, artwork, onChange, options) {
    const review = document.createElement('details');
    const summary = document.createElement('summary');
    const rows = document.createElement('ul');
    const status = document.createElement('div');
    const restore = document.createElement('button');
    let removed = null;

    review.className = 'import-preview sj-review';
    restore.type = 'button';
    restore.className = 'sj-undo';
    restore.dataset.cmd = 'reviewUndo';
    restore.textContent = '撤销';
    status.className = 'sj-status';
    status.setAttribute('role', 'status');
    review.append(summary, rows, status);
    const showLabels = clientTools(review, rows, values, options);

    function renderEntries() {
      summary.textContent = values.length + ' 项 · 查看清单';
      const offset = rows.scrollTop;
      const occurrences = new Map();
      for (const value of values) {
        const key = value.t.toLowerCase();
        occurrences.set(key, (occurrences.get(key) || 0) + 1);
      }
      rows.replaceChildren(...values.map((value, i) => makeEntry(
        value, i, values.length, artwork, occurrences.get(value.t.toLowerCase()) > 1
      )));
      disambiguate(values,rows,artwork);
      showLabels();
      rows.scrollTop = offset;
      status.replaceChildren();
      status.hidden = !removed;
      if (removed) {
        status.append('已移出 1 项', restore);
      }
    }

    function releaseRemoved() {
      const image = removed?.value.img;
      if (typeof image === 'string' && image.startsWith('blob:')) {
        URL.revokeObjectURL(image);
      }
      removed = null;
    }

    rows.onclick = event => {
      const button = event.target.closest('.sj-remove');
      if (!button || button.disabled || values.length < 2) {
        return;
      }
      event.stopPropagation();
      const index = Number(button.dataset.index);
      releaseRemoved();
      removed = {index, value:values.splice(index, 1)[0]};
      onChange();
      renderEntries();
      restore.focus({preventScroll:true});
    };
    restore.onclick = event => {
      event.stopPropagation();
      if (!removed) {
        return;
      }
      const {index, value} = removed;
      removed = null;
      values.splice(index, 0, value);
      onChange();
      renderEntries();
      rows.children[index].querySelector('button').focus({preventScroll:true});
    };

    // A cancelled or replaced draft must not retain its File objects.
    const lifetime = new MutationObserver(() => {
      // The log overlay parks the current editor's actual nodes until close.
      if (!review.isConnected && popup.querySelector('#logManager')) {
        return;
      }
      if (!review.isConnected || review.closest('[hidden]')) {
        lifetime.disconnect();
        releaseRemoved();
        review.remove();
      }
    });
    for (const parent of [drop, popup]) {
      lifetime.observe(parent, {childList:true, subtree:true, attributeFilter:['hidden']});
    }
    renderEntries();
    return review;
  };
})();
