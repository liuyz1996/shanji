// Record edits share a single view of text. Files and screenshots keep a
// separate task title, so their original name stays available on conversion.
window.sjChanges = (() => {
  const editable = row => row.k === 'text' && !row.sourceRef && !row.attachment;
  function textKind(text) {
    if (asText(text).k !== 'link') return 'text';
    try { return new URL(text).hostname && text.split('/')[2] ? 'link' : 'text'; }
    catch { return 'text'; }
  }
  function retireLegacyTitle(row) {
    if (!editable(row) || row.todo || !row.savedTitle) return;
    if (row.original && row.original!==row.t) row.originalText ??= row.original;
    if (row.savedTitle!==row.t && row.savedTitle!==row.originalText) {
      row.previousTaskText ??= row.savedTitle;
    }
    delete row.original;
    delete row.savedTitle;
  }
  function restoreText(row) {
    // Earlier builds left a new task title behind the old body. Only adopt
    // it if the body still exactly matches the stale, pre-conversion value.
    if (!editable(row) || row.todo || !row.savedTitle) return;
    if (row.t === row.original && row.savedTitle !== row.t) {
      row.originalText ??= row.t;
      row.t=row.savedTitle;
    }
    retireLegacyTitle(row);
  }
  const referencePurpose = asPurpose;
  asPurpose = (row, mode) => {
    if (!editable(row) || mode === 2 || !!row.todo === (mode === 1)) {
      referencePurpose(row, mode);
      return;
    }
    retireLegacyTitle(row);
    const title = row.t;
    if (row.todo && row.original && row.original !== title) row.originalText ??= row.original;
    referencePurpose(row, mode);
    // Never resurrect an older task title after the user changed the text.
    row.t = title;
    delete row.savedTitle;
    if (!row.todo) delete row.original;
  };

  // Track only the fields modified by this command. A later attachment
  // upload, unrelated edit or completion must not be reverted with it.
  function delta(before, after) {
    const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
    const changed = [...keys].filter(key => before[key] !== after[key] ||
      Object.hasOwn(before, key) !== Object.hasOwn(after, key));
    return changed.map(key => ({key, was:before[key], had:Object.hasOwn(before,key), value:after[key]}));
  }
  function reversal(rows, before, label) {
    const edits = rows.map((row,i) => delta(before[i],row));
    const ids = rows.map(row=>row.id);
    let used = false;
    return () => {
      const valid = !used && rows.every((row,i) => row.id===ids[i] && items.includes(row) &&
        edits[i].every(field => row[field.key] === field.value));
      if (!valid) return false;
      used = true;
      rows.forEach((row,i) => {
        for (const {key,had,was} of edits[i]) {
          if (had) row[key] = was;
          else delete row[key];
        }
        log(row.t, label, row);
      });
      return true;
    };
  }
  function notify(item, before, type, label) {
    const rollback=reversal([item],[before],type==='edit'?'撤销编辑':'撤销完成状态');
    const prior=window.sjPriorReceipt?.([item]);
    // A newer action may already own the status area when the old undo
    // handler finishes. Do not replace its pending receipt or retry button.
    const announce=text=>queueMicrotask(()=>{
      if (button.isConnected) msg(text);
    });
    msg(label,()=>{
      if (!rollback()) {
        announce('记录已变化，保留后续修改');
        return;
      }
      if (prior?.unchanged()) putNotice(prior.rows,prior.mode,prior.undo,prior.info);
      else {
        const suffix=type==='check' && project===-1 ? ' · '+projectName(item.p) : '';
        announce(type==='edit'?'已撤销编辑':'已恢复处理状态'+suffix);
      }
    });
    const button=document.querySelector('#toast button:not([data-retry])');
    if (!button) return;
    const undo=button.onclick;
    button.onclick=()=>{
      if (button.isConnected && !button.closest('[hidden]') && popup.hidden && !quickActive) undo();
    };
    button.dataset.act='undo-'+type;
    if (!prior?.info?.favorite || item.star!==before.star) return;
    // A favorite toggle is independent of a text or completion change.
    // Keep its action labelled, so either operation can be reversed alone.
    button.textContent=type==='edit'?'撤销编辑':'撤销勾选';
    const alternate=document.createElement('button');
    alternate.dataset.act='undo-favorite';
    alternate.textContent=item.star?'撤销收藏':'恢复收藏';
    alternate.onclick=()=>{
      const toast=document.querySelector('#toast');
      if (!toast.contains(alternate) || toast.hidden || !popup.hidden || quickActive) return;
      toast.hidden=true;
      prior.undo();
    };
    button.after(alternate);
  }
  const actOn=act;
  act=(row,action)=>{
    if (action==='star' && row && items.includes(row)) {
      const before=!!row.star;
      const result=actOn(row,action);
      if (before!==!!row.star) window.sjFavoriteAction?.(row);
      return result;
    }
    if (action!=='check' || !row?.todo || !items.includes(row)) return actOn(row,action);
    const before={...row};
    actOn(row,action);
    const label=row.done?'已完成待办':'已恢复待办';
    notify(row,before,'check',project===-1 ? label+' · '+projectName(row.p) : label);
  };
  return {editable, textKind, restoreText, retireLegacyTitle, reversal, notify};
})();
