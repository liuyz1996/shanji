"""Bind the legacy template to the light edition's editor and history handlers."""


def install(once, block):
    # Source text may differ from the saved text. Never substitute the two.
    block('  const title=v.original||v.name;', '  return `<div class="preview-text',
          '  const text=editorText(v.name);')
    once('    <p>${text}</p></div>`;',
         '    <p>${text}</p>${sourceDisclosure(v)}</div>`;')
    once("const caption=task||v.image||v.type==='file'?",
         "const caption=v.image||v.type==='file'?")

    # Preserve the existing form, field IDs and route picker. The task fields
    # stay mounted across changes of purpose, even when temporarily hidden.
    once("caret:$('#edit-title')||$('.route',box)", "caret:$('#edit-title:not([disabled])')||$('.route',box)")
    once('<form data-editor="${r.id}" id="editor">',
         '<form data-editor="${r.id}" data-mode="${r.mode}" id="editor">')
    block("    ${r.type==='text'||task?`<textarea", '    <button type="button" class="route"',
          '    ${editableTitle(r)}${sourceDisclosure(r)}')
    once("    ${task?`<div class=\"field-pair\">",
         '    <div class="task-fields" ${task?"":"hidden"}><div class="field-pair">')
    once('    ${task&&original!==r.name&&r.type===\'text\'?`<blockquote>${escapeHTML(original)}</blockquote>`:\'\'}',
         '    <div class="edit-purpose" hidden></div><small class="mode-status" role="status" hidden></small>')
    once(">${t}</button>`).join('')}</div>`:''}", ">${t}</button>`).join('')}</div></div>")
    block("  const v=getItem(f.dataset.editor);", "// All event handling is scoped",
          '  commitEditor(f);\n}\n;')
    block('function changePurpose(v,how){', 'function chosenDate(i){',
          'function changePurpose(v,how){applyExistingPurpose(v,how)}')

    # Only live record references may open an editor. Manual notes and events
    # whose source has changed or disappeared open their own read-only text.
    block('  if(history)return `<div class="timeline">', '  if(todo)return `<div class="task-groups">',
          '  if(history)return historyView(rows);')
    once("    case 'logs':", """    case 'history-note':{
      const log=state.logs[id];
      if(!log){closeSheet();return}
      title=log.id<0?'手动记录':'历史快照';
      body=historySnapshot(log);
      break;
    }
    case 'logs':""")
