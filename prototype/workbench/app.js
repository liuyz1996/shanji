'use strict';
document.addEventListener('DOMContentLoaded',()=>{
  // Retain the untouched application source, never a live document or editable text.
  const original='<!doctype html>\n'+document.documentElement.outerHTML;
  const $=id=>document.getElementById(id);
  const all=s=>[...document.querySelectorAll(s)];
  const make=(type,cls='',text='')=>{
    const node=document.createElement(type);
    if(cls)node.className=cls;
    node.textContent=text;
    return node;
  };
  function button(label,handler,cls='',sign='',size=16){
    const b=make('button',cls,label);
    b.type='button';b.onclick=handler;
    if(sign)b.insertAdjacentHTML('afterbegin',glyph(sign,size));
    return b;
  }
  function symbolButton(title,handler,sign){
    const b=button('',handler,'square',sign);
    b.title=title;b.setAttribute('aria-label',title);return b;
  }
  const pressed=(b,yes)=>b.setAttribute('aria-pressed',String(yes));
  const icon=(name,size=17,cls='')=>{
    const i=make('i',cls);i.innerHTML=glyph(name,size);return i;
  };
  const kbd=label=>make('kbd','',label);
  all('[data-symbol]').forEach(n=>{
    const name=n.dataset.symbol;
    n.innerHTML=name==='mark'?mark():glyph(name);
  });
  const narrow=window.matchMedia('(max-width: 800px)');
  const q=$('query'), picker=$('picker'), results=$('results'), draft=$('draft');
  let m=workModel(), anchor=null, dragSample=null, savedCursor=[0,0,0], annotation=null;
  let dismissTimer=0,reviewBack=null,queuedFocus=0;
  draft.value=draftText;
  // Temporarily separate materials by the demo customer, never infer a project.
  function parkBatch(){
    if(!m.picking||!m.queue.length||m.editing!==null)return;
    const copy=preservePicker();
    const same=m.held.find(b=>b.queue[0].client===copy.queue[0].client);
    if(same){
      for(const s of copy.queue)if(!same.queue.some(t=>t.id===s.id&&t.text===s.text))same.queue.push(s);
    }else m.held.push(copy);
    m.queue=[];m.picking=false;m.folded=false;
    initQuery();
  }
  function restoreBatch(client,keepSource=false,display='C'){
    const i=m.held.findIndex(b=>b.queue[0].client===client);
    if(i<0||m.editing!==null)return false;
    const batch=m.held.splice(i,1)[0];
    const scene=keepSource?m.scene:batch.queue[0].scene;
    parkBatch();
    m.variant=display;m.composing=false;
    returnToPicker({...batch,expanded:display!=='C',folded:false,scene});
    if(!m.annotation)placeFocus();
    return true;
  }
  function switchBatch(client){
    if(m.annotation||m.overlay)return;
    clearToast();
    restoreBatch(client);
  }
  $('held').onclick=()=>{if(m.held.length)switchBatch(m.held[0].queue[0].client);};
  function showBatchTabs(){
    const strip=$('batchTabs');strip.replaceChildren();
    strip.hidden=!m.held.length ||m.variant!=='C'||m.editing!==null||!m.picking;
    if(strip.hidden)return;
    const groups=[m.queue,...m.held.map(b=>b.queue)].sort((a,b)=>a[0].color-b[0].color);
    for(const group of groups){
      const client=group[0].client;
      const btn=button(client.slice(0,2)+' '+group.length,()=>switchBatch(client));
      btn.dataset.group=client;btn.title=client+' · '+group.length+' 项';
      pressed(btn,client===m.queue[0].client);
      strip.append(btn);
    }
  }
  function counts(){
    Object.assign(document.body.dataset,{
      variant:m.variant,scene:m.scene,saved:m.records.length,total:m.projects.length,pending:m.queue.length+m.held.reduce((n,b)=>n+b.queue.length,0)
    });
    $('held').hidden=!m.held.length||m.editing!==null;
    $('held').textContent='另有 '+m.held.length+' 批';
    $('recordCount').textContent=m.records.length;
    $('openRecords').title='本次收集 '+m.records.length+' 条';
    all('.variants button').forEach(b=>pressed(b,b.dataset.variant===m.variant));
    all('#sources button').forEach(b=>pressed(b,b.dataset.scene===m.scene));
    all('#purposes button').forEach(b=>pressed(b,b.dataset.purpose===m.purpose));
    $('edgeTarget').hidden=m.variant==='C'||m.picking;
    $('idleShelf').hidden=m.variant!=='C'||m.picking;
    $('resumeBatch').hidden=!m.folded;
    $('resumeBatch').querySelector('span').textContent='返回暂存 · '+m.queue.length+' 项';
  }
  function clearToast(){
    clearTimeout(dismissTimer);
    $('toast').hidden=true;
  }
  function toast(message,undo=false){
    clearToast();
    $('toastText').textContent=message;
    $('undo').hidden=!undo;
    $('toast').hidden=false;
    dismissTimer=setTimeout(clearToast,undo?7800:3000);
  }
  function placeFocus(){
    cancelAnimationFrame(queuedFocus);
    if(m.annotation)return;
    if(m.overlay){$(m.overlay).querySelector('button:not([disabled])')?.focus({preventScroll:true});return;}
    if(m.picking&&!m.folded){q.focus({preventScroll:true});return;}
    if(m.scene==='doc'||m.focusDoc){
      draft.focus({preventScroll:true});draft.setSelectionRange(savedCursor[0],savedCursor[1]);
      draft.scrollTop=savedCursor[2];
    }else document.querySelector('[data-sample="'+m.last.id+'"]')?.focus({preventScroll:true});
  }
  function focusLater(){cancelAnimationFrame(queuedFocus);queuedFocus=requestAnimationFrame(placeFocus);}
  function remember(){
    savedCursor=[draft.selectionStart,draft.selectionEnd,draft.scrollTop];
    $('collectDraft').disabled=draft.selectionStart===draft.selectionEnd;
  }
  ['input','click','keyup','select','blur','pointerup','scroll'].forEach(evt=>draft.addEventListener(evt,remember));
  draft.addEventListener('focus',()=>{m.focusDoc=true;});
  draft.addEventListener('input',()=>{$('draftState').textContent=draft.value===draftText?'可编辑草稿':'草稿已修改';});
  function fromDraft(){
    remember();
    const chosen=draft.value.slice(savedCursor[0],savedCursor[1]).trim();
    if(!chosen){toast('先在草稿里选中一段文字');placeFocus();return;}
    take({...samples[11],text:chosen},draft);
  }
  draft.addEventListener('pointerdown',e=>{
    if(e.altKey && draft.selectionStart!==draft.selectionEnd){e.preventDefault();fromDraft();}
  });
  $('collectDraft').onclick=fromDraft;
  const srcIcon=s=>s.scene==='chat'?'bubbles':s.icon;
  function sampleElement(s){
    const row=make('div','source '+s.scene);
    row.setAttribute('role','button');row.tabIndex=0;
    row.dataset.sample=s.id;
    row.setAttribute('aria-label','收集 '+s.client+' '+s.text);
    row.dataset.reviewLabel=sceneNames[s.scene]+'样本 '+(s.id+1);
    const front=make('i','avatar '+s.icon,s.scene==='chat'?s.title[0]:'');
    if(s.scene!=='chat')front.innerHTML=glyph(s.icon,21);
    front.style.setProperty('--customer',folders[s.color]);
    const main=make('div','words');
    const meta=make('div','sender');
    if(s.scene==='files'){
      meta.append(make('b','',s.text),make('time','',s.time));
      main.append(meta,make('p','excerpt',s.client+' / '+s.title));
    }else{
      meta.append(make('b','',s.title),make('small','',s.client),make('time','',s.time));
      main.append(meta,make('p','excerpt',s.text));
    }
    const handle=icon('drag',17,'handle');
    handle.title='拖到右边一起暂存';handle.draggable=true;
    row.append(front,main,handle);
    const body=main.querySelector('.excerpt');
    function getText(){
      const selection=window.getSelection();
      if(s.scene==='files'||!selection?.rangeCount||!body.contains(selection.anchorNode)||!body.contains(selection.focusNode))return '';
      return selection.toString().trim();
    }
    let pre='';
    row.onpointerdown=e=>{
      if(e.button!==0)return;
      pre='';
      if(e.altKey){pre=getText()||body.querySelector('.highlight')?.textContent||'';e.preventDefault();}
    };
    row.onclick=e=>{
      if(e.target.closest('.handle')&&m.variant!=='C')return;
      const text=getText()||pre||s.text;
      pre='';
      take({...s,text},row);
    };
    row.onkeydown=e=>{
      if(e.key==='Enter'||e.key===' '){e.preventDefault();if(!e.repeat)take(s,row);}
    };
    row.draggable=s.scene==='files';
    row.ondragstart=e=>{
      if(e.target!==row && e.target!==handle && !handle.contains(e.target))return;
      dragSample=s;
      e.dataTransfer.setData('application/x-shanji-demo',String(s.id));e.dataTransfer.effectAllowed='copy';
      $('desk').classList.add('dragging');
    };
    row.ondragend=stopDrag;
    return row;
  }
  function markSamples(){
    all('[data-sample]').forEach(n=>{
      const s=samples[Number(n.dataset.sample)], found=m.picking && m.queue.find(v=>v.id===s.id);
      n.classList.toggle('picked',!!found);
      n.setAttribute('aria-pressed',String(!!found));
      if(s.scene==='files')return;
      const box=n.querySelector('.excerpt');
      const i=found?s.text.indexOf(found.text):-1;
      if(i<0)box.textContent=s.text;
      else box.replaceChildren(s.text.slice(0,i),make('span','highlight',found.text),s.text.slice(i+found.text.length));
    });
  }
  function renderScene(){
    counts();
    const root=$('messages');
    root.replaceChildren();
    if(m.scene==='doc'){
      const box=make('div','docHint');
      box.append(icon('doc',28),make('b','','正在编辑青禾的文档'),make('p','','选中正文后可收下选区。去微信收一条客户消息，再回来继续写。'));
      root.append(box);
    }else{
      for(const s of samples.filter(v=>v.scene===m.scene))root.append(sampleElement(s));
    }
    $('sourceHelp').textContent=m.scene==='doc'?'切换来源会保留草稿':m.variant==='C'?'点选或拖动右侧手柄，不同客户分开暂存':'按住 Alt 点内容，也可直接点击或划选文字';
    markSamples();
  }
  function setScene(scene){
    if(m.annotation||m.overlay)return;
    if(m.scene==='doc')m.focusDoc=true;
    const keep=m.variant==='C' && m.picking && m.editing===null;
    if(m.picking&&!keep){
      if(m.queue.length>1 && m.editing===null){parkBatch();renderPicker();}else cancel(false);
    }
    m.scene=scene;
    renderScene();positionPicker();clearToast();
    if(scene==='doc'){m.focusDoc=true;placeFocus();}
    else if(m.picking)placeFocus();
  }
  all('#sources button').forEach(b=>b.onclick=()=>setScene(b.dataset.scene));
  const firstSample=()=>samples.find(s=>s.scene===m.scene && s.scene!=='doc')||m.last||samples[0];
  function stopDrag(){dragSample=null;$('desk').classList.remove('dragging');picker.classList.remove('dropHere');}
  $('desk').addEventListener('dragover',e=>{
    if(!dragSample)return;
    if(e.target.closest('#picker,#edgeTarget,#idleShelf')){
      e.preventDefault();e.dataTransfer.dropEffect='copy';picker.classList.add('dropHere');
    }else picker.classList.remove('dropHere');
  });
  document.addEventListener('drop',e=>{
    if(m.annotation)return;
    e.preventDefault();
    if(dragSample && e.target.closest('#picker,#idleShelf,#edgeTarget')&&!m.overlay)take(dragSample,document.querySelector('[data-sample="'+dragSample.id+'"]'));
    else if(!dragSample)toast('仅使用本页样本，不会读取外部文件');
    stopDrag();
  });
  document.addEventListener('dragover',e=>{if(!dragSample)e.preventDefault();});

  function positionPicker(){
    $('anchorTip').hidden=true;
    if(!m.picking||picker.hidden||m.variant!=='A'||narrow.matches)return;
    const desk=$('desk').getBoundingClientRect(),w=picker.offsetWidth,h=picker.offsetHeight;
    if(!anchor?.isConnected)anchor=document.querySelector('[data-sample="'+m.queue[0]?.id+'"]')||$('feed');
    const r=anchor.getBoundingClientRect(),x=r.left-desk.left,y=r.top-desk.top;
    const left=x-w-17, right=r.right-desk.left+17, maxW=desk.width-w-12,maxH=desk.height-h-12;
    const fits=left>12 || right<=maxW;
    const px=left>12?left:right<=maxW?right:Math.min(maxW,Math.max(12,x-10));
    const py=fits?y-36:r.bottom-desk.top+10+h<=desk.height?r.bottom-desk.top+10:y-h-10;
    const fixedTop=anchor.dataset?.sample==null?py:y-36;
    const typical=Math.min(516,desk.height-24);
    const resting=fits?Math.min(desk.height-typical-12,fixedTop):py;
    const top=Math.max(12,Math.min(maxH,resting));
    picker.style.setProperty('--posX',Math.round(px)+'px');
    picker.style.setProperty('--posY',Math.round(top)+'px');
    if(fits&&y+r.height>0&&y<desk.height){
      const tip=$('anchorTip');
      tip.hidden=false;tip.classList.toggle('left',left<=12);
      tip.style.left=Math.round((left>12?px+w:px)-6.5)+'px';
      tip.style.top=Math.round(top+Math.max(26,Math.min(h-26,y-top+27)))+'px';
    }
  }
  new ResizeObserver(positionPicker).observe(picker);
  window.addEventListener('resize',positionPicker);
  $('messages').addEventListener('scroll',positionPicker);
  function showIdle(){
    if(m.variant!=='C' || m.picking)return;
    const idle=$('idleShelf');
    const panel=make('div','idleHead');
    panel.innerHTML=mark();
    panel.append(make('strong','','侧边暂存'));
    const zone=button('点击添加示例，或拖入左侧内容',()=>take(firstSample()),'dropArea','plus',23);
    idle.replaceChildren(panel,zone);
    if(m.held.length){
      idle.append(make('div','mutedTitle','待归类的批次'));
      for(const g of m.held){
        const c=g.queue[0].client;
        idle.append(button(c+' · '+g.queue.length+' 项',()=>switchBatch(c),'heldRow','tray'));
      }
    }
    if(!m.records.length&&!m.held.length)idle.append(make('p','dim','可以连续点选消息、邮件与文件，不同客户分开暂存。'));
    else{
      idle.append(make('div','mutedTitle','最近收下'));
      for(const r of m.records.slice(0,4)){
        const b=button('',()=>openRecords(r.key),'sideRecent');
        const span=make('span','');
        span.append(make('b','',r.source.text),make('small','',r.destination.label+' · '+r.purpose));
        b.append(icon(srcIcon(r.source)),span);idle.append(b);
      }
    }
  }
  function initQuery(){
    m.scope=null;m.all=false;m.composing=false;m.expanded=false;q.value='';
  }
  function take(s,node=null,force=false){
    if(!s?.text || (m.annotation&&!force) || (m.overlay&&!force))return;
    clearToast();
    if(m.editing!==null && !force){toast('先完成或取消当前改分类');return;}
    if(m.variant!=='C' && m.queue.length>1 && !force)parkBatch();
    const duplicate=m.held.some(g=>g.queue.some(t=>t.id===s.id&&t.text===s.text));
    if(m.variant!=='C'&&duplicate && restoreBatch(s.client,true,m.variant)){
      toast('已恢复原批次 · 共 '+m.queue.length+' 项');return;
    }
    if(m.variant==='C'){
      if(m.picking&&m.queue[0].client!==s.client)parkBatch();
      if(!m.picking)restoreBatch(s.client,true);
    }
    const had=m.picking;
    const result=enqueue(m,s);
    if(result==='different')return;
    if(result==='duplicate'){toast('已在暂存栏中');m.folded=false;renderPicker();placeFocus();return;}
    m.last=s;
    if(result!=='added'||!had){initQuery();m.purpose='资料';}
    m.picking=true;m.folded=false;anchor=node;
    renderPicker();
    if(!m.annotation)placeFocus();
  }
  function cancel(returnFocus=true){
    const editing=m.editing!==null;
    m.picking=false;m.folded=false;m.queue=[];m.editing=null;
    initQuery();clearToast();
    renderPicker();
    if(editing)resumeInterrupted();
    if(!returnFocus)return;
    if(editing){openRecords();return;}
    resume();
  }
  function resume(){
    if(m.focusDoc){
      m.scene='doc';renderScene();
    }
    placeFocus();
  }
  function switchMode(id){
    if(m.annotation||!variants[id])return;
    if(m.overlay)closeOverlay(false);
    const highlighted=m.picking&&m.options[m.active]?.p;
    const client=m.queue[0]?.client;
    if(id==='C' && m.editing===null && client && m.held.some(b=>b.queue[0].client===client)){
      // Fold the current sample into the original customer batch once, preserving its draft.
      parkBatch();
      restoreBatch(client,true);
      toast('已合入'+client+'的暂存，请核对分类和用途');
      return;
    }
    m.variant=id;m.folded=false;
    renderScene();
    anchor=document.querySelector('[data-sample="'+m.queue[0]?.id+'"]')||null;
    renderPicker();
    const rank=m.options.findIndex(o=>o.p===highlighted);
    if(m.picking&&rank>=0)select(rank,true);
    if(m.picking)placeFocus();
  }
  all('.variants button').forEach(b=>b.onclick=()=>switchMode(b.dataset.variant));
  function renderPicker(){
    counts();markSamples();
    picker.hidden=!m.picking||m.folded;
    $('moreSources').hidden=m.variant!=='C'||!narrow.matches||m.editing!==null;
    $('veil').hidden=!m.picking||m.variant==='C';
    q.setAttribute('aria-expanded',String(m.picking&&!m.folded));
    if(!m.picking){$('anchorTip').hidden=true;showIdle();return;}
    if(m.folded){$('anchorTip').hidden=true;return;}
    const first=m.queue[0];
    picker.classList.toggle('moving',m.editing!==null);
    $('pickTitle').textContent=m.editing!==null?'改分类':m.variant==='C'?'暂存 · '+m.queue.length+' 项':m.variant==='B'?'已选':'闪记';
    $('quote').textContent=first.scene==='files'?first.text+' · '+first.client+' · 仅关联':first.text;
    $('quote').title=$('quote').textContent;
    showBatchTabs();
    $('pickHead').classList.toggle('fileHeader',first.scene==='files');
    $('batch').replaceChildren();
    const many=m.queue.length>1;
    $('batch').hidden=m.editing!==null||(!many&&m.variant!=='C');
    if(!$('batch').hidden){
      if(m.variant!=='C'){
        const expand=button('共 '+m.queue.length+' 项 · '+(m.expanded?'收起清单':'查看清单'),()=>{
          m.expanded=!m.expanded;renderPicker();placeFocus();
        },'batchToggle','layers');
        $('batch').append(expand);
      }
      if(m.variant==='C'||m.expanded){
        const list=make('div','batchList');
        m.queue.forEach((s,i)=>{
          const row=make('div','staged');
          const line=make('span','',s.text);
          line.title=s.text;
          const remove=symbolButton('移出第 '+(i+1)+' 项',()=>{
            m.queue.splice(i,1);
            if(!m.queue.length){cancel();return;}
            renderPicker();placeFocus();
          },'close');
          remove.dataset.unstage=String(i);
          row.append(icon(srcIcon(s),16),line,remove);
          list.append(row);
        });
        $('batch').append(list);
        if(m.variant==='C')$('batch').append(make('div','batchInfo',first.client+' · '+(m.held.length?'只收当前批次':many?'本批一起收下':'可继续添加消息、邮件或文件')));
      }
    }
    drawMatches();positionPicker();
  }
  function searchWithin(scope,value='',accepted=false){
    m.scope=scope;q.value=value;m.all=false;
    drawMatches(accepted);positionPicker();
    if(!m.annotation){placeFocus();q.setSelectionRange(value.length,value.length);}
  }
  function childrenOf(p){return m.projects.some(entry=>entry.parent===p);}
  function complete(p){
    const was=m.approx;
    if(!p||p===m.scope)return;
    if(childrenOf(p))searchWithin(p,'',was);
    else searchWithin(p.parent,p.name,was);
  }
  function folder(p){
    const i=icon('folder',18,'folderIcon');
    i.style.setProperty('--folder',folders[p.color]);
    return i;
  }
  function labelOf(hit){
    const p=hit.p, line=make('div','label');
    const offset=p.parent?Array.from(p.parent.label).length+3:0;
    let part=make('span','parent');
    p.chars.forEach((ch,i)=>{
      if(i===offset){if(offset)line.append(part);part=make('b','leaf');}
      if(ch==='/'&&i<offset)part.append(icon('next',12));
      else if(hit.hits.has(i))part.append(make('mark','',ch));
      else part.append(ch);
    });
    line.append(part);return line;
  }
  function group(text,link){
    const h=make('div','group',text);
    if(link)h.append(link);
    results.append(h);
  }
  function option(hit){
    const p=hit.p,i=m.options.length;
    const row=button('',()=>{
      if(m.composing||!m.picking)return;
      if(m.approx)complete(p);else submit(i);
    },'candidate');
    row.dataset.pick=p.id;row.id='pick-'+p.id;row.tabIndex=-1;
    row.setAttribute('role','option');
    row.title=p.label+' · '+p.number;
    row.setAttribute('aria-label',row.title);
    row.dataset.reviewLabel='候选分类行';
    row.append(folder(p),labelOf(hit));
    if(m.approx)row.append(kbd('Tab'),make('small','optAction','采纳'));
    else{
      row.append(make('span','code',p.number));
      if(m.variant==='B'&&i<9)row.append(kbd('Alt '+(i+1)));
      else row.append(icon('enter',15,'goIcon'));
    }
    row.onpointerdown=e=>{if(e.pointerType==='mouse')e.preventDefault();};
    m.options.push({p,row});results.append(row);
  }
  function select(i,reveal=false){
    let n=m.options.length;if(!n)return;
    m.active=(i+n)%n;
    for(const [j,item] of m.options.entries())item.row.setAttribute('aria-selected',String(j===m.active));
    const row=m.options[m.active].row;
    q.setAttribute('aria-activedescendant',row.id);
    if(reveal)row.scrollIntoView({block:'nearest'});
  }
  function makeLiteral(draft){
    const target=$('literal');target.hidden=false;
    const txt=make('span','newText');
    if(draft.parent)txt.append(make('span','',draft.parent.label+' › '));
    txt.append(make('b','',draft.name));
    target.replaceChildren(icon('plus',18),txt,kbd('Enter'),make('small','',m.editing===null?'新建并收下':'新建并移入'));
    target.title='按原字新建 '+draft.label;
  }
  function drawMatches(accepted=false){
    if(!m.picking)return;
    const value=q.value.trim();
    const data=listFor(m,value);
    const {kind,matches}=data;
    m.approx=!!data.fuzzy;m.conflict=data.conflict||null;
    m.raw=(m.approx||!matches.length)?data.draft:null;
    m.options=[];m.active=0;results.replaceChildren();results.scrollTop=0;
    q.removeAttribute('aria-activedescendant');
    q.placeholder=m.scope?'搜索或新建子类':narrow.matches?'输入客户、子类或首拼':'搜索 '+m.projects.length+' 个分类 · 名称、首拼或编号';
    $('clear').hidden=!q.value;
    $('literal').hidden=true;
    const chip=$('scope');
    chip.hidden=!m.scope;chip.replaceChildren();
    if(m.scope){chip.append(make('span','',m.scope.name),icon('close',12));chip.title='返回上级 · '+m.scope.label;}
    results.dataset.kind=kind;
    if(m.conflict){
      group('当前限定在「'+m.scope.name+'」');
      const change=button('改搜「'+m.conflict.label+'」',()=>searchWithin(null,q.value),'scopeChange','arrow');
      results.append(change);
    }else if(kind==='start'||kind==='all'){
      const more=button(m.all?'返回常用':'全部 '+m.projects.length,()=>{m.all=!m.all;drawMatches();placeFocus();},'plainText');
      group(m.all?'全部分类':'置顶',more);
      matches.forEach((hit,i)=>{if(i===data.pins)group('最近使用');option(hit);});
    }else{
      if(matches.length){
        const title=accepted?'已采纳联想':m.approx?'你可能想找':kind==='branch'?'当前分类':'匹配 '+matches.length+' 项';
        group(title);
        matches.forEach((hit,i)=>{if(kind==='branch'&&i===1)group('子分类');option(hit);});
      }else group(m.raw?'没有匹配的分类':'请输入分类名');
      if(m.raw)makeLiteral(m.raw);
    }
    // A customer is known only for the built-in examples. Never rewrite search input.
    const client=m.queue[0]?.client;
    const def=kind==='start' ? m.options.findIndex(o=>o.p.path[0].name===client) : 0;
    select(Math.max(0,def));
    const foot=$('pickFoot');
    const batchText=m.queue.length>1?m.queue.length+' 项':'';
    const collect=m.editing!==null?'移入':'收下'+batchText;
    foot.replaceChildren();
    if(m.conflict)foot.append(kbd('Tab'),'切换客户');
    else if(m.approx)foot.append(kbd('Tab'),'采纳联想',kbd('Enter'),'按原字新建');
    else if(m.raw)foot.append(make('span','note','仅创建闪记内的分类，不写入电脑文件夹'));
    else{
      if(m.options.length>1)foot.append(kbd('↑↓'),'选择');
      foot.append(kbd('Tab'),'补全',kbd('Enter'),collect);
    }
    if(!m.raw&&!m.approx)foot.append(kbd('Esc'),'取消');
    positionPicker();
  }
  function submit(i=m.active){
    if(m.annotation||!m.picking||m.composing||m.conflict||m.overlay||!m.queue.length)return;
    const dest=m.options[i]?.p;
    const draft=m.raw;
    if(!draft && (!dest||m.approx))return;
    if(draft){
      const current=listFor(m,q.value.trim());
      if(!current.draft||current.draft.label!==draft.label||current.draft.parent!==draft.parent||
        (current.matches.length&&!current.fuzzy)){drawMatches();return;}
    }
    const result=newBatch(m,dest,draft);if(!result)return;
    m.picking=false;initQuery();renderPicker();
    if(result.moved)openRecords();
    else resume();
    toast((result.created?'已新建并收下':result.moved?'已移入':result.count>1?'已收下 '+result.count+' 项':'已收下')+' · '+result.destination.label,true);
  }
  q.addEventListener('compositionstart',()=>{m.composing=true;});
  q.addEventListener('compositionend',()=>{m.composing=false;m.all=false;drawMatches();});
  q.oninput=()=>{m.all=false;if(!m.composing)drawMatches();};
  q.onkeydown=e=>{
    if(m.annotation||!m.picking||m.overlay||m.composing||e.isComposing||e.keyCode===229||e.metaKey||e.ctrlKey)return;
    if(e.altKey){
      if(m.variant==='B'&&/^[1-9]$/.test(e.key)){
        e.preventDefault();if(e.repeat)return;
        const i=Number(e.key)-1;
        if(m.options[i]){if(m.approx)complete(m.options[i].p);else submit(i);}
      }
      return;
    }
    switch(e.key){
      case 'Enter':
        e.preventDefault();if(!e.repeat&&(!q.value||q.value.trim()))submit();break;
      case 'ArrowUp':case 'ArrowDown':
        e.preventDefault();select(m.active+(e.key==='ArrowUp'?-1:1),true);break;
      case 'Tab':
        if(!e.shiftKey){
          e.preventDefault();
          if(!e.repeat){if(m.conflict)searchWithin(null,q.value);else complete(m.options[m.active]?.p);}
        }break;
      case 'Backspace':
        if(!q.value&&m.scope&&!e.repeat){e.preventDefault();searchWithin(m.scope.parent);}
        break;
    }
  };
  $('scope').onclick=()=>searchWithin(m.scope?.parent||null,q.value);
  $('clear').onclick=()=>searchWithin(m.scope);
  $('literal').onclick=()=>submit();
  $('cancel').onclick=()=>cancel();
  $('moreSources').onclick=()=>{m.folded=true;renderPicker();$('resumeBatch').focus({preventScroll:true});};
  $('resumeBatch').onclick=()=>{m.folded=false;renderPicker();placeFocus();};
  narrow.addEventListener('change',()=>{
    if(!narrow.matches)m.folded=false;
    renderPicker();
    if(!m.annotation&&m.picking&&!m.folded&&!m.overlay)placeFocus();
  });
  $('veil').onclick=()=>cancel();
  $('edgeTarget').onclick=()=>take(m.last);
  all('#purposes button').forEach(b=>b.onclick=()=>{m.purpose=b.dataset.purpose;counts();placeFocus();});
  all('[data-term]').forEach(b=>b.onclick=()=>{
    if(!m.picking){
      if(m.held.length)switchBatch(m.held[0].queue[0].client);
      else take(m.last||firstSample());
    }
    if(m.folded){m.folded=false;renderPicker();}
    if(m.picking)searchWithin(null,b.dataset.term);
  });

let beforeMove=null;
  function preservePicker(){
    return {queue:m.queue.slice(),picking:m.picking,folded:m.folded,purpose:m.purpose,last:m.last,scene:m.scene,
      value:q.value,scope:m.scope,active:m.active,expanded:m.expanded,all:m.all};
  }
  function returnToPicker(snapshot){
    if(!snapshot)return;
    const {value,active,...state}=snapshot;
    Object.assign(m,state);q.value=value;anchor=null;
    if(m.scope&&!m.projects.includes(m.scope))m.scope=null;
    renderScene();renderPicker();
    if(m.picking&&m.options[active])select(active,true);
  }
  function showOverlay(name){
    if(m.overlay)$(m.overlay).hidden=true;
    m.overlay=name;
    $(name).hidden=false;$('shade').hidden=false;
    document.body.dataset.overlay=name;
    m.composing=false;
    if(!m.annotation)placeFocus();
  }
  function closeOverlay(focus=true){
    if(m.overlay)$(m.overlay).hidden=true;
    $('shade').hidden=true;m.overlay=null;m.menuId=null;delete document.body.dataset.overlay;
    if(focus)focusLater();
  }
  function resumeInterrupted(){
    if(!beforeMove)return;
    const prior=beforeMove;beforeMove=null;
    m.editing=null;
    returnToPicker(prior);
  }
  function openRecords(key=null){
    resumeInterrupted();
    m.filter='全部';$('searchRecords').value='';m.menuId=null;
    showOverlay('records');drawRecords();
    if(Number.isInteger(key)){
      const row=$('recordItems').querySelector('[data-record="'+key+'"]');
      row?.scrollIntoView({block:'nearest'});row?.classList.add('spot');
    }
  }
  function moveRecord(r){
    beforeMove=preservePicker();closeOverlay(false);clearToast();
    m.editing=r.key;m.queue=[r.source];m.last=r.source;m.purpose=r.purpose;m.picking=true;m.folded=false;
    initQuery();anchor=document.querySelector('[data-sample="'+r.source.id+'"]');
    renderPicker();placeFocus();
  }
  function recordAction(r,act){
    changeRecord(m,r.key,act);
    m.menuId=null;counts();drawRecords();showIdle();
    const text=act==='remove'?'已移除，原件保留':act==='done'?(r.done?'已恢复待办':'已完成待办'):'已改为'+act;
    toast(text,true);
  }
  function drawRecords(){
    const root=$('recordItems');
    const needle=$('searchRecords').value.trim().toLowerCase();
    const entries=m.records.filter(r=>(m.filter==='全部'||r.purpose===m.filter)&&
      (r.destination.label+r.source.text+r.source.title+r.source.client).toLowerCase().includes(needle));
    $('totalRecords').textContent=m.records.length+' 条';
    all('#tabs button').forEach(b=>pressed(b,b.dataset.filter===m.filter));
    root.replaceChildren();
    if(!entries.length){
      const empty=make('div','empty');
      empty.append(icon('archive',27),make('b','',m.records.length?'没有匹配的记录':'还没收下内容'),
        make('small','',m.records.length?'试试其他关键词或用途':'点任意样本，再选一个项目。'));
      root.append(empty);
    }
    for(const r of entries){
      const card=make('article','record'+(r.done?' done':''));
      card.dataset.record=String(r.key);card.dataset.reviewLabel='收集记录卡片';
      const header=make('div','recordHeader');
      header.append(folder(r.destination),make('strong','',r.destination.label),make('small','',r.purpose));
      const menu=symbolButton('这条记录的更多操作',()=>{m.menuId=m.menuId===r.key?null:r.key;drawRecords();},'more');
      menu.classList.add('recordMore');
      menu.setAttribute('aria-expanded',String(m.menuId===r.key));
      header.append(menu);card.append(header);
      const body=make('div','recordLine');
      if(r.purpose==='待办'){
        const toggle=symbolButton(r.done?'恢复待办':'完成待办',()=>recordAction(r,'done'),r.done?'circ':'done');
        toggle.classList.add('checkTask');
        toggle.setAttribute('aria-pressed',String(r.done));body.append(toggle);
      }
      if(r.purpose==='收藏')body.append(icon('star',17,'starred'));
      body.append(make('p','',r.source.text));
      card.append(body,make('div','recordOrigin',sceneNames[r.source.scene]+' · '+r.source.client+
        (r.source.scene==='files'?' · 仅关联原件':'')+' · '+r.time));
      if(m.menuId===r.key){
        const box=make('div','recordActions');box.dataset.reviewLabel='卡片操作菜单';
        box.append(button('改分类',()=>moveRecord(r),'','folder'));
        if(r.purpose!=='待办')box.append(button('转为待办',()=>recordAction(r,'待办'),'','circ'));
        if(r.purpose!=='收藏')box.append(button('转为收藏',()=>recordAction(r,'收藏'),'','star'));
        if(r.purpose!=='资料')box.append(button('转为资料',()=>recordAction(r,'资料'),'','doc'));
        box.append(button('移除',()=>recordAction(r,'remove'),'danger','trash'));
        card.append(box);
      }
      root.append(card);
    }
  }
  $('openRecords').onclick=()=>{clearToast();openRecords();};
  $('recordsClose').onclick=()=>closeOverlay();
  $('searchRecords').oninput=()=>{m.menuId=null;drawRecords();};
  all('#tabs button').forEach(b=>b.onclick=()=>{m.filter=b.dataset.filter;m.menuId=null;drawRecords();});
  $('undo').onclick=()=>{
    if(!undoLast(m))return;
    m.menuId=null;counts();showIdle();
    if(m.picking)drawMatches();
    if(m.overlay==='records'){m.filter='全部';$('searchRecords').value='';drawRecords();}
    toast('已撤销');
  };
  function compare(){
    clearToast();
    const items=[
      ['A','target','偶尔来一条消息','在选区旁就能完成，保留原来的工作背景。','小窗的位置随材料变化。'],
      ['B','key','项目多，常用键盘','搜索位置固定，可用 Alt + 数字直达某一行。','搜索期间会压暗工作区。'],
      ['C','sidebar','一批材料连续到达','不同客户分开暂存，同一批只选一次去向。','右边要留出固定的空间。']
    ];
    const root=$('compareBody');
    root.replaceChildren();
    root.append(make('p','dim','同一条消息，三种摆放方式。切换方案会保留待收内容和关键词。'));
    const grid=make('div','compareGrid');
    for(const [id,sign,best,plus,cost] of items){
      const article=make('article','compareCard variant'+id);
      article.dataset.reviewLabel=id+' 版概览';
      const title=make('h3','',id+' · '+variants[id].name);
      title.prepend(icon(sign,19));
      const demo=make('div','miniScene');
      demo.setAttribute('aria-hidden','true');
      demo.innerHTML='<div class="miniPaper"><b></b><span></span><span></span><span></span></div>'+
        '<div class="miniSource"><i></i><span></span><span></span></div>'+
        '<div class="miniPick"><strong>宏达商务</strong><span></span><span></span></div>';
      const choose=button('试用 '+id+' 版',()=>{
        closeOverlay(false);switchMode(id);
        if(!m.picking)take(firstSample());
      },'primary');
      choose.dataset.try=id;
      article.append(title,demo,make('b','',best),make('p','',plus),make('small','',cost),choose);
      grid.append(article);
    }
    root.append(grid,button('查看参考产品和说明',showHelp,'plainText','external'));
    showOverlay('comparison');
  }
  function showHelp(){
    clearToast();
    $('helpBody').innerHTML=`
      <h3>用一条消息试三次</h3>
      <p>打开时已经带入林工的消息。直接输入「宏达商务」按回车。按 Esc 取消，点消息或按住 Alt 单击可以重新唤起，也可以只划选「12V」。本页只使用模拟样本。</p>
      <p>试着在文档中写一行，再切到微信。收下后回到刚才的草稿。选择「侧边暂存」后，还可以接连点消息、邮件和文件。按模拟客户分开暂存，去向由你指定，点客户名切换批次。</p>
      <h3>键盘与分类</h3>
      <p>首拼 hdsw 会出现宏达和恒大两家客户的商务。↑↓ 选择，Tab 进入大类或补全，空输入时按退格返回上级。出现「你可能想找」时，Tab 采纳再回车，直接回车按原字新建。B 版的 Alt 加数字可选择可见编号。输入法选词时不提交。</p>
      <h3>把想改的地方圈出来</h3>
      <p>点「圈选批注」，单击或拖动框选，回车保存。用同一浏览器重新打开原文件可以恢复批注，点右上角数字查看。清理浏览器数据或更换路径可能无法恢复。要发给对方，请另存评审页或导出 JSON。</p>
      <p>副本只带批注原文、位置和演示场景标识，不带草稿、自建分类或收集记录。复访时用样本定位，复杂临时状态可能与原来不同。请勿在意见中写入敏感内容。</p>
      <h3>离线与演示范围</h3>
      <p>不会注册全局键，不访问真实微信、剪贴板或磁盘内容。不新建真实文件夹。文件行仅演示关联。刷新会重置演示，已保存的批注单独保留。点击以下官网链接才会联网。</p>
      <div id="designLinks"></div>`;
    const links=[
      ['PopClip 选区工具','https://www.popclip.app/'],
      ['Things 快速录入','https://culturedcode.com/things/support/articles/2249437/'],
      ['PowerToys 命令面板','https://learn.microsoft.com/en-us/windows/powertoys/command-palette/overview'],
      ['SimplyFile 文件夹检索','https://www.techhit.com/SimplyFile/help/QuickPick-window.html'],
      ['Edge Drop 贴边收集','https://www.edgedrop.app/'],['Dropover 暂存','https://dropoverapp.com/'],
      ['Figma 多流程','https://help.figma.com/hc/en-us/articles/360039823894-Create-and-manage-prototype-flows'],
      ['Figma 区域批注','https://help.figma.com/hc/en-us/articles/360041068574-Add-comments-to-files'],
      ['Axure 本地交付','https://docs.axure.com/axure-rp/reference/viewing-sharing-prototypes/']
    ];
    links.forEach(([label,url])=>{
      const a=make('a','',label);a.href=url;a.target='_blank';a.rel='noopener noreferrer';
      a.append(icon('external',13));$('designLinks').append(a);
    });
    showOverlay('instructions');
  }
  $('compare').onclick=compare;$('help').onclick=showHelp;
  $('shade').onclick=()=>closeOverlay();
  all('[data-close]').forEach(b=>b.onclick=()=>closeOverlay());
  function reset(){
    clearToast();closeOverlay(false);
    m=workModel();beforeMove=null;
    draft.value=draftText;draft.setSelectionRange(0,0);draft.scrollTop=0;
    $('draftState').textContent='可编辑草稿';remember();
    renderScene();take(samples[0],document.querySelector('[data-sample="0"]'));
  }
  $('resetDemo').onclick=()=>{if(m.records.length||draft.value!==draftText||m.queue.length>1||m.held.length||m.projects.length>50)showOverlay('confirm');else reset();};
  $('confirmReset').onclick=reset;
  document.addEventListener('keydown',e=>{
    if(m.annotation||m.composing||e.isComposing||e.keyCode===229)return;
    if(e.key==='Escape'){
      e.preventDefault();
      if(m.overlay==='records' && m.menuId!==null){m.menuId=null;drawRecords();}
      else if(m.overlay)closeOverlay();
      else if(m.picking)cancel();
      else clearToast();
    }else if(e.key==='Tab' && m.overlay){
      const nodes=[...$(m.overlay).querySelectorAll('button,input,a')].filter(n=>!n.disabled&&n.getClientRects().length);
      const first=nodes[0], last=nodes[nodes.length-1];
      if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}
      else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}
    }
  });
  document.addEventListener('pointerdown',e=>{
    if(m.annotation||m.overlay||!m.picking||m.variant!=='A')return;
    if(e.target.closest('#picker,button,#chrome,#rail,#toast,[data-sample]'))return;
    const inDraft=e.target===draft;
    if(m.editing!==null)cancel();else cancel(!inDraft);
  });

  function describe(){
    const view=m.overlay||(m.folded?'folded':m.picking?'pick':'desk');
    const desc={pick:'收集窗口',folded:'暂存栏收起',desk:'工作区',records:'收集记录',comparison:'方案对比',instructions:'说明',confirm:'重置提示'};
    return {
      variant:m.variant,variantName:variants[m.variant].name,scene:m.scene,sceneName:sceneNames[m.scene],
      view,summary:desc[view]+(view==='pick'?' · '+m.purpose:''),
      sample:m.picking?String(m.queue[0]?.id??''):'',
      preset:m.picking&&fixtures.includes(q.value)?q.value:''
    };
  }
  function reviewMode(active){
    m.annotation=active;
    clearToast();
    for(const b of all('#chrome button:not(#annotate)'))b.disabled=active;
    $('surface').toggleAttribute('inert',active);
    if(!active){
      if(reviewBack){
        const saved=reviewBack;
        closeOverlay(false);m=saved.model;m.annotation=false;beforeMove=saved.moving;
        q.value=saved.value;anchor=null;
        renderScene();renderPicker();
        if(m.picking&&m.options[saved.active])select(saved.active,true);
        const overlay=saved.overlay;
        if(overlay==='comparison')compare();
        else if(overlay==='records'){showOverlay('records');drawRecords();}
        else if(overlay==='instructions')showHelp();
        else if(overlay==='confirm')showOverlay('confirm');
        reviewBack=null;
      }
      focusLater();
    }
  }
  function locate(c){
    if(!variants[c.variant]||!sceneNames[c.scene])return;
    if(!reviewBack)reviewBack={model:m,value:q.value,active:m.active,overlay:m.overlay,moving:beforeMove};
    if(m.overlay)$(m.overlay).hidden=true;
    $('shade').hidden=true;delete document.body.dataset.overlay;
    beforeMove=null;m=workModel();m.variant=c.variant;m.scene=c.scene;m.annotation=true;anchor=null;
    renderScene();
    if(c.sample!==''&&samples[Number(c.sample)]){
      const s=samples[Number(c.sample)];
      take(s.scene==='doc'?{...s,text:draftText.split('。')[0]}:s,null,true);
      m.purpose=['资料','待办','收藏'].find(p=>c.summary.endsWith(' · '+p))||'资料';
      q.value=fixtures.includes(c.preset)?c.preset:'';
    }
    renderPicker();
    if(c.view==='folded'&&narrow.matches&&m.variant==='C'){m.folded=true;renderPicker();}
    if(c.view==='records')openRecords();
    else if(c.view==='comparison')compare();
    else if(c.view==='instructions')showHelp();
    else if(c.view==='confirm')showOverlay('confirm');
    positionPicker();
    annotation?.refresh();
  }
  function saveAnnotated(data){
    const old=$('reviewPayload'),tag=old.cloneNode(false);
    tag.textContent=JSON.stringify(data).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
    if(!original.includes(old.outerHTML))throw Error('Review data slot not found');
    const html=original.replace(old.outerHTML,()=>tag.outerHTML);
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}));
    a.download='闪记-带批注评审-'+new Date().toISOString().slice(0,19).replace(/[:T]/g,'-')+'.html';
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  annotation=SJReview.mount({stage:$('stage'),button:$('annotate'),context:describe,
    onActive:reviewMode,onRestore:locate,onSaveCopy:saveAnnotated});
  reset();
  try{
    const payload=JSON.parse($('reviewPayload').textContent);
    annotation.restore(payload);
    const first=annotation.getNotes().notes[0];
    if(payload?.notes?.length&&first){
      $('annotate').click();
      locate(first.context);
      document.querySelector('.sjr-list').click();
    }
  }catch{toast('未能读取批注，已保留空白演示');}
});
