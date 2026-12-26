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
    text:'<path d="M4 5h16M4 10h16M4 15h16M4 20h10"/>',
    code:'<path d="m7 6-5 6 5 6M17 6l5 6-5 6M14 4l-4 16"/>',
    generic:'<path d="M7 8h10M7 13h7"/>',
    app:'<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="M3 9h18M6 6.5h.1M9 6.5h.1"/>',
    video:'<path d="M7 5.8a1 1 0 0 1 1.5-.9l11 6.2a1 1 0 0 1 0 1.8l-11 6.2a1 1 0 0 1-1.5-.9Z" fill="currentColor"/>',
    audio:'<path d="M9 18V6l11-3v12M9 10l11-3"/><ellipse cx="6" cy="18" rx="3" ry="2.5" fill="currentColor"/><ellipse cx="17" cy="15" rx="3" ry="2.5" fill="currentColor"/>'
  };
  const tones = {
    word:'#2565cf', sheet:'#168557', slides:'#db5b27', pdf:'#d93e4d',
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
    if (cache.size >= 96) cache.delete(cache.keys().next().value);
    cache.set(token, data);
    for (const node of document.querySelectorAll('[data-icon-token="' + token + '"]')) paint(node, data);
  });
  function observe(node, token) {
    if (!/^[0-9a-f]{32}$/.test(token)) return;
    node.dataset.iconToken = token;
    if (cache.has(token)) paint(node, cache.get(token));
    else visible.observe(node);
  }

  const badges = new Set(['word','sheet','slides','pdf','text','code','archive']);
  function labelSuffix(node, kind, ext) {
    if (ext && ext.length <= 4 && badges.has(kind)) node.dataset.suffix = ext.toUpperCase();
  }

  function mark(item) {
    const name = item.original || item.t;
    const ext = /\.([a-z0-9-]{1,12})$/i.exec(name)?.[1].toLowerCase();
    const type = types.get(ext) || {kind:'generic', name:'文件'};
    const kind = item.k === 'img' ? 'image' : type.kind;
    const label = item.k === 'img' ? '图片' : type.name;
    const node = document.createElement('span');
    node.className = 'attachmentIcon';
    node.dataset.kind = kind;
    labelSuffix(node,kind,ext);
    node.setAttribute('role', 'img');
    node.setAttribute('aria-label', label);
    node.title = label + (ext ? ' · ' + ext.toUpperCase() : '');
    node.style.setProperty('--ink', tones[kind]);
    if (kind === 'shortcut' || kind === 'app') {
      const glyph = ext === 'url' || ext === 'webloc' ? ic('Globe',24) : svg(shapes.app);
      node.innerHTML = '<span class="appGlyph">' + glyph + '</span>' + (kind === 'shortcut' ? shortcutBadge : '');
    } else {
      const glyph = kind === 'image' ? ic('Image',24) : svg(shapes[kind] || shapes.text);
      node.innerHTML = '<span class="docGlyph">' + glyph + '</span>';
    }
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

  function decorateList() {
    visible.disconnect();
    const files = new Map(items.filter(v => v.k === 'file' || (v.k === 'img' && !v.img))
                              .map(v => [v.id, v]));
    if (!files.size) return;
    for (const card of list.querySelectorAll('article[data-id]')) {
      const item = files.get(Number(card.dataset.id));
      if (!item) continue;
      const row = card.querySelector('.row');
      const icon = mark(item);
      if (item.todo) {
        icon.classList.add('taskIcon');
        row.querySelector('.bodytext').before(icon);
      } else {
        row.querySelector('.file')?.replaceWith(icon);
      }
      const meta = row.querySelector('.sub');
      if (meta?.textContent.startsWith('本地文件 · ') && icon.dataset.kind !== 'generic') {
        meta.textContent = meta.textContent.replace('本地文件', icon.getAttribute('aria-label'));
      }
    }
  }

  return {
    mark,
    decorateList,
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
