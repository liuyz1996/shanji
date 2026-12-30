// Desktop import extends the reference project's picker and its normal save path.
window.mountImporting = function (artwork, folderPicker) {
  const css = document.createElement('style');
  css.textContent = `
    .capture-note {white-space:pre-wrap;overflow-wrap:anywhere;
      margin:6px 0;background:#eef2f8;border-radius:9px;padding:7px 9px;
      font-size:12px;max-height:84px;overflow:auto}
    #popup .folder-copy {display:flex;align-items:center;gap:6px;font-size:var(--ui-meta);padding:6px 0}
    #popup .folder-copy input {width:16px;height:16px;accent-color:var(--jade)}
    #projectForm label {display:grid;gap:4px}
    #projectForm select {padding:7px;border:1px solid #dce3ee;border-radius:8px;background:white}
    #drop .lead .incoming-count {flex:none;color:#315e9a;font-size:12px}
    #folderWarning {position:absolute;top:12px;left:50%;transform:translateX(-50%);
      padding:7px 12px;border-radius:12px;background:#263344;color:white;font-size:12px;
      white-space:normal;max-width:95%;width:max-content;overflow-wrap:anywhere;pointer-events:none;z-index:20}
    #drop #folderWarning, #popup #folderWarning {position:static;transform:none;color:#82420d;
      width:auto;max-width:none;background:#fff2da;font-size:var(--ui-meta);line-height:1.35;padding:5px 9px;
      flex:none;border-radius:8px}
  `;
  document.head.append(css);

  function notePreview(text, pending = false) {
    const note = document.createElement('p');
    note.className = 'capture-note';
    note.textContent = (pending ? '文件备注（待追加文件） · ' : '导入备注 · ') + text;
    return note;
  }

  const isFile = value => value.k === 'file' || value.k === 'img';
  const explicitText = new WeakSet();
  // A caption belongs to the batch, even between removing the last file
  // and appending its replacement. Standalone text must not inherit it.
  const draftCaptions = new WeakMap();
  const draftOrigins = new WeakMap();
  const noteOf = values => draftCaptions.get(values) || values.find(value => value.captureNote)?.captureNote;

  // A narrowed selection is a draft, not a commit. Retain the actual rows
  // (including pending file offers) until the picker is cancelled or filed.
  const parked = new WeakMap();
  function prepareOptions(values) {
    const owner = label => label.split(/[/\\›>＞]/)[0].trim();
    const pins = [...pinnedIds,...usedIds].filter(id=>projects[id]).map(id=>owner(projects[id]));
    const defaults = [...new Set([...pins,...projects.map(owner)])].filter(Boolean);
    function clientHints(query) {
      if (!query) return defaults.slice(0,3);
      const {ids}=window.sjSuggestions.projectMatches(query,false);
      return [...new Set(ids.map(id=>owner(projects[id])))].filter(Boolean).slice(0,3);
    }
    function plan(subset,who) {
      if (!subset.length || subset.length===values.length || drop.hidden) return values;
      const previous = parked.get(values);
      const chosen=new Set(subset);
      const rest = values.filter(value=>!chosen.has(value));
      const pending = [...rest, ...(previous?.rest || [])];
      const order = [...new Set([...(previous?.order || []),...values])];
      parked.set(subset,{rest:pending,order,who});
      return subset;
    }
    function selectGroup(subset) {
      queued=plan(subset,'已选');
      selected=queued[0];
      folderPicker?.selectionChanged();
      const lead=drop.querySelector('.lead b');
      if (lead && !parked.has(values)) {
        lead.textContent=queued===values?'选择项目和用途':'仅收取已勾选的 '+subset.length+' 条';
      }
    }
    function take(subset,who) {
      if (plan(subset,who)===values) return;
      stage(subset);
      const review=drop.querySelector('.sj-review');
      if (review) review.open=false;
    }
    return {clientHints,selectGroup,take};
  }
  function returnButton(values,lead) {
    const group = parked.get(values);
    if (!group) return;
    const undo=document.createElement('button');
    undo.type='button';
    undo.id='batchBack';
    undo.textContent='返回整批';
    undo.title=group.who+' · 暂留 '+group.rest.length+' 条';
    undo.onclick=()=>{
      const retained=new Set([...values,...group.rest]);
      const all=[...new Set([...group.order,...values])].filter(v=>retained.has(v));
      stage(all);
      const review=drop.querySelector('.sj-review');
      if (review) review.open=true;
    };
    lead.querySelector('.cancel')?.before(undo);
    const title=lead.querySelector('b');
    title.textContent=group.who+' · '+values.length+' 条，暂留 '+group.rest.length+' 条';
    title.title=values.map(v=>v.t).join('、').slice(0,256);
  }
  window.sjNextCustomer = values => {
    const group=parked.get(values);
    if (!group?.rest.length) return null;
    return () => {
      parked.delete(values);
      folderPicker?.startNextBatch(group.rest);
      stage(group.rest,'',0);
      const status=document.createElement('div');
      status.id='batchProgress';
      status.setAttribute('role','status');
      status.textContent='正在保存 · 还有 '+group.rest.length+' 条待收取';
      drop.querySelector('.lead').after(status);
      const remaining=group.rest.length;
      return (added,skipped,invalid=0,ok=true,storage='')=>{
        if (!status.isConnected || drop.hidden) return false;
        if (!ok) {
          const retry=document.createElement('button');
          retry.type='button';
          retry.dataset.act='retry-batch';
          retry.textContent='重试保存';
          retry.onclick=()=>window.flushWorkspace();
          status.replaceChildren('上一组尚未保存　',retry);
          return true;
        }
        const extra=(skipped?'，跳过重复 '+skipped+' 条':'')+(invalid?'，无效 '+invalid+' 条':'');
        status.textContent='已收 '+added+' 条'+extra+storage+' · 还有 '+remaining+' 条待收取';
        return true;
      };
    };
  };

  function stage(values, savedQuery, savedMode) {
    const purpose = savedMode ?? (drop.hidden ? 0 : window.sjPicker.mode());
    const query = savedQuery ?? (!drop.hidden && drop.querySelector('.fsearch input')?.value);
    const folderField = !drop.hidden && drop.querySelector('#folderSearch');
    const expanded = !drop.hidden && drop.querySelector('.sj-review')?.open;
    zones(values[0]);
    window.sjPicker.setMode(purpose);
    if (values.length > 1 || isFile(values[0]) || explicitText.has(values[0]) || parked.has(values)) queued = values;
    const lead = drop.querySelector('.lead');
    if (values.length === 1 && isFile(values[0])) {
      lead.querySelector(':scope > .sj-mark, :scope > svg')?.replaceWith(artwork.mark(values[0]));
    }
    function updateSelection() {
      selected = values[0];
      folderPicker?.selectionChanged();
      drop.querySelector('.capture-note')?.remove();
      const caption = noteOf(values);
      if (caption) {
        lead.after(notePreview(caption, !values.some(isFile)));
      }
      const title = lead.querySelector('b');
      title.textContent = values.length > 1 ? '选择项目和用途' : selected.t;
      title.title = title.textContent;
    }
    if (values.length > 1) {
      const review = window.createBatchReview(values, artwork, updateSelection, prepareOptions(values));
      review.open = Boolean(expanded);
      lead.after(review);
    }
    updateSelection();
    if (values.length === 1) window.sjMedia.header(lead, values[0]);
    returnButton(values,lead);
    showOmissions(values,lead);
    if (folderField) folderPicker.openFolders(folderField.value, folderPicker.previous());
    if (query) {
      const input = drop.querySelector('.fsearch input');
      input.value = query;
      input.dispatchEvent(new Event('input'));
    }
  }

  // Both Enter and the confirmation button submit the explicitly named project.
  // In a detail sheet, a proposed route stays in the editor until Save.
  // A cancelled edit must leave neither an item change nor an empty project.
  function draftProject(root, title) {
    if (!root.proposeProject) return false;
    const plan=window.sjSuggestions.projectPlan(title);
    if (plan.id>=0 || !plan.additions?.length) return false;
    root.proposeProject(plan.label);
    return true;
  }

  function projectForm(root, initialName, initialMode, back, submit) {
    const form = document.createElement('form');
    form.id = 'projectForm';
    form.innerHTML = '<label>项目名称<input id="projectName" placeholder="项目名称，或客户 / 项目 / 子项目" ' +
      'maxlength="180" autocomplete="off" required></label>' +
      '<small class="sj-project-plan" role="status" hidden></small>' +
      (initialMode == null ? '' : '<label>收为<select id="projectPurpose">' +
        purposes.map((name, i) => '<option value="' + i + '">' + name + '</option>').join('') +
        '</select></label>') +
      '<div class="row"><button type="button" id="backPick">返回选项目</button>' +
      '<button type="submit" id="okProject"></button></div>';
    root.append(form);
    const name = form.querySelector('#projectName');
    const mode = form.querySelector('select');
    const ok = form.querySelector('#okProject');
    const preview = form.querySelector('.sj-project-plan');
    name.value = initialName;
    if (mode) mode.value = String(initialMode);
    function update() {
      const plan = window.sjSuggestions.projectPlan(name.value);
      const found = plan.id >= 0;
      ok.disabled = !!plan.error;
      preview.textContent = plan.error || plan.preview;
      preview.hidden = !preview.textContent;
      ok.textContent = mode ? (found ? '加入已有项目' : '创建并' + ['收下资料','加入待办','加入收藏'][mode.value]) :
        (found ? '选择已有项目' : root.proposeProject ? '随记录保存' : '创建项目');
    }
    form.oninput = update;
    form.onchange = update;
    form.querySelector('#backPick').onclick = back;
    form.onsubmit = event => {
      event.preventDefault();
      const title = name.value.trim();
      if (!title) { name.focus(); return; }
      if (draftProject(root,title)) return;
      const p = window.sjSuggestions.ensureProject(title);
      if (p < 0) { update(); name.focus(); return; }
      submit(p, mode ? Number(mode.value) : 0);
    };
    name.onkeydown = event => {
      if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
      event.preventDefault();
      if (!event.repeat && !ok.disabled) form.requestSubmit();
    };
    update();
    name.focus();
    return form;
  }

  const projectDrafts = new WeakMap();
  newWithFiles = (values, mode, initialName = '') => {
    if (!values.length) return;
    open();
    dialog('新建项目', '');
    const preview = document.createElement('div');
    popup.append(preview);
    function updateCaption() {
      preview.querySelector('.capture-note')?.remove();
      folderPicker?.copyChoice(values,preview);
      showOmissions(values,preview);
      const caption = noteOf(values);
      if (caption) {
        preview.append(notePreview(caption, !values.some(isFile)));
      }
    }
    function showDraft() {
      preview.replaceChildren();
      if (values.length > 1) {
        preview.append(window.createBatchReview(values, artwork, updateCaption));
      } else {
        const title = document.createElement('div');
        title.className = 'srcbox';
        title.textContent = values[0].t;
        if (window.sjMedia.isImage(values[0])) title.prepend(window.sjMedia.thumbnail(values[0]));
        else if (isFile(values[0])) title.prepend(artwork.mark(values[0]));
        preview.append(title);
      }
      updateCaption();
    }
    showDraft();
    const form = projectForm(popup, initialName, mode, () => {
      popup.hidden = true;
      stage(values, initialName, Number(form.querySelector('select').value));
    }, (p, m) => {
      popup.hidden = true;
      putMany(values, m, p);
    });
    projectDrafts.set(form, rows => {
      values = mergeDraft(rows, values);
      showDraft();
    });
  };

  const originalChooser = renderChooser;
  function requestMaterial() {
    const field = drop.querySelector('.lead input');
    if (!field) return;
    const hint = drop.querySelector('#importHint') || document.createElement('div');
    hint.id = 'importHint';
    hint.setAttribute('role', 'status');
    hint.textContent = '先输入内容或拖入文件，也可以先新建项目';
    field.closest('.lead').after(hint);
    field.focus();
  }

  function emptyProject(title, input) {
    if (!popup.hidden) return;
    dialog('新建项目', '');
    projectForm(popup, title, null, () => {
      popup.hidden = true;
      input.focus();
    }, p => {
      popup.hidden = true;
      if (quickActive) close();
      else stop();
      selectP(p);
      msg('已选择项目 · ' + projectName(p));
    });
  }
  renderChooser = (root, importing, choose, allowAll = true, current = project) => {
    const select = (p, mode) => {
      if (importing && !selected && !queued?.length) {
        requestMaterial();
        return;
      }
      if (importing && !window.sjBatchLabels.confirm(queued)) return;
      choose(p, mode);
    };
    // A previous file picker may still hide the project finder. Make it
    // visible before the reference renderer calls input.focus().
    if (importing) {
      drop.classList.remove('folder-mode');
      window.sjPicker.render(root, select, create, createTyped);
      folderPicker?.setup();
    } else {
      originalChooser(root, false, select, allowAll, current);
    }
    const finder = root.querySelector('.finder');
    const input = finder.querySelector('.fsearch input');
    function create(mode) {
      const title = input.value.trim();
      if (importing) {
        const values = queued || (selected ? [selected] : []);
        // Both New buttons can submit the entire list outside the Enter path.
        if (!window.sjBatchLabels.confirm(values)) return;
        if (!values.length) {
          emptyProject(title, input);
          return;
        }
        stop();
        newWithFiles(values, mode, title);
      } else {
        finder.hidden = true;
        projectForm(root, title, null, () => {
          root.querySelector('#projectForm').remove();
          finder.hidden = false;
          input.focus();
        }, choose);
      }
    }
    function createTyped(mode) {
      if (importing && !window.sjBatchLabels.confirm(queued)) return;
      const title = input.value.trim();
      // The import path needs content before creating virtual levels directly.
      // The desktop chooser can create a project without importing an item.
      if (!title || (importing && !selected && !queued?.length)) {
        create(mode);
        return;
      }
      if (draftProject(root,title)) return;
      const id = window.sjSuggestions.ensureProject(title);
      if (id < 0) { input.setAttribute('aria-invalid', 'true'); return; }
      select(id, mode);
    }
    if (importing) return;
    window.guardProjectChoice(finder,select,createTyped);
    window.sjFolderStars.attachChooser(root,allowAll);
  };

  // Dragging over a modal must not open another picker behind it.
  for (const type of ['dragenter', 'dragover']) {
    document.addEventListener(type, event => {
      if (drag) return;
      if (popup.hidden && (!drop.hidden || !window.sjLibraryHover?.(type, event.clientX, event.clientY))) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, true);
  }
  // The prototype ends a card drag on every dragend, including native text edits.
  document.addEventListener('dragend', event => {
    if (!drag && event.target.closest('textarea,input')) event.stopImmediatePropagation();
  }, true);
  // Browsers may expose only the number of dragged files before the drop.
  document.addEventListener('dragover', event => {
    if (drop.hidden || !drop.contains(event.target) || !popup.hidden) return;
    const count = Array.from(event.dataTransfer.items).filter(item => item.kind === 'file').length;
    if (!count) return;
    const lead = drop.querySelector('.lead');
    let badge = lead.querySelector('.incoming-count');
    if (!badge) {
      badge = document.createElement('span');
      badge.className = 'incoming-count';
      lead.querySelector('.sp').before(badge);
    }
    const title = (count + (queued?.filter(isFile).length || 0)) + ' 个文件';
    if (badge.textContent !== title) badge.textContent = title;
  });
  drop.addEventListener('dragleave', event => {
    if (!drop.contains(event.relatedTarget)) drop.querySelector('.incoming-count')?.remove();
  });

  function dismissEmptyPicker() {
    if (!quickActive && !selected && !drag && !drop.hidden) stop();
  }
  document.addEventListener('dragleave', event => {
    // Qt reports the last in-window coordinates when dragging leaves its clipped view.
    if (event.relatedTarget || drag) return;
    if (drop.hidden) {
      window.sjLibraryHover?.('dragleave', event.clientX, event.clientY);
      return;
    }
    event.stopImmediatePropagation();
    drop.querySelector('.incoming-count')?.remove();
    drop.querySelectorAll('.over').forEach(node => node.classList.remove('over'));
    dismissEmptyPicker();
  }, true);

  let warningTimer;
  function warnFolders(message, after) {
    document.getElementById('folderWarning')?.remove();
    clearTimeout(warningTimer);
    if (!message) return;
    const notice = document.createElement('div');
    notice.id = 'folderWarning';
    notice.setAttribute('role', 'status');
    notice.textContent = message;
    if (after) {
      after.after(notice);
    } else {
      (popup.hidden ? shelf : popup).append(notice);
      warningTimer=setTimeout(()=>notice.remove(),5200);
    }
  }
  function showOmissions(values, after) {
    warnFolders(window.sjFileBatch.summary(values),after);
  }

  function incoming(transfer) {
    if (!transfer) return [];
    if (transfer.files.length) {
      // Chromium presents directories as zero-byte files. Actual empty files are valid.
      const entries = Array.from(transfer.items).filter(item => item.kind === 'file');
      const files = Array.from(transfer.files).filter((file, i) =>
        !entries[i]?.webkitGetAsEntry?.()?.isDirectory);
      const skipped = transfer.files.length - files.length;
      const rows=files.length ? readDrop({files}) : [];
      if (skipped) {
        const message=window.sjFileBatch.mark(rows,{skipped,omissions:{folders:skipped}});
        if (!rows.length) warnFolders(message);
      }
      return rows;
    }
    const rows = readDrop(transfer).filter(value => value.t.trim());
    for (const row of rows) explicitText.add(row);
    return rows;
  }

  function captionCandidate(draft,rows) {
    return draft.length === 1 && isFile(rows[0]) && quickActive &&
      !isFile(draft[0]) && !explicitText.has(draft[0]);
  }
  function mergeDraft(rows, draft = queued || (selected ? [selected] : [])) {
    const first = draft[0];
    // Once separate messages enter a review list, removing their neighbours
    // must not turn the last one into a caption on an unrelated file.
    const split = parked.has(draft) || draft.some(window.sjBatchLabels.tagged);
    const caption = !split && captionCandidate(draft,rows);
    const capture = caption ? first.t : split ? '' : noteOf(draft);
    const originLabel = caption ? first.origin : draftOrigins.get(draft);
    const combined = [...(caption ? draft.slice(1) : draft), ...rows];
    if (combined.length > 1) {
      for (const value of combined) if (!isFile(value)) explicitText.add(value);
    }
    if (parked.has(draft)) parked.set(combined,parked.get(draft));
    if (capture) {
      draftCaptions.set(combined, capture);
      if (originLabel) draftOrigins.set(combined, originLabel);
      for (const file of rows.filter(isFile)) {
        file.captureNote = capture;
        if (originLabel) {
          file.origin = originLabel;
          file.src = originLabel;
        }
      }
    }
    return combined;
  }

  const activeDraft = () => !popup.hidden && projectDrafts.get(popup.querySelector('#projectForm'));
  function deliverImage(file, start) {
    const [image] = readDrop({files:[file]});
    if (!image || image.k !== 'img') return;
    image.src = '剪贴板图片';
    image.origin = '图片';
    image.fromClipboard = true;
    window.sjMedia.labelTask(image);
    const append = activeDraft();
    if (append) { append([image]); return; }
    const already = !drop.hidden && (quickActive || selected || queued);
    const batch = already ? mergeDraft([image]) : [image];
    if (!already && start) start(image);
    stage(batch);
  }

  const originalPaste = document.onpaste;
  document.onpaste = event => {
    const append = activeDraft();
    const files = event.clipboardData?.files;
    if (popup.hidden && files?.length === 1 && /^image\//i.test(files[0].type)) {
      event.preventDefault();
      deliverImage(files[0]);
      return;
    }
    if (!append && (!popup.hidden || drop.hidden)) return originalPaste(event);
    if (!event.clipboardData?.files.length && event.target.closest('textarea,input')) return;
    event.preventDefault();
    const rows = incoming(event.clipboardData);
    if (!rows.length) return;
    if (append) append(rows);
    else stage(mergeDraft(rows));
  };

  function dropOnDialog(event) {
    event.preventDefault();
    const append = activeDraft();
    if (!append || !popup.contains(event.target)) {
      return;
    }
    const rows = incoming(event.dataTransfer);
    if (rows.length) {
      append(rows);
    }
  }

  // A direct drop is not a declaration that all the existing customer
  // labels belong together. Show the group choices before any assignment.
  function reviewLabelledDrop(values) {
    if (!values.some(window.sjBatchLabels.tagged)) return false;
    // A narrowed batch can grow again when another selection arrives.
    if (parked.has(values) && !window.sjBatchLabels.mixed(values)) return false;
    stage(values);
    const review=drop.querySelector('.sj-review');
    if (review) review.open=true;
    const status=document.createElement('small');
    status.className='clipboard-tip';
    status.setAttribute('role','status');
    status.textContent='已保留客户标签，请核对清单后选择要收取的一组';
    drop.querySelector('.lead')?.after(status);
    return true;
  }

  function dropOnPicker(event) {
    event.preventDefault();
    drop.querySelector('.incoming-count')?.remove();
    if (!(atShelf(event) || shelf.contains(event.target)) || event.target.closest('.cancel')) {
      dismissEmptyPicker();
      return;
    }
    const rows = incoming(event.dataTransfer);
    if (!rows.length) {
      dismissEmptyPicker();
      return;
    }
    const batch = mergeDraft(rows);
    const target = event.target.closest('button') ||
      document.elementFromPoint(event.clientX, event.clientY)?.closest('button');
    if (target && drop.contains(target)) {
      if (reviewLabelledDrop(batch)) return;
      const {to, cmd} = target.dataset;
      const mode = window.sjPicker.mode();
      if (to != null || cmd === 'none') {
        stop();
        putMany(batch, mode, to == null ? -2 : Number(to));
        return;
      }
      if (cmd === 'new' || cmd === 'create') {
        const title = drop.querySelector('.fsearch input').value.trim();
        stop();
        newWithFiles(batch, mode, title);
        return;
      }
    }
    stage(batch);
  }

  const originalDrop = document.ondrop;
  document.ondrop = event => {
    if (drag) {
      return originalDrop(event);
    }
    if (!event.dataTransfer?.files.length && event.target.closest('textarea,input')) {
      return;
    }
    if (!popup.hidden) {
      return dropOnDialog(event);
    }
    if (!drop.hidden) return dropOnPicker(event);
    if (!shelf.contains(event.target)) return originalDrop(event);
    event.preventDefault();
    const values = incoming(event.dataTransfer);
    if (!values.length || window.sjLibraryDrop?.(values, event.target)) return;
    window.sjDesktop.importText('');
    stage(values);
  };

  desktopStages.sourceDetail = value => {
    if (value.k === 'file' || (value.k === 'img' && (value.todo || !value.img))) {
      popup.querySelector('.row strong')?.prepend(artwork.mark(value));
    }
    window.sjMedia.detailImage(value);
    if (value.captureNote) popup.append(notePreview(value.captureNote));
    if (value.sourceRef) folderPicker?.sourceDetail(value);
    if (isFile(value) && !value.todo) {
      window.addAttachmentActions(value);
    }
  };

  // A second shortcut belongs to the open draft. Recreating the picker here
  // would discard staged files, their captions and the project form.
  function nativeRows(packet) {
    return packet.files.map(file => window.sjBatchLabels.location({
      k:'file', t:file.name, sourceRef:file.ref, canCopy:file.canCopy,
      sub:'关联原件 · ' + fileSizeLabel(file.size)
    },file.parentLabel));
  }

  function deliver(packet, start) {
    const rows = nativeRows(packet);
    const note=window.sjFileBatch.mark(rows,packet);
    if (note) warnFolders(note);
    if (!rows.length) {
      dismissEmptyPicker();
      return;
    }
    const append = activeDraft();
    if (append) {
      append(rows);
      return;
    }
    const pointed = Number.isFinite(packet.x);
    if (!popup.hidden && pointed) {
      msg('请先保存或关闭当前编辑');
      return;
    }
    const target = pointed ? document.elementFromPoint(packet.x, packet.y) : null;
    if (pointed && (!target || !shelf.contains(target) || target.closest('.cancel'))) {
      dismissEmptyPicker();
      return;
    }
    routeNative(rows, target, pointed, start);
  }

  function dropOnDestination(batch,destination) {
    if (reviewLabelledDrop(batch)) return;
    const {to,cmd}=destination.dataset;
    const mode=window.sjPicker.mode();
    const query=drop.querySelector('.fsearch input')?.value.trim();
    stop();
    if (cmd==='new' || cmd==='create') newWithFiles(batch,mode,query);
    else putMany(batch,mode,to==null ? -2 : Number(to));
  }
  function routeNative(rows, target, pointed, start) {
    const destination = target?.closest('[data-to],[data-cmd=none],[data-cmd=new],[data-cmd=create]');
    const folders = !drop.hidden && drop.querySelector('#folderSearch');
    const already = !drop.hidden && (quickActive || selected || queued);
    const batch = already ? mergeDraft(rows) : rows;
    if (!already && pointed && window.sjLibraryDrop?.(rows, target)) return;
    if (!already) start(batch[0]);
    if (destination && drop.contains(destination) && !folders) {
      dropOnDestination(batch,destination);
      return;
    }
    stage(batch);
    if (!folders && (!already || (quickActive && !pointed))) {
      folderPicker?.openFolders();
    }
  }

  function fileHover(type, x, y) {
    if (window.sjLibraryHover?.(type, x, y)) return;
    if (type === 'dragleave') {
      dismissEmptyPicker();
      drop.querySelectorAll('.over').forEach(node => node.classList.remove('over'));
      return;
    }
    if (!popup.hidden) return;
    const node = document.elementFromPoint(x, y);
    if (drop.hidden) return;
    drop.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('over', b.contains(node)));
    const grid = drop.querySelector('.dgrid');
    if (grid && !drop.classList.contains('folder-mode')) {
      const box = grid.getBoundingClientRect();
      if (y > box.bottom - 22 && y < box.bottom) grid.scrollTop += 12;
      if (y < box.top + 22 && y > box.top) grid.scrollTop -= 12;
    }
  }

  function appendSelection(text) {
    const append = activeDraft();
    if (!append && (drop.hidden || drag || (!selected && !quickActive))) return false;
    if (text.trim()) {
      const value = asText(text);
      if (append || selected) explicitText.add(value);
      if (append) append([value]);
      else stage(mergeDraft([value]));
    }
    return true;
  }
  // Source is a deliberate label, never inferred from a window title.
  const filter = document.querySelector('#origin');
  if (!filter.querySelector('[value="文档"]')) filter.add(new Option('文档','文档'));
  function tagSource(field) {
    const from = document.createElement('select');
    from.id = 'captureSource';
    from.title = '标记这条资料的来源';
    from.setAttribute('aria-label','资料来源');
    const auto = selected?.k === 'link' ? '网页' : '手动';
    for (const name of ['手动','微信','邮件','网页','文档']) from.add(new Option(name, name));
    from.value = auto;
    const mark = () => {
      if (!selected || isFile(selected)) return;
      selected.src = from.value;
      selected.origin = from.value;
    };
    from.onchange = mark;
    drop.querySelector('.lead .sp').before(from);
    if (field) {
      from.hidden = true;
      field.addEventListener('input', () => {
        from.hidden = !selected;
        if (!from.dataset.touched) from.value = selected?.k === 'link' ? '网页' : '手动';
        if (from.dataset.touched) mark();
      });
    }
    from.addEventListener('change', () => { from.dataset.touched = '1'; });
  }
  if (!filter.querySelector('[value="图片"]')) filter.add(new Option('图片','图片'));
  return {appendSelection, deliver, fileHover, tagSource, deliverImage};
};
