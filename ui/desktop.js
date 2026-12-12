// Injected only into the desktop host. Keep the HTML's CSS breakpoints intact.
(() => {
  const style = document.createElement('style');
  style.textContent = `
    html, body { background: transparent !important; }
    #wall, #desk, #deskNote, #sim, #edge {display:none !important}
    #shelf {left:50% !important;top:50% !important;transform:translate(-50%,-50%) !important}
  `;
  document.head.append(style);
  new QWebChannel(qt.webChannelTransport, async ({objects: {host, workspace}}) => {
    if (workspace) {
      try { await window.connectWorkspace(workspace); }
      catch (error) { console.error(error.name); host.loadFailed(); return; }
    }
    const panel = document.querySelector('#shelf');
    const {measure, finishGesture, pauseEditor} = window.mountFloating(host, panel);
    const appendSelection = window.mountImporting();
    window.mountNavigation();
    document.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) { if(e.target.closest('article')) host.activity('detail'); return; }
      const d = b.dataset;
      const event = d.tab != null ? 'tab'+d.tab : d.pin != null || d.swap != null ? 'projectPin' :
        b.matches('.cancel') ? 'cancel' : d.to != null || d.cmd === 'none' ?
          (quickActive || !drop.hidden ? 'import'+(d.mode || '0') : 'select') :
        b.closest('#toast') ? (b.classList.contains('doit') ? 'purpose' : 'undo') :
        d.act || d.option || d.cmd || b.id;
      if (event) host.activity(event);
    },true);
    document.addEventListener('submit', e => host.activity(e.target.id || 'save'),true);
    for (const name of ['paste','drop','copy']) document.addEventListener(name,()=>host.activity(name),true);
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
    new MutationObserver(sync).observe(panel, {attributeFilter:['style']});
    new MutationObserver(sync).observe(document.body, {subtree:true,attributes:true,attributeFilter:['hidden','class']});
    window.sjDesktop = {
      async exitAfterSave() {
        host.flushed(!workspace || await window.flushWorkspace());
      },
      finishGesture,
      dismissPicker,
      showPanel() { finishGesture(); open(); sync(true); },
      importText(text) {
        finishGesture();
        if (appendSelection(text)) { sync(true); return; }
        pauseEditor();
        popup.hidden = true;
        document.querySelector('#toast').hidden = true;
        quickImport(asText(text),660,410);
        if (!text) {
          const field = document.createElement('input');
          field.placeholder = '未读到文字，在此粘贴或输入';
          field.style.cssText = 'flex:1;min-width:0;font-size:13px;background:transparent;border:0;outline:0';
          field.setAttribute('aria-label','导入内容');
          drop.querySelector('.lead b').replaceWith(field);
          field.oninput = () => { selected = field.value.trim() ? asText(field.value) : null; };
          field.oninput();
          field.onkeydown = e => {
            if (e.key === 'Enter' && !e.isComposing && selected) {
              e.preventDefault();
              drop.querySelector('.fsearch input').focus();
            }
          };
          drop.addEventListener('click', function guard(e) {
            if (!field.isConnected) { drop.removeEventListener('click',guard,true); return; }
            if (!selected && e.target.closest('[data-to],[data-cmd="none"],[data-cmd="new"],[data-cmd="create"]')) {
              e.stopImmediatePropagation(); field.focus();
            }
          },true);
          field.focus();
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
    window.sjDesktop.showPanel();
    requestAnimationFrame(() => requestAnimationFrame(() => host.ready()));
  });
})();
