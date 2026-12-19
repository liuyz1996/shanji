// Injected only into the desktop host. Keep the HTML's CSS breakpoints intact.
(() => {
  // Never send exception text or a raw stack to the host. Keep only locations
  // in our injected scripts and the local HTML. Python checks the list again.
  function report(kind, error, event) {
    const frames = [];
    let category = 'other';
    function locationOf(source, line, column) {
      const file = source === location.href ? 'reference.html' :
        /^shanji:\/\/\/[a-z]+\.js$/.test(source) ? source.slice('shanji:///'.length) : null;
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
      sheet.onload = sheet.onerror = resolve;
      document.head.append(sheet);
    });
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
  const styles = Promise.all([typeReady, loadStyle('menu.css'), loadStyle('icons.css'), loadStyle('flows.css')]);
  new QWebChannel(qt.webChannelTransport, async ({objects: {host, workspace, controls, fileIcons, collection}}) => {
    const artwork = window.mountIcons(fileIcons);
    if (workspace) {
      try { await window.connectWorkspace(workspace, error => report('workspace', error), artwork); }
      catch (error) { report('workspace', error); host.loadFailed(); return; }
    }
    await styles;
    const panel = document.querySelector('#shelf');
    const {measure, finishGesture, pauseEditor} = window.mountFloating(host, panel);
    const folderPicker = window.mountFolders(collection);
    const offered = new Set();
    function releaseDrafts() {
      if (!offered.size || !drop.hidden || !popup.hidden || quickActive) return;
      const kept = new Set([...items, ...history.map(h => h.value)].map(v => v?.sourceRef));
      for (const key of offered) {
        if (!kept.has(key)) workspace.releaseOffer(key);
      }
      offered.clear();
    }
    const releaseObserver = new MutationObserver(releaseDrafts);
    for (const node of [drop, popup]) releaseObserver.observe(node, {attributeFilter:['hidden']});
    const {appendSelection, deliver, fileHover, tagSource} = window.mountImporting(artwork, folderPicker);
    window.mountNavigation();
    window.mountDates();
    // Enrich results only after the reference list and workspace decorators
    // have run. Icons must see both original and note-only matches.
    const refreshDiscovery = window.mountDiscovery(artwork);
    const draw = render;
    function decorateList() {
      refreshDiscovery();
      artwork.decorateList();
    }
    render = () => {
      draw();
      decorateList();
    };
    search.oninput = () => render();
    decorateList();
    document.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) { if(e.target.closest('article')) host.activity('detail'); return; }
      const d = b.dataset;
      const event = d.tab != null ? 'tab'+d.tab : d.pin != null || d.swap != null ? 'projectPin' :
        b.matches('.cancel') ? 'cancel' : d.to != null || d.cmd === 'none' ?
          (quickActive || !drop.hidden ? 'import'+(d.mode || '0') : 'select') :
        d.retry != null ? 'retry' :
        b.closest('#toast') ? (b.classList.contains('doit') ? 'purpose' : 'undo') :
        d.act || d.option || d.cmd || b.id;
      if (event) host.activity(event);
    },true);
    document.addEventListener('submit', e => host.activity(e.target.id || 'save'),true);
    for (const name of ['paste','drop','copy']) document.addEventListener(name,()=>host.activity(name),true);
    // Keep the browser's normal copy action, but do not pass private draft
    // input to the reference demo's page-level copy-to-card listener.
    document.addEventListener('copy', event => {
      if (!popup.hidden || !drop.hidden ||
          event.target.closest?.('input,textarea,select,[contenteditable=true]')) {
        event.stopPropagation();
      }
    }, true);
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
      close();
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
      if (target.matches('.fbody') && event.clientX >= target.getBoundingClientRect().left + target.clientWidth) return;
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
      dismissPicker,
      showPanel() { finishGesture(); open(); sync(true); },
      fileHover,
      importFiles(packet) {
        if (!packet.shortcut && !popup.hidden && popup.querySelector('#logManager')) {
          for (const file of packet.files) workspace.releaseOffer(file.ref);
          return;
        }
        finishGesture();
        appMenu.closeLogs();
        for (const file of packet.files) offered.add(file.ref);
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
    const choice = document.querySelector('#mod');
    const check = document.createElement('button');
    const tip = document.createElement('div');
    check.id = 'checkShortcut';
    check.textContent = '检测快捷键冲突';
    check.style.color = '#236ee7';
    tip.setAttribute('role','status');
    tip.style.cssText = 'font-size:12px;line-height:1.5;color:#525a67;padding:2px 10px 8px';
    tip.hidden = true;
    choice.closest('label').after(check, tip);
    const warnings = {
      Alt: '部分软件用 Alt + 左键执行其他操作。',
      Control: 'Ctrl + 左键常用于多选或打开链接，启用后会拦截这些操作。',
      Shift: 'Shift + 左键常用于连续选择，启用后会拦截这些操作。'
    };
    let testing = false;
    function status(text) { tip.textContent = text; tip.hidden = !text; }
    choice.addEventListener('change', e => {
      e.stopImmediatePropagation();
      status(warnings[choice.value] + ' 测试通过后生效。');
      check.textContent = '检测并应用';
    }, true);
    check.onclick = () => host.testShortcut(testing ? '' : choice.value);
    window.sjDesktop.shortcutResult = (state, name) => {
      testing = state === 'waiting';
      choice.disabled = testing;
      check.textContent = testing ? '取消检测' : '检测快捷键冲突';
      if (testing) {
        status('12 秒内按住 ' + (name === 'Control' ? 'Ctrl' : name) +
               '，左键点击闪记外的空白处。本次不导入内容。');
        return;
      }
      if (state === 'passed') {
        choice.value = name;
        choice.onchange({target: choice});
        window.flushWorkspace?.();
        status('已收到组合键，当前生效。' + warnings[name]);
      } else {
        choice.value = mod;
        status(state === 'timeout' ? '未收到按键，可能被拦截或未按下。已保留原设置。' :
               state === 'disabled' ? '请先在托盘启用按键点选。' : '已取消，保留原设置。');
      }
    };
    new MutationObserver(() => {
      if (menu.hidden) {
        if (testing) host.testShortcut('');
        choice.value = mod;
        check.textContent = '检测快捷键冲突';
        status('');
      }
    }).observe(menu, {attributes:true,attributeFilter:['hidden']});
    const appMenu = window.mountAppMenu(controls);
    window.sjDesktop.showPanel();
    requestAnimationFrame(() => requestAnimationFrame(() => host.ready()));
  });
})();
