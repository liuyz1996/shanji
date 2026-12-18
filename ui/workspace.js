// The reference page stays byte-for-byte identical in demo mode.
window.connectWorkspace = async function (store, reportFailure, artwork) {
  const call = (method, ...args) => new Promise(resolve => store[method](...args, resolve));
  const raw = await call('load');
  if (!raw) throw new Error('workspace unavailable');
  const {data, previews} = JSON.parse(raw);
  seedProjects.length = 0;
  projects = data?.projects ?? [];
  items = data?.items ?? [];
  history = data?.history ?? [];
  serial = data?.serial ?? 1;
  project = data?.project ?? -1;
  tab = data?.tab ?? 0;
  pinnedIds = data?.pinnedIds ?? [];
  usedIds = data?.usedIds ?? [];
  mod = data?.mod ?? 'Alt';
  paper.value = data?.paper ?? '';
  autoHide = data?.autoHide ?? false;
  for (const v of [...items, ...history.map(h => h.value)]) {
    if (v?.k === 'img') v.img = previews[v.attachment] || '';
  }
  const imageMissing = v => v.k === 'img' && !v.img;
  const missingImageText = '本地图片副本缺失';
  const originalCard = card;
  card = v => {
    if (!imageMissing(v)) return originalCard(v);
    return originalCard({...v, k: v.todo ? v.k : 'file',
      sub: [v.sub, missingImageText].filter(Boolean).join(' · ')});
  };
  syncKeys(); paintKey(); render();
  const staged = new WeakMap();
  const originalRead = readDrop;
  readDrop = dt => {
    const rows = originalRead(dt);
    Array.from(dt.files).forEach((f, i) => {
      const handle = {};
      staged.set(handle, f);
      rows[i].upload = handle;
    });
    return rows;
  };
  async function transfer(file) {
    const token = await call('begin', file.name);
    if (!token) throw new Error('begin failed');
    const chunk = 768 * 1024;
    try {
      for (let pos = 0; pos < Math.max(file.size, 1); pos += chunk) {
        const part = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(',')[1]);
          reader.onerror = reader.onabort = reject;
          reader.readAsDataURL(file.slice(pos, pos + chunk));
        });
        if (!await call('write', token, part, pos + chunk >= file.size)) throw new Error('write failed');
      }
    } catch (error) {
      await call('abort', token);
      throw error;
    }
    return token;
  }
  const snapshot = () => JSON.stringify({
    version: 1, projects, pinnedIds, usedIds, items, history, project, tab, serial,
    mod, autoHide, paper: paper.value
  }, (k, v) => k === 'img' ? undefined : v);
  let saved = snapshot(), pending = null, dirty = false;
  // Only one persist loop runs at a time. Qt receives these markers in the
  // same channel as begin/write/save, without another awaited round trip.
  let inBatch = false;
  function startBatch() {
    if (!inBatch) {
      store.startBatch?.();
      inBatch = true;
    }
  }
  const toast = document.querySelector('#toast');
  const completed = new WeakMap();
  // A removed card can still be restored by its undo button. Keep its retry
  // state there, never in the saved history or in unrelated future saves.
  function detachRemoved(handle) {
    if (items.some(item => item.upload === handle)) return false;
    handle.detached = history.filter(entry => entry.value?.upload === handle);
    for (const entry of handle.detached) {
      delete entry.value.upload;
    }
    return true;
  }
  async function persist() {
    while (dirty) {
      dirty = false;
      const rows = [...items, ...history.map(h => h.value)].filter(Boolean);
      for (const row of rows) {
        if (!row.upload) continue;
        const handle = row.upload;
        if (!completed.has(handle)) {
          if (handle.failed && row.id != null && detachRemoved(handle)) continue;
          try {
            startBatch();
            completed.set(handle, await transfer(staged.get(handle)));
            artwork?.transferred(completed.get(handle));
          } catch (error) {
            handle.failed = true;
            if (row.id != null && detachRemoved(handle)) continue;
            throw error;
          }
          staged.delete(handle);
          for (const entry of handle.detached || []) entry.value.attachment = completed.get(handle);
        }
        row.attachment = completed.get(handle);
        delete row.upload;
      }
      // Another user action may have added more attachments during the transfer.
      if (dirty) continue;
      const body = snapshot();
      if (body === saved) continue;
      startBatch();
      if (!await call('save', body)) throw new Error('save failed');
      saved = body;
      artwork?.committed();
    }
    if (toast.querySelector('[data-retry]')) msg('已保存');
    return true;
  }
  function flush() {
    dirty = true;
    if (!pending) {
      pending = Promise.resolve().then(persist).catch(error => {
        startBatch();
        store.failBatch?.();
        reportFailure?.(error);
        clearTimeout(toastTimer);
        toast.textContent = '未能保存，请检查源文件或磁盘空间';
        const retry = document.createElement('button');
        retry.dataset.retry = '';
        retry.textContent = '重试';
        retry.onclick = flush;
        toast.append(retry); toast.hidden = false;
        return false;
      }).finally(() => { inBatch = false; pending = null; });
    }
    return pending;
  }
  window.flushWorkspace = flush;
  // Changes to cards, history, project pins and recents are finalized synchronously.
  const draw = render, syncProjects = syncKeys, record = log;
  render = (...args) => {
    draw(...args);
    if (tab === 3 && !search.value && list.querySelector('.head')) {
      list.querySelector('.head').textContent = '操作记录';
    }
    flush();
  };
  syncKeys = () => { syncProjects(); flush(); };
  log = (...args) => {
    record(...args);
    history[0].time = new Date().toLocaleDateString('zh-CN') + ' ' + history[0].time;
    flush();
  };
  render();
  const oldAppend = append;
  append = v => { oldAppend(v); flush(); msg('已添加到随手写'); };
  const oldDetail = detail;
  detail = v => {
    oldDetail(v);
    if (imageMissing(v)) {
      const status = document.createElement('p');
      status.className = 'sub';
      status.textContent = missingImageText;
      popup.append(status);
    }
    if (!v.attachment) return;
    const button = document.createElement('button');
    button.className = 'act'; button.textContent = '定位副本';
    button.dataset.cmd = 'locate';
    button.onclick = async () => {
      if (!await call('locate', v.attachment)) msg('找不到本地副本');
    };
    popup.append(button);
  };
  const oldNotice = putNotice;
  // The prototype restores the whole card on undo. Persisted cards can change
  // again while the notice is pending (completion, edits, attachment commit).
  const applyPurpose = changeUse;
  const priorCards = new WeakMap();
  changeUse = (rows, ...args) => {
    priorCards.set(rows, rows.map(row => ({...row})));
    try { applyPurpose(rows, ...args); }
    finally { priorCards.delete(rows); }
  };
  function purposeUndo(rows, before) {
    const changes = rows.map((row, i) => Object.keys(row)
      .filter(key => row[key] !== before[i][key])
      .map(key => [key, row[key]]));
    return () => {
      rows.forEach((row, i) => {
        for (const [key, applied] of changes[i]) {
          if (row[key] !== applied) continue;
          if (Object.hasOwn(before[i], key)) row[key] = before[i][key];
          else delete row[key];
        }
        log(row.t, '撤销变更', row);
      });
      selectP(rows[0].p);
      go(rows[0].todo ? 1 : 0);
      reveal(rows[0]);
    };
  }
  const showMessage = msg;
  let noticeVersion = 0;
  msg = (...args) => {
    noticeVersion++;
    return showMessage(...args);
  };
  putNotice = (rows, mode, undo) => {
    const before = priorCards.get(rows);
    if (before) undo = purposeUndo(rows, before);
    const version = ++noticeVersion;
    // An earlier undo can remove the card being changed until this save finishes.
    toast.hidden = true;
    toast.replaceChildren();
    if (quickActive) close();
    flush().then(ok => {
      // A later move or undo owns its feedback even if the import just finished saving.
      // Do not cover an editor, or allow an old undo to invalidate its card.
      if (ok && version === noticeVersion && !quickActive &&
          (popup.hidden || !popup.querySelector('#titleTask'))) {
        oldNotice(rows, mode, undo);
      }
    });
  };
  const help = document.querySelector('#help');
  help.onclick = () => {
    menu.hidden = true;
    dialog('使用闪记',
      '<p><b>项目与搜索</b>　点标题切换项目。最多置顶 3 个项目。按 Ctrl+F 可搜标题和导入备注，点「搜全部项目」可跨项目查找。</p>' +
      '<p><b>快捷导入</b>　按住 ' + modName() + ' 用左键点选内容，选择项目和用途。也可粘贴或拖入文件。松开按键后点空白处取消。</p>' +
      '<p><b>批量核对</b>　把多份文件拖到选择器空白处。点「查看清单」可移出错项或撤销，原文件不变。</p>' +
      '<p><b>移动资料</b>　点顶部带数字的「待整理」分配项目，也可点卡片的项目名或「…」移动。主菜单可撤销最近一次移动。</p>' +
      '<p><b>待办</b>　点日期快捷项或手写截止时间，再点「保存任务」。截止时间与处理状态各自独立。</p>' +
      '<p><b>窗口与日志</b>　点右上角「…」调节背景透明度或打开日志管理。按 Esc 可逐层返回。</p>' +
      '<p><b>保存与退出</b>　减号收起窗口。选「退出闪记」可保存并退出。文件保留本地副本，移除卡片不会删除历史和附件副本。</p>');
  };
  document.querySelector('#autohide').addEventListener('click', flush);
  document.querySelector('#follow').hidden = true;
  document.querySelector('#resetpos').hidden = true;
  const notes = document.createElement('button');
  notes.id = 'notes';
  notes.textContent = '随手写';
  notes.onclick = () => {
    menu.hidden = true;
    dialog('随手写', '<textarea id="localNote" placeholder="记下想法…"></textarea><button class="act" id="collectNote">收进闪记</button>');
    const input = document.querySelector('#localNote');
    input.value = paper.value;
    input.oninput = () => { paper.value = input.value; flush(); };
    document.querySelector('#collectNote').onclick = () => {
      if (!input.value.trim()) return;
      popup.hidden = true;
      add(asText(input.value));
    };
    input.focus();
  };
  help.before(notes);
};
