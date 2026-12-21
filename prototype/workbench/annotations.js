/* Offline review of one simulated desktop. Only the validated review payload is persisted. */
window.SJReview = (() => {
  'use strict';
  const format = 'shanji-workbench-review';
  const version = 1;
  const keys = ['variant', 'variantName', 'scene', 'sceneName', 'view', 'summary'];
  const presets = new Set(['','宏达','宏达商','宏达商务','宏达商物','宏达法务','hd','hdsw','018','商务','商物','门禁','hd kz','宏达门禁']);
  const clamp = (v, max = 1) => Math.max(0, Math.min(v, max));
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = 'sjr-' + cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  function action(label, click, cls) {
    const b = el('button', cls, label);
    b.type = 'button';
    b.onclick = click;
    return b;
  }
  function cleanContext(c) {
    if (!['A','B','C'].includes(c.variant) || !['chat','mail','files','doc'].includes(c.scene))
      throw Error();
    const value = {};
    for (const k of keys) {
      if (typeof c[k] !== 'string' || c[k].length > 256) throw Error();
      value[k] = c[k];
    }
    value.sample = c.sample ?? '';
    value.preset = c.preset ?? '';
    if (typeof value.sample !== 'string' || !/^(?:[0-9]|1[01])?$/.test(value.sample) ||
        !presets.has(value.preset)) throw Error();
    return value;
  }
  // Only static, unique component labels may anchor notes. Never build a DOM selector from a file.
  const safeLabel = s => typeof s==='string' && /^[\p{L}\p{N} 、·_-]{1,120}$/u.test(s) && !!s.trim();
  function validAnchor({label,x,y,w,h}) {
    if (!safeLabel(label) || ![x,y,w,h].every(Number.isFinite) || w<0 || h<0 ||
        x<-.35 || y<-.35 || x+w>1.35 || y+h>1.35 ||
        x+w/2<0 || x+w/2>1 || y+h/2<0 || y+h/2>1) return false;
    const overlap = (start,length) => length ? (clamp(start+length)-clamp(start))/length : 1;
    return overlap(x,w)*overlap(y,h)>=.5;
  }
  function parseReview(data) {
    if (data.format !== format || data.version !== version || !Array.isArray(data.notes) ||
        data.notes.length > 300) throw Error();
    return data.notes.map(n => {
      const {x,y,w,h} = n.region;
      const {width,height} = n.stage;
      if (![x,y,w,h].every(v => Number.isFinite(v) && v >= 0 && v <= 1) ||
          x+w > 1.000001 || y+h > 1.000001 ||
          ![width,height].every(v => Number.isInteger(v) && v > 0 && v <= 100000) ||
          typeof n.comment !== 'string' || !n.comment.trim() || n.comment.length > 1000 ||
          typeof n.target !== 'string' || n.target.length > 120) throw Error();
      const note = {id:n.id, context:cleanContext(n.context), target:n.target, region:{x,y,w,h},
                    stage:{width,height}, comment:n.comment.trim()};
      if (Object.hasOwn(n,'anchor')) {
        const a=n.anchor;
        if (!a || !validAnchor(a) || a.label!==n.target ||
            (a.w===0)!==(w===0) || (a.h===0)!==(h===0)) throw Error();
        note.anchor={label:a.label,x:a.x,y:a.y,w:a.w,h:a.h};
      }
      return note;
    });
  }
  const caption = c => c.variant+' · '+c.variantName+' / '+c.sceneName;
  const sameView = (a,b) => a.variant === b.variant && a.scene === b.scene &&
                            a.view === b.view && a.summary === b.summary &&
                            (a.sample || '') === (b.sample || '') && (a.preset || '') === (b.preset || '');
  const signature = ({context,target,region,comment}) => JSON.stringify([context,target,region,comment]);

  function mount({stage,button,context,onActive,onRestore,onSaveCopy,onReveal}) {
    const notes = [];
    let active = false, serial = 0, drag, panel, highlighted, top = false;
    const count = button.querySelector('[data-count]') || el('span','count');
    count.dataset.count = '';
    if (!count.parentNode) button.append(count);
    const layer = el('div','layer');
    layer.hidden = true;
    const marks = el('div','marks');
    const bar = el('div','bar');
    const hint = el('span','hint','单击标点，拖动框选');
    const flip = action('⇅', () => {
      top = !top;
      bar.classList.toggle('sjr-top',top);
      status.classList.toggle('sjr-bottom',top);
    }, 'flip');
    flip.title = '将工具栏移至上方或下方';
    flip.setAttribute('aria-label',flip.title);
    const list = action('批注', showList, 'list');
    const done = action('完成', () => toggle(false), 'primary');
    const file = el('input','file');
    file.hidden = true;
    file.type = 'file';
    file.accept = '.json,application/json';
    const direct=action('另存评审页',()=>onSaveCopy?.(getNotes()),'save-page');
    direct.hidden=true;
    bar.append(flip,hint,list,direct,done);
    layer.append(marks,bar,file);
    stage.append(layer);
    button.setAttribute('aria-pressed','false');
    count.title='查看全部批注';
    button.addEventListener('click', e => {
      if (e.target===count && notes.length) {
        if (panel) return;
        toggle(true);
        showList();
      } else toggle(!active);
    });
    // A review copy can be edited without overwriting the parent page or other copies.
    // Store only the same limited payload that can be exported as JSON.
    const status=el('div','storage');
    status.hidden=true;
    status.setAttribute('role','status');
    status.setAttribute('aria-live','polite');
    stage.append(status);
    let storeKey, snapshot=null, blocked='', warning='', statusTimer, dirty=false;
    const guard=e=>{e.preventDefault();e.returnValue='';};
    function announce(message,error=false) {
      clearTimeout(statusTimer);
      status.textContent=message;
      status.hidden=!message;
      status.classList.toggle('sjr-warning',error);
      status.classList.toggle('sjr-bottom',top && !panel);
      if (!error) statusTimer=setTimeout(()=>{status.hidden=true;},2600);
    }
    function feedback(message,error=false) {
      warning=error?message:'';
      button.classList.toggle('sjr-unsaved',error);
      button.title=warning||'圈选批注，点数字查看清单';
      announce(message,error);
    }
    function restore(data) {
      const embedded=Array.isArray(data?.notes);
      const stamp=embedded && typeof data.exportedAt==='string'?data.exportedAt.slice(0,32):'';
      storeKey=[format,version,location.pathname,stamp].join('|');
      try {
        snapshot=window.localStorage.getItem(storeKey);
        if (snapshot!==null) {
          if (snapshot.length>5*1024*1024 || !loadNotes(JSON.parse(snapshot))) throw Error();
          if (notes.length) announce('已恢复 '+notes.length+' 条批注，点右上角数字查看');
          return;
        }
      } catch {
        if (snapshot!==null) blocked='本地批注数据异常，未覆盖原记录。请另存评审页';
        warning=blocked||'此浏览器无法读取本地批注，请另存评审页';
        button.title=warning;
      }
      if (embedded && !loadNotes(data)) throw Error('Invalid review');
    }
    function commit() {
      if (!dirty) window.addEventListener('beforeunload',guard);
      dirty=true;
      if (!storeKey || blocked) return feedback(blocked||'批注无法保存在此页，请另存评审页',true);
      try {
        const store=window.localStorage;
        if (store.getItem(storeKey)!==snapshot)
          return feedback('另一页更新了批注，本页未保存。请另存评审页或导出 JSON',true);
        // An empty list is significant for an annotated copy. Do not resurrect removed notes.
        const value=JSON.stringify(getNotes());
        store.setItem(storeKey,value);
        if (store.getItem(storeKey)!==value) throw Error();
        snapshot=value;
        dirty=false;
        window.removeEventListener('beforeunload',guard);
        feedback(notes.length?'批注已保存在此浏览器，尚未发送':'已移除全部批注');
      } catch {
        feedback('无法保存到此浏览器，请在关闭前另存评审页或导出 JSON',true);
      }
    }
    const drawings = [];
    let frame=0;
    const watched = new Set();
    const resize = new ResizeObserver(schedule);
    const changes = new MutationObserver(records => {
      // Our own positioning writes must never schedule more layout work.
      if (records.some(m=>!layer.contains(m.target))) schedule();
    });
    function schedule() {
      if (!active || frame) return;
      frame=requestAnimationFrame(()=>{frame=0;reposition();});
    }
    function track(enabled) {
      if (enabled) {
        changes.observe(stage,{subtree:true,attributes:true,childList:true,characterData:true});
        stage.addEventListener('scroll',schedule,true);
        stage.addEventListener('transitionend',schedule,true);
        window.addEventListener('resize',schedule);
      } else {
        changes.disconnect();
        resize.disconnect();
        watched.clear();
        stage.removeEventListener('scroll',schedule,true);
        stage.removeEventListener('transitionend',schedule,true);
        window.removeEventListener('resize',schedule);
        cancelAnimationFrame(frame);
        frame=0;
      }
    }
    function uniqueTargets() {
      const targets=new Map();
      for (const node of stage.querySelectorAll('[data-review-label]')) {
        const label=node.dataset.reviewLabel;
        if (!layer.contains(node) && safeLabel(label)) targets.set(label,targets.has(label)?null:node);
      }
      return targets;
    }
    function project(note,b,rects) {
      const a=note.anchor, entry=a && rects.get(a.label);
      if (!entry || !b.width || !b.height) return note.region;
      const {target:t,clip}=entry;
      if (!t.width || !t.height) return clip?null:note.region;
      let x=t.left+a.x*t.width, y=t.top+a.y*t.height;
      let right=x+a.w*t.width, bottom=y+a.h*t.height;
      // A scrolled-out item must never leave a mark on its replacement.
      if (clip) {
        if (!clip.width || !clip.height || right<clip.left || x>clip.right ||
            bottom<clip.top || y>clip.bottom) return null;
        x=Math.max(x,clip.left);right=Math.min(right,clip.right);
        y=Math.max(y,clip.top);bottom=Math.min(bottom,clip.bottom);
      } else if (right<b.left || bottom<b.top || x>b.right || y>b.bottom) return note.region;
      const left=clamp((x-b.left)/b.width),top=clamp((y-b.top)/b.height);
      return {x:left,y:top,w:clamp((right-b.left)/b.width)-left,h:clamp((bottom-b.top)/b.height)-top};
    }
    function reposition() {
      if (!active) return;
      const b=layer.getBoundingClientRect(), targets=uniqueTargets(), rects=new Map();
      const next=new Set([layer]);
      if (panel) next.add(panel);
      for (const {note} of drawings) {
        const label=note.anchor?.label, node=targets.get(label);
        if (!node || rects.has(label)) continue;
        next.add(node);
        if (getComputedStyle(node).visibility==='visible') {
          const viewport=node.closest('[data-review-viewport]');
          if (viewport) next.add(viewport);
          rects.set(label,{target:node.getBoundingClientRect(),clip:viewport?.getBoundingClientRect()});
        }
      }
      for (const node of watched) if (!next.has(node)) {resize.unobserve(node);watched.delete(node);}
      for (const node of next) if (!watched.has(node)) {resize.observe(node);watched.add(node);}
      let selection=highlighted?.region;
      for (const {note,box,pin} of drawings) {
        const r=project(note,b,rects);
        if (box) box.hidden=!r;
        if (pin) pin.hidden=!r;
        if (!r) continue;
        if (note===highlighted) selection=r;
        if (box) positionBox(box,r);
        if (!pin) continue;
        pin.style.left='clamp(15px,'+r.x*100+'%,100% - 15px)';
        pin.style.top='clamp(15px,'+r.y*100+'%,100% - 15px)';
      }
      if (selection && panel?.classList.contains('sjr-editor')) {
        const x=selection.x+selection.w/2, y=selection.y+selection.h/2;
        panel.style.setProperty('--sjr-x',x*100+'%');
        panel.style.setProperty('--sjr-y',y*100+'%');
        panel.style.setProperty('--sjr-space',(panel.offsetHeight+11)+'px');
        panel.classList.toggle('sjr-left',x>.5);
        panel.classList.toggle('sjr-above',y>.5);
      }
    }

    function toggle(next) {
      if (active === next) return;
      status.hidden=!next||!warning;
      status.classList.toggle('sjr-bottom',top && next);
      active = next;
      abortDrag();
      close();
      highlighted = null;
      layer.hidden = !active;
      button.setAttribute('aria-pressed',String(active));
      onActive?.(active);
      track(active);
      refresh();
      if (active) done.focus({preventScroll:true});
      else button.focus({preventScroll:true});
    }
    function close() {
      panel?.remove();
      panel = null;
      if (warning && active) announce(warning,true);
      bar.hidden = false;
      marks.inert=false;
    }
    function refresh() {
      count.hidden = !notes.length;
      count.textContent = notes.length || '';
      list.textContent = '批注 '+notes.length;
      direct.hidden=!notes.length||!onSaveCopy;
      bar.classList.toggle('sjr-has-notes',!!notes.length);
      marks.replaceChildren();
      drawings.length=0;
      if (!active) return;
      const loc = context();
      for (const n of notes) {
        if (!sameView(n.context,loc)) continue;
        const r = n.region;
        const box=(r.w || r.h)?outline(r):null;
        if (box) marks.append(box);
        const pin = action(n.id, () => edit(n), 'pin');
        pin.title = n.comment;
        pin.setAttribute('aria-label','编辑批注 '+n.id);
        if (highlighted === n) pin.classList.add('sjr-current');
        drawings.push({note:n,box,pin});
        marks.append(pin);
      }
      if (highlighted && !highlighted.id) {
        const box=outline(highlighted.region);
        if (!highlighted.region.w && !highlighted.region.h) box.classList.add('sjr-point');
        drawings.push({note:highlighted,box});
        marks.append(box);
      }
      reposition();
    }
    function positionBox(box,r) {
      Object.assign(box.style,{left:r.x*100+'%',top:r.y*100+'%',
        width:r.w*100+'%',height:r.h*100+'%'});
    }
    function outline(r) {
      const box = el('div','box');
      positionBox(box,r);
      return box;
    }
    function point(e) {
      const b = layer.getBoundingClientRect();
      return {x:clamp((e.clientX-b.left)/b.width),y:clamp((e.clientY-b.top)/b.height)};
    }
    function region(e) {
      const a = drag.start, b = point(e);
      const w = Math.abs(a.x-b.x), h = Math.abs(a.y-b.y);
      if (w*layer.clientWidth<5 && h*layer.clientHeight<5) return {...a,w:0,h:0};
      return {x:Math.min(a.x,b.x),y:Math.min(a.y,b.y),w,h};
    }
    function targetAt(r) {
      const b = layer.getBoundingClientRect();
      const x = b.left+b.width*(r.x+r.w/2), y = b.top+b.height*(r.y+r.h/2);
      // Only explicitly provided static labels are safe to include in an export.
      // The foreground drawing plane still intercepts input during this hit test.
      const muted=[...stage.children].filter(child=>child.inert);
      let stack;
      try {
        for (const n of muted)n.inert=false;
        stack=document.elementsFromPoint(x,y);
      } finally {
        for (const n of muted)n.inert=true;
      }
      const targets=uniqueTargets();
      for (const node of stack) {
        if (!stage.contains(node) || layer.contains(node)) continue;
        let label=node.closest('[data-review-label]');
        let first;
        while (label && stage.contains(label)) {
          const target=label.dataset.reviewLabel;
          if (!safeLabel(target)) break;
          first ??= target;
          // Repeated labels (e.g. several suggestion rows) cannot identify a stable target.
          if (targets.get(target)!==label) return {target:first};
          const t=label.getBoundingClientRect();
          const anchor={label:target,x:(b.left+r.x*b.width-t.left)/t.width,
            y:(b.top+r.y*b.height-t.top)/t.height,w:r.w*b.width/t.width,h:r.h*b.height/t.height};
          if (validAnchor(anchor)) return {target,anchor};
          label=label.parentElement?.closest('[data-review-label]');
        }
        if (first) return {target:first};
      }
      const place = ['左','中','右'][clamp(Math.floor((r.x+r.w/2)*3),2)] +
                    ['上','中','下'][clamp(Math.floor((r.y+r.h/2)*3),2)];
      return {target:'模拟桌面 · '+(place==='中中'?'中央':place)};
    }
    function abortDrag() {
      if (!drag) return;
      const id = drag.id;
      drag.box?.remove();
      drag = null;
      layer.classList.remove('sjr-drawing');
      if (layer.hasPointerCapture(id)) layer.releasePointerCapture(id);
      bar.hidden = !!panel;
    }
    layer.onpointerdown = e => {
      if (panel || drag || e.target !== layer || e.button !== 0 || !e.isPrimary) return;
      e.preventDefault();
      layer.setPointerCapture(e.pointerId);
      drag = {id:e.pointerId,start:point(e)};
      layer.classList.add('sjr-drawing');
      bar.hidden = true;
    };
    layer.onpointermove = e => {
      if (drag?.id !== e.pointerId) return;
      const r = region(e);
      if (!r.w && !r.h) {
        drag.box?.remove();
        drag.box=null;
      } else if (drag.box) positionBox(drag.box,r);
      else {
        drag.box = outline(r);
        layer.append(drag.box);
      }
    };
    layer.onpointerup = e => {
      if (drag?.id !== e.pointerId) return;
      const r = region(e);
      abortDrag();
      if (notes.length >= 300) return showList('已达 300 条上限，请先导出并整理。');
      edit({region:r, ...targetAt(r), context:cleanContext(context()), comment:'',
            stage:{width:layer.clientWidth,height:layer.clientHeight}});
    };
    layer.onpointercancel = layer.onlostpointercapture = e => {
      if (drag?.id === e.pointerId) abortDrag();
    };
    function pop(title) {
      close();
      status.hidden=true;
      bar.hidden = true;
      marks.inert=true;
      panel = el('section','panel');
      panel.setAttribute('role','dialog');
      panel.setAttribute('aria-label',title);
      const head = el('div','head');
      const exit = action('×', cancel, 'close');
      exit.setAttribute('aria-label','关闭');
      head.append(el('strong','title',title),exit);
      panel.append(head);
      layer.append(panel);
    }
    function cancel() {
      close();
      highlighted=null;
      refresh();
      if (active) list.focus({preventScroll:true});
    }
    function edit(n, fromList=false) {
      const isNew = !n.id;
      highlighted = n;
      refresh();
      pop(isNew?'写批注':'批注 #'+n.id);
      panel.classList.add('sjr-editor');
      const sub = el('div','sub',caption(n.context)+' · '+n.target);
      const field = el('textarea','text');
      field.maxLength = 1000;
      field.placeholder = '这里希望怎么改？';
      field.setAttribute('aria-label','批注意见');
      field.value = n.comment;
      const finish = () => {
        cancel();
        if (fromList) showList();
      };
      const save = action('保存', () => {
        if (!field.value.trim()) return;
        n.comment = field.value.trim();
        if (isNew) { n.id=++serial; notes.push(n); }
        commit();
        finish();
      },'primary');
      field.oninput = () => {save.disabled = !field.value.trim();};
      field.oninput();
      field.onkeydown = e => {
        if (e.key==='Enter' && !e.isComposing && e.keyCode!==229 && !e.shiftKey) {
          e.preventDefault();
          if (!e.repeat) save.click();
        }
      };
      const actions = el('div','actions');
      if (!isNew) {
        let armed = false;
        const remove = action('移除', () => {
          if (!armed) {armed=true;remove.textContent='确认移除';return;}
          notes.splice(notes.indexOf(n),1);
          commit();
          finish();
        }, 'remove');
        actions.append(remove);
      } else actions.append(el('span','tip','回车保存'));
      actions.append(action('取消',finish),save);
      panel.append(sub,field,actions);
      reposition();
      field.focus({preventScroll:true});
      field.setSelectionRange(field.value.length,field.value.length);
    }
    async function locate(n) {
      const origin=panel;
      if (!sameView(context(),n.context)) await onRestore?.({...n.context});
      if (!active || panel!==origin) return;
      if (!sameView(context(),n.context)) {
        showList('已尝试切换场景。请手动回到原界面再定位。');
        return;
      }
      close();
      onReveal?.(n.anchor?.label);
      edit(n);
    }
    function showList(message) {
      highlighted=null;
      refresh();
      pop('全部批注 · '+notes.length);
      panel.classList.add('sjr-index');
      const info = el('div','sub',warning||'批注只留在此浏览器。要发给对方，请另存评审页或导出 JSON。');
      info.classList.toggle('sjr-warning',!!warning);
      const body = el('div','items');
      for (const n of notes) {
        const card = el('div','item');
        const line = el('div','line');
        line.append(el('strong','identity','#'+n.id+'  '+caption(n.context)),
          action('定位',()=>locate(n)),action('编辑',()=>edit(n,true)));
        card.append(line,el('div','meta',[n.context.summary,n.target].filter(Boolean).join(' · ')),
          el('div','opinion',n.comment));
        body.append(card);
      }
      if (!notes.length) body.append(el('div','empty','关闭清单，单击或拖框写下第一条批注。'));
      const actions = el('div','actions');
      const download = action('导出 JSON',exportNotes,'download');
      download.disabled = !notes.length;
      actions.append(action('导入 JSON',()=>file.click(),'import'),download);
      if (onSaveCopy) {
        const copy = action('另存评审页',()=>onSaveCopy(getNotes()),'copy');
        copy.classList.add('sjr-primary');
        actions.append(copy);
      } else download.classList.add('sjr-primary');
      panel.append(info,body);
      if (typeof message === 'string') panel.append(el('div','status',message));
      panel.append(actions);
      reposition();
      panel.querySelector('button').focus({preventScroll:true});
    }
    function getNotes() {
      const data = {format,version,coordinates:'region 相对模拟桌面，anchor 相对唯一组件。左上为原点，x/y/w/h 为宽高比例，宽高均为 0 表示单击。',
        exportedAt:new Date().toISOString(),notes};
      return JSON.parse(JSON.stringify(data));
    }
    function loadNotes(data) {
      let imported;
      try { imported=parseReview(data); } catch { return false; }
      const seen = new Set(notes.map(signature));
      const fresh = imported.filter(n => {
        const key=signature(n);
        if (seen.has(key)) return false;
        seen.add(key);return true;
      });
      if (notes.length+fresh.length>300) return false;
      for (const n of fresh) {
        const id = Number.isSafeInteger(n.id) && n.id>serial && n.id<=9999 ? n.id : serial+1;
        serial=id;
        notes.push({...n,id});
      }
      refresh();
      return true;
    }
    function exportNotes() {
      const data = getNotes();
      const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
      const link = el('a');
      link.href=url;
      link.download='闪记-原型批注-'+data.exportedAt.slice(0,19).replace(/[:T]/g,'-')+'.json';
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    }
    file.onchange = async () => {
      const chosen = file.files[0];
      file.value = '';
      if (!chosen) return;
      const original = panel;
      try {
        if (!/\.json$/i.test(chosen.name) || chosen.size > 5*1024*1024) throw Error();
        const data = JSON.parse(await chosen.text());
        if (!active || panel!==original) return;
        const start = notes.length;
        if (!loadNotes(data)) throw Error();
        if (notes.length!==start) commit();
        showList('已合并 '+(notes.length-start)+' 条，自动跳过重复批注。');
      } catch {
        if (active && panel===original) showList('未导入。请使用本原型的 JSON，5 MB 以内，合计不超过 300 条。');
      }
    };
    document.addEventListener('keydown',e => {
      if (!active || e.isComposing || e.keyCode===229 || e.key!=='Escape') return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (e.repeat) return;
      if (drag) {abortDrag();list.focus({preventScroll:true});}
      else if (panel) cancel();
      else toggle(false);
    },true);
    refresh();
    return {refresh,getNotes,loadNotes,restore,exit:()=>toggle(false),get active(){return active;}};
  }
  return {mount};
})();
