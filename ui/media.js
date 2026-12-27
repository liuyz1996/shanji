// The picker only requests images explicitly offered by the desktop. No file paths
// or preview pixels are added to the workspace snapshot.
window.mountMedia = function (bridge) {
  const pending = new Map();
  const draftUrls = new Set();
  const attached = new WeakMap();
  let serial = 0;
  let zoom = null;
  const node = (tag, name, text) => {
    const item = document.createElement(tag);
    item.className = name;
    if (text) item.textContent = text;
    return item;
  };
  const isImage = v => !!v && (v.k === 'img' || (v.k === 'file' && !!v.sourceRef &&
    /\.(png|jpe?g|bmp|gif|webp)$/i.test(v.original || v.t)));
  function size(v) {
    const value = v.sub?.match(/[0-9.]+\s*(?:MB|KB|B)$/)?.[0] || '';
    const kb = parseFloat(value);
    return value.endsWith('KB') && kb >= 1024 ? (kb / 1024).toFixed(2) + ' MB' : value;
  }
  const caption = v => v.original || v.t;
  const mark = v => v.origin === '截图' || v.src === '截图' ? '截图' : '图片';

  bridge?.ready.connect((key, raw) => {
    const resolve = pending.get(key);
    if (!resolve) return;
    pending.delete(key);
    let result;
    try { result = JSON.parse(raw); } catch { result = null; }
    resolve(result?.url?.startsWith('data:image/png;base64,') ? result : null);
  });

  function preview(v) {
    if (v.k === 'img' && v.img) {
      if (v.img.startsWith('blob:')) draftUrls.add(v.img);
      return Promise.resolve({url:v.img});
    }
    if (!bridge || !v.sourceRef) return Promise.resolve(null);
    if (attached.has(v)) return attached.get(v);
    const data = new Promise(resolve => {
      const key = 'image-' + (++serial);
      pending.set(key, resolve);
      bridge.request(key, v.sourceRef);
    });
    // Coalesce simultaneous requests only. Every later view rechecks the original.
    attached.set(v, data);
    data.then(() => attached.delete(v));
    return data;
  }

  function collapse(restore = true) {
    if (!zoom) return;
    const {cover, prior, standalone} = zoom;
    zoom = null;
    cover.remove();
    if (standalone?.isConnected) popup.hidden = true;
    if (restore && prior?.isConnected) prior.focus({preventScroll:true});
  }

  function expand(v, url, trigger, back = null) {
    collapse(false);
    const parent = trigger.closest('#popup,#drop');
    if (!parent || parent.hidden) return;
    const prior = parent.querySelector('#childName, #folderSearch:not([hidden])') ||
      parent.querySelector('.fsearch input:not([disabled]),#projectName') || trigger;
    const cover = node('button','sj-zoom');
    cover.type = 'button';
    cover.dataset.cmd = 'collapseImage';
    cover.setAttribute('aria-label', back ? '收起大图，返回列表' : '收起大图，返回项目选择');
    const image = node('img','');
    image.src = url;
    image.alt = caption(v);
    image.draggable = false;
    cover.append(image, node('span','','单击或按 Esc 返回'));
    cover.onclick = e => { e.stopPropagation(); collapse(); };
    zoom = {cover, prior:back || prior, standalone:back && trigger};
    parent.append(cover);
    cover.focus({preventScroll:true});
  }
  window.addEventListener('keydown', event => {
    if (!zoom || !['Escape','Tab'].includes(event.key) || event.isComposing) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!event.repeat) collapse();
  },true);

  function thumbnail(v, meta) {
    const button = node('button','sj-thumbnail');
    button.type = 'button';
    button.setAttribute('aria-label','放大图片预览');
    button.dataset.cmd = 'previewImage';
    button.disabled = true;
    button.textContent = '载入中';
    function unavailable() {
      button.textContent = '暂无预览';
      button.setAttribute('aria-label','暂无预览');
      button.title = '原件不可用、图片损坏或尺寸超过预览限制';
      button.disabled = true;
    }
    preview(v).then(data => {
      if (!button.isConnected) return;
      if (!data) { unavailable(); return; }
      const image = node('img','');
      image.alt = caption(v);
      image.draggable = false;
      image.onerror = unavailable;
      image.onload = () => {
        if (!button.isConnected) return;
        const w = data.width || image.naturalWidth;
        const h = data.height || image.naturalHeight;
        if (meta) meta.textContent = [w + ' × ' + h, size(v)].filter(Boolean).join(' · ');
        button.title = '点击放大预览';
        button.disabled = false;
      };
      button.onclick = event => {
        event.stopPropagation();
        expand(v, data.url, button);
      };
      const badge = node('span','sj-expand');
      badge.innerHTML = '<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">' +
        '<path d="M2 6V2h4m4 0h4v4m0 4v4h-4m-4 0H2v-4" fill="none" stroke="white" stroke-width="1.6"/></svg>';
      button.replaceChildren(image, badge);
      image.src = data.url;
    });
    return button;
  }

  function captureTime(v) {
    const stamp = v.t.match(/^剪贴板图片_\d{8}_(\d\d)(\d\d)(\d\d)_\d{6}\./);
    return stamp ? stamp.slice(1).join(':') : '';
  }

  function labelTask(v) {
    const time = captureTime(v);
    if (v.fromClipboard && time) v.task = (mark(v) === '截图' ? '截图' : '剪贴板图片') + ' · ' + time;
  }

  function decorateTask(article, item) {
    if (!item.todo || item.k !== 'img' || !item.img || article.querySelector('.sj-task-thumb')) return;
    const thumb = node('img','sj-task-thumb');
    thumb.alt = mark(item);
    thumb.draggable = false;
    thumb.src = item.img;
    article.querySelector('.row .bodytext')?.before(thumb);
  }

  function category(v) {
    const row = node('div','sj-kind');
    const type = node('span','sj-media-type',mark(v));
    row.append(type);
    if (v.sourceRef) {
      const label = node('span','sj-media-origin','仅关联原件');
      const format = (caption(v).split('.').pop() || '').toUpperCase();
      label.dataset.extension = format;
      row.append(label);
    } else if (v.fromClipboard) {
      // Windows reports pixels, not whether the person captured a screenshot.
      const toggle = node('button','sj-shot-switch');
      toggle.type = 'button';
      toggle.dataset.cmd = 'imageKind';
      function paint() {
        const shot = mark(v) === '截图';
        type.textContent = shot ? '截图' : '图片';
        type.classList.toggle('is-shot',shot);
        toggle.textContent = shot ? '改为图片' : '标为截图';
        toggle.setAttribute('aria-pressed',String(shot));
      }
      toggle.onclick = e => {
        e.stopPropagation();
        v.src = v.origin = mark(v) === '截图' ? '图片' : '截图';
        labelTask(v);
        paint();
        const field = drop.querySelector('.folder-panel input:not([hidden])') || drop.querySelector('.fsearch input');
        field?.focus({preventScroll:true});
      };
      paint();
      row.append(toggle);
    }
    return row;
  }

  function header(lead, v) {
    if (!isImage(v)) return;
    lead.classList.add('sj-media-lead');
    lead.querySelector(':scope > svg,:scope > .attachmentIcon')?.remove();
    const words = node('div','sj-preview-words');
    const title = lead.querySelector('b');
    const meta = node('span','sj-dimensions',size(v));
    if (v.fromClipboard) {
      const stamp = captureTime(v);
      if (stamp) title.textContent = '剪贴板 · ' + stamp;
    }
    words.append(category(v),title,meta);
    lead.prepend(thumbnail(v,meta),words);
  }

  function detailImage(v) {
    if (!isImage(v) || v.todo || popup.querySelector('.sj-detail-picture')) return;
    const container = node('div','sj-detail-picture');
    container.append(thumbnail(v));
    const embedded = popup.querySelector(':scope > img');
    if (embedded) embedded.replaceWith(container);
    else popup.querySelector('.sub')?.after(container);
  }

  // Only an explicit click on the detached picture can open this modal.
  // If a capture or another dialog supersedes it, discard late responses.
  function expandPreview(v) {
    if (!isImage(v) || !popup.hidden || !drop.hidden || quickActive) return;
    const back = document.activeElement;
    dialog('图片预览','<p class="sj-peek-image">正在载入图片…</p>');
    const marker = popup.querySelector('.sj-peek-image');
    preview(v).then(data => {
      if (!marker.isConnected || popup.hidden || quickActive || !drop.hidden) return;
      if (data) expand(v,data.url,marker,back);
      else marker.textContent = '图片已不可用';
    });
  }

  function receipt(values) {
    const v = values.length === 1 && values[0];
    if (!isImage(v)) return;
    const toast = document.querySelector('#toast');
    if (toast.hidden) return;
    const picture = node('img','sj-receipt-photo');
    picture.alt = mark(v);
    picture.hidden = true;
    toast.prepend(picture);
    preview(v).then(data => {
      if (!picture.isConnected || toast.hidden || !data) return;
      picture.onload = () => { picture.hidden = false; };
      picture.src = data.url;
    });
  }

  function release() {
    if (zoom && (!zoom.cover.isConnected || zoom.cover.closest('[hidden]'))) collapse(false);
    for (const panel of [drop, popup]) {
      if (panel.hidden) {
        for (const button of panel.querySelectorAll('.sj-thumbnail')) button.remove();
      }
    }
    if (!draftUrls.size || !drop.hidden || !popup.hidden) return;
    const keep = new Set([...items,...history.map(h=>h.value)].map(v=>v?.img));
    for (const url of draftUrls) if (!keep.has(url)) URL.revokeObjectURL(url);
    draftUrls.clear();
  }
  // Opening a preview must not overwrite the system clipboard. Copy remains
  // available as an explicit command in the detail sheet.
  list.addEventListener('click', event => {
    if (event.target.closest('button') || !note.hidden) return;
    const article = event.target.closest('article[data-id]');
    const value = article && items.find(item => item.id === Number(article.dataset.id));
    if (!isImage(value) || value.todo) return;
    event.stopImmediatePropagation();
    detail(value);
  },true);
  const observer = new MutationObserver(release);
  for (const parent of [drop,popup]) {
    observer.observe(parent,{childList:true,attributes:true,attributeFilter:['hidden']});
  }
  return {header,thumbnail,detailImage,receipt,isImage,collapse,labelTask,decorateTask,expandPreview};
};
