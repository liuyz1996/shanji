  const controls=(()=>{
    const panel=$('keyPanel'),button=$('keySettings'),demo=$('tryKey');
    const defaults={key:'Alt',mode:'double'};
    const functions=[2,4,7,8,9,10,13,14,15,16,17,18,19,20,21,22,23,24].map(n=>'F'+n);
    const allowed=['Alt','Control','Shift',...functions];
    const names=Object.fromEntries(allowed.map(k=>[k,k==='Control'?'Ctrl':k]));
    for(const key of functions)$('fnKey').append(new Option(key,key));
    const hints={
      Alt:'浏览器可能把 Alt 留给菜单。收不到时，试试 Ctrl 或 F8。',
      Control:'Ctrl ＋ 左键也常用于多选。连按 Ctrl 可能与系统定位指针冲突。',
      Shift:'Shift ＋ 左键也常用于选区，按 Shift 还可能切换输入法。',
      fn:'仅测试当前页面能否收到按键。系统或其他应用仍可能占用此键。'
    };
    const storage='shanji-intent-keys-v1|'+location.pathname;
    let chosen=defaults,preview=null,keyTarget=null,practiceId=null;
    function valid(data){
      return data&&allowed.includes(data.key)&&['double','hold'].includes(data.mode);
    }
    try{
      const stored=JSON.parse(localStorage.getItem(storage));
      if(valid(stored))chosen={key:stored.key,mode:stored.mode};
    }catch{}
    let keys=SJPress.create(chosen),practice=SJPress.create(chosen),probe=null,feedbackTimer;
    function feedback(message='',status=''){
      clearTimeout(feedbackTimer);
      if(!preview)return;
      const key=names[preview.key];
      const gesture=preview.mode==='double'?'连按两下 '+key:'长按 '+key+' 再松手';
      $('keyTest').dataset.status=status;
      $('keyFeedback').textContent=message||('试按 · '+gesture+'，或按住 '+key+' 左击这里');
      if(status==='passed')feedbackTimer=setTimeout(()=>feedback(),1700);
    }
    function probeKey(e){
      if(!probe||e.key==='Escape')return;
      const now=performance.now(),downEvent=e.type==='keydown';
      const hit=downEvent?probe.down(e,now):probe.up(e,now);
      if(e.key!==preview.key){feedback();return;}
      if(!e.ctrlKey&&!e.metaKey&&(preview.key==='Alt'||functions.includes(preview.key)))e.preventDefault();
      if(e.repeat)return;
      if(hit){feedback(preview.mode==='double'?'已识别两次按键 · 仅测试':'已识别长按松开 · 仅测试','passed');return;}
      const state=probe.state(now);
      if(state.waiting){
        feedback('再按一下 '+names[preview.key],'waiting');
        feedbackTimer=setTimeout(()=>feedback(),365);
      }else if(state.held){
        feedback(preview.mode==='hold'?'继续按住，等到提示再松开':'已按下 '+names[preview.key],'waiting');
        if(preview.mode==='hold')feedbackTimer=setTimeout(()=>{
          if(probe?.state().held)feedback('现在可以松开','ready');
        },520);
      }else if($('keyTest').dataset.status!=='passed')feedback();
    }
    function reset(){
      keys.reset();practice.reset();practiceId=null;
      if(probe){probe.reset();feedback();}
      demo.classList.remove('held');
    }
    function labels(){
      for(const n of all('.boundName'))n.textContent=names[chosen.key];
      const label=chosen.mode==='double'?'连按两下':'长按松开';
      $('repeatLabel').textContent=label;
      demo.title=chosen.mode==='double'?'也可以双击这个屏幕按键试用':'也可以按住这个屏幕按键约半秒再松开';
      button.title='按键设置 · '+label+' '+names[chosen.key];
      document.body.dataset.bind=chosen.key;document.body.dataset.method=chosen.mode;
    }
    function draw(){
      for(const n of all('[data-bind-key]'))down(n,n.dataset.bindKey===preview.key);
      for(const n of all('[data-bind-mode]'))down(n,n.dataset.bindMode===preview.mode);
      $('fixedTip').querySelector('span').textContent='按住 '+names[preview.key]+' ＋ 鼠标左键，收下指向的内容。';
      $('fnKey').value=functions.includes(preview.key)?preview.key:'';
      $('fnKey').classList.toggle('selected',functions.includes(preview.key));
      $('keyRisk').textContent=hints[preview.key]||hints.fn;
      probe=SJPress.create(preview);feedback();
    }
    function close(focus=true){
      if(panel.hidden)return;
      reset();probe=null;clearTimeout(feedbackTimer);panel.hidden=true;$('keyShade').hidden=true;preview=null;
      button.setAttribute('aria-expanded','false');
      if(focus&&keyTarget?.isConnected)keyTarget.focus({preventScroll:true});
      keyTarget=null;
    }
    function open(replay=null){
      if(!replay&&(m.review||floating()||wechat.active()||slider||modal()))return;
      if(!panel.hidden){close();return;}
      stopTimers();stopSlide();quiet();reset();
      keyTarget=document.activeElement;preview=valid(replay)?{...replay}:{...chosen};
      $('keyShade').hidden=false;panel.hidden=false;button.setAttribute('aria-expanded','true');
      draw();
      if(!replay)(panel.querySelector('[data-bind-key][aria-pressed=true]')||$('fnKey')).focus({preventScroll:true});
    }
    for(const n of all('[data-bind-key]'))n.onclick=()=>{preview.key=n.dataset.bindKey;draw();};
    for(const n of all('[data-bind-mode]'))n.onclick=()=>{preview.mode=n.dataset.bindMode;draw();};
    $('fnKey').onchange=e=>{preview.key=e.target.value;draw();};
    $('keyApply').onclick=()=>{
      if(!valid(preview))return;
      chosen={...preview};keys=SJPress.create(chosen);practice=SJPress.create(chosen);
      let saved=false;
      try{
        const settings=JSON.stringify(chosen);
        localStorage.setItem(storage,settings);saved=localStorage.getItem(storage)===settings;
      }catch{}
      labels();close();if(!saved)notice('按键已应用，浏览器只能保留到本次关闭前');
    };
    button.onclick=()=>open();$('keyEdit').onclick=()=>open();
    for(const id of ['keyClose','keyCancel','keyShade'])$(id).onclick=()=>close();
    $('lab').addEventListener('click',e=>{
      if(!panel.hidden&&e.target.closest('button')!==button&&!e.target.closest('#annotate'))close(false);
    },true);
    function busy(){
      return m.review||floating()||slider||wechat.active()||!panel.hidden||!$('guide').hidden||!$('popupMenu').hidden;
    }
    function eligible(e){
      return e.key===chosen.key&&!e.isComposing&&!e.getModifierState?.('AltGraph')&&
        !e.metaKey&&(!e.ctrlKey||chosen.key==='Control')&&(!e.altKey||chosen.key==='Alt')&&(!e.shiftKey||chosen.key==='Shift');
    }
    function useClipboard(){
      reset();collect(clip,currentPoint());
    }
    document.addEventListener('keydown',e=>{
      if(!panel.hidden&&!m.review){
        probeKey(e);
        if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();return;}
        if(e.key==='Tab'){
          const a=all('#keyPanel button');
          if(e.shiftKey&&e.target===a[0]){e.preventDefault();a.at(-1).focus();}
          else if(!e.shiftKey&&e.target===a.at(-1)){e.preventDefault();a[0].focus();}
        }
        return;
      }
      if(busy()||e.isComposing||e.keyCode===229){reset();return;}
      keys.down(e,performance.now());
      if(eligible(e)&&(e.key==='Alt'||functions.includes(e.key)))e.preventDefault();
      if(!modal())transferFocused(e);
    },true);
    document.addEventListener('keyup',e=>{
      if(!panel.hidden&&!m.review){probeKey(e);return;}
      if(busy()||e.isComposing||e.keyCode===229){reset();return;}
      if(eligible(e)&&(e.key==='Alt'||functions.includes(e.key)))e.preventDefault();
      if(keys.up(e,performance.now()))useClipboard();
    },true);
    let skipClick=null;
    document.addEventListener('pointerdown',e=>{
      skipClick=null;
      if(!panel.hidden&&!m.review&&probe){
        const held=probe.pointer(e.button,performance.now());
        if(held&&e.button===0&&e.target.closest('#keyTest')){
          e.preventDefault();feedback('已识别 '+names[preview.key]+' ＋ 左键 · 仅测试','passed');
        }
        return;
      }
      if(!e.target.closest('#tryKey'))practice.reset();
      if(busy()){reset();return;}
      const held=keys.pointer(e.button,performance.now());
      if(!held||e.button!==0||e.isPrimary===false||e.metaKey||
        (e.ctrlKey&&chosen.key!=='Control')||(e.altKey&&chosen.key!=='Alt')||
        (e.shiftKey&&chosen.key!=='Shift'))return;
      if(!e.target.closest('#samples [data-sample],#draft,#grabText,#clipTray,#docInsert')||e.target.closest('#clipClear,#docInsert button'))return;
      e.preventDefault();e.stopImmediatePropagation();
      skipClick=e.target;
      const item=targetAt(e);
      if(!item)return;
      const box=e.target.closest('#sourceApp,#editor')?.getBoundingClientRect();
      const x=box&&box.left>430?box.left-210:e.clientX;
      collect(item,{x,y:e.clientY});
    },true);
    document.addEventListener('click',e=>{
      if(!skipClick)return;
      const target=skipClick;skipClick=null;
      if(target===e.target||target.contains(e.target)||e.target.contains(target)){
        e.preventDefault();e.stopImmediatePropagation();
      }
    },true);
    for(const name of ['blur','pagehide'])window.addEventListener(name,reset);
    for(const name of ['visibilitychange','compositionstart','compositionend','pointercancel','wheel'])
      document.addEventListener(name,reset,true);
    // The on-screen key replays the same recognizer for browsers that reserve Alt.
    const simulated=()=>({key:chosen.key,code:'DemoKey'});
    demo.onpointerdown=e=>{
      if(e.button!==0||!e.isPrimary||busy())return;
      e.preventDefault();demo.setPointerCapture(e.pointerId);practiceId=e.pointerId;
      demo.classList.add('held');practice.down(simulated(),performance.now());
    };
    demo.onpointerup=e=>{
      if(e.pointerId!==practiceId)return;
      practiceId=null;demo.classList.remove('held');
      if(busy()||!demo.contains(document.elementFromPoint(e.clientX,e.clientY))){practice.reset();return;}
      if(practice.up(simulated(),performance.now()))useClipboard();
    };
    demo.onlostpointercapture=()=>{if(practiceId!==null)reset();};
    demo.onkeydown=e=>{
      if(!['Enter',' '].includes(e.key)||busy())return;
      e.preventDefault();if(!e.repeat)practice.down(simulated(),performance.now());
    };
    demo.onkeyup=e=>{
      if(!['Enter',' '].includes(e.key)||busy())return;
      e.preventDefault();if(practice.up(simulated(),performance.now()))useClipboard();
    };
    labels();
    return {reset,close,restore:open,snapshot:()=>preview?{...preview}:null,get key(){return names[chosen.key];},get double(){return chosen.mode==='double';}};
  })();
