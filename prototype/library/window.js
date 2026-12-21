// Only the manager changes its geometry or docking state. Capture has its own lifetime.
  const bounds=(x,min,max)=>Math.max(min,Math.min(x,max));
  function layout(){
    const compact=isTiny();
    const noSide=compact || m.side==='no'||m.view==='columns'&&m.side==='auto';
    const noPreview=isSlim()||!m.inspector||m.view==='columns'&&win.clientWidth<890;
    const sideDrawer=compact&&m.drawer==='side';
    const detailDrawer=isSlim()&&m.drawer==='preview';
    $('side').hidden=noSide&&!sideDrawer;
    $('preview').hidden=noPreview&&!detailDrawer;
    win.classList.toggle('noSide',noSide);
    win.classList.toggle('noPreview',noPreview);
    $('side').classList.toggle('drawer',sideDrawer);
    $('preview').classList.toggle('drawer',detailDrawer);
    $('railShade').hidden=!sideDrawer&&!detailDrawer;
    down($('togglePreview'),!$('preview').hidden);
    down($('sidebarToggle'),!$('side').hidden);
    win.style.setProperty('--navWidth',noSide?'0px':(win.clientWidth>1150?'211px':'186px'));
    win.style.setProperty('--infoWidth',noPreview?'0px':(win.clientWidth>1150?'292px':'252px'));
  }
  function setRect(rect){
    const w=stage.clientWidth,h=stage.clientHeight;
    const width=bounds(rect.width,Math.min(550,w),w);
    const height=bounds(rect.height,Math.min(374,h),h);
    m.rect={x:bounds(rect.x,0,w-width),y:bounds(rect.y,0,h-height),width,height};
    const {x,y}=m.rect;
    Object.assign(win.style,{left:Math.round(x)+'px',top:Math.round(y)+'px',width:Math.round(width)+'px',height:Math.round(height)+'px'});
    layout();
  }
  function homeRect(){
    const w=stage.clientWidth,h=stage.clientHeight;
    const width=w<=700?w:Math.min(1312,w-Math.min(100,Math.round(w*.072)));
    const height=h<=560||w<=700?h:Math.min(856,h-Math.round(h*.075));
    return {x:(w-width)/2,y:(h-height)/2,width,height};
  }
  function resizeToFit(){
    const w=stage.clientWidth,h=stage.clientHeight;
    if(!w||!h)return;
    const normal=homeRect();
    const base=m.max?{x:0,y:0,width:w,height:h}:m.custom&&m.rect?{...m.rect}:normal;
    if(m.dock==='left')base.x=0;
    if(m.dock==='right')base.x=w-base.width;
    if(m.dock==='top')base.y=0;
    if(m.dock==='bottom')base.y=h-base.height;
    setRect(base);
  }
  function syncWindows(){
    win.hidden=m.state!=='shown';
    win.classList.toggle('maximized',m.max);
    $('desktop').hidden=m.state==='shown'&&!m.dock;
    $('edgeTab').hidden=m.state!=='edge';
    setBody();
    if(!win.hidden)resizeToFit();
  }
  function stopTimers(){
    clearTimeout(timer);clearTimeout(hoverTimer);
  }
  let slide=null,slideFallback=0;
  const slideTo=()=>({left:'translateX(-102%)',right:'translateX(102%)',top:'translateY(-102%)',bottom:'translateY(102%)'})[m.dock];
  const animateOK=()=>!!win.animate&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function stopSlide(){
    clearTimeout(slideFallback);
    if(slide){slide.onfinish=null;slide.cancel();slide=null;}
  }
  function showManager(){
    if(m.review)return;
    const peek=m.state==='edge';
    stopTimers();stopSlide();m.state='shown';
    syncWindows();layout();
    if(peek&&animateOK()){
      slide=win.animate([{transform:slideTo()},{transform:'none'}],{duration:165,easing:'cubic-bezier(.18,.75,.2,1)'});
      slide.onfinish=()=>{slide=null};
    }
  }
  function hideManager(edge=false,finish=false){
    if(m.review||m.dialog)return;
    stopTimers();stopSlide();hideMenu();m.drawer='';
    if(edge && m.pin){notice('主窗已固定，取消图钉后可贴边隐藏');return;}
    if(edge){
      if(!m.dock)m.dock='right';
      if(!finish&&m.state==='shown'&&animateOK()){
        $('desktop').hidden=false;
        slide=win.animate([{transform:'none'},{transform:slideTo()}],{duration:128,easing:'cubic-bezier(.57,.05,.85,.45)'});
        // Background or heavily loaded tabs can throttle animation completion.
        // A late callback must not hide a window the user has already reopened.
        const active=slide;
        const finishDock=()=>{if(slide===active)hideManager(true,true);};
        slide.onfinish=finishDock;
        slideFallback=setTimeout(finishDock,225);
        return;
      }
      m.max=false;m.state='edge';
    }else m.state='hidden';
    syncWindows();
  }
  function scheduleHide(){
    clearTimeout(timer);
    if(!m.dock || m.pin||m.state!=='shown'||slider||dragRows.length||m.review||m.drawer||modal()||floating()||wechat.active())return;
    timer=setTimeout(()=>{
      if(m.dock&&!m.pin&&!slider&&m.state==='shown'&&!m.review&&!dragRows.length&&!m.drawer&&!modal()&&!floating()&&!wechat.active()&&
         document.activeElement!==finder&&!win.matches(':hover'))hideManager(true);
    },720);
  }
  function maximize(){
    if(m.dialog||m.review)return;
    stopSlide();m.dock='';m.max=!m.max;
    if(m.max){m.unmax=m.custom?{...m.rect}:null;m.custom=false;}
    else{m.custom=!!m.unmax;m.rect=m.unmax;}
    setBody();resizeToFit();syncWindows();
  }
  $('pinManager').onclick=()=>{
    m.pin=!m.pin;stopTimers();stopSlide();setBody();
    notice(m.pin?'主窗已固定 · 暂停自动隐藏':'已取消固定');
  };
  $('dockManager').onclick=()=>hideManager(true);
  $('hideManager').onclick=()=>hideManager(false);
  $('maxManager').onclick=maximize;
  $('showManager').onclick=showManager;
  $('workScene').onclick=()=>hideManager(false);
  win.addEventListener('pointerenter',stopTimers);
  win.addEventListener('pointerleave',scheduleHide);
  $('edgeTab').onclick=showManager;
  $('edgeTab').onpointerenter=e=>{
    clearTimeout(hoverTimer);
    if(e.pointerType==='mouse'&&!floating()&&!m.review)
      hoverTimer=setTimeout(()=>{if(!floating()&&m.state==='edge')showManager()},230);
  };
  $('edgeTab').onpointerleave=()=>clearTimeout(hoverTimer);
  function detectEdge(x,y){
    const w=stage.clientWidth,h=stage.clientHeight;
    const edges=[['left',x],['right',w-x],['top',y],['bottom',h-y]];
    edges.sort((a,b)=>a[1]-b[1]);return edges[0][1]<25?edges[0][0]:'';
  }
  function beginMove(e,resize){
    if(e.button!==0||e.isPrimary===false||m.review||m.dialog||m.max||slider||
       e.target.closest('button,input,label,select'))return;
    const parent=e.currentTarget;
    stopTimers();stopSlide();hideMenu();quiet();
    slider={x:e.clientX,y:e.clientY,rect:{...m.rect},id:e.pointerId,resize,parent,edge:m.dock,custom:m.custom};
    parent.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  function moving(e){
    if(!slider||slider.id!==e.pointerId)return;
    const dx=e.clientX-slider.x,dy=e.clientY-slider.y;
    if(!slider.moved&&Math.hypot(dx,dy)<5)return;
    slider.moved=true;
    const r={...slider.rect};
    win.classList.add('moving');
    if(slider.resize){r.width+=dx;r.height+=dy;}
    else{
      r.x+=dx;r.y+=dy;
      const a=stage.getBoundingClientRect();
      const pointerEdge=detectEdge(e.clientX-a.left,e.clientY-a.top);
      // Dock when the dragged window reaches an edge, even if the cursor is in the middle of the title bar.
      const frameEdge=Math.abs(dx)>=Math.abs(dy)?
        (dx<0 && r.x<=16?'left':dx>0 && stage.clientWidth-r.x-r.width<=16?'right':''):
        (dy<0 && r.y<=16?'top':dy>0 && stage.clientHeight-r.y-r.height<=16?'bottom':'');
      const edge=pointerEdge||frameEdge;
      slider.drop=edge;
      $('dockHint').hidden=!edge;
      if(edge)$('dockHint').dataset.edge=edge;
    }
    setRect(r);
  }
  function endMove(abort=false){
    const s=slider;if(!s)return;
    slider=null;
    if(s.parent.hasPointerCapture(s.id))s.parent.releasePointerCapture(s.id);
    $('dockHint').hidden=true;win.classList.remove('moving');
    if(!s.moved)return;
    if(abort){m.custom=s.custom;m.dock=s.edge;setRect(s.rect);}
    else{
      m.custom=true;
      m.dock=s.resize?s.edge:s.drop||'';
      if(s.resize&&['bottom','right'].includes(s.edge))m.dock='';
    }
    syncWindows();scheduleHide();
  }
  $('titlebar').onpointerdown=e=>beginMove(e,false);
  $('titlebar').ondblclick=e=>{if(!e.target.closest('button,input,label'))maximize()};
  $('resizeCorner').onpointerdown=e=>beginMove(e,true);
  document.addEventListener('pointermove',moving);
  document.addEventListener('pointerup',e=>{if(slider?.id===e.pointerId)endMove()});
  document.addEventListener('pointercancel',()=>endMove(true));
  window.addEventListener('blur',()=>endMove(true));
  new ResizeObserver(()=>{if(!slider&&m.state==='shown'){hideMenu();resizeToFit();}}).observe(stage);
  // A narrow viewport may need a different drawer after a drag or resize.
  new ResizeObserver(()=>{if(!win.hidden)layout()}).observe(win);
