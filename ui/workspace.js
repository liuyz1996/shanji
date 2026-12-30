// The reference page stays byte-for-byte identical in demo mode.
window.connectWorkspace = async function (store, reportFailure, artwork) {
  const call = (method, ...args) => new Promise(resolve => store[method](...args, resolve));
  const raw = await call('load');
  if (!raw) throw new Error('workspace unavailable');
  const {data, previews, recoveryFiles, repairedFields, blockSize, blockThreshold, generation} = JSON.parse(raw);
  let revision=generation;
  const snapshots=window.sjSnapshots(store.saveSegments ? blockSize : 0,blockThreshold);
  // Encode the old rows before restoring preview URLs and legacy titles.
  const original=data && snapshots.eligible(data.items,data.history) ?
    snapshots.capture({},data.items,data.history,true) : null;
  function recoveryHint() {
    const warnings=[];
    if (repairedFields>0) warnings.push('已修复 '+repairedFields+' 处异常，原始快照已保留');
    if (recoveryFiles>0) warnings.push('已保留 '+recoveryFiles+' 个待核对的未提交副本');
    return warnings.join(' · ');
  }
  browse.recoveryHint=recoveryHint();
  window.sjFolderRefs = data?.folderRefs || {};
  // Only a copy already resolved by this workspace may use a file URL.
  // The web page must not turn arbitrary paths or linked originals into previews.
  window.sjStoredImage=(item,url)=>item?.k==='img' && !!item.attachment &&
    Object.hasOwn(previews,item.attachment) && previews[item.attachment]===url && item.img===url;
  const legacyKey = data?.mod ?? 'Alt';
  function restoreWorkspace() {
    projects = data?.projects ?? [];
    window.sjFolderStars.load(data?.folderStars);
    items = data?.items ?? [];
    for (const row of items) window.sjChanges.restoreText(row);
    history = data?.history ?? [];
    serial = data?.serial ?? 1;
    project = data?.project ?? -1;
    tab = data?.tab ?? 0;
    pinnedIds = data?.pinnedIds ?? [];
    usedIds = data?.usedIds ?? [];
    // Keep the three-key field readable by the v0.6 desktop on rollback.
    mod = data?.collectionKey ?? legacyKey;
    window.sjCaptureMode = data?.captureMode === 'hold' ? 'hold' : 'double';
    paper.value = data?.paper ?? '';
    autoHide = data?.autoHide ?? false;
    for (const v of [...items, ...history.map(h => h.value)]) {
      if (v?.k === 'img') v.img = previews[v.attachment] || '';
    }
  }
  restoreWorkspace();
  const imageMissing = v => v.k === 'img' && !v.img;
  const missingImageText = '本地图片副本缺失';
  desktopStages.previewItem = v => {
    if (!imageMissing(v)) return v;
    return {...v, k:v.todo?v.k:'file',
      sub:[v.sub,missingImageText].filter(Boolean).join(' · ')};
  };
  syncKeys(); $('#mod').value=mod; render();
  const staged = new WeakMap();
  const originalRead = readDrop;
  readDrop = dt => {
    const input = Array.from(dt.files || []);
    if (!input.length) {
      const raw = dt.getData('text/plain') || dt.getData('text/uri-list') || '';
      if (new TextEncoder().encode(raw).length > 1000000) {
        msg('文字超过 1 MB，请先保存为文件再关联');
        return [];
      }
      return originalRead(dt);
    }
    // A browser File alone has no trustworthy filesystem path. Never silently
    // duplicate an unsupported file or turn a failed import into a name card.
    const allowed = input.filter(f => f.size <= 1000000 &&
      /\.(txt|md|csv|log|json|srt|tsv|png|jpe?g|gif|bmp|webp)$/i.test(f.name));
    if (input.length !== allowed.length) {
      msg('无原件路径或超出复制范围，请用「选文件」关联');
    }
    if (!allowed.length) return [];
    const rows = originalRead({files:allowed});
    allowed.forEach((f, i) => {
      const handle = {};
      staged.set(handle, f);
      rows[i].upload = handle;
    });
    return rows;
  };
  window.sjKeepSmall = item => {
    if (!item.sourceRef || !item.canCopy || item.upload) return;
    const handle = {};
    staged.set(handle, {sourceRef:item.sourceRef});
    item.upload = handle;
  };
  async function transfer(file) {
    if (file.sourceRef) {
      const copy = await call('copyReference', file.sourceRef);
      if (!copy) return null;
      return copy;
    }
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
        if (!await call('write', token, part, pos + chunk >= file.size)) {
          if (await call('refused', token)) {
            await call('abort', token);
            return null;
          }
          throw new Error('write failed');
        }
      }
    } catch (error) {
      await call('abort', token);
      throw error;
    }
    return token;
  }
  function withoutPreview(row) {
    return row && Object.hasOwn(row,'img') ? {...row,img:undefined} : row;
  }
  function historyRow(entry) {
    const value=withoutPreview(entry.value);
    return value===entry.value ? entry : {...entry,value};
  }
  function header() {
    return {
      version:1,projects,pinnedIds,usedIds,project,tab,serial,
      mod:['Alt','Control','Shift'].includes(mod) ? mod : legacyKey,
      collectionKey:mod,captureMode:window.sjCaptureMode,autoHide,paper:paper.value,
      folderRefs:window.sjFolderRefs,folderStars:window.sjFolderStars.snapshot()
    };
  }
  function snapshot() {
    return snapshots.capture(header(),items.map(withoutPreview),history.map(historyRow));
  }
  const currentView=()=>JSON.stringify({project,tab,usedIds});
  // Only a view over the existing model can use the lightweight write.
  // In-place content edits call changed(); a replaced list is detected here.
  const modelStamp=()=>[projects,projects.length,items,items.length,history,history.length,serial,paper.value];
  let committedModel=modelStamp(), writingModel=null;
  function sameModel() {
    // A flush during an outstanding ACK must compare against the sent state.
    // A change back to the last committed value is itself a new edit.
    const target=writingModel ?? committedModel;
    return modelStamp().every((part,i)=>part===target[i]);
  }
  if (original) original.header=JSON.stringify(header());
  let saved=original || (data ? snapshot() : null), savedView=currentView(), pending=null;
  let dirty=false, viewDirty=false, ticket=0;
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
  // Results belong to the specific imported objects. A later receipt must not
  // borrow the failed count or undo operation of a previous batch.
  const refusals=new WeakMap();
  function discardImports(rejected,reason) {
    const excluded=new Set(items.filter(rejected));
    for (const row of excluded) {
      refusals.set(row,reason);
      if (row.img?.startsWith('blob:')) URL.revokeObjectURL(row.img);
    }
    items=items.filter(row=>!excluded.has(row));
    history=history.filter(entry=>!entry.value || !rejected(entry.value));
    render();
    if (!receipt?.rows.some(row=>excluded.has(row))) msg(reason);
  }
  async function discardStaleOffers() {
    if (!store.rejectedOffers) return false;
    const invalid=new Set(JSON.parse(await call('rejectedOffers')));
    if (!invalid.size) return false;
    const stale=row=>invalid.has(row.sourceRef);
    if (!items.some(stale) && !history.some(h=>h.value && stale(h.value))) return false;
    discardImports(stale,'原件已移动或被替换，未收取，请重新选择原件');
    for (const ref of invalid) {
      store.releaseOffer?.(ref);
      window.sjReleaseOffer?.(ref);
    }
    return true;
  }
  function rejectUpload(handle) {
    if (handle.refused) return;
    handle.refused = true;
    discardImports(row=>row.upload===handle,'已跳过无效附件，请用选文件关联原件');
  }
  function saveDeferred(body) {
    return new Promise((resolve,reject)=>{
      const id=++ticket;
      const finish=(reply,success)=>{
        if (reply!==id) return;
        store.saveFinished.disconnect(finish);
        resolve(success);
      };
      store.saveFinished.connect(finish);
      try {
        if (typeof body==='string') store.saveDeferred(id,body,revision);
        else snapshots.send(store,id,body,saved,revision);
      }
      catch (error) {store.saveFinished.disconnect(finish);reject(error);}
    });
  }
  async function saveSnapshot(body) {
    startBatch();
    // Large snapshots and original validation must not monopolize Qt's
    // event thread. Keep only one outstanding ACK across all write paths.
    const deferred=typeof body!=='string' || body.length>=128000 || items.some(row=>row.sourceRef);
    const ok=deferred ? await saveDeferred(body) : await call('save',body,revision);
    if (ok) {revision++;return true;}
    if (await discardStaleOffers()) return false;
    throw new Error('save failed');
  }
  async function finishUploads() {
    if (!items.some(row=>row.upload) && !history.some(entry=>entry.value?.upload)) return;
    const rows = [...items, ...history.map(h => h.value)].filter(Boolean);
    for (const row of rows) {
      if (!row.upload) continue;
      const handle = row.upload;
      if (!completed.has(handle)) {
        if (handle.failed && row.id != null && detachRemoved(handle)) continue;
        try {
          startBatch();
          completed.set(handle, await transfer(staged.get(handle)));
          if (completed.get(handle)) artwork?.transferred(completed.get(handle));
        } catch (error) {
          handle.failed = true;
          if (row.id != null && detachRemoved(handle)) continue;
          throw error;
        }
        staged.delete(handle);
        for (const entry of handle.detached || []) entry.value.attachment = completed.get(handle);
      }
      const copy = completed.get(handle);
      if (copy) row.attachment = copy;
      else if (!row.sourceRef) {
        rejectUpload(handle);
        continue;
      } else {
        row.copySkipped = true;
        row.sub = '仅关联 · 小副本未保存';
      }
      delete row.upload;
    }
  }

  async function saveView() {
    const view=currentView();
    if (view===savedView) return;
    startBatch();
    if (!await call('saveView',view,revision)) throw new Error('view save failed');
    savedView=view;
  }

  async function persist() {
    const startRevision=revision;
    while (dirty || viewDirty) {
      if (!dirty && saved!==null && sameModel()) {
        viewDirty=false;
        try {await saveView();}
        catch(error){viewDirty=true;throw error;}
        continue;
      }
      dirty=false;
      try {
        await finishUploads();
        // Only acknowledge the snapshot sent, never later changes made while waiting.
        if (dirty) continue;
        const body=snapshot(), view=currentView(), stamp=modelStamp();
        viewDirty=false;
        if (snapshots.equal(body,saved) && view===savedView) {
          committedModel=stamp;
          continue;
        }
        writingModel=stamp;
        try {
          if (!await saveSnapshot(body)) continue;
        } finally {
          writingModel=null;
        }
        saved=body;
        savedView=view;
        committedModel=stamp;
        artwork?.committed();
      } catch(error) {
        dirty=true;
        throw error;
      }
    }
    // A quick note owns its draft until the host has acknowledged its content.
    // A presentation problem cannot turn a committed transaction into a failure.
    if (revision!==startRevision) {
      try { window.sjAfterWorkspaceSave?.(); }
      catch (error) { reportFailure?.(error); }
    }
    if (toast.querySelector('[data-retry]')) retryReceipt();
    return true;
  }

  // Only explicit view changes are coalesced into a small sidecar write.
  let browsing=false,viewTimer=0;
  function changed() {
    dirty=true;
    return flush();
  }
  function onChange() {
    if (!browsing) return changed();
    viewDirty=true;
    clearTimeout(viewTimer);
    viewTimer=setTimeout(flush,150);
  }
  function browse(action) {
    const previous = browsing;
    browsing = true;
    try { return action(); }
    finally { browsing = previous; }
  }
  function copyReceipt(rows) {
    const files=rows.filter(row=>row.sourceRef);
    if (!files.length) return '';
    const copied=files.filter(row=>row.attachment).length;
    const missing=files.filter(row=>row.copySkipped).length;
    if (missing) {
      if (files.length===1) return ' · 仅关联原件，未保存副本';
      return ' · 已存副本 '+copied+' 份，未保存副本 '+missing+' 份';
    }
    if (!copied) return ' · 仅关联原件';
    return copied===files.length ? ' · 已另存副本' : ' · 已另存副本 '+copied+'/'+files.length;
  }
  let partial=null;
  function batchProgress(ok) {
    if (!partial) return;
    const {rows, feedback, skipped, omissions}=partial;
    const savedRows=new Set(items);
    const accepted=rows.filter(row=>savedRows.has(row));
    const status=copyReceipt(accepted)+(omissions?' · '+omissions:'');
    const visible=feedback(accepted.length,skipped,rows.length-accepted.length,ok,ok ? status : '');
    if (ok || !visible) partial=null;
  }
  function flush(force=false) {
    clearTimeout(viewTimer);
    // A programmatic editor update can reach Exit before its input notification.
    if (force===true || !sameModel()) dirty=true;
    if (!pending) {
      pending = Promise.resolve().then(persist).then(ok=>{
        batchProgress(ok);
        return ok;
      }).catch(error => {
        batchProgress(false);
        startBatch();
        store.failBatch?.();
        reportFailure?.(error);
        window.sjClearStarReceipt?.();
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
  const syncProjects = syncKeys, record = log;
  desktopStages.persist=onChange;
  syncKeys = () => { syncProjects(); onChange(); };
  log = (...args) => {
    record(...args);
    history[0].time = new Date().toLocaleDateString('zh-CN') + ' ' + history[0].time;
    changed();
  };
  render();
  const oldAppend = append;
  append = v => { oldAppend(v); changed(); msg('已添加到随手写'); };
  desktopStages.fileDetail = v => {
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
      if (!await call('locate', v.attachment)) msg('未能定位副本，请重试或检查副本');
    };
    popup.append(button);
  };
  const oldNotice = putNotice;
  // The prototype restores the whole card on undo. Persisted cards can change
  // again while the notice is pending (completion, edits, attachment commit).
  const applyPurpose = changeUse;
  const priorCards = new WeakMap();
  changeUse = (rows, ...args) => {
    priorCards.set(rows, {
      before:rows.map(row => ({...row})),
      favorite:args[0] === 2,
      keepView:args[3]===true,
      prior:args[3]===true ? null : window.sjPriorReceipt(rows)
    });
    try { applyPurpose(rows, ...args); }
    finally { priorCards.delete(rows); }
  };
  function purposeUndo(rows, {before, prior, keepView}) {
    const revert = window.sjChanges.reversal(rows, before, '撤销变更');
    return () => {
      if (!revert()) {
        queueMicrotask(() => msg('记录已变化，保留后续修改'));
        return;
      }
      if (keepView || q.value.trim() || !$('#search').hidden || !popup.hidden) render();
      else {
        selectP(rows[0].p);
        go(rows[0].todo ? 1 : 0);
        reveal(rows[0]);
      }
      if (prior?.unchanged()) putNotice(prior.rows,prior.mode,prior.undo,prior.info);
    };
  }
  const showMessage = msg;
  let noticeVersion = 0, receipt = null;
  // Share a prior step only for the exact same records and while its notice
  // is actionable. Never undo a different project's coincident import.
  window.sjPriorReceipt = rows => {
    if (!receipt) return null;
    if (receipt.info?.starOnly && receipt.view!==starView()) return null;
    const box=receipt.info?.starOnly ? $('#starReceipt') : toast;
    if (!receipt.pending && (!box || box.hidden)) return null;
    const same = receipt.rows.length === rows.length && receipt.rows.every(row => rows.includes(row));
    return same ? receipt : null;
  };
  function snapshotReceipt(rows,mode,undo,info) {
    const keys=['id','t','p','k','src','sourceRef','todo','star','done','later','memo','priority','due','pin','captureNote'];
    const values=rows.map(row=>keys.map(key=>row[key]));
    const unchanged=()=>rows.every((row,i)=>items.includes(row) &&
      keys.every((key,j)=>values[i][j]===row[key]));
    const view=info?.starOnly ? starView() : null;
    return {rows,mode,undo,info,unchanged,pending:true,view};
  }
  function starView() {
    return JSON.stringify([project,tab,origin,search.value,document.body.classList.contains('library-mode')]);
  }
  function clearReceipt() {
    window.sjClearStarReceipt?.();
    receipt=null;
    noticeVersion++;
  }
  window.sjRefreshStarReceipt=()=>{
    if (!receipt?.info?.starOnly) return;
    if (receipt.view!==starView() || !items.includes(receipt.rows[0])) clearReceipt();
  };
  msg = (...args) => {
    // An informational notice may never consume the only retry control.
    // A new reversible edit (e.g. removing a failed upload) owns its own
    // save and undo. A new write failure will restore the retry control.
    if (typeof args[1]!=='function' && toast.querySelector('[data-retry]')) {
      if (!quickActive) toast.hidden=false;
      return;
    }
    clearReceipt();
    return showMessage(...args);
  };
  const batchUndos=new WeakSet();
  function undoImport(rows,undo) {
    return () => {
      const present=rows.filter(row=>items.includes(row));
      undo();
      const remaining=new Set(items);
      for (const row of present) {
        if (!remaining.has(row)) log(row.t,'已撤销',row);
      }
    };
  }
  function retryReceipt() {
    const step=receipt;
    toast.hidden=true;
    toast.replaceChildren();
    if (step?.pending && !step.info?.advance && popup.hidden && !quickActive &&
        step.rows.every(row=>refusals.has(row)||items.includes(row))) {
      reportSaved(step);
    } else msg('已保存');
  }
  function reportSaved(step) {
    const {mode,undo,info}=step;
    const rows=step.rows.filter(row=>!refusals.has(row));
    const refused=step.rows.length-rows.length;
    if (refused && !rows.length) {
      msg(refusals.get(step.rows[0]));
      return;
    }
    if (!rows.length || !rows.every(row=>items.includes(row))) return;
    step.pending=false;
    if (info?.starOnly) {
      if (step.view!==starView() || !step.unchanged()) return;
      receipt=step;
      window.sjCompleteReceipt?.(rows,mode,undo,info,step);
      return;
    }
    oldNotice(rows,mode,undo);
    receipt=refused ? {...snapshotReceipt(rows,mode,undo,info),pending:false} : step;
    window.sjCompleteReceipt?.(rows,mode,undo,info,receipt);
    const skipped=info?.skipped || 0;
    if (refused) {
      const stale=step.rows.some(row=>refusals.get(row)?.includes('原件已移动'));
      toast.firstChild.textContent=projectName(rows[0].p)+' · 已收 '+rows.length+' 条'+purposes[mode]+
        ' · 跳过 '+refused+' 条'+(stale?'（原件失效，请重选）':'（无效附件）')+
        (skipped?' · 跳过重复 '+skipped+' 条':'');
    }
    if (!info?.correction) {
      toast.firstChild.textContent+=copyReceipt(rows);
      if (info?.omissions) toast.firstChild.textContent+=' · '+info.omissions;
    }
    if (rows.some(row=>row.copySkipped)) render();
    window.sjMedia?.receipt(rows);
  }
  function pendingNotice(step, version) {
    const box=step.info?.starOnly ? $('#starReceipt') : toast;
    const wait=document.createElement('span');
    wait.dataset.pendingSave='';
    wait.setAttribute('role','status');
    wait.textContent=step.rows.length>1 ? '正在保存 '+step.rows.length+' 项…' : '正在保存…';
    const token=setTimeout(()=>{
      if (!box || receipt!==step || noticeVersion!==version || !toast.hidden ||
          !menu.hidden || !popup.hidden || quickActive || !isOpen()) return;
      box.replaceChildren(wait);
      box.hidden=false;
    },260);
    return ()=>{
      clearTimeout(token);
      if (box && wait.parentNode===box) {
        wait.remove();
        box.hidden=true;
      }
    };
  }
  putNotice = (rows, mode, undo, info) => {
    const command = priorCards.get(rows);
    if (command) {
      undo = purposeUndo(rows,command);
      if (command.favorite && !rows[0].star) mode=rows[0].todo?1:0;
      const starOnly=command.favorite && command.keepView && rows.length===1;
      info = {...info, favorite:command.favorite, correction:true,starOnly};
    }
    if (rows.length>1 && !info?.correction && undo && !batchUndos.has(undo)) {
      undo=undoImport(rows,undo);
      batchUndos.add(undo);
    }
    const step=snapshotReceipt(rows,mode,undo,info);
    receipt=step;
    const version = ++noticeVersion;
    // A pending write must retire old undo commands, but a retry stays
    // available until the host has accepted the whole batch of changes.
    window.sjClearStarReceipt?.();
    clearTimeout(toastTimer);
    if (!toast.querySelector('[data-retry]')) {
      toast.hidden = true;
      toast.replaceChildren();
    }
    // The rest of a split batch must be remounted synchronously. Closing
    // first would release uncommitted file offers and clipboard thumbnails.
    const feedback=info?.advance?.();
    if (feedback) partial={feedback,rows,skipped:info.skipped,omissions:info.omissions};
    if (quickActive && !feedback) close();
    const finishPending = feedback ? null : pendingNotice(step,version);
    flush().then(ok => {
      finishPending?.();
      if (!step.pending) return; // A retry may already have issued this receipt.
      if (receipt===step && ok) receipt=null;
      if (feedback) return;
      // A later move or undo owns its feedback even if the import just finished saving.
      // Do not cover an editor, or allow an old undo to invalidate its card.
      if (ok && version === noticeVersion && !quickActive &&
          (popup.hidden || !popup.querySelector('#titleTask,#recordFields,#receiptRoute'))) {
        reportSaved(step);
      }
    });
  };
  const help = document.querySelector('#help');
  help.onclick = () => {
    menu.hidden = true;
    dialog('使用闪记',
      '<p><b>项目与搜索</b>　点标题切换项目。最多置顶 3 个项目。按 Ctrl+F 可搜标题和导入备注，点「搜全部项目」可跨项目查找。</p>' +
      '<p><b>快捷导入</b>　按住 ' + modName() + ' 用鼠标右键点文件图标、名称或选中的文字，选择项目和用途。也可粘贴或拖入文件。松开按键后点空白处取消。</p>' +
      '<p><b>收下剪贴板</b>　仅主动连按两次收藏键或单独长按半秒松开时读取当前内容。也可使用托盘菜单。打开按键设置可试按和更换方式。</p>' +
      '<p><b>图片预览</b>　点图片放大，按 Esc 返回。剪贴板图片可标为截图。没有原件路径且大于 1 MB 时请先另存，再关联文件。</p>' +
      '<p><b>关联文件夹</b>　点文件后打字搜索。首次使用先选择范围。↑↓ 选择、回车关联，或按提示确认新建空目录。≤1 MB 文本或图片可另存至闪记，不会往目标目录写文件。</p>' +
      '<p><b>批量核对</b>　把多份文件拖到选择器空白处。点「查看清单」可移出错项或撤销，原文件不变。</p>' +
      '<p><b>移动资料</b>　点顶部带数字的「待整理」分配项目，也可点卡片的项目名或「…」移动。主菜单可撤销最近一次移动。</p>' +
      '<p><b>待办</b>　点日期快捷项或手写截止时间，再点「保存任务」。截止时间与处理状态各自独立。</p>' +
      '<p><b>悬浮窗口</b>　点斜箭头打开资料管理。在小窗拖入内容后选去向，或点「收取」预览剪贴板。拖顶部移动，右下角调整大小。</p>      <p><b>窗口与日志</b>　点右上角「…」调节字号、背景透明度或打开日志管理。按 Esc 可逐层返回。</p>' +
      '<p><b>保存与退出</b>　大窗点减号回到小窗，小窗点减号贴边隐藏。选「退出闪记」可保存并退出。本地文件默认只关联。移除卡片不删除原件、已存副本或历史。</p>');
  };
  document.querySelector('#autohide').addEventListener('click', changed);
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
    input.oninput = () => { paper.value = input.value; changed(); };
    document.querySelector('#collectNote').onclick = () => {
      if (!input.value.trim()) return;
      popup.hidden = true;
      add(asText(input.value));
    };
    input.focus();
  };
  help.before(notes);
  return browse;
};
