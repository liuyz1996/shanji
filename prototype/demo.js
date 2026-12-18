/* A self-contained interaction model. No browser storage, system hooks or uploads. */
(() => {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const panel = $('#panel');
  const source = $('#samples');
  const NOTE = '外发前先换成蓝底再给客户确认。';
  const EXAMPLES = [
    {t:'报价单.pdf', size:'248 KB', kind:'pdf'},
    {t:'报价单.pdf', size:'176 KB', kind:'pdf'},
    {t:'封面校样.png', size:'620 KB', kind:'image'},
    {t:'交付说明.txt', size:'3 KB', kind:'text'}
  ];
  const BASE_PROJECTS = ['产品研发','客户交付','短视频运营','官网重构','品牌设计','活动执行','会议筹备','渠道合作','用户调研','财务报销'];
  const PALETTE = ['#526ffe','#12a58a','#ed9036','#ad78ec','#de5b9a','#1484c6'];
  const PURPOSES = ['资料','待办','收藏'];
  const NOTES = {
    collect:['01　/　收集','两份报价，留对的那一份','展开清单，移出 176 KB 的文件，再选「客户交付 → 待办」。'],
    find:['02　/　查找','只记得对方说过“蓝底”','搜索“蓝底”，点备注摘录看原话。切换到全部项目可以扩大范围。'],
    inbox:['03　/　整理','先收下来，空了再分','点顶部带数字的收件箱，选择一条记录，再点目标项目。'],
    task:['04　/　执行','把交付时间定下来','点「明天」，再点「保存任务」。选择日期不会改变任务状态。']
  };
  const SYMBOLS = {
    search:'<circle cx="10.5" cy="10.5" r="7.6"/><path d="m16 16 5 5"/>',
    pin:'<path d="M12 17v5M6 16v-2l3-3V6H7V3h10v3h-2v5l3 3v2Z"/>',
    dots:'<path stroke-width="3.4" d="M4 12h.01M12 12h.01M20 12h.01"/>',
    down:'<path d="m6 9 6 6 6-6"/>', close:'<path d="M6 6l12 12M6 18 18 6"/>',
    minus:'<path d="M5 12h14"/>', plus:'<path d="M5 12h14M12 5v14"/>',
    up:'<path d="M12 20V4M4 12l8-8 8 8"/>', right:'<path d="m9 5 7 7-7 7"/>',
    check:'<path d="m4 12 5 5L20 6"/>', box:'<path d="M20 11v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h10M9 10l4 4 9-10"/>',
    star:'<path d="M12 2 15 8l7 1-5 5 1.2 7-6.2-3.4L5.8 21 7 14 2 9l7-1Z"/>',
    inbox:'<path d="m3 13 4-9h10l4 9v6H3zM3 13h5l2 3h4l2-3h5"/>',
    folder:'<path d="M3 19V5a1 1 0 0 1 1-1h6l2 3h7a1 1 0 0 1 1 1v2M3 19l3-8h16l-3 8H3Z"/>',
    text:'<path d="M4 5h16M4 10h16M4 15h16M4 20h9"/>',
    image:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="m3 19 9-9 9 9M7 7h.2"/>',
    sheet:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 10v10"/>',
    round:'<circle cx="12" cy="12" r="9"/>'
  };
  const UNFILED = -2;
  const ALL = -1;
  const PAGE = 6;
  const state = {};
  let messageTimer;
  const escape = text => String(text ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;')
    .replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
  const icon = (key, n=17) => '<svg viewBox="0 0 24 24" width="'+n+'" height="'+n+'" aria-hidden="true">'+SYMBOLS[key]+'</svg>';
  const button = (cmd, text, cls='', attr='') => '<button type="button" class="'+cls+'" data-cmd="'+cmd+'" '+attr+'>'+text+'</button>';
  const tool = (cmd, glyph, title) => button(cmd,icon(glyph,18),'icon','title="'+title+'" aria-label="'+title+'"');
  const projectName = id => id === ALL ? '全部项目' : state.projects[id] || '未分类';
  const dot = id => id < 0 ? '' : '<i class="dot" style="--color:'+PALETTE[id%PALETTE.length]+'"></i>';
  const folded = value => String(value || '').toLowerCase();
  const nextId = () => ++state.serial;

  function artwork(item) {
    const kind = item.kind;
    const color = {image:'#188579',text:'#556f90',pdf:'#d93e4d',sheet:'#168557'}[kind] || '#556f90';
    const shape = kind === 'pdf' ? '' : icon(SYMBOLS[kind] ? kind : 'text',24);
    return '<span class="attachmentIcon" data-kind="'+kind+'" style="--ink:'+color+'"><span class="docGlyph">'+shape+'</span></span>';
  }
  function reset() {
    Object.assign(state, {
      serial:100, project:1, tab:0, mode:'home', search:'', searching:false, pinned:[0,1,2], recent:[3,4,5],
      expanded:false, finder:null, quick:'',
      projects:BASE_PROJECTS.concat(Array.from({length:40},(_,i)=>'协作项目 '+(i+11))),
      draft:[], removed:null, undo:null, records:[], pinnedWindow:false, lastNew:[], notes:true,
      rows:[
        {id:1,t:'上一版封面.pdf',kind:'pdf',p:1,size:'128 KB',note:'请保留上一版的蓝底。',src:'文件'},
        {id:2,t:'会场平面图.pdf',kind:'pdf',p:UNFILED,size:'86 KB',src:'文件'},
        {id:3,t:'确认供应商到场时间',p:UNFILED,todo:true,src:'微信',priority:'重要'},
        {id:4,t:'确认样稿的色值和字体',p:1,todo:true,src:'邮件'},
        {id:5,t:'封面校样.png',kind:'image',p:0,size:'620 KB',note:'新版发布页保留蓝底。',src:'文件'},
        {id:6,t:'确认短片的字幕和配乐',p:2,src:'微信',star:true}
      ]
    });
    scene('collect');
  }
  function setGuide(value) {
    $('#guide').textContent = value;
  }
  function notice(message, undo) {
    const box = $('#notice');
    clearTimeout(messageTimer);
    box.textContent = message;
    box.hidden = false;
    if (undo) {
      state.undo = undo;
      box.insertAdjacentHTML('beforeend',button('undo','撤销'));
    }
    messageTimer = setTimeout(() => { box.hidden=true; },undo ? 8000 : 2600);
  }
  function renderSource() {
    const [step, headline] = NOTES[state.scene];
    $('#step').textContent = step;
    $('#headline').textContent = headline;
    for (const tab of document.querySelectorAll('[data-scene]')) {
      tab.setAttribute('aria-pressed', String(tab.dataset.scene === state.scene));
    }
    $('#message').textContent = NOTE;
    $('#message').draggable = true;
    $('#message').dataset.example = 'note';
    $('#message').title = '点击或拖动，带入这句备注';
    source.innerHTML = EXAMPLES.map((item,i) => {
      const selected = state.draft.some(v=>v.example===i);
      return '<div class="sample" draggable="true" data-example="'+i+'">'+artwork(item)+
        '<div class="grow"><b>'+escape(item.t)+'</b><small>'+item.size+'</small></div>'+
        button('sample', selected ? icon('check',14)+' 已加入' : icon('plus',14)+' 加入','','data-index="'+i+'" '+(selected ? 'disabled' : ''))+'</div>';
    }).join('');
    $('#sourceFoot').innerHTML = '<span>可将例子拖到右侧</span>'+button('bring','带入聊天原话');
  }
  function scene(name) {
    state.scene = name;
    state.searching = false;
    state.search = '';
    $('#notice').hidden = true;
    panel.hidden = false;
    $('#restore').hidden = true;
    setGuide(NOTES[name][2]);
    if (name === 'collect') {
      if (!state.draft.length) {
        state.draft = EXAMPLES.slice(0,3).map((v,example)=>({...v,example}));
        state.notes = true;
      }
      collect();
    } else {
      state.project = name === 'find' ? 1 : ALL;
      state.tab = name === 'task' ? 1 : 0;
      state.searching = name === 'find';
      state.search = name === 'find' ? '蓝底' : '';
      home();
      if (name === 'task') { taskEditor(state.rows.find(v=>v.id===3)); }
      if (name === 'inbox' && !unfiled().length) { setGuide('所有材料都已分配。可以从左侧加入一份文件，再选「未分类」。'); }
    }
    renderSource();
  }
  function addExample(id) {
    if (id === 'note') {
      state.notes = true;
    } else {
      const entry = EXAMPLES[Number(id)];
      if (!entry || state.draft.some(item=>item.example===Number(id))) {return;}
      state.draft.push({...entry,example:Number(id)});
    }
    state.removed = null;
    state.expanded = state.draft.length>1;
    state.scene = 'collect';
    setGuide('按名称或首字母搜索项目，也可先放到未分类。');
    collect();
  }
  function renderBatch() {
    const list = $('#batch');
    const undo = state.removed ? '<div class="sj-status" role="status">已移出 1 项'+button('undoRemove','撤销','sj-undo')+'</div>' : '';
    list.hidden = state.draft.length < 2 && !state.removed;
    const content = state.draft.map((row,i)=>'<li class="sj-entry" data-order="'+(i+1)+'">'+artwork(row)+
      '<span class="sj-label" title="'+escape(row.t)+'">'+escape(row.t)+'</span><span class="sj-size" data-size="'+escape(row.size)+'"></span>'+
      button('remove',icon('close',14),'sj-remove','data-index="'+i+'" aria-label="移除第 '+(i+1)+' 项 '+escape(row.t)+'" '+(state.draft.length===1?'disabled':''))+'</li>').join('');
    list.innerHTML='<summary>'+state.draft.length+' 项 · 查看清单</summary><ul>'+content+'</ul>'+undo;
    list.open=Boolean(state.expanded);
    list.ontoggle=()=>{state.expanded=list.open;};
    renderSource();
  }
  function collect() {
    $('#notice').hidden = true;
    panel.hidden = false;
    $('#restore').hidden=true;
    panel.className='quick';
    state.mode='collect';
    const previousQuery = $('#finder input')?.value || '';
    const title=state.draft.length===1 ? state.draft[0].t : '选择项目和用途';
    panel.innerHTML='<div class="inline">'+icon('folder',15)+'<b class="clip">'+escape(title)+'</b><span class="grow"></span>'+button('cancel','取消')+'</div>'+
      (state.notes?'<div class="note">导入备注 · '+NOTE+'</div>':'')+
      '<details class="sj-review" id="batch"></details><div class="finder" id="finder"></div>';
    renderBatch();
    makeFinder('collect');
    if (previousQuery) {
      $('#finder input').value = previousQuery;
      drawChoices();
    }
  }
  function overlay(title, html) {
    $('#dialog')?.remove();
    panel.insertAdjacentHTML('beforeend','<section id="dialog" role="dialog" aria-label="'+escape(title)+'"><div class="panelrow">'+
      escape(title)+'<span class="grow"></span>'+tool('close','close','关闭')+'</div>'+html+'</section>');
  }
  function makeFinder(type, item) {
    state.finder={type,item,all:false,page:0,swap:null};
    const root=$('#finder');
    root.innerHTML='<div class="search">'+icon('search',16)+'<input type="search" autocomplete="off" aria-label="搜索项目" placeholder="搜索 '+state.projects.length+' 个项目 · 名称或首字母"></div><div id="choices"></div><div id="foot" class="buttons"></div>';
    const field=root.querySelector('input');
    field.oninput=()=>{state.finder.page=0;state.finder.swap=null;drawChoices();};
    field.onkeydown=e=>{
      if (e.key!=='Enter'||e.isComposing) {return;}
      e.preventDefault();
      const first=$('#choices [data-to]');
      if (first) { choose(+first.dataset.to,e.ctrlKey ? 1 : 0); }
      else if (field.value.trim()) {newProject();}
    };
    drawChoices();
    if (field.getBoundingClientRect().width > 0) {field.focus({preventScroll:true});}
  }
  function drawChoices() {
    const f=state.finder;
    const projectIds=state.projects.map((_,i)=>i);
    const text=folded($('#finder input').value.trim());
    const short=['cpyf','khjf','dspyy','gwzg','ppsj','hdzx','hycb','qdhz','yhdy','cwbx'];
    const ids=projectIds.filter(id=>!text||folded(state.projects[id]).includes(text)||(short[id]||'xzxm'+(id+1)).startsWith(text));
    const capture=f.type==='collect';
    const select=(p,m,label,css)=>button('choose',label,css,'data-to="'+p+'" data-mode="'+m+'" aria-label="'+escape(projectName(p))+' '+PURPOSES[m]+'"');
    function line(p) {
      const pinned=state.pinned.includes(p);
      const name=dot(p)+'<span>'+escape(projectName(p))+'</span>'+(capture?'<small>资料</small>':p===state.project?icon('check',13):'');
      return '<div class="choice">'+button('pin',icon('pin',14),'pin '+(pinned?'pinned':''),'data-p="'+p+'" aria-label="'+(pinned?'取消置顶':'置顶')+'"')+
        select(p,0,name,'name')+(capture?select(p,1,icon('box',14)+'待办','use')+select(p,2,icon('star',14)+'收藏','use'):'')+'</div>';
    }
    function group(title, groupIds) {
      return '<div class="choicesTitle">'+title+'</div>'+(groupIds.length ? groupIds.map(line).join('') : '<div class="empty">暂无项目</div>');
    }
    let results='';
    if (f.swap!=null) {
      results='<div class="choicesTitle">替换哪个置顶项目？</div>'+state.pinned.map(p=>'<div class="choice">'+button('replace',dot(p)+escape(projectName(p)),'name','data-p="'+p+'"')+'</div>').join('');
    } else if (text||f.all) {
      const pages=Math.max(1,Math.ceil(ids.length/PAGE));
      const pager=pages>1?'<span class="grow"></span>'+button('prev','‹','',f.page?'':'disabled')+
        '<small>'+(f.page+1)+' / '+pages+'</small>'+button('next','›','',f.page+1<pages?'':'disabled'):'';
      results=group((text?'匹配项目':'全部项目')+' · '+ids.length+pager,ids.slice(PAGE*f.page,PAGE*(f.page+1)));
    } else {
      results=group('置顶 <small>'+state.pinned.length+' / 3</small>',state.pinned)+
        group('最近使用',state.recent.filter(i=>!state.pinned.includes(i)).slice(0,3));
    }
    $('#choices').innerHTML=results;
    $('#choices').scrollTop=0;
    $('#foot').innerHTML=f.swap!=null ? button('back','取消替换') :
      (f.type==='switch'?button('overview','总览'):'')+
      (text||f.all?button('back','返回常用'):button('all','全部项目 '+state.projects.length))+
      button('newProject',icon('plus',14)+'新建项目')+button('unfiled','未分类');
  }
  function newProject() {
    const name=$('#finder input').value.trim();
    const capture=state.finder.type==='collect';
    overlay('新建项目','<label class="dialogContent">项目名称<input id="newName" maxlength="32" placeholder="输入新项目名称" value="'+escape(name)+'"></label>'+
      (capture?'<label>收为<select id="purpose"><option>资料</option><option>待办</option><option>收藏</option></select></label>':'')+
      '<div class="actions">'+button('backFromNew','返回选项目')+button('create','确认','primary')+'</div>');
    if (capture) {
      $('#dialog .panelrow').after($('#batch'));
    }
    $('#newName').focus();
    $('#newName').onkeydown=e=>{ if(e.key==='Enter'&&!e.isComposing){createProject();} };
  }
  function createProject() {
    const name=$('#newName').value.trim();
    if (!name) {$('#newName').focus();return;}
    let id=state.projects.findIndex(t=>folded(t)===folded(name));
    if (id<0) {id=state.projects.push(name)-1;}
    choose(id,$('#purpose')?.selectedIndex||0);
  }
  function choose(p, mode) {
    const f=state.finder;
    if (!f) {return;}
    if (p>=0) {state.recent=[p,...state.recent.filter(i=>i!==p)];}
    state.finder=null;
    if (f.type==='move') {
      const old=f.item.p;
      f.item.p=p;
      home();
      if (old!==p) {
        notice('已归入'+projectName(p),()=>{ f.item.p=old;home(); });
        setGuide('归档完成。用途、备注、收藏状态都保留了。');
      }
      return;
    }
    state.project=p;
    if (f.type==='switch') {home();return;}
    const values=state.draft.length ? state.draft : [{t:NOTE,src:'微信'}];
    const created=values.map(v=>({...v,id:nextId(),src:v.src||'文件',p,todo:mode===1,star:mode===2,note:v.kind&&state.notes?NOTE:''}));
    state.rows.unshift(...created);
    state.records.unshift(...created);
    state.lastNew=created;
    state.draft=[];state.removed=null;state.expanded=false;
    state.searching=false;state.tab=mode;state.search='';
    home();
    notice(created.length+' 项 · '+projectName(p)+' / '+PURPOSES[mode],()=>{
      state.rows=state.rows.filter(v=>!created.includes(v));
      state.records=state.records.filter(v=>!created.includes(v));
      home();
    });
    setGuide('已收下 '+created.length+' 项。试试从「备注检索」找回带有“蓝底”的附件。');
  }
  function unfiled() { return state.rows.filter(v=>v.p===UNFILED); }
  function home() {
    state.mode='home';
    panel.className='';
    const pending=unfiled();
    const tasks=state.rows.filter(v=>v.todo&&!v.done&&(state.project===ALL||v.p===state.project));
    const inbox=pending.length?button('queue',icon('inbox',18)+'<span class="sj-badge">'+pending.length+'</span>','sj-inbox','id="inboxEntry" title="待整理"'):'';
    const project=button('project',dot(state.project)+'<span class="clip">'+escape(projectName(state.project))+'</span>'+icon('down',14),'','id="project"');
    panel.innerHTML='<div class="panelbar"><img src="../ui/shanji.svg" alt="">'+project+
      '<span class="grow"></span>'+inbox+tool('find','search','搜索')+tool('fix','pin','模拟置顶')+tool('options','dots','更多')+tool('hide','minus','收起')+'</div>'+
      '<div class="panelnav">'+[...PURPOSES,'记忆'].map((name,i)=>button('tab',name+(i===1?'<small>'+tasks.length+'</small>':''),state.tab===i?'on':'','data-tab="'+i+'"')).join('')+'</div>'+
      '<div id="recordSearch" class="search" '+(state.searching?'':'hidden')+'><input type="search" placeholder="搜索'+(state.project===ALL?'全部':'当前')+'项目" value="'+escape(state.search)+'">'+
      (state.project!==ALL?button('expand','搜全部项目'):'')+'</div><div id="list"></div>'+
      '<form id="entry"><input maxlength="2000" aria-label="快速记录" placeholder="'+(state.tab===1?'添加待办，回车保存…':'记一句，或粘贴内容…')+'"><button aria-label="加入">'+icon('up')+'</button></form>';
    panel.querySelector('[data-cmd=fix]').setAttribute('aria-pressed',String(state.pinnedWindow));
    const field=$('#recordSearch input');
    field.oninput=()=>{state.search=field.value;renderList();};
    if (state.searching) {field.focus({preventScroll:true});field.select();}
    $('#entry input').value=state.quick;
    $('#entry input').oninput=e=>{state.quick=e.target.value;};
    $('#entry').onsubmit=e=>{
      e.preventDefault();
      const t=$('#entry input').value.trim();
      if (!t) {return;}
      state.quick='';
      const row={id:nextId(),t,p:state.project===ALL?UNFILED:state.project,todo:state.tab===1,star:state.tab===2,src:'手动'};
      if (state.tab!==3) {state.rows.unshift(row);}
      state.records.unshift(row);
      state.searching=false;state.search='';home();notice('已收下');
    };
    renderList();
    renderSource();
  }
  function hit(note, query) {
    const pos=folded(note).indexOf(folded(query));
    if (!query||pos<0) {return '';}
    const start=Math.max(0,pos-6);
    return '<button class="sj-hit" data-cmd="open"><span>'+(start?'…':'')+escape(note.slice(start,pos))+
      '<mark>'+escape(note.slice(pos,pos+query.length))+'</mark>'+escape(note.slice(pos+query.length))+'</span></button>';
  }
  function record(row) {
    const prefix=row.todo ? button('done',icon(row.done?'check':'round',20),'check','aria-label="切换完成状态"') : '';
    const meta=state.project===ALL?button('move',dot(row.p)+escape(projectName(row.p))):'';
    const body=(row.kind?artwork(row):'')+'<div class="label '+(row.done?'complete':'')+'"><b>'+escape((row.todo&&row.kind?'处理 ':'')+row.t)+'</b>'+
      (row.size?'<div class="sub">'+({pdf:'PDF 文档',image:'图片',text:'文本',sheet:'电子表格'}[row.kind]||'文件')+' · '+escape(row.size)+'</div>':'')+
      (row.due?'<div class="sub">截止 '+escape(row.due)+'</div>':'')+'</div>';
    return '<article class="record" data-id="'+row.id+'"><div class="meta">'+escape(row.src)+' · 09:30<span class="grow"></span>'+meta+
      button('star',icon('star',16),row.star?'star':'','title="收藏"')+button('move',icon('dots',16),'','title="移动到项目"')+'</div>'+
      '<div class="fileBody">'+prefix+body+'</div>'+hit(row.note||'',state.search.trim())+'</article>';
  }
  function renderList() {
    const query=folded(state.search.trim());
    const rows=(state.tab===3?state.records:state.rows).filter(v=>state.project===ALL||v.p===state.project)
      .filter(v=>query?[v.t,v.note,projectName(v.p)].some(text=>folded(text).includes(query)):
        [!v.todo,v.todo,v.star,true][state.tab]);
    $('#list').innerHTML=rows.length?'<div class="section">'+(query?'搜索结果':state.tab===1?'我的待办':state.tab===3?'本次操作':'最近收纳')+'</div>'+
      rows.map(record).join(''):'<p class="empty">'+(query?'没有找到相关记录':'暂无记录')+'</p>';
  }
  function queue() {
    const rows=unfiled();
    if (!rows.length) {notice('没有待整理内容');return;}
    const content=rows.map(v=>button('move',(v.kind?artwork(v):'<span class="sj-type">'+icon(v.todo?'box':'text',18)+'</span>')+
      '<span class="sj-label"><span>'+escape(v.t)+'</span><small>'+(v.todo?'待办':'资料')+' · '+escape(v.src)+(v.star?' · 收藏':'')+
      '</small></span><span class="sj-action">归入项目'+icon('right',13)+'</span>','sj-route','data-id="'+v.id+'"')).join('');
    overlay('待整理 · '+rows.length,'<div class="sj-queue">'+content+'</div>');
  }
  function openItem(row) {
    if (row.todo) {taskEditor(row);return;}
    overlay('卡片详情','<p class="sub">'+escape(projectName(row.p))+' · '+escape(row.src)+'</p><p class="dialogContent">'+escape(row.t)+'</p>'+
      (row.note?'<p class="note">导入备注 · '+escape(row.note)+'</p>':'')+
      '<div class="actions">'+button('move','移动到项目','','data-id="'+row.id+'"')+button('makeTask','转为待办','primary','data-id="'+row.id+'"')+'</div>');
  }
  function dateValue(which) {
    if (which==='clear') {return '';}
    const date=new Date();
    const add=which==='tomorrow'?1:which==='monday'?8-(date.getDay()||7):0;
    date.setDate(date.getDate()+add);
    return [date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-');
  }
  function taskEditor(task) {
    const options=(values,selected)=>values.map((x,i)=>'<option value="'+i+'" '+(i===selected?'selected':'')+'>'+escape(x)+'</option>').join('');
    overlay('任务详情','<textarea id="titleTask" aria-label="任务标题">'+escape(task.t)+'</textarea><div class="fields">'+
      '<label>归属项目<select id="taskProject">'+options(['未分类',...state.projects],task.p<0?0:task.p+1)+'</select></label>'+
      '<label>处理状态<select id="taskState">'+options(['今天','稍后','已完成'],task.done?2:task.later?1:0)+'</select></label>'+
      '<label>截止时间<input id="ed" placeholder="可不填" value="'+escape(task.due)+'"></label>'+
      '<label>优先级<select id="taskPriority">'+options(['普通','重要'],task.priority==='重要'?1:0)+'</select></label></div>'+
      '<div class="sj-dates">'+['今天','明天','下周一','清除'].map((x,i)=>button('date',x,'','data-date="'+['today','tomorrow','monday','clear'][i]+'"')).join('')+'</div>'+
      '<div class="actions">'+button('saveTask','保存任务','','data-id="'+task.id+'"')+'</div>'+
      '<p class="note dialogContent">'+escape(task.src)+' · 09:30</p>'+(task.note?'<p class="note">导入备注 · '+escape(task.note)+'</p>':''));
    function refreshDates() {
      for (const b of document.querySelectorAll('[data-date]')) {
        const clear=b.dataset.date==='clear';
        b.disabled=clear&&!$('#ed').value;
        b.setAttribute('aria-pressed',String(!clear && $('#ed').value===dateValue(b.dataset.date)));
      }
    }
    $('#ed').oninput=refreshDates;
    refreshDates();
  }
  function saveTask(task) {
    const title=$('#titleTask').value.trim();
    if (!title) {$('#titleTask').focus();return;}
    task.t=title;
    task.due=$('#ed').value;
    task.later=$('#taskState').selectedIndex===1;
    task.done=$('#taskState').selectedIndex===2;
    task.priority=$('#taskPriority').selectedIndex?'重要':'普通';
    task.p=$('#taskProject').selectedIndex-1;
    if (task.p<0) {task.p=UNFILED;}
    state.searching=false;state.search='';state.project=task.p;state.tab=1;
    home();
    setGuide(task.due ? '已记录截止时间 '+task.due+'。点待办标题可以再次编辑。' : '任务已保存，未设置截止时间。');
    notice('已保存任务');
  }
  function projectChooser(row) {
    overlay(row?'移动到项目':'切换项目','<div class="finder" id="finder"></div>');
    makeFinder(row?'move':'switch',row);
  }
  function cancel() {
    if ($('#dialog')) {
      if ($('#dialog #batch')) {$('#finder').before($('#batch'));}
      if ($('#newName') && state.finder?.type!=='collect') {
        projectChooser(state.finder.item);
      } else {$('#dialog').remove();}
      return;
    }
    if (state.mode==='collect') {state.draft=[]; state.removed=null; state.expanded=false;}
    state.searching=false;state.search='';home();
  }
  function runCommand(btn,row) {
    const d=btn.dataset;
    const f=state.finder;
    switch(d.cmd) {
      case 'remove': {
        if (state.draft.length<2) { return; }
        const i=Number(d.index);
        state.removed={index:i,item:state.draft.splice(i,1)[0]};
        state.expanded=true;renderBatch();break;
      }
      case 'undoRemove':
        if (state.removed) {
          state.draft.splice(state.removed.index,0,state.removed.item);
          state.removed=null;state.expanded=true;renderBatch();
        }
        break;
      case 'choose':choose(+d.to,+d.mode);break;
      case 'unfiled':choose(UNFILED,0);break;
      case 'overview':choose(ALL,0);break;
      case 'all':f.all=true;drawChoices();break;
      case 'back':f.all=false;f.swap=null;f.page=0;$('#finder input').value='';drawChoices();break;
      case 'prev':case 'next':f.page+=d.cmd==='prev'?-1:1;drawChoices();break;
      case 'newProject':newProject();break;
      case 'backFromNew':cancel();break;
      case 'create':createProject();break;
      case 'pin':
        if (state.pinned.includes(+d.p)) { state.pinned=state.pinned.filter(p=>p!==+d.p); }
        else if (state.pinned.length<3) {state.pinned.push(+d.p);}
        else {f.swap=+d.p;}
        drawChoices();break;
      case 'replace':state.pinned=state.pinned.map(p=>p===+d.p?f.swap:p);f.swap=null;drawChoices();break;
      case 'cancel':case 'close':cancel();break;
      case 'queue':queue();break;
      case 'open':openItem(row);break;
      case 'move':projectChooser(row);break;
      case 'project':projectChooser();break;
      case 'star':row.star=!row.star;renderList();break;
      case 'done':row.done=!row.done;home();break;
      case 'makeTask':row.todo=true;state.tab=1;state.search='';state.searching=false;home();taskEditor(row);break;
      case 'date':$('#ed').value=dateValue(d.date);$('#ed').oninput();break;
      case 'saveTask':saveTask(row);break;
      case 'find':state.searching=!state.searching;state.search='';home();break;
      case 'expand':state.project=ALL;home();break;
      case 'tab':state.tab=+d.tab;state.search='';state.searching=false;home();break;
      case 'undo': {
        const undo=state.undo;
        state.undo=null;$('#notice').hidden=true;
        if (undo) {undo(); notice('已撤销');}
        break;
      }
      case 'options':overlay('更多','<div class="actions">'+button('queue','待整理')+
        (state.undo?button('undo','撤销上一步'):'')+button('collect','返回收集')+'</div><p class="sub">系统托盘、日志与退出请在 Windows 版体验。</p>');break;
      case 'fix':state.pinnedWindow=!state.pinnedWindow;btn.setAttribute('aria-pressed',String(state.pinnedWindow));notice('已模拟'+(state.pinnedWindow?'置顶':'取消置顶'));break;
      case 'collect':scene('collect');break;
      case 'hide':panel.hidden=true;$('#restore').hidden=false;$('#notice').hidden=true;break;
    }
  }
  document.addEventListener('click',e=>{
    const btn=e.target.closest('button');
    if (btn?.dataset.scene) {scene(btn.dataset.scene);return;}
    if (btn?.id==='reset') {reset();return;}
    if (btn?.id==='restore') {panel.hidden=false;btn.hidden=true;return;}
    if (btn?.dataset.cmd==='bring'||e.target.closest('#message')) {addExample('note');return;}
    if (btn?.dataset.cmd==='sample') {addExample(btn.dataset.index);return;}
    const id=Number(e.target.closest('[data-id]')?.dataset.id);
    const row=state.rows.find(r=>r.id===id)||state.records.find(r=>r.id===id);
    if (btn?.dataset.cmd) {runCommand(btn,row);}
    else if (row && e.target.closest('article')) {openItem(row);}
  });
  document.addEventListener('keydown',e=>{
    if (e.isComposing) {return;}
    if (e.key==='Escape') {
      e.preventDefault();
      if (!$('#dialog') && state.searching && state.search) {state.search='';home();}
      else {cancel();}
    } else if (e.key.toLowerCase()==='f'&&e.ctrlKey&&state.mode==='home'&&!$('#dialog')) {
      e.preventDefault();state.searching=true;home();
    }
  });
  $('.context').ondragstart=e=>{
    const node=e.target.closest('[data-example]');
    if (node) {e.dataTransfer.setData('application/x-shanji-example',node.dataset.example);e.dataTransfer.effectAllowed='copy';}
  };
  document.addEventListener('dragover',e=>{
    e.preventDefault();
    panel.classList.toggle('dragging',panel.contains(e.target));
    document.querySelectorAll('.choice button.over').forEach(b=>b.classList.remove('over'));
    e.target.closest('[data-to]')?.classList.add('over');
  });
  document.addEventListener('dragend',()=>panel.classList.remove('dragging'));
  document.addEventListener('dragleave',e=>{if(!e.relatedTarget){panel.classList.remove('dragging');}});
  document.addEventListener('drop',e=>{
    e.preventDefault();
    panel.classList.remove('dragging');
    const match=e.target.closest('[data-to]');
    const assign=match && state.finder?.type==='collect';
    if (!panel.contains(e.target)||$('#dialog')) {return;}
    const sample=e.dataTransfer.getData('application/x-shanji-example');
    if (sample) {addExample(sample);}
    else if (e.dataTransfer.files.length) {
      for (const file of e.dataTransfer.files) {
        const suffix=file.name.split('.').pop().toLowerCase();
        const kind=/^(png|jpeg|jpg|webp)$/.test(suffix)?'image':suffix==='pdf'?'pdf':suffix==='xlsx'?'sheet':'text';
        state.draft.push({t:file.name,kind,size:Math.max(1,Math.round(file.size/1024))+' KB'});
      }
      state.removed=null;state.expanded=true;collect();
    } else {return;}
    if (assign) {choose(+match.dataset.to,+match.dataset.mode);}
  });
  reset();
})();
