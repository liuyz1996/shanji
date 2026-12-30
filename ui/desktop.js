// Injected only into the desktop host. Keep the HTML's CSS breakpoints intact.
(() => {
  // Never send exception text or a raw stack to the host. Keep only locations
  // in our injected scripts and the local HTML. Python checks the list again.
  function sourceName(source) {
    if (/^shanji:\/\/\/[a-z]+\.js$/.test(source)) return source.slice('shanji:///'.length);
    const folder=new URL('.',location.href).href;
    const relative=source?.startsWith(folder) && source.slice(folder.length);
    return /^core\/[a-z]+\.js$/.test(relative) ? relative : null;
  }
  function report(kind, error, event) {
    const frames = [];
    let category = 'other';
    function locationOf(source, line, column) {
      const file = source === location.href ? 'shell.html' : sourceName(source);
      if (!file || !(line > 0 && line <= 999999 && column >= 0 && column <= 999999)) return;
      const frame = file + ':' + Number(line) + ':' + Number(column);
      if (!frames.includes(frame)) frames.push(frame);
    }
    if (event) locationOf(event.filename, event.lineno, event.colno);
    try {
      if (error instanceof Error || error instanceof DOMException) {
        const name = error.name;
        if (typeof name === 'string' &&
            /^(?:Error|TypeError|RangeError|ReferenceError|SyntaxError|URIError|EvalError|AggregateError|DOMException)$/.test(name)) category = name;
        const stack = error.stack;
        if (typeof stack === 'string') {
          for (const entry of stack.slice(0, 8192).split('\n').slice(1)) {
            const match = /^\s*at (?:[^()]*\()?([^()]+?):(\d+):(\d+)\)?$/.exec(entry);
            if (match) locationOf(match[1], match[2], match[3]);
            if (frames.length === 6) break;
          }
        }
      }
    } catch { /* A thrown object can have throwing name or stack getters. */ }
    console.error(['SJERR', kind, category, frames.join(',')].join('|'));
  }
  window.addEventListener('error', e => {
    // Muted evaluation errors may still have a usable native console entry.
    if (!e.error && !e.filename && !e.lineno) return;
    report('runtime', e.error, e);
    e.preventDefault();
  });
  window.addEventListener('unhandledrejection', e => {
    report('promise', e.reason);
    e.preventDefault();
  });

  const style = document.createElement('style');
  style.textContent = `
    html, body { background: transparent !important; }
    #wall, #desk, #deskNote, #sim, #edge {display:none !important}
    #shelf {left:50% !important;top:50% !important;transform:translate(-50%,-50%) !important}
  `;
  // Load the local Chinese face while the workspace opens. Measure the first
  // visible frame with its final font, even on a cold start.
  const typography = document.createElement('link');
  typography.rel = 'stylesheet';
  typography.href = 'typography.css';
  function loadStyle(href) {
    return new Promise(resolve => {
      const sheet = document.createElement('link');
      sheet.rel = 'stylesheet';
      sheet.href = href;
      sheet.onload = () => resolve(null);
      sheet.onerror = () => resolve({sheet,href});
      document.head.append(sheet);
    });
  }
  async function ensureStyles(host) {
    const shellSheets=[...document.querySelectorAll('link[href^="core/"]')]
      .filter(sheet=>!sheet.sheet).map(sheet=>({sheet,href:sheet.getAttribute('href')}));
    for (const entry of [...shellSheets,...await styles]) {
      if (!entry) continue;
      const content=await new Promise(done=>host.recoverStyle(entry.href,done));
      if (!content) {
        host.styleUnavailable();
        return false;
      }
      const replacement=document.createElement('style');
      replacement.textContent=content;
      entry.sheet.replaceWith(replacement);
    }
    return true;
  }
  const typeReady = new Promise(resolve => {
    typography.onload = () => resolve(true);
    typography.onerror = () => resolve(false);
  }).then(async loaded => {
    if (!loaded) { console.warn('TypographyStyleError'); return; }
    const faces = await document.fonts.load('400 14px "Shanji SC"', '闪记').catch(() => []);
    if (!faces.length) console.warn('TypographyFontError');
  });
  document.head.append(style, typography);
  const styles = Promise.all([typeReady, loadStyle('menu.css'), loadStyle('icons.css'), loadStyle('flows.css'),
    loadStyle('media.css'), loadStyle('bindings.css'), loadStyle('workbench.css'), loadStyle('picker.css'), loadStyle('editguard.css'), loadStyle('symbols.css'), loadStyle('peek.css'), loadStyle('editor.css'), loadStyle('motion.css')]);
  new QWebChannel(qt.webChannelTransport, async ({objects: {host, workspace, controls, fileIcons, collection, previews}}) => {
    const records = window.mountRecordViewport();
    const artwork = window.mountIcons(fileIcons);
    if (workspace) {
      artwork.parentHints=keys=>new Promise(resolve=>{
        workspace.parentHints(JSON.stringify(keys),result=>resolve(JSON.parse(result)));
      });
    }
    workspace?.locateFailed?.connect(()=>msg('未能定位副本，请重试或检查副本'));
    collection?.locateFailed?.connect(()=>msg('未能定位原件，请核对路径或重试'));
    window.sjArtwork = artwork;
    window.sjFolderStars = window.mountFolderStars(artwork,state=>host.controlState('folderStar',state));
    window.sjFavoriteAction = row => {
      window.sjMotion?.favorite?.(row.id, !!row.star);
      const file=row.k==='file' || row.k==='img';
      host.controlState(file?'fileStar':'recordStar',!!row.star);
      if (!row.star || !file) return;
      const art=list.querySelector('article[data-id="'+row.id+'"] :is(.attachmentIcon,.sj-photo-art)');
      if (art?.hasAttribute('data-saved')) artwork.saved(art,true,true);
    };
    window.sjMedia = window.mountMedia(previews);
    let browse = action => action();
    if (workspace) {
      try { browse = await window.connectWorkspace(workspace, error => report('workspace', error), artwork); }
      catch (error) { report('workspace', error); host.loadFailed(); return; }
    }
    if (!await ensureStyles(host)) return;
    const panel = document.querySelector('#shelf');
    function limitPicker(width, height) {
      const root=document.documentElement.style;
      root.setProperty('--work-max-height',Math.max(276,height)+'px');
      root.setProperty('--work-max-width',Math.max(336,width)+'px');
    }
    limitPicker(window.sjWindowConfig.workWidth,window.sjWindowConfig.workHeight);
    host.pickerArea.connect(limitPicker);
    const frame = window.mountFloating(host, panel, records);
    const {measure, finishGesture, pauseEditor} = frame;
    const folderPicker = window.mountFolders(collection);
    const offered = new Set();
    function releaseDrafts() {
      if (!offered.size || !drop.hidden || !popup.hidden || quickActive) return;
      const kept = new Set([...items, ...history.map(h => h.value)].map(v => v?.sourceRef));
      for (const key of offered) {
        window.sjReleaseOffer?.(key);
        if (!kept.has(key)) workspace.releaseOffer(key);
      }
      offered.clear();
    }
    const releaseObserver = new MutationObserver(releaseDrafts);
    for (const node of [drop, popup]) releaseObserver.observe(node, {attributeFilter:['hidden']});
    const {appendSelection, deliver, fileHover, tagSource, deliverImage} = window.mountImporting(artwork, folderPicker);
    window.mountNavigation(browse);
    window.mountDates();
    // Include note-only matches before the workbench decorates visible rows.
    const refreshDiscovery = window.mountDiscovery(artwork, records);
    desktopStages.discover = () => {
      refreshDiscovery();
      window.sjShortcutHint();
    };
    function toastCommand(button) {
      if (button.dataset.act==='view-saved') return 'view-saved';
      if (button.dataset.act==='reroute') return 'correct';
      return button.classList.contains('doit') ? 'purpose' : 'undo';
    }
    document.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) { if(e.target.closest('article')) host.activity('detail'); return; }
      const d = b.dataset;
      // The actual submit path owns import logging for mouse, hotkeys and IME.
      if ((d.to!=null || d.cmd==='none') && drop.contains(b)) return;
      const event = d.tab != null ? 'tab'+d.tab : d.pin != null || d.swap != null ? 'projectPin' :
        b.matches('.cancel') ? 'cancel' : d.to != null || d.cmd === 'none' ?
          'select' :
        d.retry != null ? 'retry' :
        b.closest('#toast') ? toastCommand(b) :
        d.act || d.option || d.cmd || b.id;
      if (event) host.activity(event);
    },true);
    document.addEventListener('submit', e => host.activity(e.target.id || 'save'),true);
    for (const name of ['paste','drop','copy']) document.addEventListener(name,()=>host.activity(name),true);
    // Never let the reference demo convert an ordinary copy into a record.
    document.addEventListener('copy', event => event.stopPropagation(), true);
    // The system owns desktop coordinates. Send only visible bounds, in CSS pixels.
    let previous = '';
    function sync(force = false, passive = false) {
      const popup = document.querySelector('#popup'), toast = document.querySelector('#toast');
      const box = document.body.classList.contains('open') ? panel : null;
      // Keep the native crop fixed until the user releases the grip.
      if (box && !quickActive && panel.classList.contains('resizing')) {
        if (!popup.hidden || !toast.hidden) measure();
        return;
      }
      const busy = !!box && measure();
      // Dialogs and notices live inside the panel. A notice must never keep a
      // closed panel alive as a tiny, independently positioned native window.
      const bounds = box ? [box.offsetLeft, box.offsetTop, box.offsetWidth, box.offsetHeight] : [0,0,0,0];
      const key = JSON.stringify([bounds,quickActive,busy]);
      if (force === true || previous !== key) host.setBounds(...bounds,quickActive,busy,passive === true);
      previous = key;
    }
    function dismissPicker() {
      if (!quickActive) return;
      close(false);
      sync(true, true);
    }
    // The desktop hook handles other applications. Inside this transparent
    // window only an actual blank surface (including the shadow) dismisses.
    function dismissOnBlank(event) {
      if (!quickActive || event.button > 2) return;
      const target = event.target;
      if (!(target instanceof Element) ||
          !target.matches('html,body,#shelf,#drop,#drop .lead,#drop .lead .sp,' +
                          '#drop .finderMount,#drop .finder,#drop .fbody,#drop .ffoot,#drop .fgtitle,#drop .fnothing')) return;
      if (target.matches('.fbody,#drop') && event.clientX >= target.getBoundingClientRect().left + target.clientWidth) return;
      event.stopImmediatePropagation();
      dismissPicker();
    }
    window.addEventListener('click', dismissOnBlank, true);
    window.addEventListener('auxclick', dismissOnBlank, true);
    document.addEventListener('focusin', () => queueMicrotask(sync));
    document.addEventListener('focusout', () => queueMicrotask(sync));
    const size = new ResizeObserver(sync);
    [panel,document.querySelector('#popup'),document.querySelector('#toast')].forEach(el => size.observe(el));
    new MutationObserver(() => sync()).observe(document.querySelector('#toast'), {childList:true});
    new MutationObserver(sync).observe(panel, {attributeFilter:['style']});
    new MutationObserver(sync).observe(document.body, {subtree:true,attributes:true,attributeFilter:['hidden','class']});
    window.sjDesktop = {
      setCollectionEnabled(enabled) {
        const button=panel.querySelector('#sjCollect');
        if (!button) return;
        button.disabled=!enabled;
        button.title=enabled ? '收取剪贴板' : '已暂停收取，可从闪记托盘菜单重新启用';
        button.setAttribute('aria-label',button.title);
        const text=button.querySelector('span');
        if (text) text.textContent=enabled?'收取':'已暂停';
      },
      async exitAfterSave(request, discard) {
        let success = false;
        try {
          if (!await appMenu.allowExit(request, discard)) return;
          success = !workspace || await window.flushWorkspace();
        }
        catch (error) { report('workspace', error); }
        host.flushed(request, success);
      },
      finishGesture,
      checkPickerFocus() {
        if (!quickActive) return false;
        const owner = popup.hidden ? drop : popup;
        if (document.activeElement === document.body) {
          const fields = owner.querySelectorAll('input:not(:disabled),textarea:not(:disabled)');
          const editable = [...fields].find(f => f.getClientRects().length && f.type !== 'checkbox');
          editable?.focus({preventScroll:true});
        }
        return owner.contains(document.activeElement) && !document.hasFocus();
      },
      dismissPicker,
      showPanel() { finishGesture(); open(); sync(true); },
      fileHover,
      importClipboard(packet) {
        finishGesture();
        appMenu.closeLogs();
        if (packet.kind === 'image') {
          const photo = packet.value;
          const bytes = Uint8Array.from(atob(photo.data), c => c.charCodeAt(0));
          const file = new File([bytes], photo.name, {type:photo.mime});
          deliverImage(file, value => {
            pauseEditor();
            popup.hidden = true;
            document.querySelector('#toast').hidden = true;
            quickImport(value,660,410);
          });
          sync(true);
          return;
        }
        const warnings = {
          large:'图片超过 1 MB 或尺寸上限，请先另存成文件，再点「选文件」关联原件。',
          textLimit:'文字超过 1 MB，请另存成文本文件后关联。',
          invalid:'图片格式不受支持或损坏，请尝试另存后关联。',
          busy:'收取通道正忙，请稍后重试。',
          selectionIncomplete:'无法完整取得选区，未收取。可分段选择或复制后再主动收取。',
          files:'未找到可关联的本地文件，请点「选文件」。'
        };
        const message=window.sjFileBatch.describe(packet.omissions) || warnings[packet.value] || '剪贴板里没有可收下的内容，请先复制或截图。';
        const form=quickActive && !popup.hidden && popup.querySelector('#projectForm');
        if (!form && (drop.hidden || !quickActive)) this.importText('');
        const host=form || drop;
        const hint=host.querySelector('.clipboard-tip') || document.createElement('div');
        hint.className='clipboard-tip';
        hint.id=form?'projectImportHint':'importHint';
        hint.setAttribute('role','status');
        hint.textContent=message;
        if (form) form.prepend(hint);
        else drop.querySelector('.lead')?.after(hint);
      },
      importFiles(packet) {
        if (!packet.shortcut && !popup.hidden && popup.querySelector('#logManager')) {
          for (const file of packet.files) workspace.releaseOffer(file.ref);
          return;
        }
        finishGesture();
        appMenu.closeLogs();
        for (const file of packet.files) {
          offered.add(file.ref);
          window.sjNoteOffer?.(file);
        }
        deliver(packet, first => {
          pauseEditor();
          popup.hidden = true;
          document.querySelector('#toast').hidden = true;
          quickImport(first,660,410);
        });
        queueMicrotask(releaseDrafts);
        sync(true);
      },
      importText(text) {
        finishGesture();
        appMenu.closeLogs();
        if (appendSelection(text)) { sync(true); return; }
        pauseEditor();
        popup.hidden = true;
        document.querySelector('#toast').hidden = true;
        quickImport(asText(text),660,410);
        if (!text) {
          const field = document.createElement('input');
          field.placeholder = '粘贴或输入';
          field.style.cssText = 'flex:1;min-width:0;font-size:13px;background:transparent;border:0;outline:0';
          field.setAttribute('aria-label','导入内容');
          drop.querySelector('.lead b').replaceWith(field);
          folderPicker?.manual(field);
          field.oninput = () => {
            selected = field.value.trim() ? asText(field.value) : null;
            if (selected) drop.querySelector('#importHint')?.remove();
          };
          field.oninput();
          tagSource(field);
          field.onkeydown = e => {
            if (e.key === 'Enter' && !e.isComposing && selected) {
              e.preventDefault();
              drop.querySelector('.fsearch input').focus();
            }
          };
          field.focus();
        } else {
          tagSource();
        }
        sync(true);
      }
    };
    window.mountBindings(host);
    const appMenu = window.mountAppMenu(controls);
    let menuShown=!menu.hidden;
    new MutationObserver(()=>{
      if (menuShown===!menu.hidden) return;
      menuShown=!menu.hidden;
      host.controlState('menu',menuShown);
    }).observe(menu,{attributeFilter:['hidden']});
    window.sjDesktop.openView=window.mountWorkbench(host, panel, frame, sync, records, artwork, browse);
    window.mountPicker(host, panel);
    window.mountPeek(host, panel);
    window.mountEditGuard();
    window.mountIntake(mode=>{
      host.activity('import'+mode);
      return (first,end)=>{
        // These opaque bounds are used in memory only, never written to a log.
        if (workspace && end<=2147483647) workspace.trackImport(first,end);
      };
    });
    window.sjMotion=window.mountSwitchMotion(panel,frame);
    window.sjDesktop.showPanel();
    if (browse.recoveryHint) msg(browse.recoveryHint);
    requestAnimationFrame(() => requestAnimationFrame(() => host.ready()));
  });
})();
