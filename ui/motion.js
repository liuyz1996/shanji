// Local desktop transitions. The selection and the card set always commit
// synchronously. Animation never owns focus, input, routing or persistence.
window.mountSwitchMotion = function (panel, frame) {
  const nav = panel.querySelector('nav');
  const projectsBar = panel.querySelector('.sj-projects');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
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
    return supported && !reduce.matches && !document.hidden && !drag &&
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
      if (glyph) ink.append(glyph.cloneNode(true));
      ink.dataset.caption=button.textContent;
      layer.append(ink);
    }
    return layer;
  }

  function prepare(group, kind, base, from, to, target) {
    if (kind==='ink') {
      return {layer:inkLayer(group,base),keys:[{clipPath:clip(from,base)},{clipPath:clip(to,base)}]};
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
    else run.layer.remove();
    run.player.cancel();
  }
  function move(group, first, target, kind) {
    const current=flights.get(group);
    if (!enabled() || !group?.isConnected || !target || !first || first===target) {
      if (current) release(group,current);
      return;
    }
    const box=group.getBoundingClientRect();
    const to=rectOf(target,box);
    const from=current ? pointAt(current) : rectOf(first,box);
    if (current) release(group,current);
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
    pending=false;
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
      if (record.oldValue!=='true' || !old.isConnected || old.getAttribute('aria-pressed')!=='false') continue;
      const group=old.parentElement;
      if (!group?.matches(segments) || handled.has(group)) continue;
      handled.add(group);
      const active=group.querySelector(':scope > button[aria-pressed=true]');
      move(group,old,active,group.matches('.record-purpose')?'record':'ink');
    }
  }
  const observer=new MutationObserver(changed);
  for (const root of [drop,menu,popup]) {
    observer.observe(root,{subtree:true,attributes:true,attributeFilter:['aria-pressed'],attributeOldValue:true});
  }
  function cancel() {
    for (const [group,run] of flights) release(group,run);
    for (const a of accents.values()) a.cancel();
    accents.clear();
    clearContent();
    lastChange=-Infinity;
  }

  function press(e) {
    if (e.button || !enabled()) return;
    const button=e.target.closest('button');
    if (!button || !button.matches('nav [data-tab], .sj-folder, [data-purpose], .sj-options button')) return;
    const icon=button.querySelector('svg')||button.querySelector('small');
    if (!icon) return;
    accents.get(icon)?.cancel();
    const a=icon.animate([{scale:'1'},{scale:'.83',offset:.28},{scale:'1'}],
      {duration:185,easing:'ease-out'});
    accents.set(icon,a);
    a.onfinish=a.oncancel=()=>{if(accents.get(icon)===a) accents.delete(icon);};
  }
  document.addEventListener('pointerdown',press,true);
  document.addEventListener('visibilitychange',cancel);
  reduce.addEventListener('change',cancel);
  list.addEventListener('scroll',()=>{if (content.size) clearContent();},{passive:true});
  return {scheduleView,cancel,prime};
};
