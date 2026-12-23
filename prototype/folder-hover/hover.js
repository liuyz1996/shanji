let activePeek=null,planned=null,openTimer=0,closeTimer=0,muted=null,previousPoint=null,detachedDrag=null;
const targetRule='#library [data-record],.project-tabs .file-tab,#edge .etag,.shortcut[data-source]';
const overPeek=n=>n instanceof Element&&!!n.closest('#peek');
const notReady=()=>!!modal||!!capture||dragging||fileCarry||!$('#loupe').hidden||reviewing();
const visibleTarget=n=>n?.isConnected&&!!n.getClientRects().length;
function cutQueue(){
  clearTimeout(openTimer);planned=null;
}
function stay(){clearTimeout(closeTimer);closeTimer=0}
function expire(wait=210){
  if(closeTimer||!activePeek||activePeek.locked||activePeek.exiting)return;
  closeTimer=setTimeout(()=>dismiss(false),wait);
}
function disposePreview(){
  cutQueue();stay();
  const s=activePeek;
  if(s){
    cancelAnimationFrame(s.frame);
    s.anchor.classList.remove('floating-from');
    s.anchor.style.removeProperty('--lift-step');
    s.anchor.removeAttribute('aria-expanded');
  }
  activePeek=null;detachedDrag=null;
  peek.hidden=true;peek.className='';surface.replaceChildren();peekActions.replaceChildren();
  motionShell.classList.remove('follows');
  stage.classList.remove('has-preview');
}
function dismiss(suppress=false,immediate=false){
  cutQueue();stay();
  const s=activePeek;
  if(!s)return;
  if(suppress)muted=s.anchor;
  if(immediate || !visibleTarget(s.anchor)){disposePreview();return}
  if(s.exiting)return;
  const actual=boxFor(s.anchor);
  s.box.fromX=actual.cx-s.box.x-s.box.w/2;
  s.box.fromY=actual.cy-s.box.y-s.box.h/2;
  s.exiting=true;
  peek.classList.add('exiting');
  slide(s,0,disposePreview);
}
function lockPreview(on){
  const s=activePeek;if(!s)return;
  if(on&&!s.locked&&s.progress===1&&!playing){
    // Freeze the current follow offset. Pinning never shifts the button below the cursor.
    const box=boxFor(motionShell);
    motionShell.classList.remove('follows');
    place(s,box.left,box.top);
  }
  s.locked=!!on;stay();cutQueue();
  peek.classList.toggle('locked',s.locked);
  const b=$('.hold-preview',peek);
  b.setAttribute('aria-pressed',String(on));b.title=on?'取消固定预览':'固定预览';
  b.setAttribute('aria-label',b.title);
  if(on)livePoint(s,null);
}
function showPreview(node,point=null,fixed=false,manual=false){
  const meta=previewSource(node);
  if(!meta||!visibleTarget(node))return null;
  if(activePeek?.anchor===node&&!activePeek.exiting){
    stay();cutQueue();if(fixed)lockPreview(true);return activePeek;
  }
  disposePreview();
  const s={meta,anchor:node,pointer:point,locked:false,progress:0,frame:0,exiting:false};
  activePeek=s;
  composePreview(node,meta);
  node.setAttribute('aria-expanded','true');node.classList.add('floating-from');
  peek.hidden=false;stage.classList.add('has-preview');
  positionOf(s);place(s,s.box.x,s.box.y);
  lockPreview(fixed);
  if(manual)paintMotion(s,1,point);else slide(s,1);
  return s;
}
function enqueue(node,point,delay,renew=false){
  if(!renew && node===planned)return;
  cutQueue();
  planned=node;
  openTimer=setTimeout(()=>{
    if(planned!==node||notReady()||playing||!visibleTarget(node)||activePeek?.locked||muted===node)return;
    showPreview(node,previousPoint||point);
  },delay);
}
// Keep a safe corridor between a tile and the detached preview. A deliberate
// stop over a different tile can still replace the preview without a click.
function travelling(s,last,p){
  if(!last||!s.box)return false;
  const b=s.box,r=b.rect;
  const right=b.place==='right';
  if(!right&&b.place!=='left')return false;
  const sign=right?1:-1,dx=(p.x-last.x)*sign;
  if(dx<=.25)return false;
  const start=right?r.right:r.left,end=right?b.x:b.x+b.w;
  const f=clamp((p.x-start)/(end-start||1),0,1);
  return (p.x-start)*sign>=-2 && (end-p.x)*sign>=-24 &&
    p.y>=r.top*(1-f)+b.y*f-33 && p.y<=r.bottom*(1-f)+(b.y+b.h)*f+33;
}
function hoverAt(target,point){
  if(notReady()||playing||detachedDrag)return;
  const last=previousPoint;previousPoint=point;
  const node=target instanceof Element?target.closest(targetRule):null;
  if(node!==muted)muted=null;
  let s=activePeek;
  if(s&&!visibleTarget(s.anchor)){disposePreview();s=null}
  if(s?.locked&&!s.exiting)return;
  if(s&&overPeek(target)){
    stay();cutQueue();
    if(s.exiting){s.exiting=false;peek.classList.remove('exiting');slide(s,1)}
    return;
  }
  if(!preferences.active||(node&&node===muted)){cutQueue();expire();return}
  if(node&&node===s?.anchor){
    stay();cutQueue();
    if(s.exiting){s.exiting=false;peek.classList.remove('exiting');slide(s,1)}
    livePoint(s,point);return;
  }
  if(node&&s?.exiting){disposePreview();s=null}
  const crossing=s&&travelling(s,last,point);
  if(node){
    stay();enqueue(node,point,crossing?345:preferences.delay,crossing);return;
  }
  cutQueue();if(crossing)stay();expire(crossing?385:218);
}
function fitPinnedPreview(){
  if(playing)return;
  const s=activePeek;
  detachedDrag=null;
  if(!s?.locked||s.exiting||!visibleTarget(s.anchor)){disposePreview();return}
  // A docked preview can choose a new side. A manually placed one keeps its
  // relative position in the space available after the viewport changes.
  const prior=s.box;
  const across=prior.x/Math.max(1,prior.viewWidth-prior.w);
  const down=prior.y/Math.max(1,prior.viewHeight-prior.h);
  cancelAnimationFrame(s.frame);s.frame=0;
  const b=positionOf(s);
  if(s.moved)place(s,(b.viewWidth-b.w)*across,(b.viewHeight-b.h)*down);
  else place(s,b.x,b.y);
  paintMotion(s,1,null);
}
function hookPreview(){
  window.addEventListener('pointerdown',e=>{
    if(e.pointerType==='touch')document.body.classList.add('touch-mode');
    else if(e.pointerType==='mouse')document.body.classList.remove('touch-mode');
  },true);
  window.addEventListener('pointermove',e=>{
    if(detachedDrag){
      const d=detachedDrag;
      if(e.pointerId!==d.id)return;
      if(e.pointerType==='mouse'&&!(e.buttons&1)){detachedDrag=null;return}
      if(!d.moved&&Math.hypot(e.clientX-d.x,e.clientY-d.y)<4)return;
      if(!d.moved){d.moved=true;d.s.moved=true;lockPreview(true)}
      if(d.s===activePeek)place(d.s,d.left+e.clientX-d.x,d.top+e.clientY-d.y);
      return;
    }
    if(e.pointerType!=='touch'&&!e.buttons)hoverAt(e.target,viewPoint(e));
  });
  const release=e=>{
    if(!detachedDrag||e.pointerId===undefined||e.pointerId===detachedDrag.id)detachedDrag=null;
  };
  peek.addEventListener('lostpointercapture',release);
  window.addEventListener('blur',release);
  window.addEventListener('pointerup',release,true);
  window.addEventListener('pointercancel',release,true);
  peek.addEventListener('pointerdown',e=>{
    if(e.button!==0||detachedDrag||e.target.closest('button')||!e.target.closest('.peek-head')||!activePeek||playing||reviewing())return;
    const s=activePeek;
    peek.setPointerCapture(e.pointerId);
    detachedDrag={id:e.pointerId,x:e.clientX,y:e.clientY,s,left:s.box.x,top:s.box.y,moved:false};
  });
  document.addEventListener('pointerdown',e=>{
    if(playing||reviewing()||e.target.closest('#annotate,#notes,[data-form-review]'))return;
    cutQueue();
    if(e.target.closest('.alt-eye')||overPeek(e.target))return;
    if(activePeek&&(!activePeek.locked||e.target.closest('.file-tab,.material,.task-line,.category')))disposePreview();
  },true);
  document.addEventListener('click',e=>{
    if(reviewing()||playing)return;
    const b=e.target.closest('[data-peek],[data-preview-open]');
    if(!b)return;
    e.preventDefault();e.stopImmediatePropagation();
    if(b.hasAttribute('data-preview-open')){
      const node=b.closest('[data-record]');if(node)showPreview(node,null,true);
    }else if(activePeek)runCommand(b.dataset.peek,b,activePeek);
  },true);
  window.addEventListener('keydown',e=>{
    if(playing||reviewing()||e.isComposing||e.repeat)return;
    if(e.key==='Escape'&&activePeek){
      e.preventDefault();e.stopImmediatePropagation();
      const returnTo=overPeek(document.activeElement)?activePeek.anchor:null;
      dismiss(true,true);returnTo?.focus({preventScroll:true});return;
    }
    if(notReady())return;
    if(e.key===' '&&e.target.matches(targetRule)){
      e.preventDefault();e.stopImmediatePropagation();showPreview(e.target,null,true);
      $('.hold-preview',peek)?.focus({preventScroll:true});
    }
  },true);
  stage.addEventListener('pointerleave',()=>{if(!playing&&!reviewing()&&!activePeek?.locked){cutQueue();expire()}});
  window.addEventListener('blur',()=>{if(!playing&&!reviewing()&&!activePeek?.locked)disposePreview()});
  window.addEventListener('resize',fitPinnedPreview);
  stage.addEventListener('scroll',e=>{
    if(playing||reviewing()||overPeek(e.target))return;
    cutQueue();
    if(activePeek&&!activePeek.locked)disposePreview();
  },true);
}
