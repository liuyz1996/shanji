// The entire bridge lives for the lifetime of one sandboxed iframe.
(() => {
  'use strict';
  const cfg = window.previewConfig;
  const noop = () => {};
  const reply = (fn, ...args) => {
    if (typeof fn === 'function') queueMicrotask(() => fn(...args));
  };
  function signal() {
    const events = new Set();
    return {
      connect:fn => events.add(fn),
      disconnect:fn => events.delete(fn),
      emit(...args) { for (const fn of events) reply(fn, ...args); }
    };
  }
  const prefs = new Map();
  window.previewPrefs = {
    getItem:key => prefs.get(key) ?? null,
    setItem:(key, value) => prefs.set(key, String(value))
  };
  window.previewPixel = 'data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=';
  window.sjWindowConfig = {
    x:0, y:0, left:0, right:0, top:0, bottom:0,
    width:356, height:572, minWidth:336, minHeight:320, maxWidth:860, maxHeight:764,
    pinned:false, transparency:4
  };
  window.previewBlocked = () => msg('离线演示，不访问系统剪贴板');
  for (const type of ['copy','cut','paste','drop','dragenter','dragover','contextmenu']) {
    window.addEventListener(type, event => {
      if (type.startsWith('drag') || type === 'drop') {
        if (typeof drag !== 'undefined' && drag) return;
      }
      event.preventDefault();
      if (type === 'contextmenu') return; // Retain card detail handlers, block browser items.
      event.stopImmediatePropagation();
      if (['copy','cut','paste'].includes(type)) window.previewBlocked();
      if (type === 'drop') msg('仅使用内置示例文件');
    }, true);
  }
  document.addEventListener('click', event => {
    if (event.target.closest('a,input[type=file]')) event.preventDefault();
  }, true);

  function post(kind, data = {}) {
    parent.postMessage({kind, slot:cfg.slot, ...data}, '*');
  }
  const host = {
    ready() { window.previewStart(); },
    loadFailed() { post('frameError', {message:'无法读取演示数据'}); },
    setBounds(x, y, w, h, quick) { post('bounds', {w, h, quick}); },
    holdFrame(flag, cb) { reply(cb); },
    pinPanel(enabled) { window.sjWindowConfig.pinned = enabled; },
    testShortcut(name) {
      // Never report a mock check as a successful system conflict test.
      if (!name) return;
      const hint = document.querySelector('#bindingHint');
      window.sjDesktop.shortcutResult('disabled', name);
      hint.hidden = false;
      hint.textContent = '离线试用只支持本页试按，不检测系统热键。';
    },
    setCaptureMode:noop, shortcutSettings:noop, activity:noop, resetPanel:noop,
    beginDrag:noop, movePanel:noop, endDrag:noop, flushed:noop
  };

  let state, serial = 0;
  const next = () => (++serial).toString(16).padStart(32,'0');
  const workspace = {
    load(cb) {
      state ??= window.previewSeed();
      reply(cb, JSON.stringify(state));
    },
    save(body, cb) {
      state.data = JSON.parse(body);
      reply(cb, true);
    },
    begin(name, cb) { reply(cb, next()); },
    write(token, data, last, cb) { reply(cb, true); },
    refused(token, cb) { reply(cb, false); },
    abort(token, cb) { reply(cb); },
    copyReference(token, cb) { reply(cb, token); },
    locate(token, cb) { msg('示例附件只在当前页面内可用'); reply(cb, true); },
    releaseOffer:noop, startBatch:noop, failBatch:noop
  };

  const roots = [{key:'demo',path:'演示项目'}];
  const dirs = ['宏达科技','青禾电器','恒大电子','宏达科技\\门禁','宏达科技\\商务','青禾电器\\照明']
    .map(path => ({id:next(),name:path.split('\\').at(-1),path:'演示项目\\'+path}));
  const photoToken = 'c'.repeat(32);
  const collection = {
    listed:signal(),
    scan(id) {
      this.listed.emit(id, JSON.stringify({rows:roots.length ? dirs : [],roots,partial:false}));
    },
    browseRoot(cb) {
      if (!roots.length) roots.push({key:'demo',path:'演示项目'});
      reply(cb, 'ok');
    },
    forgetRoot(key, cb) { roots.length = 0; reply(cb); },
    selectFolder(id, child, cb) {
      let dir = dirs.find(v => v.id === id);
      if (dir && child) {
        const path = dir.path + '\\' + child;
        if (dirs.some(v => v.path === path)) dir = {error:'已有同名文件夹'};
        else {
          dir = {name:child,id:next(),path};
          dirs.push(dir);
        }
      }
      reply(cb, JSON.stringify(dir || {error:'演示目录不存在'}));
    },
    browseFile(cb) {
      reply(cb, JSON.stringify({files:[{ref:photoToken,name:'样机照片.png',size:268800,canCopy:true}]}));
    },
    sourceInfo(token, cb) { reply(cb, '演示项目\\' + (token === photoToken ? '样机照片.png' : '示例原件')); },
    locateSource(token, cb) { msg('仅演示关联，未访问磁盘'); reply(cb,true); }
  };
  const previews = {
    ready:signal(),
    request(id, token) {
      const url = state.previews?.[token];
      this.ready.emit(id, JSON.stringify(typeof url === 'string' ? {url} : {}));
    }
  };
  const fileIcons = {
    ready:signal(), request(token) { this.ready.emit(token, ''); }
  };

  let detail = false;
  const sessions = [{id:'demo',stamp:'今天 09:30',current:true,size:3268},
    {id:'before',stamp:'昨天 16:25',current:false,size:2072}];
  const rows = [
    ['10:18:25','INFO','图片已归档','workspace.saved op=save-7'],
    ['10:18:22','INFO','预览已生成','preview.ready op=capture-5'],
    ['10:17:46','WARNING','已跳过重复项目','capture.skipped op=capture-4'],
    ['10:16:31','INFO','项目搜索完成','search.completed op=search-2'],
    ['09:30:16','INFO','闪记已启动','app.ready']
  ].map(([time,level,title,text]) => ({time,level,title,text:title+' · '+text}));
  const controls = {
    detailChanged:signal(), logResult:signal(), notice:signal(),
    requestLogs(request, id, level, query, offset) {
      const filtered = rows.filter(r =>
        (level === 'all' || level === r.level.toLowerCase()) &&
        r.text.toLowerCase().includes(query.trim().toLowerCase()));
      this.logResult.emit(request, JSON.stringify({
        sessions,session:id || 'demo',rows:filtered.slice(offset),more:false,truncated:false
      }));
    },
    detailed(cb) { reply(cb, detail); },
    setDetail(value) { detail = value; this.detailChanged.emit(value); },
    openLog(id, cb) { reply(cb,true); this.notice.emit('仅演示运行记录，未访问磁盘'); },
    cleanOldLogs() { sessions.splice(1); this.notice.emit('仅清理本页模拟记录'); },
    setTransparency(value) { window.sjWindowConfig.transparency = value; },
    confirmDiscard(request, cb) { reply(cb,false); },
    quitApp() { document.querySelector('#hide').click(); }
  };
  window.qt = {webChannelTransport:{}};
  window.QWebChannel = function (transport, ready) {
    ready({objects:{host,workspace,controls,fileIcons,collection,previews}});
  };
})();
