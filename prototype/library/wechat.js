  // Simulated WeChat is an isolated source. Only this bundled image can reach
  // the screenshot handoff. No screen, clipboard or file API is requested.
  const wechat=(()=>{
    const host=$('wxStage'),area=$('wxCrop'),image=$('wxImage'),outline=$('wxSelection');
    const trigger=$('wechatShot'),done=$('wxDone'),hint=$('wxHint');
    const baseHint=hint.textContent,full=[0,0,1200,630];
    const inactive=[win,$('edgeTab'),$('editor'),$('deskHint'),$('sourceApp')];
    let rect=full.slice(),drag=null,prior=null,caret=null,before=null,session=0;
    const active=()=>!host.hidden;
    const selecting=()=>active()&&host.dataset.phase==='select';
    const valid=v=>Array.isArray(v)&&v.length===4&&v.every(Number.isSafeInteger)&&
      v[0]>=0&&v[1]>=0&&v[2]>0&&v[3]>0&&v[0]+v[2]<=full[2]&&v[1]+v[3]<=full[3];
    function paint(v){
      rect=valid(v)?v.slice():full.slice();
      const [x,y,w,h]=rect,pc=(a,m)=>100*a/m+'%';
      Object.assign(outline.style,{left:pc(x,1200),top:pc(y,630),width:pc(w,1200),height:pc(h,630)});
      const l=pc(x,1200),t=pc(y,630),r=pc(x+w,1200),b=pc(y+h,630);
      area.style.setProperty('--wx-mask','polygon(evenodd,0 0,100% 0,100% 100%,0 100%,0 0,'+
        [l+' '+t,r+' '+t,r+' '+b,l+' '+b,l+' '+t].join(',')+')');
      $('wxSize').textContent=w+' × '+h;
      $('wxReset').disabled=w===1200&&h===630;
      hint.textContent=baseHint;
    }
    function locate(e){
      const b=area.getBoundingClientRect();
      return [bounds(Math.round((e.clientX-b.left)/b.width*1200),0,1200),
        bounds(Math.round((e.clientY-b.top)/b.height*630),0,630)];
    }
    for(const key of ['nw','n','ne','e','se','s','sw','w']){
      const knob=el('i','wxGrip');
      knob.dataset.grip=key;
      Object.assign(knob.style,{left:key.includes('w')?'0':key.includes('e')?'100%':'50%',
        top:key.includes('n')?'0':key.includes('s')?'100%':'50%',cursor:key+'-resize'});
      outline.append(knob);
    }
    function move(e){
      if(!drag||drag.id!==e.pointerId)return;
      const [x,y]=locate(e),[ox,oy,w,h]=drag.original;
      const k=drag.grip;
      if(!drag.moved&&Math.hypot(e.clientX-drag.left,e.clientY-drag.top)<4)return;
      drag.moved=true;
      const a=k?(k.includes('w')?ox+w:ox):drag.anchor[0];
      const b=k?(k.includes('n')?oy+h:oy):drag.anchor[1];
      const p=k&&!/[we]/.test(k)?ox+w:x;
      const q=k&&!/[ns]/.test(k)?oy+h:y;
      if(Math.abs(a-p)<12||Math.abs(b-q)<12)return;
      paint([Math.min(a,p),Math.min(b,q),Math.abs(a-p),Math.abs(b-q)]);
    }
    function release(abort=false){
      const d=drag;if(!d)return;
      drag=null;
      if(area.hasPointerCapture(d.id))area.releasePointerCapture(d.id);
      if(abort)paint(d.original);
    }
    area.onpointerdown=e=>{
      if(!selecting()||m.review||drag||!e.isPrimary||e.button!==0)return;
      e.preventDefault();
      area.setPointerCapture(e.pointerId);
      drag={id:e.pointerId,grip:e.target.dataset.grip||'',anchor:locate(e),left:e.clientX,top:e.clientY,original:rect.slice()};
    };
    area.onpointermove=move;
    area.onpointerup=e=>{if(drag?.id===e.pointerId){move(e);release();}};
    area.onlostpointercapture=area.onpointercancel=e=>{if(drag?.id===e.pointerId)release(true);};
    window.addEventListener('blur',()=>release(true));
    function picture(v){
      const [x,y,w,h]=v;
      const canvas=document.createElement('canvas');
      canvas.width=w;canvas.height=h;
      const context=canvas.getContext('2d');
      context.drawImage(image,x,y,w,h,0,0,w,h);
      const png=canvas.toDataURL('image/png');
      const size=(png.length-png.indexOf(',')-1)*3/4-(png.endsWith('==')?2:png.endsWith('=')?1:0);
      if(!png.startsWith('data:image/png;base64,')||size>1000000)throw Error('Invalid demo crop');
      return {png,width:w,height:h,bytes:size,info:w+' × '+h+' · '+Math.max(1,Math.ceil(size/1000))+' KB'};
    }
    function phase(value){
      host.dataset.phase=value;
      host.setAttribute('aria-modal',String(value==='select'));
      document.body.classList.toggle('wxPicking',value==='pick');
      $('wxTools').inert=value==='pick';
    }
    function open(options={}){
      if(active()||slider)return;
      if(!options.replay){
        if(m.review)return;
        if(floating()){
          $('capQuery').focus({preventScroll:true});
          notice('请先完成当前导入，或按 Esc 取消');
          return;
        }
        hideHelp();hideMenu();quiet();
      }
      stopTimers();stopSlide();
      session++;
      prior=options.prior||null;
      caret=options.caret||((prior===draft)?[draft.selectionStart,draft.selectionEnd,draft.scrollTop]:null);
      for(const n of inactive)n.inert=true;
      $('desktop').hidden=false;
      $('wxShield').hidden=false;
      document.body.classList.add('wxDemo');
      down(trigger,true);
      host.hidden=false;
      host.scrollTop=0;
      paint(options.rect);
      phase(options.phase==='pick'?'pick':'select');
      if(!options.replay)host.focus({preventScroll:true});
    }
    function end(refocus=true){
      if(!active())return;
      release();session++;
      const target=prior,saved=caret;
      prior=null;caret=null;
      host.hidden=true;host.removeAttribute('data-phase');
      $('wxShield').hidden=true;
      for(const n of inactive)n.inert=false;
      down(trigger,false);
      document.body.classList.remove('wxDemo','wxPicking');
      $('desktop').hidden=m.state==='shown'&&!m.dock;
      if(refocus&&!m.review){
        const next=target?.isConnected&&target.getClientRects().length?target:trigger;
        next.focus({preventScroll:true});
        if(next===draft&&saved){
          draft.setSelectionRange(saved[0],saved[1]);draft.scrollTop=saved[2];trackCursor();
        }
      }
    }
    function source(){
      return {id:-1,scene:'chat',kind:'screenshot',title:'微信截图',client:'宏达科技',
        text:'微信截图 · 12V 电源输入保护与滤波',shot:picture(rect)};
    }
    async function finish(){
      if(!selecting()||m.review||drag||done.disabled)return;
      const token=session;
      try{
        if(!image.complete)await image.decode();
        if(token!==session||!selecting()||m.review)return;
        const item=source();
        phase('pick');
        launch([item],null,prior);
      }catch{
        if(token===session){phase('select');hint.textContent='无法生成这次截图，请恢复整图后重试';}
      }
    }
    function cancel(){
      if(m.review)return;
      if(selecting())end();
      else if(active())ui.close();
    }
    function snapshot(){
      return active()?{rect:rect.slice(),phase:host.dataset.phase,prior,caret}:null;
    }
    function begin(){
      if(m.review||slider)return;
      const target=before||document.activeElement;
      before=null;
      if(active()){cancel();return;}
      open({prior:target===document.body?null:target});
    }
    // Switch directly to the manager, desktop or help even during selection.
    $('lab').addEventListener('click',e=>{
      if(!m.review&&active()&&e.target.closest('#workScene,#showManager,#help,#launchCapture'))cancel();
    },true);
    trigger.onpointerdown=()=>{before=document.activeElement;};
    trigger.onclick=begin;
    done.onclick=finish;
    $('wxCancel').onclick=cancel;
    $('wxReset').onclick=()=>{paint(full);host.focus({preventScroll:true});};
    $('wxShield').onclick=cancel;
    area.ondblclick=finish;
    host.oncontextmenu=e=>{e.preventDefault();cancel();};
    document.addEventListener('keydown',e=>{
      if(m.review||e.isComposing||e.keyCode===229)return;
      if(!active() && !floating() && !modal() && e.altKey&&!e.ctrlKey&&!e.shiftKey&&!e.metaKey&&e.code==='KeyA'){
        e.preventDefault();e.stopImmediatePropagation();
        if(!e.repeat){before=null;begin();}
        return;
      }
      if(!selecting())return;
      if(e.key==='Escape'){
        e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)cancel();
      }else if(e.key==='Enter'&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&
        (e.target===host||e.target===done||e.target===trigger||e.target===document.body)){
        e.preventDefault();e.stopImmediatePropagation();if(!e.repeat)finish();
      }
    },true);
    return {active,open,end,snapshot,source,selecting};
  })();
