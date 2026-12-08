// The reference page stays byte-for-byte identical in demo mode.
window.connectWorkspace = async function (store) {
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
    if (v?.k === 'img' && v.attachment) {
      if (previews[v.attachment]) v.img = previews[v.attachment];
      else { v.k = 'file'; v.sub = '本地图片副本缺失'; }
    }
  }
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
    for (let pos = 0; pos < Math.max(file.size, 1); pos += chunk) {
      const part = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(file.slice(pos, pos + chunk));
      });
      if (!await call('write', token, part, pos + chunk >= file.size)) throw new Error('write failed');
    }
    return token;
  }
  const snapshot = () => JSON.stringify({
    version: 1, projects, pinnedIds, usedIds, items, history, project, tab, serial,
    mod, autoHide, paper: paper.value
  }, (k, v) => k === 'img' ? undefined : v);
  let saved = snapshot(), pending = null, dirty = false;
  const completed = new WeakMap();
  async function persist() {
    while (dirty) {
      dirty = false;
      const rows = [...items, ...history.map(h => h.value)].filter(Boolean);
      for (const row of rows) {
        if (!row.upload) continue;
        const handle = row.upload;
        if (!completed.has(handle)) {
          completed.set(handle, await transfer(staged.get(handle)));
          staged.delete(handle);
        }
        row.attachment = completed.get(handle);
        delete row.upload;
      }
      // Another user action may have added more attachments during the transfer.
      if (dirty) continue;
      const body = snapshot();
      if (body === saved) continue;
      if (!await call('save', body)) throw new Error('save failed');
      saved = body;
    }
    return true;
  }
  function flush() {
    dirty = true;
    if (!pending) {
      pending = Promise.resolve().then(persist).catch(() => {
        const toast = document.querySelector('#toast');
        clearTimeout(toastTimer);
        toast.textContent = '未能保存，请检查磁盘空间';
        const retry = document.createElement('button');
        retry.textContent = '重试';
        retry.onclick = async () => { if (await flush()) msg('已保存'); };
        toast.append(retry); toast.hidden = false;
        return false;
      }).finally(() => { pending = null; });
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
    if (!v.attachment) return;
    const button = document.createElement('button');
    button.className = 'act'; button.textContent = '定位副本';
    button.onclick = async () => {
      if (!await call('locate', v.attachment)) msg('找不到本地副本');
    };
    popup.append(button);
  };
  const oldNotice = putNotice;
  putNotice = (...args) => {
    const quick = quickActive;
    if (quick) close();
    flush().then(ok => {
      if (ok && !quickActive) oldNotice(...args);
    });
  };
  const help = document.querySelector('#help');
  help.onclick = () => {
    menu.hidden = true;
    dialog('使用闪记','<p>点击标题新建或切换项目。点图钉固定最多 3 个常用项目。</p>' +
      '<p>按住导入键并单击外部文字，选择项目和用途。无法取词时可直接粘贴。</p>' +
      '<p>拖入文件后，闪记保留本地副本。右键卡片查看详情并定位副本。</p>' +
      '<p>项目、待办和记录自动保存在本机。移除卡片不会删除历史或附件副本。</p>');
  };
  document.querySelector('#autohide').addEventListener('click', flush);
  document.querySelector('#follow').hidden = true;
  document.querySelector('#resetpos').hidden = true;
  const notes = document.createElement('button');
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
