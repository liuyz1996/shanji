// Separate review chrome. The three apps run in mutually isolated documents.
(() => {
  'use strict';
  const $ = (s,p=document)=>p.querySelector(s);
  const all = (s,p=document)=>Array.from(p.querySelectorAll(s));
  const raw = '<!doctype html>\n' + document.documentElement.outerHTML;
  const frame = JSON.parse($('#frameSource').textContent);
  const font = frame.match(/data:font\/woff2;base64,[A-Za-z0-9+/=]+/);
  if (font && window.FontFace) {
    const face = new FontFace('ShanjiReview','url("'+font[0]+'")',{weight:'100 900'});
    face.load().then(f=>{
      document.fonts.add(f);
      document.body.style.fontFamily='"Segoe UI",ShanjiReview,"Microsoft YaHei UI",sans-serif';
    }).catch(()=>{});
  }
  const G = {
    bolt:'M15 2 4.5 13.2a.6.6 0 0 0 .5 1H11L9 22l10.5-11.3a.6.6 0 0 0-.5-1H13L15 2Z',
    compare:'M3 4h4v16H3zM10 4h4v16h-4zM17 4h4v16h-4z',
    split:'M3 4h18v16H3zM12 4v16',
    frame:'M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M8 9h8v6H8z',
    expand:'M14 4h6v6M20 4l-7 7M10 20H4v-6m0 6 7-7',
    select:'M4 8V4h4m5 0h3m4 5V5M4 13v3m0 4h4m10-9 3 3-7 7h-3v-3zM16 13l3 3',
    chat:'M20 14a4 4 0 0 1-4 4H9l-5 3v-6a4 4 0 0 1-1-3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v6Z M8 9h8m-8 4h5',
    help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4 2.8c-.8.33-1 .85-1 1.7m0 3h.01',
    chevron:'m6 9 6 6 6-6',prev:'m15 6-6 6 6 6',next:'m9 6 6 6-6 6',
    reset:'M3 5v6h6M3.3 11a9 9 0 1 1 2.2 7',close:'m6 6 12 12M18 6 6 18',
    moon:'M21 13a9 9 0 0 1-10-10A9 9 0 1 0 21 13Z',
    sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19',
    download:'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
    edit:'M5 15 16.5 3.5l4 4L9 19l-5 1zM14 6l4 4'
  };
  const svg = id => '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+G[id]+'"/></svg>';
  for (const icon of all('[data-icon]')) icon.innerHTML=svg(icon.dataset.icon);
  const themes = {
    base:{id:'原',title:'当前版本',desc:'v0.7.0',letter:'#f2f4f9',ink:'#64738c',r:24,bg:'#fbfcff'},
    mist:{id:'A',title:'清透白',desc:'轻盈分组',letter:'#eaf3ff',ink:'#1b65db',r:23,bg:'#f1f5fb'},
    linen:{id:'B',title:'暖纸色',desc:'细线分隔',letter:'#e7f1e9',ink:'#15634c',r:14,bg:'#fdfbf6'},
    night:{id:'C',title:'深石墨',desc:'低亮度',letter:'#35394d',ink:'#c3cbff',r:20,bg:'#1d212c'}
  };
  const variants=['mist','linen','night'];
  const groups=[
    ['主面板',['todo','materials','star','history','search','empty']],
    ['快捷收取',['capture','text','fuzzy','zoom','file','batch','receipt']],
    ['项目与编辑',['projects','new','edit','card','purpose','move','removed']],
    ['更多操作',['menu','more','inbox','logs','help','exit']]
  ];
  const meta={
    todo:['待办','试试勾选任务、点日期或把「今天」改到「稍后」'],
    materials:['资料','点图片查看详情，用右侧的星标切换收藏'],
    star:['收藏','点项目名切换项目，点星标取消收藏'],
    history:['记忆','查看近期记录，点右侧图标转待办'],
    search:['搜索资料','试试搜索「12V」，也可以搜全部项目'],
    empty:['空白页','点击快捷键提示，查看使用说明'],
    capture:['截图导入','点缩略图放大，按 Esc 返回。可直接在搜索框输入 hdsw'],
    text:['文字导入','输入「宏达」，选择资料、待办或收藏'],
    fuzzy:['模糊联想','按 Tab 接受「宏达商务」，按回车确认。直接回车按原字新建'],
    zoom:['放大预览','单击大图或按 Esc，返回项目搜索'],
    file:['文件关联','试试按首拼查目录。示例文件和目录不会写入电脑'],
    batch:['批量核对','点「查看清单」展开或收起，移出错项后可撤销'],
    receipt:['保存回执','示例回执暂停计时，可以试试改用途或撤销'],
    projects:['切换项目','置顶 3 个，最近 3 个。输入 yh 找第 50 个项目'],
    new:['新建项目','核对新项目名称和用途，确认后只写入本页样例'],
    edit:['任务详情','试试修改优先级、截止时间和项目'],
    card:['图片详情','点图片放大，试试移动到项目或转为待办'],
    purpose:['改用途','把同一条消息改成待办，或添加收藏星标'],
    move:['移动资料','选择新项目，移动后可以撤销'],
    removed:['删除与撤销','示例已移除一条待办，点「撤销」恢复。这里保留回执供查看'],
    menu:['设置菜单','试试调整背景透明度，或打开日志管理。快捷键试按只在网页中生效'],
    more:['卡片操作','试试切换用途、移动和置顶'],
    inbox:['待整理','点一条待整理资料，为它指定项目'],
    logs:['日志管理','使用的是模拟日志。可筛选、搜索和展开'],
    help:['使用说明','滚动查看说明，按 Esc 返回'],
    exit:['退出提示','选择继续编辑，检查草稿是否保留']
  };
  const order=groups.flatMap(g=>g[1]);
  const featured=['todo','materials','capture','projects','edit','menu'];
  const quickScenes=new Set(['capture','text','fuzzy','zoom','file','batch','new']);
  const nodes = new Map();
  const sceneMenu=$('#sceneMenu'), drawer=$('#drawer'), stage=$('#stage'), board=$('#board');
  const params=new URLSearchParams(location.hash.slice(1));
  const sizeMode = ()=>innerWidth<=720?'one':innerWidth<1030?'pair':'all';
  const defaultScene=params.get('scene')||location.hash.slice(1);
  let scene = order.includes(defaultScene)?defaultScene:'todo';
  let chosen = variants.includes(params.get('skin'))?params.get('skin'):'mist';
  let mode = ['all','one','pair'].includes(params.get('mode'))?params.get('mode'):sizeMode();
  if(innerWidth<=720 && mode==='all') mode='one';
  let generation=0, marking=false, selectedNote=null, popupTimer=0;
  const make=(tag,cls,txt)=>{
    const x=document.createElement(tag);
    if(cls) x.className=cls;
    if(txt!==undefined) x.textContent=txt;
    return x;
  };
  function button(text,fn) {
    const b=make('button','',text); b.type='button'; b.onclick=fn; return b;
  }
  function iconButton(id,title,fn) {
    const b=button('',fn);b.className='square';b.title=title;b.ariaLabel=title;
    const i=make('span');i.dataset.icon=id;i.innerHTML=svg(id);b.append(i);return b;
  }
  function status(text) {
    const label=$('#snack');label.textContent=text;label.hidden=false;
    clearTimeout(popupTimer);popupTimer=setTimeout(()=>label.hidden=true,2500);
  }
  function showWhich() {return mode==='all'?variants:mode==='pair'?['base',chosen]:[chosen];}
  function closePopovers() {
    sceneMenu.hidden=true;$('#moreScenes').setAttribute('aria-expanded','false');
    drawer.hidden=true;$('#review').setAttribute('aria-expanded','false');
  }
  function setScene(next) {
    closePopovers(); setPen(false);
    scene=next; selectedNote=null;
    draw(true);
  }
  function setMode(next) {
    if(innerWidth<=720 && next==='all') next='one';
    mode=next;closePopovers();draw(false);
  }
  function sceneButton(key,owner) {
    const b=button(meta[key][0],()=>setScene(key));
    b.dataset.scene=key;owner.append(b);
  }
  for (const key of featured) sceneButton(key,$('#topScenes'));
  for (const [title,keys] of groups) {
    const group=make('div');group.append(make('b','',title));
    for(const s of keys)sceneButton(s,group);
    sceneMenu.append(group);
  }
  for(const name of variants) {
    const v=themes[name];
    const b=button(v.id+' '+v.title,()=>{chosen=name;draw(false);});
    b.dataset.select=name;b.style.setProperty('--color',name==='night'?'#5b6692':v.ink);$('#choices').append(b);
  }
  for(const b of all('[data-mode]')) b.onclick=()=>setMode(b.dataset.mode);
  function mount(skin) {
    const t=themes[skin];
    const group=make('section','variant');
    group.dataset.skin=skin;group.setAttribute('aria-label',t.title);
    group.style.cssText='--color:'+t.ink+';--letter:'+t.letter+';--round:'+t.r+'px;--sheet:'+t.bg;
    const label=make('div','variant-label');
    const badge=make('span','tone-id',t.id);
    label.append(badge,make('strong','',t.title),make('span','slogan',t.desc));
    const zoom=iconButton('expand','单独查看'+t.title,()=>{chosen=skin;setMode('one');});
    zoom.classList.add('goOne');label.append(zoom);
    const view=make('div','viewport'),mat=make('div','mat');
    const layer=make('div','screen-layer'),again=make('div','launchAgain');
    const restore=button('重新打开',()=>reload(n));restore.classList.add('primary');again.hidden=true;
    const message=make('span','','窗口已收起');again.append(message,restore);
    mat.append(layer,again);view.append(mat);group.append(label,view);board.append(group);
    const n={group,label,zoom,view,mat,layer,again,message,skin,el:null,w:356,h:572,scene:null,slot:'',ready:false};
    nodes.set(skin,n);bindSelection(n);
    return n;
  }
  function reload(n) {
    n.scene=scene;n.ready=false;n.slot=n.skin+'-'+(++generation);
    n.viewName=scene;n.offsets=[];delete n.group.dataset.error;
    n.again.hidden=true;n.mat.classList.add('pending');
    n.el?.remove();
    const app=document.createElement('iframe');
    app.title=themes[n.skin].title+' · '+meta[scene][0];
    app.setAttribute('sandbox','allow-scripts');
    app.referrerPolicy='no-referrer';
    const config={slot:n.slot,skin:n.skin,scene};
    const quick=quickScenes.has(scene);
    n.w=quick?372:356;n.h=quick?436:572;
    app.srcdoc=frame.replace('__SJ_CONFIG__',JSON.stringify(config));n.el=app;
    n.mat.prepend(app);fit();
  }
  function fit() {
    const visible=Array.from(nodes.values()).filter(n=>!n.group.hidden);
    if(!visible.length || !board.clientHeight)return;
    const gap= Math.max(12,Math.min(50,Math.round(innerWidth*.029)));
    const pad= innerWidth<=720?20:Math.max(34,innerWidth*.064);
    const avail=board.clientWidth-pad-gap*(visible.length-1);
    const maxHeight= Math.max(...visible.map(n=>n.h));
    const labelHeight=visible[0].label.offsetHeight+parseFloat(getComputedStyle(visible[0].group).gap);
    let target=Math.min(avail/visible.reduce((sum,n)=>sum+n.w,0),
      (board.clientHeight-labelHeight-18)/maxHeight,mode==='one'?1.27:1.15);
    if(target>1 && target<1.055) target=1;
    target=Math.max(.22,Math.floor(target*100)/100);
    board.style.setProperty('--gutter',gap+'px');
    for(const n of visible) {
      n.group.classList.toggle('isquick',n.h<=436);
      n.mat.style.cssText='--viewW:'+n.w+'px;--viewH:'+n.h+'px;--ratio:'+target;
      n.view.style.width=n.w*target+'px';n.view.style.height=n.h*target+'px';
      n.label.style.width=n.w*target+'px';
      $('.slogan',n.label).hidden=n.w*target<229;n.zoom.hidden=n.skin==='base'||mode==='one'||n.w*target<166;
    }
    $('#realSize').textContent=visible.every(n=>n.w===visible[0].w&&n.h===visible[0].h)
      ?visible[0].w+' × '+visible[0].h:'独立窗口';
  }
  function draw(reset) {
    const needed=showWhich();
    $('#choices').hidden=mode==='all';
    const current=all('[data-mode],[data-scene],[data-select]');
    for(const el of current) {
      const hit=el.dataset.mode===mode||el.dataset.scene===scene||el.dataset.select===chosen;
      el.classList.toggle('selected',hit);el.setAttribute('aria-pressed',String(hit));
    }
    const topVisible=featured.includes(scene) && !!$('#topScenes [data-scene="'+scene+'"]')?.offsetWidth;
    $('#sceneTitle').textContent=topVisible?'全部场景':meta[scene][0];
    $('#moreScenes').classList.toggle('selected',!topVisible);
    $('#hint').textContent=meta[scene][1];
    $('#number').textContent=(order.indexOf(scene)+1)+' / '+order.length;
    for(const [skin,n] of nodes)n.group.hidden=!needed.includes(skin);
    for(const skin of needed){
      const n=nodes.get(skin)||mount(skin);
      n.group.hidden=false;n.group.style.order=needed.indexOf(skin);
      if(reset || n.scene!==scene) {
        if(n.el && n.ready && n.scene!==scene && n.again.hidden){
          n.scene=scene;n.ready=false;n.mat.classList.add('pending');
          n.el.contentWindow.postMessage({kind:'switch',scene},'*');
        }else reload(n);
      }
      showBoxes(n);
    }
    fit();
  }
  window.addEventListener('message',e=>{
    const n=Array.from(nodes.values()).find(i=>i.slot===e.data?.slot && i.el?.contentWindow===e.source);
    if(!n)return;
    const p=e.data;
    if(p.kind==='location' && order.includes(p.view) && Array.isArray(p.scroll)){
      n.viewName=p.view;
      n.offsets=p.scroll.slice(0,8).map(i=>Math.max(0,Math.min(Number(i)||0,20000)));
      showBoxes(n);
    }
    if(p.kind==='loaded' && p.scene===n.scene){
      n.ready=true;n.mat.classList.remove('pending');fit();
      const target=notes[selectedNote];
      if(target && target.skin===n.skin && target.scene===n.scene && target.scroll){
        n.el.contentWindow.postMessage({kind:'offsets',scroll:target.scroll},'*');
      }
    }
    if(p.kind==='fault'||p.kind==='frameError'){n.group.dataset.error=p.reason||p.message;n.message.textContent='场景载入失败，请复位';n.again.hidden=false;n.mat.classList.remove('pending')}
    if(p.kind==='bounds') {
      if(!p.w||!p.h){n.message.textContent='窗口已收起';n.again.hidden=false;return;}
      n.again.hidden=true;
      if(p.w>=320 && p.w<=860 && p.h>=300 && p.h<=764){
        n.w=Math.round(p.w);n.h=Math.round(p.h);fit();
      }
    }
  });
  $('#moreScenes').onclick=()=> {
    const visible=sceneMenu.hidden;
    closePopovers();if(!visible)return;
    sceneMenu.hidden=false;$('#moreScenes').setAttribute('aria-expanded','true');
    const r=$('#moreScenes').getBoundingClientRect();
    sceneMenu.style.top=r.bottom+7+'px';
    sceneMenu.style.left=Math.max(14,Math.min(r.right-sceneMenu.offsetWidth,innerWidth-sceneMenu.offsetWidth-14))+'px';
  };
  $('#reset').onclick=()=>setScene(scene);
  $('#backdrop').onclick=()=>{
    const dark=document.body.classList.toggle('dusk');
    $('#backdrop span').innerHTML=svg(dark?'sun':'moon');
    $('#backdrop').title=dark?'切换浅色桌面':'切换深色桌面';
    $('#backdrop').setAttribute('aria-label',$('#backdrop').title);
  };
  const advance=step=>setScene(order[(order.indexOf(scene)+step+order.length)%order.length]);
  $('#next').onclick=()=>advance(1);$('#prev').onclick=()=>advance(-1);
  $('#guide').onclick=()=>{ closePopovers(); $('#info').showModal(); };
  for (const b of all('[data-close]')) b.onclick=()=>{
    const dest=$('#'+b.dataset.close);
    if(dest===drawer)closePopovers();else dest.close();
  };
  document.addEventListener('pointerdown',event=>{
    if(!event.target.closest('#sceneMenu,#moreScenes,#review,#drawer'))closePopovers();
  },true);
  window.addEventListener('blur',closePopovers);
  window.addEventListener('keydown',e=>{
    if($('dialog[open]')||e.isComposing||e.metaKey||e.ctrlKey||e.altKey)return;
    if(e.key==='Escape'){closePopovers();setPen(false)}
    if(['ArrowLeft','ArrowRight'].includes(e.key) && sceneMenu.hidden && drawer.hidden){
      e.preventDefault();advance(e.key==='ArrowLeft'?-1:1);
    }
  });
  new ResizeObserver(fit).observe(board);
  window.addEventListener('resize',()=>{
    if(mode==='all'&&innerWidth<=720)mode='one';
    closePopovers();draw(false);
  });

  // Feedback lives outside the app. Only bounded rectangles and plain text are serialized.
  const bundle=JSON.parse($('#embeddedFeedback').textContent);
  const embedded=Array.isArray(bundle)?bundle:bundle.notes||[];
  const valid=n=>n && order.includes(n.scene) && Object.hasOwn(themes,n.skin) &&
    typeof n.text==='string' && n.text.trim() && ['x','y','w','h'].every(k=>Number.isFinite(n[k])&&n[k]>=0&&n[k]<=1);
  const notesKey='shanji.appearance.1:' + location.pathname + ':' + (bundle.edition||'draft');
  let notes=embedded.filter(valid), memoryOnly=false, pending=null;
  try {
    const stored=JSON.parse(localStorage.getItem(notesKey)||'null');
    if(Array.isArray(stored))notes=stored.filter(valid);
  }catch{memoryOnly=true}
  function persist(){
    try{localStorage.setItem(notesKey,JSON.stringify(notes));memoryOnly=false}
    catch{memoryOnly=true}
    renderNotes();
  }
  function setPen(on){
    marking=on;selectedNote=null;
    document.body.classList.toggle('marking',on);
    $('#markHint').hidden=!on;$('#pen').setAttribute('aria-pressed',String(on));
    for(const n of nodes.values())showBoxes(n);
  }
  function placeRect(box,rect) {
    for(const [k,name] of [['x','left'],['y','top'],['w','width'],['h','height']]){
      box.style[name]=rect[k]*100+'%';
    }
  }
  function showBoxes(n) {
    if(n.layer.querySelector('.new') && marking) return;
    n.layer.replaceChildren();
    const selected=selectedNote!==null && notes[selectedNote];
    n.layer.style.display=marking?'block':'';
    n.layer.style.pointerEvents=marking?'auto':'none';
    notes.forEach((note,i)=>{
      if(note.scene!==(n.viewName||scene) || note.skin!==n.skin || (!marking && i!==selectedNote)) return;
      if(note.scroll && n.offsets && note.scroll.some((p,k)=>Math.abs(n.offsets[k]-p)>5))return;
      const rect=make('div','box');rect.dataset.index=i+1;
      placeRect(rect,note);n.layer.append(rect);
    });
    if(selected && selected.scene===(n.viewName||scene) && selected.skin===n.skin)n.layer.style.display='block';
  }
  function ask(note,index=-1) {
    pending={note,index};$('#noteTarget').textContent=themes[note.skin].title+' · '+meta[note.scene][0];
    $('#comment').value=note.text||'';$('#noteDialog').showModal();$('#comment').focus();
  }
  function bindSelection(n) {
    const layer=n.layer;
    const point=e=>{
      const r=layer.getBoundingClientRect(),cap=v=>Math.min(1,Math.max(0,v));
      return {x:cap((e.clientX-r.left)/r.width),y:cap((e.clientY-r.top)/r.height)};
    };
    let start,draft,pointer;
    function update(e){
      const stop=point(e);
      const rect={x:Math.min(start.x,stop.x),y:Math.min(start.y,stop.y),
        w:Math.abs(start.x-stop.x),h:Math.abs(start.y-stop.y)};
      placeRect(draft,rect);return rect;
    }
    layer.onpointerdown=e=>{
      if(e.button!==0||!marking||!n.ready)return;
      e.preventDefault();layer.setPointerCapture(e.pointerId);pointer=e.pointerId;
      start=point(e);draft=make('div','box new');layer.append(draft);update(e);
    };
    layer.onpointermove=e=>{if(start && e.pointerId===pointer)update(e)};
    layer.onpointercancel=()=>{draft?.remove();start=null};
    layer.onpointerup=e=>{
      if(!start||e.pointerId!==pointer||!marking)return;
      const rect=update(e);start=null;
      if(rect.w<.025 && rect.h<.025){
        rect.x=Math.min(.8,Math.max(0,rect.x-.1)); rect.y=Math.min(.91,Math.max(0,rect.y-.045));
        rect.w=.2;rect.h=.09;
      }
      rect.w=Math.min(1-rect.x,Math.max(.035,rect.w));
      rect.h=Math.min(1-rect.y,Math.max(.028,rect.h));
      placeRect(draft,rect);
      ask({scene:n.viewName||scene,skin:n.skin,scroll:n.offsets||[],...rect,text:''});
    };
  }
  function renderNotes() {
    $('#counter').textContent=notes.length;
    $('#review').setAttribute('aria-label','查看与导出 '+notes.length+' 条批注');
    $('#saveState').textContent=memoryOnly?'当前浏览器无法保存，请在关闭前导出副本。':'批注保存在本机浏览器内。发给别人时请导出副本。';
    const box=$('#notesList');box.replaceChildren();
    if(!notes.length)box.append(button('圈出要修改的区域',()=>{closePopovers();setPen(true);}));
    notes.forEach((note,i)=>{
      const row=make('div','line');
      const jump=button('',()=>{
        closePopovers();setPen(false);scene=note.scene;
        if(note.skin==='base')mode='pair';
        else {chosen=note.skin;if(innerWidth<=720)mode='one';}
        selectedNote=i;draw(true);status(note.text);
      });
      jump.className='jump';
      jump.append(make('b','',String(i+1)+'　'+themes[note.skin].title+' · '+meta[note.scene][0]),make('span','',note.text));
      const edit=iconButton('edit','编辑这条批注',()=>ask(note,i));
      row.append(jump,edit);box.append(row);
    });
    $('#exportJson').disabled=notes.length===0;
  }
  $('#noteForm').onsubmit=e=>{
    e.preventDefault();const text=$('#comment').value.trim();
    if(!text||!pending)return;
    const {note,index}=pending;const saved={...note,text};
    if(index<0)notes.push(saved);else notes[index]=saved;
    persist();pending=null;$('#noteDialog').close();setPen(false);
    selectedNote=index<0?notes.length-1:index;draw(false);
    status(memoryOnly?'已记录，请导出副本':'批注已保存在此浏览器，可从右上角导出');
  };
  $('#noteDialog').onclose=()=>{pending=null;for(const n of nodes.values()){n.layer.querySelector('.new')?.remove();showBoxes(n)}};
  $('#review').onclick=()=>{
    const open=drawer.hidden;closePopovers();
    drawer.hidden=!open;$('#review').setAttribute('aria-expanded',String(open));renderNotes();
  };
  $('#pen').onclick=()=>{closePopovers();setPen(!marking)};
  function download(data,mime,name){
    const href=URL.createObjectURL(new Blob([data],{type:mime+';charset=utf-8'}));
    const a=document.createElement('a');a.download=name;a.href=href;document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(href),20000);
  }
  function annotated() {
    const safe=JSON.stringify({edition:Date.now().toString(36),notes}).replaceAll('<','\\u003c').replaceAll('>','\\u003e').replaceAll('&','\\u0026');
    return raw.replace(/(<script id="embeddedFeedback" type="application\/json">)[\s\S]*?(<\/script>)/,
      (_,a,b)=>a+safe+b);
  }
  $('#exportHtml').onclick=()=>download(annotated(),'text/html','闪记-外观批注-'+notes.length+'.html');
  $('#exportJson').onclick=()=>download(JSON.stringify({version:1,notes},null,2),'application/json','闪记-外观批注.json');
  renderNotes();draw(false);
  if(embedded.length && notes.length)$('#review').click();
})();
