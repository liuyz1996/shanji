// The order in this in-memory draft is authoritative. Names are not identifiers.
(() => {
  const REMOVE_ICON_SIZE = 14;

  function makeEntry(value, index, count, artwork) {
    const row = document.createElement('li');
    row.className = 'sj-entry';
    row.dataset.order = String(index + 1);

    const file = value.k === 'file' || value.k === 'img';
    if (file) {
      row.append(window.sjMedia?.isImage(value) ? window.sjMedia.thumbnail(value) : artwork.mark(value));
    }
    const title = document.createElement('span');
    title.className = 'sj-label';
    title.textContent = value.t;
    title.title = value.t;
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
    remove.setAttribute('aria-label', '移除第 ' + (index + 1) + ' 项 ' + value.t);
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

  function clientTools(review, rows, values, options) {
    if (!options) {
      return () => {};
    }
    const toggle = document.createElement('button');
    const groups = document.createElement('div');
    toggle.type = 'button';
    toggle.className = 'sj-clients';
    toggle.textContent = '按客户分';
    groups.className = 'sj-client-groups';
    groups.setAttribute('aria-label', '选一组收取，保留其他资料');
    review.append(toggle, groups);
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
      if (!enabled) {
        return;
      }
      if (owners.size < 2) {
        groups.textContent = '为不同客户指定标签后，可以分开收取';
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
      const choices = new Set([...options.owners, ...values.map(clientOf)].filter(Boolean));
      values.forEach((value, index) => {
        const row = rows.children[index];
        row.querySelector('.sj-client')?.remove();
        if (!enabled) {
          return;
        }
        const field = document.createElement('select');
        field.className = 'sj-client';
        field.setAttribute('aria-label', '第 ' + (index + 1) + ' 项客户');
        field.add(new Option('未标记', ''));
        for (const name of choices) {
          field.add(new Option(name, name));
        }
        field.value = clientOf(value);
        field.onchange = () => {
          labels.set(value, field.value);
          updateGroups();
        };
        row.querySelector('.sj-remove').before(field);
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
      rows.replaceChildren(...values.map((value, i) => makeEntry(value, i, values.length, artwork)));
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
