// Desktop-only commands live in the same popover as the reference controls.
window.mountAppMenu = function (controls) {
  const config = window.sjWindowConfig;
  Object.assign(icons, {
    LogBook: '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 8h8M8 12h8M8 16h4"/>',
    Power: '<path d="M12 2v10M6.5 5.8a9 9 0 1 0 11 0"/>',
    Reset: '<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6"/>',
    Refresh: '<path d="M3 11a9 9 0 0 1 15-6l3 3m0-6v6h-6m6 5a9 9 0 0 1-15 6l-3-3m0 6v-6h6"/>',
    Forward: '<path d="m9 5 7 7-7 7"/>',
    Keys: '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15h8"/>'
  });
  const more = $('#pin');
  more.title = '更多设置';
  more.setAttribute('aria-label', '更多设置');
  more.setAttribute('aria-controls', 'panelMenu');
  menu.setAttribute('aria-label', '更多设置');
  const help = $('#help');
  $('#resetpos').insertAdjacentHTML('beforebegin', `
    <hr>
    <div class="alphaControl">
      <div><label for="transparency">背景透明度</label><output for="transparency" id="alphaValue"></output>
        <button id="resetTransparency" title="恢复默认透明度 4%" aria-label="恢复默认透明度 4%">${ic('Reset',14)}</button>
      </div>
      <div class="alphaRail">
        <input id="transparency" type="range" min="0" max="80" step="1" value="4">
        <span aria-hidden="true" class="track"></span>
        <span aria-hidden="true" class="travel"><span class="level"></span><span class="thumb"></span></span>
      </div>
    </div>`);
  $('#resetpos').insertAdjacentHTML('afterend', '<hr>');
  help.insertAdjacentHTML('beforebegin', `
    <button id="openLogs">${ic('LogBook')}日志管理<span class="sp"></span>${ic('Forward',14)}</button>`);
  for (const [id, symbol] of [['resetpos','PanelsTopLeft'],['notes','NotebookPen']]) {
    $('#' + id)?.insertAdjacentHTML('afterbegin', ic(symbol));
  }
  // Keep the reference shortcut checker free to update its own button text.
  $('#checkShortcut').insertAdjacentHTML('beforebegin','<span class="keySymbol">'+ic('Keys')+'</span>');
  menu.insertAdjacentHTML('beforeend', `
    <hr>
    <button id="quitApp">${ic('Power')}退出闪记</button>
    <div id="quitConfirm" hidden role="alertdialog" aria-labelledby="quitTitle">
      <strong id="quitTitle">还有未提交的内容</strong>
      <div id="quitHint"></div>
      <button id="saveAndQuit">保存并退出</button>
      <button id="keepEditing">继续编辑</button>
      <button id="discardAndQuit">放弃并退出</button>
    </div>`);

  const slider = $('#transparency');
  const rail = slider.parentElement;
  const reset = $('#resetTransparency');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const defaultValue = 4;
  let saved = config.transparency ?? defaultValue;
  let resetFrame = 0, iconMotion;
  function preview(value) {
    const percent = Math.max(0, Math.min(80, Math.round(value)));
    slider.value = String(percent);
    slider.setAttribute('aria-valuetext', percent + '%');
    $('#alphaValue').value = percent + '%';
    rail.style.setProperty('--pos', (percent * 100 / 80) + '%');
    document.documentElement.style.setProperty('--panel-alpha', String((100 - percent) / 100));
  }
  function stopReset() {
    if (resetFrame) cancelAnimationFrame(resetFrame);
    resetFrame = 0;
    iconMotion?.cancel();
    iconMotion = null;
  }
  function commit(value) {
    preview(value);
    if (saved === value) return;
    saved = config.transparency = value;
    controls.setTransparency(value);
  }
  function finishReset() {
    if (resetFrame) cancelAnimationFrame(resetFrame);
    resetFrame = 0;
    commit(defaultValue);
  }
  function startReset() {
    stopReset();
    const from = slider.valueAsNumber;
    if (reduced.matches || menu.hidden || from === defaultValue) {
      finishReset();
      return;
    }
    const start = performance.now();
    iconMotion = reset.querySelector('svg').animate(
      [{transform:'rotate(0)'}, {transform:'rotate(-360deg)'}],
      {duration:330,easing:'cubic-bezier(.18,.8,.24,1)'});
    function step(time) {
      const t = Math.max(0, (time - start) / 220);
      if (t >= 1 || menu.hidden || reduced.matches) {
        finishReset();
        return;
      }
      preview(defaultValue + (from - defaultValue) * (1 - t) ** 3);
      resetFrame = requestAnimationFrame(step);
    }
    resetFrame = requestAnimationFrame(step);
  }
  preview(saved);
  slider.addEventListener('pointerdown', stopReset);
  slider.addEventListener('keydown', event => {
    if (/^(Arrow(Left|Right|Up|Down)|Home|End|PageUp|PageDown)$/.test(event.key)) stopReset();
  });
  slider.oninput = () => {stopReset();preview(slider.valueAsNumber);};
  slider.onchange = () => {stopReset();commit(slider.valueAsNumber);};
  reset.onclick = startReset;
  reduced.addEventListener('change', () => {
    if (reduced.matches) {
      if (resetFrame) finishReset();
      stopReset();
    }
  });
  function closeSlider() {
    // An explicit reset commits its final value even on immediate dismissal.
    // An interrupted drag that never produced change is only a preview.
    if (resetFrame) finishReset();
    stopReset();
    if (slider.valueAsNumber !== saved) preview(saved);
  }
  const logs = window.mountLogs(controls);
  $('#openLogs').onclick = () => { menu.hidden = true; logs.open(); };

  const confirm = $('#quitConfirm');
  function exit(discard = false) {
    menu.hidden = true;
    controls.quitApp(discard);
  }
  function editor() {
    if (popup.hidden) return null;
    // An unchanged attachment sheet has no pending work. As soon as its
    // note, route, star or role changes, use the normal exit protection.
    const field = popup.querySelector('#titleTask,#edit,#projectName');
    if (field?.matches('#edit:read-only') && !popup.querySelector('#taskChooser') &&
        !window.sjDirtyEditor?.()) return null;
    return field;
  }
  function staged() {
    return !drop.hidden && (selected || queued?.length);
  }
  $('#quitApp').onclick = () => {
    const editing = editor(), pending = staged();
    const otherDrafts = window.sjOtherDrafts?.() || 0;
    if (!q.value.trim() && !editing && !pending && !otherDrafts) return exit();
    const target = window.sjQuickDestination();
    const destination = projectName(target);
    const tooLong = q.getAttribute('aria-invalid')==='true';
    $('#quitHint').textContent = tooLong ? '快速记录超过上限，请继续编辑并缩短，或放弃未提交内容。' : otherDrafts ? '其他项目还有 ' + otherDrafts + ' 条草稿。可继续编辑，或放弃未提交内容。' : pending ? '导入内容还未归档，请先选择项目和用途。' :
      editing ? '请先保存正在编辑的内容，或放弃更改。' :
      target===null ? '保存位置已变更，请继续编辑并重新选择。' :
      '将保存到「' + destination + '」的' + (purposes[tab] || '记忆') + '。';
    $('#saveAndQuit').hidden = Boolean(tooLong || editing || pending || otherDrafts || target===null);
    confirm.hidden = false;
    menu.scrollTop = 0;
    $('#keepEditing').focus();
  };
  $('#keepEditing').onclick = () => {
    confirm.hidden = true;
    menu.hidden = true;
    (editor() || (staged() && drop.querySelector('.fsearch input')) || q).focus();
  };
  $('#saveAndQuit').onclick = async () => {
    const save=$('#saveAndQuit');
    if (save.disabled || save.hidden || confirm.hidden) return;
    save.disabled=true;
    try {
      if (window.sjQuickDestination()===null) { $('#quitApp').click(); return; }
      $('#quick').requestSubmit();
      if (q.value.trim() && !await window.flushWorkspace()) {
        menu.hidden=true;
        return;
      }
      if (!q.value.trim() && !window.sjOtherDrafts?.() && !confirm.hidden && !menu.hidden) exit();
    } finally {save.disabled=false;}
  };
  $('#discardAndQuit').onclick = () => exit(true);

  function menuState() {
    more.setAttribute('aria-expanded', String(!menu.hidden));
    if (menu.hidden) {confirm.hidden = true;closeSlider();}
    else menu.scrollTop = 0;
  }
  new MutationObserver(menuState).observe(menu, {attributeFilter:['hidden']});
  menuState();
  return {
    closeLogs: logs.close,
    async allowExit(request, discard) {
      logs.close();
      if (discard) return true;
      if (!quickActive && !q.value.trim() && !editor() && !staged() && !window.sjOtherDrafts?.()) return true;
      // Tray commands and second-instance requests can bypass the menu.
      return new Promise(resolve => controls.confirmDiscard(request, resolve));
    }
  };
};
