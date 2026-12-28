// File artwork is a view of the attachment, never part of a saved record.
window.mountIcons = function (native) {
  const types = new Map();
  function register(kind, name, extensions) {
    for (const ext of extensions.split(' ')) types.set(ext, {kind, name});
  }
  register('shortcut','快捷方式','lnk url webloc appref-ms');
  register('word','文档','doc docx docm dot dotx odt wps rtf pages');
  register('sheet','电子表格','xls xlsx xlsm xlsb xlt xltx csv tsv ods et numbers');
  register('slides','演示文稿','ppt pptx pptm pps ppsx odp dps key');
  register('pdf','PDF 文档','pdf');
  register('archive','压缩包','zip 7z rar tar gz bz2 xz tgz zst cab');
  register('text','文本','txt log md markdown nfo srt');
  register('image','图片','jpeg jpg gif webp png bmp heif heic tif tiff avif svg ico psd ai raw');
  register('video','视频','mp4 mkv avi mov mpeg mpg webm m4v wmv flv');
  register('audio','音频','mp3 flac ogg wav wma m4a aac opus amr');
  register('app','应用程序','exe msi msix appx apk dmg');
  register('code','代码','js jsx mjs ts tsx html htm css xml json yml yaml py pyw cs java rs go php sql c cpp h sh ps1 cmd bat vue');

  const shapes = {
    word:'<path d="M4 6l4 13 4-10 4 10 4-13" stroke-width="2.4"/>',
    sheet:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 10v10"/>',
    slides:'<path d="M10.5 3.8a8.4 8.4 0 1 0 9.7 9.7h-9.7z"/><path d="M14 3a8 8 0 0 1 7 7h-7z" fill="currentColor" stroke-width="1.3"/>',
    archive:'<path d="M10 1h3m-2 3h3m-4 3h3m-2 3h3"/><rect x="9" y="13" width="6" height="8" rx="2"/><path d="M11.5 18h1"/>',
    pdf:'<path d="M5 18Q13 4 10 3C7 2 10 16 19 16s-4-8-13 0-4 6-1 2Z" stroke-width="2.1"/>',
    text:'<path d="M4 5h16M4 10h16M4 15h16M4 20h10"/>',
    code:'<path d="m7 6-5 6 5 6M17 6l5 6-5 6M14 4l-4 16"/>',
    generic:'<path d="M7 8h10M7 13h7"/>',
    app:'<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="M3 9h18M6 6.5h.1M9 6.5h.1"/>',
    video:'<path d="M7 5.8a1 1 0 0 1 1.5-.9l11 6.2a1 1 0 0 1 0 1.8l-11 6.2a1 1 0 0 1-1.5-.9Z" fill="currentColor"/>',
    audio:'<path d="M9 18V6l11-3v12M9 10l11-3"/><ellipse cx="6" cy="18" rx="3" ry="2.5" fill="currentColor"/><ellipse cx="17" cy="15" rx="3" ry="2.5" fill="currentColor"/>'
  };
  const tones = {
    word:'#2565cf', sheet:'#087957', slides:'#db5b27', pdf:'#cb3345',
    archive:'#b66c12', text:'#556f90', code:'#7751cb', generic:'#748093',
    app:'#286ddc', shortcut:'#286ddc', video:'#7550cb', audio:'#d94281', image:'#188579'
  };
  const svg = content => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
    'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + content + '</svg>';
  const shortcutBadge = '<span class="shortcutBadge">' + svg('<path d="M4 20v-4a9 9 0 0 1 9-9h6M13 2l6 5-6 6" stroke-width="3"/>') + '</span>';

  // Only visible application/shortcut cards need a native resource. A small
  // cache also avoids flashing the placeholder on tab and project switches.
  const cache = new Map(), pending = new Set();
  const staged = new WeakMap(), uploading = new Set();
  const visible = new IntersectionObserver(entries => {
    for (const {isIntersecting, target} of entries) {
      if (!isIntersecting || !target.isConnected) continue;
      visible.unobserve(target);
      const token = target.dataset.iconToken;
      if (cache.has(token)) paint(target, cache.get(token));
      else if (!pending.has(token)) {
        pending.add(token);
        native.request(token);
      }
    }
  });
  function paint(node, data) {
    if (!data) return;
    const img = document.createElement('img');
    img.alt = '';
    img.draggable = false;
    img.src = 'data:image/png;base64,' + data;
    node.firstElementChild.replaceWith(img);
  }
  if (native) native.ready.connect((token, data) => {
    if (!pending.delete(token)) return;
    // A busy manifest can temporarily return no artwork. Retry on the next view.
    if (data) {
      if (cache.size >= 96) cache.delete(cache.keys().next().value);
      cache.set(token, data);
    }
    for (const node of document.querySelectorAll('[data-icon-token="' + token + '"]')) paint(node, data);
  });
  function observe(node, token) {
    if (!/^[0-9a-f]{32}$/.test(token)) return;
    node.dataset.iconToken = token;
    if (cache.has(token)) paint(node, cache.get(token));
    else visible.observe(node);
  }

  // A folded ticket carries the same favorite cue on documents, raster
  // thumbnails, native icons and project folders. No artwork enters storage.
  const ticket = '<i class="sj-ticket" aria-hidden="true"></i>';
  function saved(node, on, pulse=false) {
    if (!node) return;
    const pin=node.querySelector(':scope > .sj-ticket');
    const base=node.dataset.label;
    if (base) {
      node.setAttribute('aria-label', base + (on ? ' · 已收藏' : ''));
      node.title = base + (node.dataset.ext ? ' · '+node.dataset.ext : '') + (on ? ' · 已收藏' : '');
    }
    node.toggleAttribute('data-saved',!!on);
    if (!on) {pin?.remove();return;}
    if (!pin) node.insertAdjacentHTML('beforeend',ticket);
    if (pulse && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      node.lastElementChild.animate([
        {transform:'translateY(-28%) scale(.75)',opacity:0},
        {transform:'translateY(4%) scale(1.07)',opacity:1,offset:.67},
        {transform:'translateY(0) scale(1)',opacity:1},
      ],{duration:240,easing:'ease-out'});
    }
  }
  function folder(color, starred=false) {
    const icon=document.createElement('span');
    icon.className='sj-folder-art';
    icon.setAttribute('aria-hidden','true');
    icon.style.setProperty('--folder-color',color);
    icon.innerHTML='<svg class="sj-folder-icon" viewBox="0 0 40 36" aria-hidden="true" focusable="false">'+
      '<path fill="currentColor" d="M2 9.5Q2 4 7.5 4h7.2c2.8 0 3.7 3.9 6.9 3.9h10.1Q37 7.9 37 13v14.8Q37 33 31.7 33H7.6Q2 33 2 27.5Z"/>'+
      '<path opacity=".15" d="M2 14h35v14Q37 33 32 33H7q-5 0-5-5Z"/>'+
      '<path class="sj-cover-sheet" d="M5.8 11h26q2 0 2 2v12h-28z" fill="#fff" opacity=".65"/>'+
      '<path class="sj-paper" d="M6.5 14h24q2 0 2 2v11h-26z" fill="white"/>'+
      '<path fill="currentColor" d="M2.8 20c0-2.2 1.6-3.7 3.8-3.7h12.5c3.5 0 4.1-2.9 7.9-2.9h8.5c2.4 0 3.8 1.6 3.4 4l-2.1 11.2q-.8 4.4-5.6 4.4H8.4q-4.7 0-5.1-4.6Z"/>'+
      '<path fill="#fff" opacity=".21" d="M2.8 20c0-2.2 1.6-3.7 3.8-3.7h12.5c3.5 0 4.1-2.9 7.9-2.9h8.5c2.4 0 3.8 1.6 3.4 4L3.3 28.4Z"/>'+
      '<path fill="none" stroke="white" opacity=".85" stroke-width="2.1" stroke-linecap="round" d="M9 27.4h8.2"/></svg>';
    saved(icon,starred);
    return icon;
  }
  function decoratePhoto(article,item) {
    if (item.k!=='img' || !item.img || !item.star) return;
    const img=article.querySelector('img.photo,img.sj-task-thumb');
    if (!img || img.parentNode.classList.contains('sj-photo-art')) return;
    const outer=document.createElement('span');
    outer.className='sj-photo-art';
    outer.setAttribute('role','img');
    outer.dataset.label=item.origin==='截图'||item.src==='截图'?'截图':'图片';
    img.before(outer);
    outer.append(img);
    saved(outer,true);
  }

  const badges = new Set(['word','sheet','slides','pdf','text','code','archive']);
  function describe(item) {
    const name = item.original || item.t;
    const ext = /\.([a-z0-9-]{1,12})$/i.exec(name)?.[1].toLowerCase();
    const type = types.get(ext) || {kind:'generic', name:'文件'};
    const kind = item.k === 'img' ? 'image' : type.kind;
    const label = item.k === 'img' ? '图片' : type.name;
    const suffix=ext && ext.length<=4 && badges.has(kind) ? ext.toUpperCase() : '';
    return {kind,label,ext,suffix};
  }
  function cue(item) {
    const {kind,suffix}=describe(item);
    return suffix ? {accent:tones[kind],suffix} : null;
  }
  function mark(item) {
    const {kind,label,ext,suffix}=describe(item);
    const node = document.createElement('span');
    node.className = 'attachmentIcon';
    node.dataset.kind = kind;
    if (suffix) node.dataset.suffix=suffix;
    node.setAttribute('role', 'img');
    node.dataset.label = label;
    if (ext) node.dataset.ext = ext.toUpperCase();
    node.style.setProperty('--ink', tones[kind]);
    if (kind === 'shortcut' || kind === 'app') {
      const glyph = ext === 'url' || ext === 'webloc' ? ic('Globe',24) : svg(shapes.app);
      node.innerHTML = '<span class="appGlyph">' + glyph + '</span>' + (kind === 'shortcut' ? shortcutBadge : '');
    } else {
      const glyph = kind === 'image' ? ic('Image',24) : svg(shapes[kind] || shapes.text);
      node.innerHTML = '<span class="docGlyph">' + glyph + '</span>';
    }
    saved(node, !!item.star);
    if (native && ['lnk', 'exe', 'ico'].includes(ext)) {
      if (item.attachment && !uploading.has(item.attachment)) {
        observe(node, item.attachment);
      } else if (item.id != null && (item.upload || item.attachment)) {
        node.dataset.waitingIcon = '';
        staged.set(node, item);
      }
    }
    return node;
  }

  function decorateCard(article, item) {
    if (item.k !== 'file' && !(item.k === 'img' && !item.img)) return;
    const row = article.querySelector('.row');
    const icon = mark(item);
    if (item.todo) {
      icon.classList.add('taskIcon');
      row.querySelector('.bodytext').before(icon);
    } else {
      row.querySelector('.file')?.replaceWith(icon);
    }
    const meta = row.querySelector('.sub');
    if (meta?.textContent.startsWith('本地文件 · ') && icon.dataset.kind !== 'generic') {
      meta.textContent = meta.textContent.replace('本地文件', icon.dataset.label);
    }
  }

  return {
    mark, folder, saved, decoratePhoto, cue,
    decorateCard,
    resetRows() { visible.disconnect(); },
    releaseRows(parent) {
      for (const icon of parent.querySelectorAll('[data-icon-token]')) visible.unobserve(icon);
    },
    transferred(token) { uploading.add(token); },
    committed() {
      uploading.clear();
      for (const node of document.querySelectorAll('[data-waiting-icon]')) {
        const item = staged.get(node);
        if (item?.attachment) {
          observe(node, item.attachment);
          delete node.dataset.waitingIcon;
          staged.delete(node);
        }
      }
    }
  };
};
