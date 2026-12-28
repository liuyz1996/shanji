// Match the desktop gesture locally while the menu is visible. Never read clipboard data.
(() => {
  const HOLD_MS = 520;
  const TAP_MS = 300;
  const GAP_MS = 360;
  const FEEDBACK_MS = 1700;
  const functions = [2,4,7,8,9,10,13,14,15,16,17,18,19,20,21,22,23,24];
  const keyName = key => key === 'Control' ? 'Ctrl' : key;
  const chord = key => keyName(key) + ' + 右键';
  const warnings = {
    Alt: '部分应用会打开菜单或占用 Alt ＋ 右键。',
    Control: '部分应用使用 Ctrl ＋ 右键打开操作菜单。',
    Shift: 'Shift ＋ 右键可能与 Windows 扩展菜单冲突。'
  };
  const warning = key => warnings[key] || '功能键可能与软件命令冲突。';

  // The archived HTML has its own shortcut and localStorage change handler.
  // Desktop settings are applied only after the host confirms the new chord.
  function refreshLabels() {
    const hint = $('#hint kbd');
    if (hint) hint.textContent = chord(mod);
    for (const node of document.querySelectorAll('#sim .simfoot span')) {
      if (node.textContent.includes('点选导入')) node.textContent = chord(mod) + ' 点选导入';
    }
  }

  window.sjShortcutHint = () => {
    const empty = list.querySelector('#blank');
    if (!empty || tab !== 0 || origin || search.value.trim()) return;
    const hint = empty.querySelector('.sj-quick-hint') || document.createElement('button');
    hint.type = 'button';
    hint.className = 'sj-quick-hint';
    const key = keyName(mod);
    const action = window.sjCaptureMode === 'hold' ? '长按 ' + key + ' 松开' : '连按两下 ' + key;
    hint.textContent = chord(mod) + '点选 · ' + action + ' 收剪贴板';
    hint.title = '查看快捷操作说明';
    hint.onclick = () => $('#help').click();
    if (!hint.isConnected) empty.append(hint);
  };

  function createControls(choice) {
    for (const number of functions) {
      const key = 'F' + number;
      choice.add(new Option(key, key));
    }
    choice.value = mod;
    choice.setAttribute('aria-label', '收藏键');
    choice.closest('label').firstChild.textContent = '收藏键';
    choice.closest('label').insertAdjacentHTML('afterend', `
      <label>收剪贴板<select id="captureMode" aria-label="收剪贴板">
        <option value="double">连按两下</option>
        <option value="hold">长按松开</option>
      </select></label>
      <div id="bindingProbe" tabindex="0" role="status"></div>
      <p id="bindingPrivacy">单按不触发。只在主动收取时读取剪贴板，复制或截图不会弹窗。</p>
      <button type="button" id="checkShortcut">检测快捷键冲突</button>
      <div id="bindingHint" role="status" hidden></div>`);
    const mode = $('#captureMode');
    mode.value = window.sjCaptureMode === 'hold' ? 'hold' : 'double';
    return {mode, probe:$('#bindingProbe'), check:$('#checkShortcut'), hint:$('#bindingHint')};
  }

  function localTrial(choice, mode, probe) {
    let first = null, pressed = null, timer;
    const active = () => !menu.hidden && !choice.disabled && $('#quitConfirm')?.hidden !== false;
    function reset() {
      clearTimeout(timer);
      first = pressed = null;
      probe.dataset.state = 'idle';
      const action = mode.value === 'hold' ? '长按半秒松开' : '连按两下';
      probe.textContent = '试按 · ' + action + ' ' + keyName(choice.value) + '，或按住它右击这里';
    }
    function mark(text, state = 'waiting') {
      clearTimeout(timer);
      probe.textContent = text;
      probe.dataset.state = state;
    }
    function pass(action) {
      first = pressed = null;
      mark('已识别' + action + ' · 仅测试', 'passed');
      timer = setTimeout(reset, FEEDBACK_MS);
    }
    function match(e) {
      return e.key === choice.value && !e.isComposing && e.keyCode !== 229 && !e.metaKey &&
        (!e.ctrlKey || e.key === 'Control') && (!e.shiftKey || e.key === 'Shift') &&
        (!e.altKey || e.key === 'Alt') && !e.getModifierState?.('AltGraph');
    }
    function press(e) {
      if (!active()) return;
      if (!match(e)) { reset(); return; }
      if (e.key === 'Alt' || e.key.startsWith('F')) e.preventDefault();
      if (e.repeat) return;
      if (pressed) { reset(); return; }
      const now = performance.now();
      const second = first && now - first.at <= GAP_MS && first.code === e.code;
      first = null;
      pressed = {code:e.code, at:now, second};
      if (mode.value === 'hold') {
        mark('请继续按住…');
        timer = setTimeout(() => mark('现在松开即可'), HOLD_MS);
      } else {
        mark('已按下 ' + keyName(choice.value));
      }
    }
    function release(e) {
      if (!active() || !pressed) return;
      if (!match(e) || e.code !== pressed.code) { reset(); return; }
      const now = performance.now(), elapsed = now - pressed.at;
      const second = pressed.second;
      pressed = null;
      if (mode.value === 'hold') {
        if (elapsed >= HOLD_MS) pass('长按松开');
        else reset();
      } else if (elapsed > TAP_MS) reset();
      else if (second) pass('连按两下');
      else {
        first = {at:now, code:e.code};
        mark('再按一下 ' + keyName(choice.value));
        timer = setTimeout(reset, GAP_MS);
      }
    }
    function pointer(e) {
      if (!active()) return;
      if (pressed && e.button === 2 && e.buttons === 2 && probe.contains(e.target)) {
        e.preventDefault();
        pass(chord(choice.value));
      } else reset();
    }
    document.addEventListener('keydown', press, true);
    document.addEventListener('keyup', release, true);
    document.addEventListener('pointerdown', pointer, true);
    for (const event of ['blur','visibilitychange','compositionstart','pointercancel','wheel']) {
      window.addEventListener(event, () => { if (active()) reset(); }, true);
    }
    reset();
    return reset;
  }

  window.mountBindings = function (host) {
    const choice = $('#mod');
    const {mode, probe, check, hint} = createControls(choice);
    refreshLabels();
    const reset = localTrial(choice, mode, probe);
    let testing = false, requested = false, visible = !menu.hidden, leftDuringTest = false;
    function status(text) {
      hint.textContent = text;
      hint.hidden = !text;
    }
    function saveMode() {
      if (window.sjCaptureMode !== mode.value) {
        window.sjCaptureMode = mode.value;
        host.setCaptureMode(mode.value);
      }
      window.sjShortcutHint();
      window.flushWorkspace?.(true);
    }
    function restore() {
      choice.value = mod;
      mode.value = window.sjCaptureMode === 'hold' ? 'hold' : 'double';
      check.textContent = '检测快捷键冲突';
      reset();
    }
    function change() {
      reset();
      if (choice.value !== mod) {
        status(warning(choice.value) + ' 检测通过后应用。');
        check.textContent = '检测并应用';
      } else {
        status('');
        check.textContent = '检测快捷键冲突';
        saveMode();
      }
    }
    choice.addEventListener('change', event => {
      event.stopImmediatePropagation();
      change();
    }, true);
    mode.onchange = change;
    check.onclick = () => {
      requested = !testing && !requested;
      host.testShortcut(requested ? choice.value : '');
    };
    window.sjDesktop.shortcutResult = (state, name) => {
      testing = state === 'waiting';
      requested = false;
      if (testing && menu.hidden) host.testShortcut('');
      choice.disabled = mode.disabled = testing;
      probe.hidden = testing;
      reset();
      if (testing) {
        check.textContent = '取消检测';
        status('12 秒内按住 ' + keyName(name) + '，右击闪记外的空白处。本次不导入。');
        return;
      }
      if (state === 'passed') {
        choice.value = name;
        mod = name;
        disarm();
        refreshLabels();
        saveMode();
        msg('导入快捷键已改为 ' + chord(name));
        status('已收到组合键。' + warning(name));
      } else {
        status(state === 'timeout' ? '未收到组合键，已保留原设置。' :
          state === 'disabled' ? '请先在托盘启用按键点选。' : '已取消，保留原设置。');
      }
      restore();
      if (leftDuringTest && $('#quitConfirm')?.hidden !== false) menu.hidden = true;
      leftDuringTest = false;
    };
    function sync() {
      if (visible === !menu.hidden) return;
      visible = !menu.hidden;
      leftDuringTest = false;
      host.shortcutSettings(visible);
      if (!visible && (testing || requested)) host.testShortcut('');
      restore();
      status('');
    }
    // A menu left open in another application must not keep collection in trial mode.
    // The external conflict test intentionally waits for a click outside this window.
    window.addEventListener('focus', () => { leftDuringTest = false; });
    window.addEventListener('blur', () => {
      if (menu.hidden || $('#quitConfirm')?.hidden === false) return;
      if (testing || requested) leftDuringTest = true;
      else menu.hidden = true;
    });
    new MutationObserver(sync).observe(menu, {attributes:true, attributeFilter:['hidden']});
    host.shortcutSettings(visible);
  };
})();
