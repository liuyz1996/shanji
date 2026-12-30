// Local desktop transitions. The selection and the card set always commit
// synchronously. Animation never owns focus, input, routing or persistence.
window.mountSwitchMotion = function (panel, frame) {
  const nav = panel.querySelector('nav');
  const projectsBar = panel.querySelector('.sj-projects');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const forced = matchMedia('(forced-colors: active)');
  let composing = null;
  const supported = typeof Element.prototype.animate === 'function';
  // Sampled offline with tools/motion_curves.mjs (Motion 12.43.0).
  const spring = 'linear(0,0.0358,0.1338,0.2743,0.4341,0.5915,0.7296,0.8389,0.9167,0.966,0.993,1.0048,1.0077,1.0066,1.0043,1.0023,1)';
  const soft = 'linear(0,0.1144,0.3208,0.5164,0.6711,0.7831,0.8601,0.9113,0.9445,0.9656,0.9789,0.9871,0.9922,0.9953,0.9972,0.9983,1)';
  const fallback = 'cubic-bezier(.2,.84,.22,1)';
  const glide = CSS.supports('animation-timing-function',spring) ? spring : fallback;
  const settle = CSS.supports('animation-timing-function',soft) ? soft : fallback;
  const segments = '.sj-purpose, #receiptRoute .intentrow, .record-purpose, .sj-options';
  const flights = new Map();
  const plates = new Map();
  const accents = new Map();
  const content = new Set();
  let lastView = {project,tab};
  let pending = false, lastChange = -Infinity;

  function enabled() {
    return supported && !reduce.matches && !forced.matches && !composing?.isConnected &&
      !document.hidden && !drag &&
      !frame.interrupted() && !panel.classList.contains('resizing');
  }

  // Only animate paint. The real buttons, scroll anchor, drag destinations
  // and Qt crop keep their own untransformed rectangles throughout.
  function rectOf(button, base) {
    const b = button.getBoundingClientRect();
    return {x:b.left-base.left, y:b.top-base.top, w:b.width, h:b.height};
  }
  function pointAt(run) {
    const progress=run.player.effect.getComputedTiming().progress ?? 1;
    const result={};
    for (const k of ['x','y','w','h']) {
      result[k]=run.from[k]+(run.to[k]-run.from[k])*progress;
    }
    return result;
  }
  const shape = r => 'translate3d('+r.x+'px,'+r.y+'px,0)';
  function clip(r,box) {
    return 'inset('+[r.y,box.width-r.x-r.w,box.height-r.y-r.h,r.x].join('px ')+'px round 32px)';
  }
  function element(className) {
    const v=document.createElement('span');
    v.className=className;
    v.setAttribute('aria-hidden','true');
    return v;
  }

  // Keep these two layers in their layout containers. Adding a child after
  // the list has been measured otherwise forces a second layout on long lists.
  function prime() {
    for (const group of [nav, projectsBar]) {
      if (!plates.has(group)) {
        const plate=element('sj-plate');
        plate.inert=true;
        plates.set(group,plate);
      }
      const plate=plates.get(group);
      if (plate.parentNode!==group) group.append(plate);
    }
  }
  prime();

  // An inverted selection needs light ink only where the moving capsule
  // covers a label. Copy the static symbols, never IDs or event handlers.
  function inkLayer(group, base) {
    const layer=element('sj-flight sj-ink');
    for(const button of group.querySelectorAll(':scope > button')) {
      const box=rectOf(button,base);
      const glyph=button.querySelector('svg');
      const ink=element('sj-ink-label');
      Object.assign(ink.style,{left:box.x+'px',top:box.y+'px',width:box.w+'px',height:box.h+'px'});
      const style=getComputedStyle(button);
      ink.style.gap=style.columnGap;
      ink.style.fontSize=style.fontSize;
      ink.style.fontWeight=style.fontWeight;
      if (glyph) {
        const copy=glyph.cloneNode(true);
        const size=getComputedStyle(glyph);
        copy.style.width=size.width;
        copy.style.height=size.height;
        ink.append(copy);
      }
      const number=button.querySelector(':scope > small');
      if (number) {
        // The reading-level control has a smaller numeric label. Flattening
        // its text makes it jump sideways as the light ink passes over it.
        const value=document.createElement('small');
        value.textContent=number.textContent;
        ink.append(button.firstChild.textContent,value);
      } else ink.dataset.caption=button.textContent;
      layer.append(ink);
    }
    return layer;
  }

  function prepare(group, kind, base, from, to, target) {
    if (kind==='ink') {
      // Paint the gradient at capsule size, not track size. Otherwise its
      // first and last segments change color when the layer is released.
      const key=r=>({clipPath:clip(r,base),backgroundSize:r.w+'px '+r.h+'px',
        backgroundPosition:r.x+'px '+r.y+'px'});
      return {layer:inkLayer(group,base),keys:[key(from),key(to)]};
    }
    const layer=plates.get(group) || element('sj-flight sj-tile');
    layer.style.width=to.w+'px';
    layer.style.height=to.h+'px';
    if (kind==='project') layer.style.setProperty('--sj-dot',target.style.getPropertyValue('--folder-color'));
    const key = r => ({transform:shape(r)+' scale('+r.w/to.w+','+r.h/to.h+')'});
    return {layer,keys:[key(from),key(to)]};
  }
  function release(group, run) {
    if (flights.get(group)!==run) return;
    flights.delete(group);
    delete group.dataset.sjGlide;
    if (plates.has(group)) run.layer.removeAttribute('style');
    else {
      for (const icon of run.layer.querySelectorAll('svg')) stopAccent(icon);
      run.layer.remove();
    }
    run.player.cancel();
  }
  function move(group, first, target, kind) {
    const current=flights.get(group);
    if (!enabled() || !group?.isConnected || !target || !first || first===target) {
      if (current) release(group,current);
      return;
    }
    const bounds=group.getBoundingClientRect();
    const box={left:bounds.left+group.clientLeft,top:bounds.top+group.clientTop,
      width:bounds.width-2*group.clientLeft,height:bounds.height-2*group.clientTop};
    const to=rectOf(target,box);
    const from=current ? pointAt(current) : rectOf(first,box);
    if (current) {
      stopAccent(first.querySelector('svg'));
      release(group,current);
    }
    if (!box.width || !to.w || !to.h || !from.w || !from.h) return;
    const distance=Math.hypot(to.x-from.x,to.y-from.y);
    if (distance<0.5) return;
    const {layer,keys}=prepare(group,kind,box,from,to,target);
    const duration=current ? 210 : Math.min(365,290+distance*.28);
    group.dataset.sjGlide=kind;
    if (layer.parentNode!==group) {
      layer.inert=true;
      group.append(layer);
    }
    const player=layer.animate(keys,{duration,easing:glide,fill:'both'});
    const run={layer,player,from,to};
    flights.set(group,run);
    tilt(target,kind==='ink'?layer:null);
    player.onfinish=()=>release(group,run);
    player.oncancel=()=>release(group,run);
  }

  function clearContent() {
    for (const a of content) a.cancel();
    content.clear();
  }
  function fade(node,keys,duration) {
    if (!node) return;
    const a=node.animate(keys,{duration,easing:settle});
    content.add(a);
    a.onfinish=a.oncancel=()=>content.delete(a);
  }
  function visibleLabels() {
    // Read the new layout once before creating any compositor effects.
    const box=list.getBoundingClientRect();
    const texts=[];
    for (const row of list.querySelectorAll('article,#blank')) {
      const r=row.getBoundingClientRect();
      if (r.top>=box.bottom) break;
      if (r.bottom<=box.top) continue;
      // A byline can contain a project button. In that case slide only
      // its title, leaving the button at its final hit location.
      const body=row.querySelector('.bodytext, p, b');
      const text=body?.querySelector('button,a,[data-act],.labelP') ?
        body.querySelector(':scope > p,:scope > b') : body;
      if (text && !text.matches('button,a,[data-act]')) texts.push(text);
      if (texts.length>=8) break;
    }
    return texts;
  }
  function revealList(texts, direction, vertical, rapid) {
    const duration=rapid?145:225;
    const travel=(rapid?7:15)*direction;
    const offset=vertical ? '0,'+travel+'px' : travel+'px,0';
    const keys=[{transform:'translate3d('+offset+',0)'},{transform:'translate3d(0,0,0)'}];
    // Shift only non-interactive text; the scroll viewport and hit regions stay put.
    fade(list,[{opacity:rapid ? .8 : .54},{opacity:1}],duration);
    for (const text of texts) fade(text,keys,duration);
    if (vertical) fade(panel.querySelector('.sj-title'),keys,duration);
  }

  function position(id) {
    return [...projectsBar.querySelectorAll('.sj-folder')].findIndex(b=>Number(b.dataset.project)===id);
  }
  function onView() {
    if (!pending) return;
    pending=false;
    prune();
    const prior=lastView;
    lastView={project,tab};
    const newTab=prior.tab!==tab, newProject=prior.project!==project;
    if ((!newTab && !newProject) || !enabled() || quickActive || !drop.hidden) return;
    const big=document.body.classList.contains('library-mode');
    const texts=visibleLabels();
    if (newTab) {
      move(nav,nav.querySelector('[data-tab="'+prior.tab+'"]'),
        nav.querySelector('[data-tab="'+tab+'"]'),big?'rail':'tabs');
    }
    if (big && newProject) {
      move(projectsBar,projectsBar.querySelector('[data-project="'+prior.project+'"]'),
        projectsBar.querySelector('[data-project="'+project+'"]'),'project');
    }
    const step=newTab ? tab-prior.tab : big ? position(project)-position(prior.project) : 1;
    const now=performance.now();
    clearContent();
    revealList(texts,step<0?-1:1,big,now-lastChange<175);
    lastChange=now;
  }
  function scheduleView() {
    // Capture can visit a different project and return in one call stack.
    // Coalesce those intermediate renders so no unrelated record is exposed.
    if (pending) return;
    pending=true;
    queueMicrotask(onView);
  }

  function changed(records) {
    if (!enabled()) return;
    const handled=new Set();
    for (const record of records) {
      const old=record.target;
      if (record.oldValue!=='true' || !old.isConnected) continue;
      const group=old.parentElement;
      if (!group?.matches(segments) || handled.has(group)) continue;
      handled.add(group);
      if (old.getAttribute('aria-pressed')!=='false' || group.closest('[hidden]')) continue;
      const active=group.querySelector(':scope > button[aria-pressed=true]');
      move(group,old,active,group.matches('.record-purpose')?'record':'ink');
    }
  }
  const observer=new MutationObserver(changed);
  for (const root of [drop,menu,popup]) {
    observer.observe(root,{subtree:true,attributes:true,attributeFilter:['aria-pressed'],attributeOldValue:true});
  }
  // Only decorate presentational children. Scaling a Qt crop, a form or a
  // button would also move its hit area during the user's next click.
  const accentEase='cubic-bezier(.18,.8,.24,1)';
  function stopAccent(node) {
    const run=accents.get(node);
    if (!run) return;
    accents.delete(node);
    run.player.cancel();
    run.cleanup?.();
  }
  function pulse(node,keys,duration,easing=accentEase,cleanup) {
    if (!node?.isConnected || !enabled()) return;
    stopAccent(node);
    const player=node.animate(keys,{duration,easing});
    const run={player,cleanup};
    accents.set(node,run);
    player.onfinish=player.oncancel=()=>{
      if (accents.get(node)!==run) return;
      accents.delete(node);
      cleanup?.();
    };
  }
  function favorite(id,on) {
    if (!enabled() || !Number.isSafeInteger(id)) return;
    const row=list.querySelector('article[data-id="'+id+'"]');
    const button=row?.querySelector('button[data-act=star]');
    const icon=button?.querySelector('svg');
    if (!icon || button.classList.contains('starred')!==on) return;
    if (!on) {
      pulse(icon,[{scale:'1'},{scale:'.74'},{scale:'1'}],195);
      return;
    }
    pulse(icon,[{scale:'.7',rotate:'-14deg'},{scale:'1.25',rotate:'9deg',offset:.48},
      {scale:'1',rotate:'0deg'}],390,accentEase,()=>delete button.dataset.sjSpark);
    button.dataset.sjSpark='';
  }
  function ticket(node) {
    pulse(node,[
      {transform:'translateY(-28%) scale(.75)',opacity:0},
      {transform:'translateY(4%) scale(1.07)',opacity:1,offset:.67},
      {transform:'translateY(0) scale(1)',opacity:1}
    ],240,'ease-out');
  }
  function tilt(target,layer) {
    const selected=target.dataset.purpose ?? target.dataset.tab;
    if (selected===undefined) return;
    const keys=[{rotate:'0deg'},{rotate:selected==='2'?'-13deg':'-5deg',offset:.4},{rotate:'0deg'}];
    pulse(target.querySelector('svg'),keys,325);
    // Rotate the clipped white glyph in lockstep with the underlying ink.
    const label=layer?.children[Number(selected)];
    if (label) pulse(label.querySelector('svg'),keys,325);
  }
  function press(e) {
    if (e.button || !enabled()) return;
    const button=e.target.closest?.('button');
    if (!button || !button.matches('nav [data-tab], .sj-folder, [data-purpose], .sj-options button')) return;
    const icon=button.querySelector('svg')||button.querySelector('small');
    pulse(icon,[{scale:'1'},{scale:'.83',offset:.28},{scale:'1'}],185,'ease-out');
  }
  function sheet(root,selector,distance) {
    const keys=[{opacity:0,translate:'0 '+distance+'px',scale:'.978'},
      {opacity:1,translate:'0 -1px',scale:'1.002',offset:.72},
      {opacity:1,translate:'none',scale:'1'}];
    for (const node of root.querySelectorAll(selector)) {
      if (!node.querySelector('input,button,select,textarea,a,[tabindex],[contenteditable]')) {
        pulse(node,keys,260);
      }
    }
  }
  function reveal(root) {
    if (root===drop) {
      sheet(drop,'.lead > :is(.sj-mark,b,.attachmentIcon),.lead .sj-preview-words > b',10);
    } else if (root===popup) {
      sheet(popup,':scope > .row:first-child > strong, :scope > .sub, .sj-excerpt',10);
    } else if (root===menu) {
      sheet(menu,':scope > button > svg:first-child, .sj-levels > span:first-child',-6);
    } else if (!root.querySelector('[data-retry]')) {
      const dy=root.querySelector('button')?'none':'0 6px';
      pulse(root,[{opacity:.3,translate:dy},{opacity:1,translate:'none'}],175);
    }
  }
  function prune() {
    for (const [group,run] of flights) {
      if (!group.isConnected || group.closest('[hidden]')) release(group,run);
    }
    for (const node of accents.keys()) {
      if (!node.isConnected || node.closest('[hidden]')) stopAccent(node);
    }
  }
  function cancel() {
    // An input, drag or resize may start in the same turn as a click, before
    // queued view changes or aria-pressed mutations have been delivered.
    pending=false;
    lastView={project,tab};
    observer.takeRecords();
    sheets.takeRecords();
    for (const [group,run] of flights) release(group,run);
    for (const node of accents.keys()) stopAccent(node);
    clearContent();
    lastChange=-Infinity;
  }
  let visible=isOpen(), library=document.body.classList.contains('library-mode');
  function updateSheets(records) {
    const opened=isOpen(), manager=document.body.classList.contains('library-mode');
    const entering=opened && (!visible || manager!==library);
    visible=opened;
    library=manager;
    if (!opened && !quickActive) {
      cancel();
      return;
    }
    prune();
    if (!enabled()) return;
    if (entering && !quickActive) {
      sheet(panel,library?'.sj-identity .sj-mark,.sj-title > h1':'#logo .sj-mark,#pickP .sj-project-name',7);
    }
    const showing=new Set();
    for (const {target,oldValue,type} of records) {
      if (target===document.body || target.hidden) continue;
      if (oldValue!==null || type==='childList') showing.add(target);
    }
    for (const root of showing) reveal(root);
  }
  const sheets=new MutationObserver(updateSheets);
  sheets.observe(document.body,{attributeFilter:['class']});
  for (const root of [drop,menu,popup,$('#toast'),$('#starReceipt')]) {
    if (root) sheets.observe(root,{attributeFilter:['hidden'],attributeOldValue:true,
      childList:root.id==='toast'||root.id==='starReceipt'});
  }
  document.addEventListener('pointerdown',press,true);
  document.addEventListener('visibilitychange',cancel);
  document.addEventListener('dragstart',cancel,true);
  document.addEventListener('compositionstart',e=>{composing=e.target;cancel();},true);
  document.addEventListener('compositionend',()=>{composing=null;},true);
  document.addEventListener('focusout',e=>{if (e.target===composing) composing=null;},true);
  reduce.addEventListener('change',cancel);
  forced.addEventListener('change',cancel);
  list.addEventListener('scroll',()=>{if (content.size) clearContent();},{passive:true});
  return {scheduleView,cancel,prime,favorite,ticket};
};
