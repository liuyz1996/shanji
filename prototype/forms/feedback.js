// Independent review overlay. Keep the application DOM and user drafts out of the export.
(() => {
  'use strict';

  const byId = id => document.getElementById(id);
  const bounded = value => Math.max(0, Math.min(1, value));
  const element = (tag, cls, label) => {
    const n = document.createElement(tag);
    n.className = cls;
    if (label !== undefined) n.textContent = label;
    return n;
  };
  const button = (cls, label, fn) => {
    const b = element('button', cls, label);
    b.type = 'button';
    b.addEventListener('click', fn);
    return b;
  };
  const clean = (key, value) => {
    if (['__proto__','constructor','prototype'].includes(key)) return;
    if (key!=='text' && typeof value === 'string' && /^(data:|blob:)/i.test(value)) return;
    return value;
  };
  const valid = n => n && n.view && typeof n.view.scene === 'string' &&
    typeof n.text === 'string' && n.text.trim() && n.text.length <= 1000 &&
    ['x','y','w','h'].every(k => Number.isFinite(n[k]) && bounded(n[k]) === n[k]) &&
    n.w > 0 && n.h > 0 && n.x + n.w <= 1.001 && n.y + n.h <= 1.001;

  window.installFormFeedback = function({ readView, restoreView, source }) {
    const stage = byId('stage'), pen = byId('annotate'), menu = byId('notes');
    if (byId('frOverlay')) return;
    const manifest = JSON.parse(byId('reviewData').textContent || '[]',clean);
    const embedded = Array.isArray(manifest) ? manifest : manifest.notes || [];
    const key = 'shanji.forms.review.1:' + location.pathname + ':' + (manifest.edition || 'original');
    let notes = embedded.filter(valid), local = true;
    try {
      const stored = JSON.parse(localStorage.getItem(key) || 'null',clean);
      if (Array.isArray(stored)) notes = stored.filter(valid);
    } catch { local = false; }

    const ui = element('div','fr-ui');
    ui.id = 'frOverlay';
    ui.dataset.formReview = '';
    ui.innerHTML = `
      <div class="fr-canvas" hidden></div>
      <div class="fr-tip" hidden role="status"></div>
      <aside class="fr-panel" aria-label="查看批注" hidden>
        <div class="fr-head"><strong>界面批注</strong><button type="button" class="fr-close" aria-label="关闭批注列表">×</button></div>
        <div class="fr-rows"></div>
        <small class="fr-storage"></small>
        <div class="fr-export">
          <button type="button" class="fr-blue fr-html">导出带批注的 HTML</button>
          <button type="button" class="fr-json">导出 JSON</button>
        </div>
      </aside>
      <dialog class="fr-dialog" aria-labelledby="frCaption">
        <form>
          <div class="fr-head"><strong id="frCaption">添加批注</strong><button type="button" class="fr-cancel" aria-label="关闭编辑">×</button></div>
          <textarea aria-label="修改意见" maxlength="1000" placeholder="你希望这里怎么改？" required></textarea>
          <div class="fr-actions"><button type="button" class="fr-cancel">取消</button><button type="submit" class="fr-blue">保存批注</button></div>
        </form>
      </dialog>`;
    document.body.append(ui);
    const get = s => ui.querySelector(s);
    const canvas = get('.fr-canvas'), panel = get('.fr-panel'), tip = get('.fr-tip');
    const modal = get('dialog'), field = get('textarea');
    let mode = 'idle', draft = null, gesture = null, editor = null, focused = -1;
    let timer, sequence = 0;
    function toast(text, duration=2800) {
      clearTimeout(timer);
      tip.hidden = !text;
      tip.textContent = text;
      if (duration && text) timer = setTimeout(() => { tip.hidden=true; },duration);
    }
    function save() {
      try {localStorage.setItem(key, JSON.stringify(notes));local=true;}
      catch {local=false;}
      refresh();
    }
    function set(next) {
      sequence++;
      mode=next;
      gesture=null;
      draft=null;
      panel.hidden=mode!=='list';
      document.body.classList.toggle('reviewing',mode!=='idle' || modal.open);
      pen.setAttribute('aria-pressed',String(mode==='mark'));
      menu.setAttribute('aria-expanded',String(mode==='list'));
      focused=-1;
      clearMarker();
      toast('');
      if (mode==='mark') {
        align();
        canvas.hidden=false;
        canvas.classList.add('fr-picking');
        toast('拖框或点击想改的位置，Esc 退出批注',0);
      }
      if (mode==='list') refresh();
    }
    function clearMarker() {
      canvas.hidden=true;
      canvas.replaceChildren();
      canvas.classList.remove('fr-picking');
    }
    function align() {
      const r=stage.getBoundingClientRect();
      Object.assign(canvas.style,{left:r.left+'px',top:r.top+'px',width:r.width+'px',height:r.height+'px'});
    }
    function box(n, index=-1) {
      const b=element('div','fr-box');
      if (index>=0) b.append(element('span','fr-num',index+1));
      canvas.replaceChildren(b);
      place(b,n);
      return b;
    }
    function place(b,n) {
      Object.assign(b.style,{left:n.x*100+'%',top:n.y*100+'%',width:n.w*100+'%',height:n.h*100+'%'});
    }
    function caption(v) {return String(v.title || v.scene).slice(0,90);}
    function show(index) {
      const value=notes[index];
      if (!value) return;
      focused=index;
      align();canvas.hidden=false;
      box(value,index);
      toast((index+1)+' · '+value.text,4400);
    }
    async function visit(index) {
      const value=notes[index];
      if (!value) return;
      set('restoring');
      const serial=sequence;
      try {
        await restoreView(JSON.parse(JSON.stringify(value.view),clean));
        await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
        if (serial!==sequence) return;
        set('idle');
        show(index);
      } catch {
        if (serial===sequence) {
          set('list');
          toast('没有恢复到原画面，批注仍在列表中');
        }
      }
    }
    function edit(value,index=-1) {
      editor={value,index};
      get('#frCaption').textContent=caption(value.view)+' · '+(index<0?'添加批注':'编辑批注');
      field.value=value.text || '';
      field.setCustomValidity('');
      toast('');
      modal.showModal();
      field.focus();
    }
    function discard(index) {
      const row=panel.querySelectorAll('.fr-entry')[index];
      const bar=row.querySelector('.fr-actions');
      bar.replaceChildren(element('span','fr-confirm','移除这条批注？'),
        button('','取消',refresh), button('fr-remove','移除',()=>{
          notes.splice(index,1);
          save();
        }));
    }
    function refresh() {
      byId('noteCount').textContent=notes.length;
      menu.setAttribute('aria-label','查看 '+notes.length+' 条批注并导出');
      get('.fr-storage').textContent=local?'批注保存在当前浏览器。分享时请导出带批注的副本。':'当前浏览器无法保存，请在关闭前导出批注。';
      const list=get('.fr-rows');
      list.replaceChildren();
      if (!notes.length) list.append(button('fr-empty','圈一处，写下第一条意见',()=>set('mark')));
      notes.forEach((n,index)=>{
        const row=element('div','fr-entry');
        const open=button('fr-jump','',()=>visit(index));
        open.append(element('b','',String(index+1).padStart(2,'0')+'　'+caption(n.view)),element('span','',n.text));
        const bar=element('div','fr-actions');
        bar.append(button('','定位',()=>visit(index)),button('','编辑',()=>edit(n,index)),button('fr-remove','移除',()=>discard(index)));
        row.append(open,bar);list.append(row);
      });
      get('.fr-json').disabled=get('.fr-html').disabled=!notes.length;
    }
    function point(e) {
      const r=canvas.getBoundingClientRect();
      return {x:bounded((e.clientX-r.left)/r.width),y:bounded((e.clientY-r.top)/r.height)};
    }
    function rectangle(e) {
      const end=point(e), start=gesture.start;
      return {x:Math.min(end.x,start.x),y:Math.min(end.y,start.y),
        w:Math.abs(end.x-start.x),h:Math.abs(end.y-start.y)};
    }
    canvas.addEventListener('pointerdown',e=>{
      if (e.button!==0 || mode!=='mark' || gesture || modal.open) return;
      e.preventDefault();
      const view=JSON.parse(JSON.stringify(readView(),clean));
      const start=point(e);
      canvas.setPointerCapture(e.pointerId);
      draft=box({...start,w:0,h:0});
      gesture={id:e.pointerId,start,view};
    });
    canvas.addEventListener('pointermove',e=>{
      if (gesture && gesture.id===e.pointerId) place(draft,rectangle(e));
    });
    canvas.addEventListener('pointercancel',()=>set('mark'));
    canvas.addEventListener('pointerup',e=>{
      if (!gesture || gesture.id!==e.pointerId) return;
      const rect=rectangle(e), view=gesture.view;
      gesture=null;
      const small=rect.w<0.02 && rect.h<0.02;
      if (small) {
        rect.w=Math.min(.42,120/canvas.clientWidth);
        rect.h=Math.min(.2,50/canvas.clientHeight);
        rect.x-=rect.w/2;
        rect.y-=rect.h/2;
      }
      rect.w=Math.max(rect.w,.015);rect.h=Math.max(rect.h,.015);
      rect.x=Math.max(0,Math.min(1-rect.w,rect.x));
      rect.y=Math.max(0,Math.min(1-rect.h,rect.y));
      place(draft,rect);
      // Wait until the release-generated click has passed before creating a modal.
      const serial=sequence;
      requestAnimationFrame(()=>{if (serial===sequence) edit({...rect,view});});
    });
    field.oninput=()=>field.setCustomValidity('');
    get('form').onsubmit=e=>{
      e.preventDefault();
      const text=field.value.trim();
      if (!text){field.setCustomValidity('请写下你的意见');field.reportValidity();return;}
      const {value,index}=editor;
      const record={...value,text};
      if(index<0) notes.push(record);else notes[index]=record;
      const id=index<0?notes.length-1:index;
      save();
      editor=null;
      modal.close();
      if(index<0) {
        set('idle');
        show(id);
        toast(local?'已保存批注 · 点右上角批注列表查看或导出':'本页已记录，请在关闭前导出批注');
      } else set('list');
    };
    modal.onclose=()=>{
      if(!editor) return;
      const wasAdding=editor.index<0;
      editor=null;set(wasAdding?'idle':'list');
    };
    for(const b of ui.querySelectorAll('.fr-cancel')) b.onclick=()=>modal.close();
    get('.fr-close').onclick=()=>set('idle');
    for(const b of [pen,menu]) b.addEventListener('mousedown',e=>e.preventDefault());
    pen.addEventListener('click',()=>set(mode==='mark'?'idle':'mark'));
    menu.addEventListener('click',()=>set(mode==='list'?'idle':'list'));
    window.addEventListener('pointerdown',e=>{
      if (ui.contains(e.target) || pen.contains(e.target) || menu.contains(e.target)) return;
      if (mode!=='idle' || focused>=0) set('idle');
    },true);
    window.addEventListener('keydown',e=>{
      if(modal.open || e.isComposing)return;
      if(e.key==='Escape' && (mode!=='idle'||focused>=0)){
        e.preventDefault();e.stopImmediatePropagation();set('idle');
      } else if (mode==='idle' && focused>=0 && !e.repeat) set('idle');
    },true);
    function changed() {
      if(!canvas.hidden) align();
    }
    new ResizeObserver(changed).observe(stage);
    window.addEventListener('resize',changed);
    window.addEventListener('scroll',e=>{
      if (focused>=0 && stage.contains(e.target)) set('idle');
      else changed();
    },true);

    function download(contents,format) {
      const href=URL.createObjectURL(new Blob([contents],{type:(format==='html'?'text/html':'application/json')+';charset=utf-8'}));
      const a=element('a','');
      a.href=href;
      a.download='闪记-界面批注-'+notes.length+'.'+format;
      ui.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(href),15000);
    }
    get('.fr-json').onclick=()=>download(JSON.stringify({version:1,notes},null,2),'json');
    get('.fr-html').onclick=()=>{
      const edition=Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,10);
      const safe=JSON.stringify({version:1,edition,notes}).replace(/[<>&\u2028\u2029]/g,c=>
        '\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
      const markup=source.replace(/(<script\b[^>]*\bid=["']reviewData["'][^>]*>)[\s\S]*?(<\/script>)/i,
        (_,op,cl)=>op+safe+cl);
      if (markup===source || !markup.includes(safe)) {toast('没有找到批注位置，请先导出 JSON');return;}
      download(markup,'html');
    };
    set(embedded.length && notes.length?'list':'idle');
    refresh();
  };
})();
