// Limit draft protection to the record and task editors. The popup is also
// used for the project chooser, import preview, log browser, and settings.
window.mountEditGuard = function () {
  const editors = new WeakMap();
  const make = (tag, text = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  const editor = () => !quickActive && !popup.hidden &&
    editors.get(popup.querySelector('#edit,#titleTask'));
  const dirty = state => state.fields.some(([field, value]) => field.value !== value);

  function displayOriginal(item) {
    if (item.k !== 'text' && item.k !== 'link') return;
    // An earlier desktop build put a text task's source in .srcbox > p.
    // Do not show that old text above the current description, or show it
    // twice. File titles and their original paths belong to the file editor.
    const legacy = item.todo ? item.original : null;
    if (legacy) popup.querySelector('.srcbox > p')?.remove();
    const original = item.originalText ?? legacy;
    const sources = [['查看原文',original],['查看旧版待办标题',item.previousTaskText]];
    for (const [label, text] of sources) {
      if (typeof text !== 'string' || text === item.t) continue;
      const disclosure = make('details');
      disclosure.className = 'edit-origin';
      disclosure.append(make('summary',label), make('div',text));
      popup.append(disclosure);
    }
  }

  function attachNote(item) {
    const note = make('textarea');
    note.id = 'memo';
    note.rows = 2;
    note.placeholder = '添加备注（可选）';
    note.setAttribute('aria-label','待办备注');
    note.value = item.memo || '';
    popup.querySelector('#saveT').closest('.row').before(note);
    return note;
  }

  function restore(state) {
    const pending = state.pending;
    if (!pending || editor() !== state) return;
    pending.root.remove();
    state.pending = null;
    const target = pending.field.isConnected ? pending.field : state.title;
    target.focus({preventScroll:true});
    if (pending.selection && target.setSelectionRange) {
      target.setSelectionRange(...pending.selection);
      target.scrollTop = pending.fieldScroll;
    }
    popup.scrollTop = pending.scroll;
  }

  function ask(state, action, proceed) {
    if (state.pending || editor() !== state) return;
    const remove = action === 'remove';
    const write = action === 'write';
    const question = remove ? '放弃修改并移除记录？' : '有尚未保存的修改';
    const root = make('section');
    root.id = 'draftGuard';
    root.setAttribute('role', 'alertdialog');
    root.setAttribute('aria-labelledby', 'draftQuestion');
    root.setAttribute('aria-modal', 'true');
    const heading = make('h2', question);
    heading.id = 'draftQuestion';
    const actions = make('div');
    function option(type, text, handler) {
      const button = make('button', text);
      button.type = 'button';
      button.dataset.act = 'draft-' + type;
      button.onclick = () => {
        if (state.pending?.root !== root || editor() !== state) return;
        restore(state);
        handler?.();
      };
      actions.append(button);
      return button;
    }
    const resume = option('continue', '继续编辑');
    if (!remove) {
      option('save', write ? '保存并放入' : '保存', () => {
        state.save.click();
        if (write && popup.hidden) proceed();
      });
    }
    option('discard', remove ? '放弃并移除' : write ? '放弃并放入原文' : '放弃修改', proceed);
    root.append(heading, actions);
    const field = state.focus;
    const selection = field.selectionStart == null ? null :
      [field.selectionStart, field.selectionEnd, field.selectionDirection];
    state.pending = {root, scroll:popup.scrollTop, field, selection, fieldScroll:field.scrollTop};
    // Keep the actual controls and listeners mounted, including the hidden
    // project id. The import and log views can suspend these exact DOM nodes.
    popup.append(root);
    popup.scrollTop = 0;
    resume.focus({preventScroll:true});
  }

  function protect(state, selector, action) {
    const control = popup.querySelector(selector);
    if (!control) return;
    const previous = control.onclick;
    control.onclick = event => {
      if (editor() !== state) return;
      if (state.pending) { restore(state); return; }
      const chooser = popup.querySelector('#taskChooser');
      if (chooser) { chooser.remove(); return; }
      const proceed = () => {
        if (action === 'remove' && !items.includes(state.item)) return;
        previous.call(control, event);
      };
      if (dirty(state)) ask(state, action, proceed);
      else proceed();
    };
  }

  function attach(item, task, fresh) {
    if (fresh) window.sjEditor.bindRoute(popup.querySelector('#ep'), popup.querySelector('#epPick'));
    const form = fresh ? null : window.sjEditor.mount(item,task);
    const title = form?.title || popup.querySelector('#titleTask');
    if (!title || editors.has(title)) return;
    const save = form?.save || popup.querySelector('#saveT');
    const memo = form?.memo || attachNote(item);
    const fields = [...popup.querySelectorAll('#titleTask,#edit,#memo,#ep,#ew,#ed,#ei,#recordMode,#recordFavorite')];
    const state = {title, item, save, focus:title, fields:fields.map(field => [field, field.value])};
    editors.set(title, state);
    if (!fresh) displayOriginal(item);
    protect(state, '#dismiss', 'close');
    protect(state, task ? '#delT' : '#remove', 'remove');
    if (!task) protect(state, '#write', 'write');

    const submit = save.onclick;
    save.onclick = event => {
      if (editor() !== state || state.pending || popup.querySelector('#taskChooser')) return;
      const name = title.value.trim();
      if (!name) {
        title.setAttribute('aria-invalid', 'true');
        title.setAttribute('aria-description', task ? '请输入任务标题' : '请输入内容');
        title.focus();
        return;
      }
      if ((!fresh && !items.includes(item)) || !window.sjEditor.commitRoute()) return;
      if (fresh && memo.value) item.memo = memo.value;
      submit.call(save, event);
    };
    title.addEventListener('input', () => {
      title.removeAttribute('aria-invalid');
      title.removeAttribute('aria-description');
    });
  }

  window.sjDirtyEditor = () => { const state=editor(); return state && dirty(state); };
  const openTask = editTask, openRecord = detail;
  editTask = (item, fresh = false) => {
    openTask(item, fresh);
    attach(item, true, fresh);
  };
  detail = item => {
    openRecord(item);
    if (!item.todo && items.includes(item)) attach(item, false, false);
  };
  popup.addEventListener('focusin', event => {
    const state = editor();
    if (state && event.target.matches('#titleTask,#edit,#ed,#ei,#ew,#epPick,#memo,[data-date]')) {
      state.focus = event.target;
    }
  });
  // The archived page binds Alt+C to close(). Never let it dismiss a
  // desktop editor, a pending confirmation, or the task's nested picker.
  window.addEventListener('keydown', event => {
    if (event.altKey && event.code==='KeyC' && !popup.hidden) {
      event.preventDefault();
      event.stopImmediatePropagation();
      const state=editor();
      if (state && !state.pending && dirty(state) && menu.hidden &&
          !event.repeat && !event.isComposing && !popup.querySelector('#taskChooser,.sj-zoom')) {
        popup.querySelector('#dismiss').click();
      }
    }
  }, true);
  window.addEventListener('keydown', event => {
    const state = editor();
    if (!state || !menu.hidden || popup.querySelector('#taskChooser,.sj-zoom')) return;
    if (event.isComposing || event.keyCode === 229) {
      if (event.key === 'Escape') event.stopPropagation();
      return;
    }
    if (event.key === 'Tab' && state.pending) {
      event.preventDefault();
      const buttons = [...state.pending.root.querySelectorAll('button')];
      const index = buttons.indexOf(document.activeElement);
      buttons[(index + (event.shiftKey ? -1 : 1) + buttons.length) % buttons.length].focus();
    }
    if (event.key !== 'Escape' || (!state.pending && !dirty(state))) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (event.repeat) return;
    if (state.pending) restore(state);
    else popup.querySelector('#dismiss').click();
  }, true);
};
