// Qt crops a stable WebEngine viewport to the panel's current bounds.
window.mountFloating = function(host, panel, records) {
  const config = window.sjWindowConfig;
  const css = document.createElement('style');
  css.textContent = `
    #shelf {left:var(--panel-x,${config.x}px)!important;top:var(--panel-y,${config.y}px)!important;transform:none!important}
    body.importing #shelf {left:${config.x}px!important;top:${config.y}px!important}
    /* The simulated desktop behind the panel is hidden in the native host. */
    #shelf {backdrop-filter:none;
      box-shadow:0 5px 12px -3px #172b4329,0 1px 4px #10283712,inset 0 0 0 1px #ffffff85;
      clip-path:inset(-${config.top}px -${config.right}px -${config.bottom}px -${config.left}px)}
    body:not(.importing) #shelf {width:var(--panel-w,410px)!important;height:var(--panel-h,548px)!important}
    #popup {box-sizing:border-box;overflow:auto;scrollbar-width:thin}
    #popup .finder .ffoot {flex-wrap:wrap}
    #shelf button:active,#popup button:active,#toast button:active,#drop button:hover,#drop button.over {transform:none!important}
    #shelf nav {display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}
    #shelf nav button {min-width:0;white-space:nowrap}
    #shelf #list {overscroll-behavior:contain;overflow-anchor:none}
    #shelf header .ic {flex:none}
    #shelf #bar {flex:0 1 auto;min-width:0}
    #shelf header .sp {min-width:12px}
    #shelf #windowPin[aria-pressed=true] {background:#e6efff;color:#236ee7}
    #toast {bottom:auto;white-space:normal;overflow-wrap:anywhere;max-width:328px;
      transform:translate(-50%,-100%);width:max-content}
    .resize-grip {position:absolute;z-index:10;touch-action:none;user-select:none}
    body.importing .resize-grip {display:none}
    #shelf .resize-grip[data-edge=se]::after {content:"";position:absolute;right:7px;bottom:7px;
      width:10px;height:10px;background:repeating-linear-gradient(135deg,transparent 0 2px,#98a3b7 2px 3px);
      clip-path:polygon(100% 0,100% 100%,0 100%)}
  `;
  document.head.append(css);
  const pin = document.createElement('button');
  pin.className = 'ic'; pin.id = 'windowPin'; pin.innerHTML = ic('Pin',17);
  document.querySelector('#pin').before(pin);
  function paint(value) {
    pin.setAttribute('aria-pressed', String(value));
    pin.title = value ? '取消固定，贴边时自动隐藏' : '固定在最前并保持展开';
    pin.setAttribute('aria-label',pin.title);
  }
  function size(w,h) {
    if (w > 0 && h > 0) {
      panel.style.setProperty('--panel-w',w+'px');
      panel.style.setProperty('--panel-h',h+'px');
    } else {
      panel.style.removeProperty('--panel-x');
      panel.style.removeProperty('--panel-y');
      panel.style.removeProperty('--panel-w');
      panel.style.removeProperty('--panel-h');
    }
  }
  size(config.width,config.height); paint(config.pinned);
  pin.onclick = () => {
    const value = pin.getAttribute('aria-pressed') !== 'true';
    paint(value); host.pinPanel(value);
  };
  autoHide = false;
  shelf.onmouseleave = null;
  const reset = document.querySelector('#resetpos');
  document.querySelector('#autohide').hidden = true;
  reset.hidden = false; reset.textContent = '恢复默认大小与位置';
  reset.onclick = () => { menu.hidden = true; size(0,0); host.resetPanel(); };
  let activeGesture = null;
  const finishGesture = () => activeGesture?.();
  window.addEventListener('blur', finishGesture);
  window.addEventListener('keydown', event => {
    if (activeGesture && event.key === 'Escape' && !event.isComposing) {
      event.preventDefault();
      event.stopImmediatePropagation();
      activeGesture(event);
    }
  }, true);
  function reserveDragSpace(width, height) {
    // Alternating opposite edges can walk the panel across its backing view.
    // Only shift the crop between gestures, and only when the next gesture
    // would otherwise be able to run out of space.
    const x = panel.offsetLeft, y = panel.offsetTop;
    const resetX = x + width - config.maxWidth < config.left || x + config.maxWidth > innerWidth - config.right;
    const resetY = y + height - config.maxHeight < config.top || y + config.maxHeight > innerHeight - config.bottom;
    if (!resetX && !resetY) return;
    host.holdFrame(true, () => {
      if (activeGesture) { host.holdFrame(false); return; }
      // A shortcut can arrive between releasing the grip and this callback.
      // The picker overrides left/top, so update the main panel's CSS variables
      // even while it is hidden. Otherwise its next drag can run out of room.
      if (resetX) panel.style.setProperty('--panel-x', (config.x - Math.floor((width-config.minWidth)/2))+'px');
      if (resetY) panel.style.setProperty('--panel-y', (config.y - Math.floor((height-config.minHeight)/2))+'px');
      if (quickActive || !isOpen()) { host.holdFrame(false); return; }
      // The first callback precedes painting and the second may still precede
      // the compositor swap in WebEngine. Keep Qt's last frame through both.
      requestAnimationFrame(() => requestAnimationFrame(() =>
        requestAnimationFrame(() => host.holdFrame(false))));
    });
  }
  function gesture(el, edge) {
    el.onpointerdown = e => {
      if (activeGesture || e.button || quickActive || e.target.closest('button,input,select')) return;
      const x=e.screenX, y=e.screenY, w=panel.offsetWidth, h=panel.offsetHeight;
      const rect = panel.getBoundingClientRect();
      const left = x - e.clientX + rect.left, top = y - e.clientY + rect.top;
      const west = edge.includes('w'), north = edge.includes('n');
      const horizontalRoom = west ? left + w - screen.availLeft : screen.availLeft + screen.availWidth - left;
      const verticalRoom = north ? top + h - screen.availTop : screen.availTop + screen.availHeight - top;
      // An existing panel may be larger than the work area after a monitor change.
      const maxW = Math.max(w, Math.min(config.maxWidth, Math.round(horizontalRoom)));
      const maxH = Math.max(h, Math.min(config.maxHeight, Math.round(verticalRoom)));
      let dx = 0, dy = 0, width = w, height = h, frame = 0, dragging = false;
      function paintFrame() {
        frame = 0;
        if (!edge) { host.movePanel(dx,dy); return; }
        const nextW = Math.round(Math.max(config.minWidth, Math.min(maxW, w + (west ? -dx : edge.includes('e') ? dx : 0))));
        const nextH = Math.round(Math.max(config.minHeight, Math.min(maxH, h + (north ? -dy : edge.includes('s') ? dy : 0))));
        if (nextW === width && nextH === height) return;
        width = nextW; height = nextH;
        // Qt has reserved the full sweep of this gesture. The panel, rounded
        // corners and controls all move together in one web frame.
        const anchorX = west ? rect.right - width : rect.left;
        const anchorY = north ? rect.bottom - height : rect.top;
        const px = Math.max(config.left, Math.min(innerWidth - width - config.right, Math.round(anchorX)));
        const py = Math.max(config.top, Math.min(innerHeight - height - config.bottom, Math.round(anchorY)));
        panel.style.setProperty('--panel-x',px+'px');
        panel.style.setProperty('--panel-y',py+'px');
        size(width, height);
      }
      function sample(event) {
        dx = event.screenX - x; dy = event.screenY - y;
        if (!dragging && Math.hypot(dx,dy) >= 4) {
          dragging = true;
          window.sjMotion?.cancel();
          menu.hidden = true;
          if (edge) panel.classList.add('resizing');
          host.beginDrag(edge);
          return true;
        }
        return false;
      }
      el.setPointerCapture(e.pointerId);
      e.preventDefault();
      el.onpointermove = f => {
        if (f.pointerId !== e.pointerId) return;
        // Show the first movement immediately, then coalesce high-rate moves.
        if (sample(f)) paintFrame();
        else if (dragging && !frame) frame = requestAnimationFrame(paintFrame);
      };
      function finish(event) {
        if (event?.pointerId != null && event.pointerId !== e.pointerId) return;
        if (event?.type === 'pointerup') sample(event);
        activeGesture = null;
        el.onpointermove = el.onpointerup = el.onpointercancel = el.onlostpointercapture = null;
        if (frame) cancelAnimationFrame(frame);
        if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
        if (!dragging) return;
        const cancelled = event?.key === 'Escape';
        if (cancelled) dx = dy = 0;
        paintFrame();
        host.endDrag(width,height,cancelled);
        if (edge && !cancelled) reserveDragSpace(width, height);
        panel.classList.remove('resizing');
      }
      activeGesture = finish;
      el.onpointerup = el.onpointercancel = el.onlostpointercapture = finish;
    };
  }
  gesture(panel.querySelector('header'),'');
  for(const edge of ['n','s','e','w','nw','ne','se','sw']) {
    const grip=document.createElement('div');
    grip.className='resize-grip'; grip.dataset.edge=edge;
    const corner=edge.length===2;
    Object.assign(grip.style,{cursor:edge+'-resize',
      width:corner?'23px':/[we]/.test(edge)?'6px':'calc(100% - 46px)',
      height:corner?'23px':/[ns]/.test(edge)?'6px':'calc(100% - 46px)',
      [edge.includes('e')?'right':'left']:/[we]/.test(edge)?'0':'23px',
      [edge.includes('s')?'bottom':'top']:/[ns]/.test(edge)?'0':'23px'});
    panel.append(grip); gesture(grip,edge);
  }
  // The picker and editor share #popup. Move the existing form out of the way
  // so a new-project dialog cannot overwrite its controls and save handlers.
  let resumeEditor = null, resumeField = null, resumePosition = null;
  function pauseEditor() {
    window.sjMotion?.cancel();
    if (quickActive) return;
    resumePosition = records.remember();
    resumeField = [q,search].includes(document.activeElement) ? document.activeElement : null;
    if (popup.hidden || !popup.querySelector('#titleTask,#edit,#projectForm,#localNote,#recordFields,#receiptRoute')) return;
    const controls = [...popup.childNodes], focused = document.activeElement, scroll = popup.scrollTop;
    popup.hidden = true;
    popup.replaceChildren();
    resumeEditor = () => {
      popup.replaceChildren(...controls);
      popup.hidden = false;
      popup.scrollTop = scroll;
      if (popup.contains(focused)) focused.focus({preventScroll:true});
    };
  }
  // The reference picker opens the destination on save. An interrupted draft
  // must retain the original quick-entry project, purpose, search and caret.
  function recallPosition() {
    return quickActive ? resumePosition : records.remember();
  }
  // A capture can visit several intermediate destinations. Do not store
  // those temporary list positions as the user's last reading position.
  let interrupted = false;
  function keepDraft(action) {
    return (...args) => {
      const form = document.querySelector('#search');
      const writing = !!q.value.trim();
      const preserve = quickActive || window.sjLibrarySaving;
      if (!preserve && !writing && !resumeEditor) return action(...args);
      const view = {project, tab, origin, query:search.value, hidden:form.hidden,
        anchor:recallPosition(),
        top:list.scrollTop, start:q.selectionStart, end:q.selectionEnd,
        focus:resumeField, searchStart:search.selectionStart, searchEnd:search.selectionEnd};
      const previous = interrupted;
      interrupted = true;
      let result;
      try {
        result = action(...args);
        if (project !== view.project || tab !== view.tab || origin !== view.origin ||
            search.value !== view.query || form.hidden !== view.hidden) {
          project = view.project;
          tab = view.tab;
          origin = view.origin;
          search.value = view.query;
          form.hidden = view.hidden;
          render();
        }
      } finally {
        interrupted = previous;
      }
      list.scrollTop = view.top;
      records.restore(view.anchor);
      if (preserve && popup.hidden && drop.hidden && !quickActive && view.focus === search) {
        search.focus({preventScroll:true});
        search.setSelectionRange(view.searchStart, view.searchEnd);
      } else if (writing && popup.hidden && drop.hidden && !quickActive && document.activeElement !== search) {
        q.focus({preventScroll:true});
        q.setSelectionRange(view.start, view.end);
      }
      return result;
    };
  }
  putMany = keepDraft(putMany);
  changeUse = keepDraft(changeUse);
  // A shortcut ends the temporary picker only. Keep the same main panel alive.
  const hidePanel = close;
  close = (restoreFocus = true) => {
    finishGesture();
    if (!quickActive) return hidePanel();
    endQuick(); stop(); menu.hidden=true; popup.hidden=true;
    // Only a still-live storage failure survives cancellation of the picker.
    // An ordinary receipt must not regain an expired undo command.
    const toast=document.querySelector('#toast');
    if (toast.querySelector('[data-retry]')) toast.hidden=false;
    document.activeElement.blur(); open();
    if (restoreFocus && !resumeEditor && resumeField && !resumeField.closest('[hidden]')) {
      resumeField.focus({preventScroll:true});
    }
    resumeEditor?.();
    resumeField = resumeEditor = resumePosition = null;
  };
  document.querySelector('#hide').onclick = () => close();
  function measure() {
    const rect=panel.getBoundingClientRect();
    const toast=document.querySelector('#toast');
    // A retry is actionable, not transient feedback. Give it its own strip
    // above the dialog, including on short panels, without moving the window.
    const retry = !popup.hidden && !toast.hidden && toast.querySelector('[data-retry]');
    const gap = 6;
    toast.style.maxWidth = Math.min(328, rect.width - gap * 2) + 'px';
    toast.style.setProperty('--toast-limit',rect.width+'px');
    const strip = retry ? toast.offsetHeight + gap : 0;
    toast.style.left=rect.x+rect.width/2+'px';
    toast.style.top = (strip ? rect.top + strip : rect.bottom - 66) + 'px';
    if (!popup.hidden) {
      const formWidth=popup.querySelector('#receiptRoute')?526:popup.querySelector('#recordFields')?502:408;
      popup.style.width=(popup.querySelector('.sj-peek-image') ? rect.width-12 : Math.min(formWidth,rect.width-12))+'px';
      popup.style.maxHeight=(rect.height-12-strip)+'px';
      popup.style.left=rect.x+rect.width/2+'px';
      popup.style.top=rect.y+(rect.height+strip)/2+'px';
    }
    return !popup.hidden || !drop.hidden || !menu.hidden || !toast.hidden ||
      Boolean(panel.querySelector('input:focus,textarea:focus,select:focus'));
  }
  return {measure, finishGesture, pauseEditor, size, gesture, interrupted:()=>interrupted};
};
