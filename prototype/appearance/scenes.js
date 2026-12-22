// A read-only fixture factory. Every window receives the same synthetic workday.
// The existing desktop scripts own all controls and decisions after each scene opens.
(() => {
  'use strict';
  const cfg = window.previewConfig;
  const board = '__BOARD_DATA__';
  const diagram = '__DIAGRAM_DATA__';
  const schematic = 'a'.repeat(32);
  const sample = 'b'.repeat(32);
  const original = 'c'.repeat(32);
  const projectNames = [
    '宏达门禁','青禾照明','恒大电子','宏达商务','蓝海储能','南山智造',
    ...Array.from({length:43},(_,k)=>'试制项目 '+String(k+7).padStart(2,'0')),'远航电器'
  ];
  const message = '电源由 24V 改为 12V。请更新报价单，周五前发给我。';
  const announce = (kind,props={}) => parent.postMessage({kind,slot:cfg.slot,...props},'*');
  const emit = n => n.dispatchEvent(new Event('input',{bubbles:true}));
  const fill = (selector,value) => {
    const field = document.querySelector(selector);
    if (!field) throw Error('Missing field: '+selector);
    field.value = value;
    emit(field);
  };
  const click = selector => {
    const b = document.querySelector(selector);
    if (!b) throw Error('Missing control: '+selector);
    b.click();
  };
  const byId = n => items.find(a=>a.id===n);
  const changeTone = key => {
    document.documentElement.dataset.skin = key;
    document.documentElement.dataset.demo = cfg.scene;
  };
  changeTone(cfg.skin);
  window.previewSeed = function() {
    const note = (id,src,time,t,custom={})=>({id,p:0,k:'text',t,src,time,star:false,pin:false,done:false,...custom});
    const job = (id,src,time,t,custom={})=>note(id,src,time,t,{todo:true,later:false,priority:'普通',...custom});
    const dataRows = [
      note(1,'微信','10:42',message,{star:true,origin:'微信'}),
      note(2,'截图','10:18','电源输入保护与滤波.png',{k:'img',attachment:schematic,sub:'本地图片 · 58 KB',origin:'截图'}),
      note(3,'文件','09:56','门禁控制板 BOM · V3.xlsx',{k:'file',sub:'本地文件 · 186 KB',star:true,captureNote:'12V 方案的元器件清单'}),
      note(4,'邮件','09:24','首批样机共 12 套，包装标注新料号。',{origin:'邮件'}),
      note(5,'网页','昨天','https://example.org/parts/power',{k:'link',sub:'电源模块选型'}),
      job(11,'微信','10:42','更新 12V 电源方案报价',{priority:'重要',star:true,original:message,origin:'微信'}),
      job(12,'截图','10:18','核对门禁板接口位置',{k:'img',attachment:sample,sub:'样机照片',origin:'截图',original:'门禁控制板样机.png'}),
      job(13,'邮件','09:24','整理第二轮样机测试数据',{later:true,due:'周五',origin:'邮件'}),
      job(14,'手动','昨天','确认首批样机数量',{done:true}),
      note(21,'微信','10:03','灯具亮度再调高一点，周五前寄样。',{p:1}),
      note(22,'邮件','昨天','确认下周的电源评审时间。',{p:2}),
      job(23,'微信','09:30','向客户确认调光范围',{p:1})
    ];
    if (cfg.scene === 'inbox') {
      dataRows.push(note(24,'微信','11:02','确认样机快递单号',{p:-2}),
        note(25,'截图','10:50','12V 电源图.png',{p:-2,k:'img',attachment:schematic}),
        note(26,'文件','10:29','客户需求记录.docx',{p:-2,k:'file',sub:'本地文件 · 240 KB'}));
    }
    const events = [
      [11, '添加待办 · 宏达门禁', '今天 10:42'],[2, '收下资料 · 宏达门禁','今天 10:18'],
      [3,'加入收藏 · 宏达门禁','今天 09:56'],[13,'设为稍后 · 宏达门禁','今天 09:24'],
      [14,'完成待办 · 宏达门禁','昨天 18:10']
    ].map(([id,src,time])=>{
      const v=dataRows.find(i=>i.id===id);
      return {p:v.p,t:v.t,src,time,origin:v.src,value:{...v}};
    });
    const tabMap = {todo:1,edit:1,removed:1,star:2,history:3};
    const empty = cfg.scene === 'empty';
    const data = {
      version:1,serial:120,projects:empty?[]:projectNames.slice(),project:empty?-1:0,tab:tabMap[cfg.scene]||0,
      pinnedIds:empty?[]:[0,1,2],usedIds:empty?[]:[0,3,1,4,2,5,6],items:empty?[]:dataRows,
      history:empty?[]:events,mod:'Alt',captureMode:'double',autoHide:false,paper:'',folderRefs:{}
    };
    return {data,previews:{[schematic]:diagram,[sample]:board,[original]:board}};
  };

  function shot() {
    // The sample is an in-repository diagram. No user file or clipboard is read.
    const value = {k:'img',img:diagram,t:'剪贴板图片_20261222_101800_437202.png',
      sub:'本地图片 · 58 KB',origin:'截图',src:'截图',fromClipboard:true};
    window.sjMedia.labelTask(value);
    quickImport(value,20,20);
    window.sjMedia.header(drop.querySelector('.lead'),value);
  }
  function file() {
    window.sjDesktop.importFiles({files:[{name:'门禁控制板样机.png',size:2601390,ref:original,canCopy:false}],shortcut:true});
  }
  function choose(s) {
    switch (s) {
      case 'todo': case 'materials': case 'star': case 'history': case 'empty': break;
      case 'capture': shot(); break;
      case 'fuzzy': shot(); fill('#drop .fsearch input','宏达商物'); break;
      case 'zoom': shot(); break;
      case 'text': sjDesktop.importText(message); break;
      case 'file': file(); break;
      case 'batch':
        sjDesktop.importText(message);
        sjDesktop.importFiles({files:[{name:'门禁控制板样机.png',size:2601390,ref:original,canCopy:false},
          {name:'控制板 BOM 清单.xlsx',size:190124,ref:'d'.repeat(32),canCopy:false}],shortcut:true});
        if (drop.querySelector('details')) drop.querySelector('details').open=true;
        break;
      case 'new': sjDesktop.importText(message); fill('#drop .fsearch input','朗辰电源'); click('#drop [data-cmd="new"]'); break;
      case 'projects': click('#pickP'); break;
      case 'edit': detail(byId(11)); break;
      case 'card': detail(byId(2)); break;
      case 'menu': click('#pin'); break;
      case 'more': moreCard(byId(1)); break;
      case 'purpose': chooseUse([byId(1)]); break;
      case 'move': picker(byId(1)); break;
      case 'logs': click('#openLogs'); break;
      case 'search': click('#find'); fill('#search input','12V'); break;
      case 'inbox': click('#inboxEntry'); break;
      case 'exit': fill('#quick input','待确认试产日期'); click('#pin');click('#quitApp'); break;
      case 'removed': detail(byId(11)); click('#delT'); clearTimeout(toastTimer); break;
      case 'receipt':
        shot(); click('#drop [data-to="3"][data-mode="2"]'); break;
      case 'help': click('#help');break;
    }
  }

  // Metadata is used only to color an existing source line. No handlers are replaced.
  function decorate() {
    for (const row of list.querySelectorAll('article:not([data-channel])')) {
      const v=byId(Number(row.dataset.id));
      const ch=v?.src||'记忆';
      row.dataset.channel=ch;
      row.dataset.kind=v?.k||'history';
      row.dataset.state=v?.done?'done':v?.priority==='重要'?'priority':'normal';
    }
  }
  new MutationObserver(decorate).observe(list,{childList:true,subtree:true});
  // Report only a known scene ID and numeric scroll offsets. Draft contents,
  // query strings, inputs and the HTML of a live app never enter a review export.
  const areas = ['#list','#panelMenu','#popup','#drop .fbody','#popup .fbody',
    '.folder-results','#logRows','.sj-review ul'];
  function showing(){
    const has = q=>!!popup.querySelector(q);
    if(!menu.hidden)return document.querySelector('#quitConfirm')?.hidden?'menu':'exit';
    if(!popup.hidden){
      if(has('#logManager'))return 'logs';
      if(has('#projectForm'))return 'new';
      if(has('#titleTask'))return 'edit';
      if(has('.actionlist'))return 'more';
      if(has('.intentrow'))return 'purpose';
      if(has('.sj-queue'))return 'inbox';
      if(has('.finder'))return popup.querySelector('.row strong')?.textContent.includes('移动')?'move':'projects';
      if(popup.querySelector('.row strong')?.textContent==='使用闪记')return 'help';
      return 'card';
    }
    if(!drop.hidden){
      if(drop.querySelector('.sj-zoom'))return 'zoom';
      if(drop.querySelector('.sj-review'))return 'batch';
      if(drop.classList.contains('folder-mode'))return 'file';
      if(drop.querySelector('.fgtitle')?.textContent.includes('相似'))return 'fuzzy';
      return drop.querySelector('.sj-media-lead')?'capture':'text';
    }
    if(!document.querySelector('#toast').hidden) {
      if(document.querySelector('#toast .sj-receipt-photo'))return 'receipt';
      if(document.querySelector('#toast').textContent.includes('已删除任务'))return 'removed';
    }
    if(!document.querySelector('#search').hidden)return 'search';
    if(!projects.length)return 'empty';
    return ['materials','todo','star','history'][tab]||cfg.scene;
  }
  let watchFrame=0;
  function reportView(){
    watchFrame=0;
    announce('location',{view:showing(),scroll:areas.map(q=>Math.round(document.querySelector(q)?.scrollTop||0))});
  }
  function queueView(){
    if(!watchFrame)watchFrame=requestAnimationFrame(reportView);
  }
  document.addEventListener('scroll',queueView,true);
  new MutationObserver(queueView).observe(document.body,
    {childList:true,subtree:true,attributes:true,attributeFilter:['hidden','class','open']});
  // Gallery navigation reloads only the sample day. No pixels or edited content
  // are sent to the parent. Keep the real renderer and the resource cache warm.
  function resetSample(scene) {
    document.querySelector('#popup:not([hidden]) #dismiss')?.click();
    if (quickActive) close();
    stop();
    window.sjMedia.collapse(false);
    popup.hidden=true;menu.hidden=true;
    clearTimeout(toastTimer);
    document.getElementById('toast').hidden=true;
    document.getElementById('search').hidden=true;
    document.getElementById('origin').value='';
    q.value=search.value=origin='';
    for(const key of Object.keys(window.sjFolderRefs)) delete window.sjFolderRefs[key];
    cfg.scene=scene;
    changeTone(cfg.skin);
    const {data,previews}=window.previewSeed();
    ({items,history,serial,project,projects,tab,pinnedIds,usedIds}=data);
    for(const item of items) if(item.k==='img')item.img=previews[item.attachment];
    syncKeys();open();render();
    list.scrollTop=0;
    window.previewStart();
  }
  window.addEventListener('message', e=>{
    if(e.source!==parent || !e.data) return;
    if (e.data.kind==='switch') {
      try {resetSample(e.data.scene)}
      catch(err) {announce('fault',{reason:String(err).slice(0,110)})}
    }
    if (e.data.kind==='offsets' && Array.isArray(e.data.scroll)) {
      areas.forEach((q,k)=>{
        const node=document.querySelector(q);
        if(node && node.getClientRects().length && Number.isFinite(e.data.scroll[k]))
          node.scrollTop=e.data.scroll[k];
      });
      queueView();
    }
    if (e.data.kind==='tone') changeTone(e.data.skin);
    if (e.data.kind==='review-focus') {
      const input=document.querySelector('#drop:not([hidden]) #folderSearch,#drop:not([hidden]):not(.folder-mode) .fsearch input');
      if(input) input.focus({preventScroll:true});
    }
  });
  let wave = 0;
  window.previewStart = () => {
    const turn = ++wave;
    try {
      choose(cfg.scene);
      decorate();
      const wait=()=> {
        if(cfg.scene==='zoom'){
          const b=document.querySelector('#drop .sj-thumbnail');
          if(!b || b.disabled) return;
          b.click();
        }
        if(cfg.scene==='receipt') {
          if(!document.querySelector('#toast:not([hidden]) .sj-receipt-photo')?.naturalWidth) return;
          clearTimeout(toastTimer);
        }
        if(cfg.scene==='file' && !document.querySelector('#folderSearch')) return;
        if(cfg.scene==='logs' && !document.querySelector('#logManager')) return;
        return true;
      };
      let rounds=0;
      function finish(){
        if(turn!==wave) return;
        if(!wait()){
          if(++rounds<140)return setTimeout(finish,25);
          announce('fault',{reason:'未完成 '+cfg.scene+' 的渲染'});
          return;
        }
        announce('loaded',{scene:cfg.scene,quick:!!quickActive});
        queueView();
      }
      requestAnimationFrame(finish);
    } catch (err) {
      announce('fault',{reason:String(err).slice(0,110)});
    }
  };
})();
