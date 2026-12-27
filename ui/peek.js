// Previews only use the local workspace, already-decoded thumbnails and pointer
// coordinates from inside our own panel. No shell, clipboard or chat access.
window.mountPeek = function (host, panel) {
  const config = window.sjWindowConfig;
  const query = 'article[data-id],#libraryRail .sj-folder';
  const delays = [120, 210, 420];
  let active = config.previews !== false;
  let follow = config.previewFollow !== false;
  let delay = delays.includes(config.previewDelay) ? config.previewDelay : 210;
  let timer, candidate, anchor, visible = false, pinned = false;
  let followFrame = 0, followPoint, lastOffset = null;

  function preferences() {
    const toggle = document.createElement('button'), tool = document.createElement('button');
    tool.id = 'sjPeek';
    tool.type = toggle.type = 'button';
    tool.className = 'ic';
    toggle.id = 'sjTogglePeek';
    toggle.dataset.cmd = tool.dataset.cmd = 'preview';
    tool.innerHTML = ic('PanelLeftClose',18);
    const fold = document.createElement('button');
    fold.id = 'sjFoldNow';
    fold.type = 'button';
    fold.dataset.cmd = 'hide';
    fold.innerHTML = ic('Minus')+'贴边隐藏';
    fold.onclick = () => {
      if (!popup.hidden || !drop.hidden || quickActive || !document.body.classList.contains('library-mode')) return;
      menu.hidden = true;
      host.foldPanel();
    };
    const options = document.createElement('div');
    options.className = 'sj-preview-options';
    options.innerHTML = '<label for="hoverFollows">轻微跟随鼠标<input type="checkbox" id="hoverFollows"></label>' +
      '<label for="hoverTime">悬停时间<select id="hoverTime">' +
      delays.map((t,i)=>'<option value="'+t+'">'+['快','标准','慢'][i]+' · '+t+' 毫秒</option>').join('') +
      '</select></label>';
    const line = document.createElement('div');
    line.className = 'sj-preview-line';
    const adjust = document.createElement('button');
    adjust.type = 'button';
    adjust.id = 'sjPeekSettings';
    adjust.dataset.cmd = 'sjPeekSettings';
    adjust.title = '预览设置';
    adjust.setAttribute('aria-label',adjust.title);
    adjust.setAttribute('aria-controls','sjPreviewOptions');
    adjust.innerHTML = ic('Sliders',17);
    options.id = 'sjPreviewOptions';
    function expand(show) {
      options.hidden = !show;
      adjust.setAttribute('aria-expanded',String(show));
    }
    expand(false);
    adjust.onclick = () => expand(options.hidden);
    new MutationObserver(()=>{ if (menu.hidden) expand(false); }).observe(menu,{attributeFilter:['hidden']});
    line.append(toggle,adjust);
    $('#sjView').after(fold,line,options);
    panel.querySelector('header .sp').after(tool);
    const motion = $('#hoverFollows'), speed = $('#hoverTime');
    motion.checked = follow;
    speed.value = String(delay);
    motion.onchange = speed.onchange = () => {
      follow = motion.checked;
      delay = Number(speed.value);
      host.previewPreferences(delay,follow);
    };
    function paint() {
      const label = active ? '暂停悬停预览' : '开启悬停预览';
      toggle.innerHTML = ic('PanelLeftClose') + label;
      tool.title = label;
      tool.setAttribute('aria-label',label);
      tool.setAttribute('aria-pressed',String(active));
      toggle.setAttribute('aria-pressed',String(active));
      speed.disabled = motion.disabled = !active;
    }
    toggle.onclick = tool.onclick = () => {
      active = !active;
      leave(true);
      host.allowPreview(active);
      paint();
    };
    paint();
  }
  function thumbnail(row, item, maxWidth=530, maxHeight=320, limit=380000) {
    const image = row?.querySelector('img.photo,img.sj-task-thumb');
    if (!image?.naturalWidth || !image.complete) return '';
    const src=image.getAttribute('src');
    if (!/^(blob:|data:image\/)/.test(src) && !window.sjStoredImage?.(item,src)) return '';
    let scale = Math.min(1,maxWidth/image.naturalWidth,maxHeight/image.naturalHeight);
    const canvas = document.createElement('canvas');
    try {
      for (let i=0;i<3;i++) {
        canvas.width = Math.max(1,Math.round(image.naturalWidth*scale));
        canvas.height = Math.max(1,Math.round(image.naturalHeight*scale));
        canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
        const data = canvas.toDataURL('image/png').split(',')[1];
        if (data.length < limit) return data;
        scale *= 0.65;
      }
    } catch { return ''; }
    return '';
  }
  function shortRow(item, includeImage) {
    const value = {id:item.id,text:item.t.slice(0,110),time:item.time,source:source(item),
      star:!!item.star && (item.k==='file' || item.k==='img')};
    if (item.k==='file') value.fileCue=window.sjArtwork.cue(item);
    if (includeImage && item.k==='img') {
      const row = list.querySelector('article[data-id="'+item.id+'"]');
      value.thumbnail = thumbnail(row,item,52,52,18000);
    }
    return value;
  }
  function projectSummary(id, includeImage) {
    if (id<0 || !projects[id]) return null;
    const data = {id,project:true,caption:projectName(id).slice(0,150),
      accent:window.sjProjectColor?.(id),star:window.sjFolderStars.has(id),recent:[],tasks:[],recentCount:0,tasksCount:0};
    for (const item of items) {
      if (item.p!==id || (item.todo && item.done)) continue;
      const key = item.todo?'tasks':'recent';
      data[key+'Count']++;
      if (data[key].length < 2) data[key].push(shortRow(item,includeImage));
    }
    return data;
  }
  function sendEdge(ticket) {
    const ids = [...new Set(pinnedIds)].filter(id=>projects[id]).slice(0,3);
    if (!ids.length && projects[project]) ids.push(project);
    if (ids.includes(project)) ids.unshift(...ids.splice(ids.indexOf(project),1));
    host.edgeProjects(ticket,JSON.stringify(ids.map(id=>projectSummary(id,false))));
  }
  function summary(row) {
    if (row.hasAttribute('data-project')) return projectSummary(Number(row.dataset.project),true);
    const id = Number(row.dataset.id), item = items.find(v=>v.id===id);
    if (!item) return null;
    const extra = [item.captureNote,item.due,item.memo,item.sub].filter(Boolean);
    return {id,caption:[source(item),item.time].filter(Boolean).join(' · '),
      text:[item.t,...extra].join('\n\n').slice(0,400),thumbnail:thumbnail(row,item),
      todo:!!item.todo,done:!!item.done,star:!!item.star};
  }
  function ready() {
    return isOpen() && !quickActive && drop.hidden && popup.hidden && menu.hidden &&
      !panel.classList.contains('resizing') && !drag;
  }
  function mark(node) {
    anchor?.classList.remove('sj-previewing');
    anchor = node;
    lastOffset = null;
    node?.classList.add('sj-previewing');
  }
  function present(row, manual=false) {
    if (!row?.isConnected || (!manual && (pinned || !active || row!==candidate)) || !ready()) return;
    const data = summary(row);
    if (!data) return;
    const base = panel.getBoundingClientRect(), r = row.getBoundingClientRect();
    data.row = [r.x-base.x,r.y-base.y,r.width,r.height].map(Math.round);
    if (manual) {
      clearTimeout(timer);
      candidate = null;
      host.manualPreview(JSON.stringify(data));
    } else host.showPreview(JSON.stringify(data));
    mark(row);
  }
  function leave(immediate=false) {
    clearTimeout(timer);
    candidate = null;
    if (immediate) mark(null);
    host.hidePreview(immediate);
  }
  function track(row,e) {
    if (!follow || !visible || row!==anchor || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    followPoint = [e.clientX,e.clientY];
    if (followFrame) return;
    followFrame = requestAnimationFrame(()=>{
      followFrame = 0;
      if (!visible || row!==candidate || row!==anchor || !row.isConnected) return;
      const r = row.getBoundingClientRect();
      const project = row.hasAttribute('data-project');
      const uid = Number(project ? row.dataset.project : row.dataset.id);
      const dx = Math.round((followPoint[0]-r.left)/Math.max(r.width,1)*8-4);
      const dy = Math.round((followPoint[1]-r.top)/Math.max(r.height,1)*16-8);
      if (lastOffset?.x===dx && lastOffset?.y===dy) return;
      lastOffset = {x:dx,y:dy};
      host.followPreview(uid,project,dx,dy);
    });
  }
  function motion(e) {
    if (pinned || e.buttons || e.pointerType==='touch' || !active || !ready()) return;
    const row = e.target.closest(query);
    if (!row || e.target.closest('article button')) {
      if (candidate) leave();
      return;
    }
    if (row===candidate) {track(row,e);return;}
    candidate = row;
    clearTimeout(timer);
    timer = setTimeout(()=>present(row),delay);
  }
  function manualButton(article) {
    const meta = article.querySelector('.meta');
    if (!meta || meta.querySelector('.sj-eye')) return;
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'sj-eye';
    b.dataset.cmd = 'preview';
    b.title = '分离预览';
    b.setAttribute('aria-label',b.title);
    b.innerHTML = ic('PanelLeftClose',17);
    b.onclick = e => {
      e.preventDefault();
      e.stopPropagation();
      present(article,true);
    };
    meta.prepend(b);
  }
  function action(id,command) {
    if (!ready()) return;
    if (command==='all') {
      $('#showProjects')?.click();
      return;
    }
    if (command==='project'||command==='tasks') {
      if (projects[id]) {
        selectP(id);
        go(command==='tasks'?1:0);
      }
      return;
    }
    const entry = items.find(v=>v.id===id);
    if (!entry) return;
    if (command==='open') detail(entry);
    else if (command==='expand') window.sjMedia.expandPreview(entry);
    else if (command==='star') act(entry,'star');
    else if (command==='done' && entry.todo) act(entry,'check');
    else if (command==='todo' && !entry.todo) changeUse([entry],1,entry.p);
  }
  preferences();
  $('#pickP')?.setAttribute('aria-haspopup','dialog');
  window.sjPeekButton = manualButton;
  list.querySelectorAll('article[data-id]').forEach(manualButton);
  panel.addEventListener('pointermove',motion);
  panel.addEventListener('pointerleave',()=>{if (candidate) leave();});
  list.addEventListener('scroll',()=>{if (candidate) leave();},{passive:true});
  panel.addEventListener('pointerdown',e=>{
    clearTimeout(timer);
    if (e.target.closest('.sj-eye')) return;
    if (e.target.closest(query+',nav,#pin,#sjSwitch,#sjView,#sjCollect,#pickP,#sjSettings,#sjType')) leave(true);
  },true);
  host.edgeRequested.connect(sendEdge);
  host.previewPinned.connect(value=>{
    pinned = value;
    clearTimeout(timer);
  });
  const layers = new MutationObserver(()=>{
    if ((visible || candidate) && (!menu.hidden || !popup.hidden || !drop.hidden)) leave(true);
  });
  for (const layer of [menu,popup,drop]) layers.observe(layer,{attributeFilter:['hidden']});
  host.previewVisible.connect(value=>{
    visible = value;
    if (!value) {
      // A native dismissal may leave the mouse in the same folder row.
      // Allow a fresh hover there without cancelling a different pending row.
      if (candidate===anchor) candidate=null;
      mark(null);
    }
  });
  host.previewAction.connect(action);
  window.sjClosePreview = () => {
    clearTimeout(timer);
    if (!visible) return false;
    leave(true);
    return true;
  };
  document.addEventListener('keydown',e=>{
    if (e.isComposing || e.keyCode===229 || e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    if ((e.code==='Space' || e.key===' ') && ready() && e.target.matches(query)) {
      e.preventDefault();
      e.stopImmediatePropagation();
      present(e.target,true);
    }
  },true);
};
