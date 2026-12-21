/* One capture surface, independent from the library selection. */
window.CaptureUI = (() => {
  'use strict';
  const modes = {type:'打字', wheel:'快投', columns:'分栏'};
  const node = (tag,cls,text) => {
    const n=document.createElement(tag);
    if(cls)n.className=cls;
    if(text!==undefined)n.textContent=text;
    return n;
  };
  const icon = (name,size=16) => {
    const n=node('i','cap-icon');
    n.innerHTML=glyph(name,size);
    return n;
  };
  function button(cls,name,click) {
    const b=node('button',cls);
    b.type='button';b.title=name;b.setAttribute('aria-label',name);
    b.onclick=click;
    return b;
  }
  function mount({root,stage,getModel,onSubmit,onClose}) {
    root.hidden=true;
    root.setAttribute('role','dialog');
    root.setAttribute('aria-label','闪记快速导入');
    root.dataset.reviewLabel ||= '快捷导入窗';
    root.innerHTML=`
      <div class="cap-head" data-review-label="导入来源预览">
        <img id="capShot" alt="刚完成的微信截图" data-review-label="微信截图缩略图" hidden>
        <span class="cap-mark">${glyph('bolt',19)}</span>
        <div class="cap-preview"><small id="capFrom"></small><div id="capText"></div></div>
        <button type="button" id="capCancel" aria-label="取消导入" title="取消导入 (Esc)">${glyph('close')}</button>
      </div>
      <div class="cap-modes" role="group" aria-label="导入方式" data-review-label="浮窗导入方式"></div>
      <div class="cap-input" data-review-label="导入分类搜索框">
        ${glyph('search')}<button type="button" hidden id="capScope"></button>
        <input id="capQuery" type="text" maxlength="80" autocomplete="off" spellcheck="false"
          aria-label="搜索分类" role="combobox" aria-controls="capChoices" aria-autocomplete="list">
        <button type="button" id="capClear" aria-label="清空搜索" hidden>${glyph('close',14)}</button>
      </div>
      <div id="capChoices" role="listbox" aria-label="匹配的分类" data-review-label="导入候选列表"></div>
      <button type="button" id="capCreate" hidden data-review-label="新建导入分类"></button>
      <div id="capWheel" hidden data-review-label="方向快投"></div>
      <div id="capColumns" hidden data-review-label="分栏选取"></div>
      <div class="cap-status" role="status"></div>
      <div class="cap-bottom">
        <div class="cap-uses" role="group" aria-label="收集用途" data-review-label="导入用途"></div>
        <button id="capUnsorted" type="button" data-review-label="先放未分类">先放未分类</button>
      </div>`;
    const $=s=>root.querySelector(s);
    const q=$('#capQuery'), results=$('#capChoices'), make=$('#capCreate'), wheel=$('#capWheel'),
      columns=$('#capColumns'), status=$('.cap-status'), chip=$('#capScope');
    let mode='type', source=null, point=null, scope=null, purpose='资料', all=false;
    let searchMemory=null, columnMemory=null;
    let composing=false, sending=false, gesture=null, options=[], selected=0, data=null, draft=null;
    const focus=()=>{if(source && !root.closest('[inert]'))q.focus({preventScroll:true});};
    const model=()=>({...getModel(),scope,all});
    const available=()=>source && !root.hidden && !root.closest('[inert]');
    const children=p=>getModel().projects.filter(row=>row.parent===p);
    const folder=p=>{
      const i=icon('folder',17);
      i.style.color=folders[p.color];return i;
    };
    for(const [key,name] of Object.entries(modes)){
      const b=button('',name,()=>setMode(key));
      b.dataset.mode=key;b.append(icon({type:'key',wheel:'target',columns:'sidebar'}[key]),name);
      $('.cap-modes').append(b);
    }
    for(const [label,key] of [['资料','folder'],['待办','circ'],['收藏','star']]){
      const b=button('',label,()=>{purpose=label;syncButtons();focus();});
      b.dataset.purpose=label;b.append(icon(key,15),label);
      $('.cap-uses').append(b);
    }
    function syncButtons(){
      for(const b of root.querySelectorAll('[data-mode],[data-purpose]')){
        b.setAttribute('aria-pressed',String(b.dataset.mode===mode||b.dataset.purpose===purpose));
      }
    }
    function place(){
      if(!source)return;
      const rect=stage.getBoundingClientRect();
      const sx=rect.width/stage.offsetWidth||1, sy=rect.height/stage.offsetHeight||1;
      const w=stage.clientWidth,h=stage.clientHeight,gap=8;
      root.style.width=Math.max(1,Math.min(392,w-gap*2))+'px';
      const fullHeight=Math.max(1,Math.min(492,h-gap*2));
      root.style.height=fullHeight+'px';
      let x=point?(point.x-rect.left)/sx-stage.clientLeft:w/2;
      let y=point?(point.y-rect.top)/sy-stage.clientTop:h/2;
      if(source.shot){
        const card=stage.querySelector('#wxStage').getBoundingClientRect();
        const side=(card.left-rect.left)/sx;
        if(side>=root.offsetWidth+gap+12){
          x=side-16-root.offsetWidth/2;
          y=(card.top+card.height/2-rect.top)/sy;
        }
      }
      const fit=(v,size,max)=>Math.round(Math.max(gap,Math.min(v,max-size-gap)))+'px';
      root.style.left=fit(x-root.offsetWidth/2,root.offsetWidth,w);
      // Keep the search field stationary when the list shrinks. Only the lower edge moves.
      root.style.top=fit(y-(mode==='wheel'?wheel.offsetTop+wheel.offsetHeight/2:fullHeight/2),fullHeight,h);
      if(mode==='type'&&!all&&(scope||q.value.trim())){
        const used=Array.from(results.children).reduce((sum,row)=>sum+row.offsetHeight,0);
        const chrome=fullHeight-results.clientHeight;
        const desired=chrome+Math.max(34,used)+6;
        root.style.height=Math.min(fullHeight,desired)+'px';
      }
    }
    new ResizeObserver(place).observe(stage);
    function open(args){
      endGesture();
      source=args.source;point=args.point||null;
      purpose='资料';composing=false;
      const link=source.kind==='file'||source.kind==='image';
      $('#capFrom').textContent=[source.client,link?'仅关联原件':source.title].filter(Boolean).join(' · ')||'快速收集';
      const fileName=[source.title,source.text].find(v=>/\.[a-z\d]{1,10}$/i.test(v||''));
      $('#capText').textContent=link?(fileName||source.title||source.text):source.text||source.title;
      root.toggleAttribute('data-shot',!!source.shot);
      $('#capShot').hidden=!source.shot;
      if(source.shot){
        $('#capShot').src=source.shot.png;
        $('#capFrom').textContent='微信截图 · '+source.shot.info;
        $('#capText').textContent='收进哪个项目？';
      }
      $('#capText').title=$('#capText').textContent;
      root.hidden=false;
      searchMemory=null;columnMemory=null;
      mode=Object.hasOwn(modes,args.mode)?args.mode:'type';
      q.value='';scope=null;all=false;
      if(args.resume)resume(args.resume);
      else{render();focus();}
      place();
    }
    function dismiss(saved){
      if(!source)return;
      endGesture();source=null;searchMemory=null;columnMemory=null;
      root.hidden=true;
      q.value='';scope=null;draft=null;data=null;options=[];composing=false;
      results.replaceChildren();wheel.replaceChildren();columns.replaceChildren();
      $('#capFrom').textContent=$('#capText').textContent=$('#capText').title='';
      $('#capShot').removeAttribute('src');$('#capShot').hidden=true;
      root.removeAttribute('data-shot');
      onClose({saved,mode});
    }
    function submit(p=null,create=null){
      if(!available()||sending||composing)return;
      if(p && !getModel().projects.includes(p))return;
      sending=true;
      try{
        if(onSubmit({source,purpose,projectId:p?.id??null,draft:create})!==false)dismiss(true);
      }finally{sending=false;}
    }
    // This draft stays in memory only. The review file uses a separate allowlist.
    function snapshot(){
      return {mode,query:q.value,scopeId:scope?.id??null,purpose,all,
        picked:mode==='type'?options[selected]?.p.id:null,
        scroll:results.scrollTop,point:point?{...point}:null};
    }
    function resume(frame){
      if(!source)return;
      mode=Object.hasOwn(modes,frame.mode)?frame.mode:'type';
      if(['资料','待办','收藏'].includes(frame.purpose))purpose=frame.purpose;
      scope=getModel().projects.find(p=>p.id===frame.scopeId)||null;
      all=!!frame.all;
      q.value=mode==='type' ? frame.query||'' : '';
      render();
      if(mode==='type'){
        const i=options.findIndex(o=>o.p.id===frame.picked);
        if(i>=0)choose(i);
        results.scrollTop=frame.scroll||0;
      }
      focus();
    }
    function setMode(value){
      if(!source||source.shot||!Object.hasOwn(modes,value))return;
      if(mode===value){focus();return;}
      endGesture();
      if(mode==='type')searchMemory=snapshot();
      if(mode==='columns')columnMemory=snapshot();
      composing=false;
      const current=value==='type'?searchMemory:value==='columns'?columnMemory:null;
      resume({...current,mode:value,purpose});
    }
    function render(accepted=false){
      const changed=root.dataset.view!==mode;
      root.dataset.view=mode;
      results.hidden=mode!=='type';wheel.hidden=mode!=='wheel';columns.hidden=mode!=='columns';
      chip.hidden=true;make.hidden=true;$('#capClear').hidden=!q.value;
      q.setAttribute('aria-expanded',String(mode==='type'));
      q.removeAttribute('aria-activedescendant');
      q.placeholder=source.shot?'搜索项目或文件夹，如 宏达商务':mode==='type'?'搜索 '+getModel().projects.length+' 个分类 · 名称、首拼或编号':'输入名称，切换到搜索';
      syncButtons();
      if(mode==='type')drawSearch(accepted);
      else if(mode==='wheel')drawWheel();
      else drawColumns();
      place();
      if(changed)root.dispatchEvent(new CustomEvent('capturemodechange',{detail:{mode},bubbles:true}));
    }
    function within(parent,value='',accepted=false){
      scope=parent;all=false;q.value=value;
      render(accepted);focus();q.setSelectionRange(value.length,value.length);
    }
    function complete(p){
      if(!p||p===scope)return;
      if(children(p).length)within(p,'',data.fuzzy);
      else within(p.parent,p.name,data.fuzzy);
    }
    function choose(i,reveal=false){
      if(!options.length)return;
      selected=(i+options.length)%options.length;
      options.forEach(({row},j)=>row.setAttribute('aria-selected',String(j===selected)));
      const row=options[selected].row;
      q.setAttribute('aria-activedescendant',row.id);
      if(reveal)row.scrollIntoView({block:'nearest'});
    }
    function group(label){
      const line=node('div','cap-group',label);
      results.append(line);return line;
    }
    function option({p,hits}){
      const i=options.length;
      const row=button('cap-option',p.label+' · '+p.number,()=>{
        if(!composing){if(data.fuzzy)complete(p);else submit(p);}
      });
      row.id='cap-pick-'+p.id;row.dataset.pick=p.id;row.tabIndex=-1;row.setAttribute('role','option');
      const name=node('span','cap-label');
      p.chars.forEach((c,j)=>{
        if(c==='/')name.append(icon('next',12));
        else if(hits.has(j))name.append(node('mark','',c));
        else name.append(c);
      });
      row.append(folder(p),name,node('small','',data.fuzzy?'Tab 采纳':p.number));
      results.append(row);options.push({p,row});
    }
    function drawSearch(accepted){
      data=listFor(model(),q.value);
      const {matches,kind,fuzzy,conflict}=data;
      draft=(!matches.length||fuzzy)&&!conflict?data.draft:null;
      options=[];selected=0;results.replaceChildren();results.scrollTop=0;
      if(scope){
        chip.hidden=false;chip.replaceChildren(node('span','',scope.name),icon('close',12));
        chip.title='返回上级 · '+scope.label;q.placeholder='搜索或新建子类';
      }
      status.textContent='↑ ↓ 选择　Tab 补全　回车收下';
      if(conflict){
        group('当前限定在「'+scope.name+'」');
        const change=button('cap-change','切换客户',()=>within(null,q.value));
        change.append('改搜「'+conflict.label+'」',icon('arrow'));
        results.append(change);status.textContent='Tab 切换客户';return;
      }
      if(kind==='start'||kind==='all'){
        const more=button('cap-all','查看全部或返回常用',()=>{all=!all;render();focus();});
        more.append(all?'返回常用':'全部 '+model().projects.length,icon('next',12));
        group(all?'全部分类':'置顶').append(more);
      }else if(matches.length){
        group(accepted?'已采纳联想':fuzzy?'你可能想找':kind==='branch'?'当前分类':'匹配 '+matches.length+' 项');
      }else group(draft?'未找到匹配的分类':'请输入分类名称');
      matches.forEach((hit,i)=>{
        if(kind==='start'&&i===data.pins)group('最近使用');
        if(kind==='branch'&&i===1)group('子分类');
        option(hit);
      });
      if(draft){
        make.hidden=false;
        make.replaceChildren(icon('plus'),node('span','cap-label','新建 '+draft.label),icon('enter'));
        make.title='新建并收下 · '+draft.label;
        status.textContent='回车新建并收下 · 仅在闪记内创建';
      }
      if(fuzzy)status.textContent=draft?'Tab 采纳联想　回车按原字新建':'Tab 采纳联想';
      choose(Math.max(0,kind==='start'?options.findIndex(({p})=>p.path[0].name===source.client):0));
    }
    function confirm(){
      if(data.conflict||(q.value&&!q.value.trim()))return;
      if(draft){
        const check=listFor(model(),q.value);
        if(check.draft?.label!==draft.label||check.draft.parent!==draft.parent||
           (check.matches.length&&!check.fuzzy))return render();
        submit(null,draft);
      }else if(!data.fuzzy&&options[selected])submit(options[selected].p);
    }
    function input(){
      if(!source||composing)return;
      if(mode!=='type'){endGesture();mode='type';scope=null;}
      all=false;render();
    }
    q.oncompositionstart=()=>{composing=true;};
    q.oncompositionend=()=>{composing=false;input();};
    q.oninput=input;
    q.onkeydown=e=>{
      if(!available()||mode!=='type'||composing||e.isComposing||e.keyCode===229||e.ctrlKey||e.altKey||e.metaKey)return;
      switch(e.key){
        case 'Enter': e.preventDefault();if(!e.repeat)confirm();break;
        case 'ArrowUp':case 'ArrowDown':
          e.preventDefault();choose(selected+(e.key==='ArrowUp'?-1:1),true);break;
        case 'Tab':
          if(!e.shiftKey&&(data.conflict||options[selected])){
            e.preventDefault();
            if(!e.repeat){if(data.conflict)within(null,q.value);else complete(options[selected].p);}
          }
          break;
        case 'Backspace':
          if(!q.value&&scope&&!e.repeat){e.preventDefault();within(scope.parent);}
          break;
      }
    };
    make.onclick=confirm;
    chip.onclick=()=>within(scope.parent,q.value);
    $('#capClear').onclick=()=>within(scope);
    $('#capUnsorted').onclick=()=>submit();
    $('#capCancel').onclick=()=>dismiss(false);

    function drawColumns(){
      const clients=children(null);
      if(!scope)scope=clients.find(c=>c.name===source.client)||clients[0];
      const left=node('div','cap-clientList'),right=node('div','cap-childList');
      const before=columns.firstChild?.scrollTop||0;
      columns.replaceChildren(left,right);
      left.append(node('div','cap-colTitle','客户 · '+clients.length));
      for(const c of clients){
        const b=button('cap-client',c.label,()=>{scope=c;drawColumns();focus();});
        b.dataset.client=c.id;b.setAttribute('aria-pressed',String(c===scope?.path[0]));
        b.append(node('span','',c.name),icon('next',12));left.append(b);
      }
      left.scrollTop=before;
      const selectedClient=left.querySelector('[aria-pressed=true]');
      if(!before&&selectedClient){
        const extra=selectedClient.getBoundingClientRect().bottom-left.getBoundingClientRect().bottom;
        if(extra>0)left.scrollTop+=extra+4;
      }
      status.textContent='选客户，再点目标收下';
      if(!scope)return;
      const back=button('cap-back',scope.label,()=>{if(scope.parent){scope=scope.parent;drawColumns();focus();}});
      back.disabled=!scope.parent;
      if(scope.parent)back.append(icon('back',14));
      back.append(node('span','',scope.label));right.append(back);
      for(const p of [scope,...children(scope)]){
        const row=node('div','cap-branch');
        const send=button('cap-collect','收至 '+p.label,()=>submit(p));
        send.dataset.collect=p.id;
        send.append(p===scope?icon('enter',15):folder(p),node('span','',p===scope?'收至本级':p.name));
        row.append(send);
        if(p!==scope&&children(p).length){
          const dive=button('cap-dive','进入 '+p.label,()=>{scope=p;drawColumns();focus();});
          dive.dataset.dive=p.id;dive.append(icon('next',14));row.append(dive);
        }
        right.append(row);
      }
    }
    function drawWheel(){
      wheel.replaceChildren(node('div','cap-ring'));
      const destinations=listFor(model(),'').matches.slice(0,6);
      for(const {p} of destinations){
        const b=button('cap-spoke','收至 '+p.label,()=>submit(p));
        b.dataset.spoke=p.id;
        b.style.setProperty('--cap-tint',folders[p.color]);
        b.append(node('small','',p.parent?.label||'本级'),node('strong','',p.name));
        wheel.append(b);
      }
      const hub=button('cap-hub','从这里拖向目标',focus);
      hub.id='capHub';hub.append(icon('cursor',19),node('span','','拖向'));
      hub.onpointerdown=startGesture;
      wheel.append(hub);
      status.textContent='点目标，或从中心拖到目标上松手';
    }
    // Start on the hub or on a real sample via the host's Alt + pointerdown.
    function startGesture(e){
      if(!available()||mode!=='wheel'||e.button!==0||e.isPrimary===false||gesture)return false;
      const owner=e.target;
      if(!owner?.setPointerCapture)return false;
      try{owner.setPointerCapture(e.pointerId);}catch{return false;}
      e.preventDefault();
      gesture={id:e.pointerId,owner,x:e.clientX,y:e.clientY};
      owner.addEventListener('lostpointercapture',cancelGesture);
      return true;
    }
    function hit(e){
      if(Math.hypot(e.clientX-gesture.x,e.clientY-gesture.y)<9)return null;
      const item=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-spoke]');
      return item&&wheel.contains(item)?item:null;
    }
    function endGesture(){
      if(!gesture)return;
      const {owner,id,over}=gesture;gesture=null;
      over?.classList.remove('cap-over');
      owner.removeEventListener('lostpointercapture',cancelGesture);
      if(owner.hasPointerCapture(id))owner.releasePointerCapture(id);
      status.textContent='点目标，或从中心拖到目标上松手';
    }
    function cancelGesture(e){if(gesture?.id===e.pointerId)endGesture();}
    document.addEventListener('pointermove',e=>{
      if(!gesture||e.pointerId!==gesture.id)return;
      const item=hit(e);
      if(gesture.over===item)return;
      gesture.over?.classList.remove('cap-over');
      gesture.over=item;item?.classList.add('cap-over');
      status.textContent=item?'松手'+item.title:'移到目标上松手，松在空白处取消';
    },true);
    document.addEventListener('pointerup',e=>{
      if(!gesture||e.pointerId!==gesture.id)return;
      const item=hit(e);endGesture();
      if(available()&&item)item.click();
    },true);
    document.addEventListener('pointercancel',cancelGesture,true);
    window.addEventListener('blur',endGesture);
    document.addEventListener('pointerdown',e=>{
      if(!available()||root.contains(e.target)||e.target.closest('#annotate,[data-capture-mode],[data-keep-capture]'))return;
      dismiss(false);
    },true);
    document.addEventListener('keydown',e=>{
      if(!available()||e.key!=='Escape'||composing||e.isComposing||e.keyCode===229)return;
      e.preventDefault();e.stopPropagation();dismiss(false);
    },true);
    return {open,close:()=>dismiss(false),setMode,startGesture,
      getContext:()=>({...snapshot(),searchMemory,columnMemory}),
      restore(frame){
        if(!source)return;
        searchMemory=frame.searchMemory||null;
        columnMemory=frame.columnMemory||null;
        resume(frame);place();
      }};
  }
  return {mount};
})();
