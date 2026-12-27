// Record edits share a single view of text. Files and screenshots keep a
// separate task title, so their original name stays available on conversion.
window.sjChanges = (() => {
  const editable = row => row.k === 'text' && !row.sourceRef && !row.attachment;
  function restoreText(row) {
    // Earlier builds left a new task title behind the old body. Only adopt
    // it if the body still exactly matches the stale, pre-conversion value.
    if (!editable(row) || row.todo || !row.savedTitle || row.t !== row.original) return;
    if (row.savedTitle === row.t) return;
    row.originalText ??= row.t;
    row.t = row.savedTitle;
  }
  const referencePurpose = asPurpose;
  asPurpose = (row, mode) => {
    if (!editable(row) || mode === 2 || !!row.todo === (mode === 1)) {
      referencePurpose(row, mode);
      return;
    }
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
    return () => {
      const valid = rows.every((row,i) => items.includes(row) &&
        edits[i].every(field => row[field.key] === field.value));
      if (!valid) return false;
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
  return {editable, restoreText, reversal};
})();
