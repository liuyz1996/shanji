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

  window.createBatchReview = function (values, artwork, onChange) {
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

    function renderEntries() {
      summary.textContent = values.length + ' 项 · 查看清单';
      const offset = rows.scrollTop;
      rows.replaceChildren(...values.map((value, i) => makeEntry(value, i, values.length, artwork)));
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
