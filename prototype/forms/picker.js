// One shared project selector for the detached, inline and management views.
(() => {
  'use strict';

  const node = (tag, style, text) => {
    const item = document.createElement(tag);
    if (style) item.className = style;
    if (text !== undefined) item.textContent = text;
    return item;
  };

  function shortPath(project) {
    const names = project.path.map(p => p.name);
    if (names.length > 1 && project.path[0].own.length > 1) {
      names[0] = names[0].replace(/(科技|电子|电器|制造|光电|电气|技术|实业|智能|照明)$/, '');
    }
    return names.join(' › ');
  }

  // A Windows IME may commit before the pointerdown event reaches Chromium.
  // Preserve the visible buttons through that click; never edit the preedit.
  function connectInput(field, list, draw, navigate, signal) {
    let composing = false, holding = false, timer = 0;
    const clear = () => { clearTimeout(timer); timer = 0; };
    const refresh = () => {
      clear();
      if (signal.aborted || holding) return;
      const raw = field.value.trim();
      const query = composing ? raw.replace(/([a-z])['’](?=[a-z])/gi, '$1') : raw;
      draw(query, composing);
    };
    const defer = ms => { clear(); timer = setTimeout(refresh, ms); };
    field.addEventListener('compositionstart', () => { composing = true; }, {signal});
    field.addEventListener('compositionend', () => {
      composing = false;
      if (holding) return;
      if (timer || list.querySelector('.pick-row')) defer(160);
      else refresh();
    }, {signal});
    field.addEventListener('input', event => {
      if (holding) return;
      if (composing || event.isComposing) defer(36);
      else if (timer && event.inputType?.startsWith('insert')) defer(160);
      else refresh();
    }, {signal});
    list.addEventListener('pointerdown', event => {
      if (!(timer || composing) || event.button || !event.target.closest('button')) return;
      clear();
      holding = true;
    }, {signal});
    list.addEventListener('mousedown', event => {
      if (holding && !event.button) event.preventDefault();
    }, {signal});
    function release() {
      if (!holding) return;
      holding = false;
      defer(0);
    }
    window.addEventListener('pointerup', release, {signal, capture:true});
    window.addEventListener('pointercancel', release, {signal, capture:true});
    window.addEventListener('blur', release, {signal});
    field.addEventListener('keydown', e => {
      if (composing || e.isComposing || e.keyCode === 229 || holding) {
        e.stopPropagation();
        return;
      }
      if (timer) refresh();
      navigate(e);
    }, {signal});
    signal.addEventListener('abort', clear, {once:true});
    return refresh;
  }

  window.connectProjectInput = connectInput;
  window.mountPicker = function mountPicker(root, options) {
    const {projects, recent, kind, icon, onPin, onCancel, onChoose, onCreate} = options;
    let pins = options.pinned;
    const capture = kind !== 'switch';
    const controller = new AbortController();
    const {signal} = controller;
    const field = node('div','pick-field');
    const input = node('input');
    input.type = 'text';
    input.value = options.query || '';
    input.maxLength = 64;
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.setAttribute('aria-label','搜索项目');
    const results = node('div','pick-results');
    const foot = node('div','pick-foot');
    let all = false, creating = false, fuzzy = false, draft = null, swap = null;
    let cursor = -1, rows = [], createButton = null;
    const focus = () => { if (!signal.aborted) input.focus({preventScroll:true}); };

    function button(cls, label, glyph, size = 15) {
      const b = node('button',cls);
      b.type = 'button';
      b.title = label;
      b.setAttribute('aria-label',label);
      // Only the app's own SVG symbols are trusted markup.
      if (glyph) b.innerHTML = icon(glyph,size);
      return b;
    }

    field.innerHTML = icon('search',18);
    const clear = button('pick-clear','清空搜索','x',13);
    const close = button('pick-close','取消','x',17);
    field.append(input,clear,close);
    const browse = button('pick-all','全部项目');
    const make = button('pick-new','新建项目','plus');
    const none = button('pick-none','未分类');
    browse.dataset.cmd = 'all';
    make.dataset.cmd = 'new';
    none.dataset.cmd = 'none';
    make.append('新建项目');
    none.append('未分类');
    if(options.overview){
      const overview=button('pick-overview','全部项目总览');
      overview.textContent='总览';overview.dataset.cmd='overview';foot.append(overview);
    }
    foot.append(browse,make,none);
    root.replaceChildren(field,results,foot);

    function row(p) {
      const entry = node('div','pick-row');
      entry.dataset.id = p.id;
      const pinned = pins.includes(p.id);
      const pin = button('pick-pin' + (pinned ? ' pinned' : ''),
        (pinned ? '取消置顶 ' : '置顶 ') + p.label, 'pin',13);
      pin.setAttribute('aria-pressed',String(pinned));
      const main = button('pick-name',p.label + (capture ? ' · 资料' : ''));
      main.dataset.mode = 'data';
      const dot = node('i','pick-dot');
      dot.style.setProperty('--dot',folders[p.color] || folders[0]);
      const path = node('span','pick-path',shortPath(p));
      main.append(dot,path);
      entry.append(pin,main);
      if (capture) {
        main.append(node('small','','资料'));
        for (const [mode,name,symbol] of [['todo','待办','checkSquare'],['star','收藏','star']]) {
          const choice = button('pick-use',p.label + ' · ' + name,symbol,14);
          choice.dataset.mode = mode;
          choice.append(name);
          entry.append(choice);
        }
      }
      rows.push({entry,p});
      return entry;
    }

    function group(cls, title, items, count) {
      const panel = node('section','pick-group ' + cls);
      const heading = node('div','pick-heading',title);
      if (count !== undefined) heading.append(node('small','',count));
      panel.append(heading, ...items.map(row));
      results.append(panel);
      return panel;
    }

    function addCreation(panel) {
      createButton = button('pick-create','新建 ' + draft.label,'plus',14);
      createButton.dataset.cmd = 'create';
      createButton.append(node('span','','新建「' + draft.label + '」'));
      panel.append(createButton);
    }

    function highlight(index, scroll) {
      rows[cursor]?.entry.classList.remove('current');
      cursor = index;
      const target = rows[cursor]?.entry;
      target?.classList.add('current');
      if (scroll && target) target.scrollIntoView({block:'nearest',inline:'nearest'});
    }

    function draw(query, pending=false) {
      cursor = -1;
      swap=null;
      rows = [];
      draft = createButton = null;
      fuzzy = false;
      if (query) all = false;
      const filtered = !!(query || all || creating);
      results.replaceChildren();
      results.classList.toggle('filtered',filtered);
      field.classList.toggle('creating',creating);
      input.placeholder = creating ? '输入新项目名称，回车创建' : '搜索 ' + projects.length + ' 个项目 · 名称或首拼';
      clear.hidden = !input.value;
      const label = filtered ? '返回常用' : '全部项目 ' + projects.length;
      browse.textContent = label;
      browse.title = label;
      browse.setAttribute('aria-label',label);
      const byId = id => projects.find(p => p.id === id);
      if (!filtered) {
        const pinned = [...new Set(pins)].map(byId).filter(Boolean).slice(0,3);
        const last = [...new Set(recent)].filter(id=>!pins.includes(id)).map(byId).filter(Boolean).slice(0,3);
        const top = group('pinned-group','置顶',pinned,pinned.length+' / 3');
        if (!pinned.length) top.append(node('div','pick-empty','点项目旁的图钉置顶'));
        const bottom = group('recent-group','最近使用',last);
        if (!last.length) bottom.append(node('div','pick-empty','暂无最近项目'));
      } else if (!query) {
        if (creating) group('match-group','输入项目名，也可连写客户和子项目',[]);
        else group('match-group','全部项目',projects,projects.length);
      } else {
        const data = ProjectSearch.search(projects,query,null,[...pins,...recent]);
        fuzzy = !!data.fuzzy;
        if (!pending) draft = data.draft;
        const hits = data.matches.map(m=>m.p);
        let title = hits.length ? '匹配项目' : '未找到项目';
        if (pending) title = '正在输入';
        else if (fuzzy) title = draft ? '相似项目 · Tab 采纳，回车按原字新建' : '相似项目 · Tab 采纳';
        else if (creating) title = draft ? '回车新建项目' : '项目已存在';
        else if (!hits.length && !draft) title = '请输入有效项目名';
        const panel = group('match-group',title,hits,hits.length && !fuzzy ? hits.length : undefined);
        if (draft && (fuzzy || creating || !hits.length)) addCreation(panel);
      }
      results.classList.toggle('fuzzy',fuzzy);
      results.scrollTop = 0;
      highlight(filtered && rows.length ? 0 : -1, false);
    }

    function change(value,showAll=false,newProject=false) {
      input.value=value;
      all=showAll;
      creating=newProject;
      refresh();
      focus();
    }

    function navigate(e) {
      const quick = e.altKey && !e.ctrlKey && !e.metaKey && /^[1-3]$/.test(e.key);
      if (!quick && !['ArrowUp','ArrowDown','Enter','Escape','Tab'].includes(e.key)) return;
      if (e.key==='Tab' && (e.shiftKey || e.ctrlKey || e.metaKey || e.altKey || !rows[cursor] || !input.value.trim())) return;
      e.preventDefault();
      e.stopPropagation();
      if (swap!=null){
        if(e.key==='Escape')refresh();
        return;
      }
      if (e.key.startsWith('Arrow')) {
        if (!rows.length) return;
        const delta = e.key === 'ArrowUp' ? -1 : 1;
        const next = cursor < 0 ? (delta === 1 ? 0 : rows.length-1) : (cursor + delta + rows.length)%rows.length;
        highlight(next,true);
        return;
      }
      if (e.repeat) return;
      if (quick) {
        const id = pins[Number(e.key)-1];
        if (id != null && !input.value.trim() && !all && !creating) onChoose(id,capture&&e.shiftKey?'todo':'data');
        return;
      }
      if (e.key==='Escape') {
        if (creating || all) change('');
        else onCancel();
        return;
      }
      if (e.altKey || e.metaKey || e.shiftKey) return;
      if (e.key==='Tab') {
        change(rows[cursor].p.label);
        input.setSelectionRange(input.value.length,input.value.length);
        return;
      }
      const mode = capture && e.ctrlKey ? 'todo' : 'data';
      if (draft && (fuzzy || creating || !rows.length)) onCreate(draft,mode);
      else if (rows.length) onChoose(rows[Math.max(0,cursor)].p.id,mode);
    }

    function click(e) {
      const target = e.target.closest('button');
      if (!target) {
        if (field.contains(e.target) && e.target!==input) focus();
        return;
      }
      if (!root.contains(target)) return;
      if(target.dataset.replace!=null && swap!=null){
        if(target.dataset.replace!=='back'){
          const updated=onPin(swap,Number(target.dataset.replace));
          if(Array.isArray(updated))pins=updated;
        }
        refresh();focus();return;
      }
      const entry = target.closest('.pick-row');
      if (entry) {
        const id = Number(entry.dataset.id);
        if (target.classList.contains('pick-pin')) {
          if(!pins.includes(id)&&pins.length>=3){
            swap=id;
            const panel=node('section','pick-group match-group');
            panel.append(node('div','pick-heading','已置顶 3 个项目，选择要替换的一项'));
            for(const old of pins){
              const prior=projects.find(v=>v.id===old);
              const button=node('button','swap-project',prior.label);
              button.dataset.replace=old;button.type='button';panel.append(button);
            }
            const back=node('button','swap-project','取消替换');back.dataset.replace='back';back.type='button';
            panel.append(back);results.classList.add('filtered');results.replaceChildren(panel);
            focus();return;
          }
          const updated = onPin(id);
          if (Array.isArray(updated)) pins = updated;
          refresh(); focus();
        } else onChoose(id,target.dataset.mode);
        return;
      }
      if (options.overview && target.dataset.cmd==='overview')onChoose(-1,'data');
      else if (target === close) onCancel();
      else if (target === clear) change('',false,creating);
      else if (target === browse) change('',!all&&!input.value&&!creating);
      else if (target === none) onChoose(-2,'data');
      else if ((target===createButton || target===make) && draft) onCreate(draft,'data');
      else if (target===make) change(input.value,false,true);
    }

    const refresh = connectInput(input,results,draw,navigate,signal);
    root.addEventListener('click',click,{signal});
    refresh();
    return {
      focus,
      value:()=>input.value,
      state:()=>({all,creating,cursor}),
      revive(status){
        if(!status)return;
        change(input.value,!!status.all,!!status.creating);
        if(Number.isInteger(status.cursor)&&status.cursor>=0&&status.cursor<rows.length)highlight(status.cursor,true);
      },
      destroy(){
        controller.abort();
        if(field.parentNode===root)root.replaceChildren();
      }
    };
  };
})();
