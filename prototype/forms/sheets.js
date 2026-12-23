function closeSheet(){
  modalPicker?.destroy();modalPicker=null;modal=null;
  $('#modalLayer').hidden=true;$('#sheet').replaceChildren();
}
// The inner route chooser borrows the same sheet. Nothing is written until Save.
function returnEditor(p){
  if(!modal?.route)return;
  modalPicker?.destroy();modalPicker=null;
  const {type,extra,nodes,top,caret}=modal.route;
  const box=$('#sheet');box.replaceChildren(...nodes);
  modal.route=null;box.className='dialog-'+type;
  box.scrollTop=top;
  if(Number.isInteger(p)){
    $('#editor').dataset.route=String(p);
    $('.route',box).innerHTML=icon('folder',16)+escapeHTML(pathName(p))+icon('chevron',15);
  }
  (caret||extra)?.focus({preventScroll:true});
}
function chooseEditorRoute(){
  const box=$('#sheet');
  const route={type:modal.type,extra:$('.route',box),nodes:Array.from(box.childNodes),top:box.scrollTop,
    caret:$('#edit-title')||$('.route',box)};
  modal.route=route;
  box.innerHTML='<header><h2 id="sheetHeading">归属项目</h2>'+act('return-edit','close','返回编辑')+'</header><div id="projectPicker"></div>';
  modalPicker=switcher($('#projectPicker'),'switch',id=>returnEditor(id),()=>returnEditor());
  modalPicker.focus();
}
function cancelSheet(){
  if(modal?.route)return returnEditor();
  closeSheet();pick?.focus();
}
function pauseForm(){
  if(!modal || modal.route || !['detail','new-task','scratch'].includes(modal.type))return null;
  const sheet=$('#sheet');
  return {type:modal.type,id:modal.id,nodes:Array.from(sheet.childNodes),field:document.activeElement,
    top:sheet.scrollTop};
}
function restoreForm(paused){
  if(!paused)return;
  openSheet(paused.type,paused.id);const sheet=$('#sheet');
  sheet.replaceChildren(...paused.nodes);sheet.scrollTop=paused.top;
  if(sheet.contains(paused.field))paused.field.focus({preventScroll:true});
}
function option(id,value,text,current){
  return `<option value="${id}" ${value===current?'selected':''}>${escapeHTML(text)}</option>`;
}
const menuLine=(key,name,title,id='',extra='')=>`<button class="action-row" data-act="${key}" data-id="${id}">${icon(name,17)}<span>${title}</span>${extra}</button>`;
function detailHTML(r){
  const task=r.mode==='todo', original=r.original||r.name;
  return `<div class="detail-meta">${chip(r)}<time>${r.time}</time>${act('star','star',r.star?'取消收藏':'加入收藏',r.id,17,r.star?'starred':'')}</div>
  ${r.image?`<button class="sheet-image" data-act="zoom" data-id="${r.id}" title="放大预览"><img src="${images[r.image]}" alt="${escapeHTML(original)}">${icon('expand',15)}</button>`:''}
  ${r.type==='file'?`<div class="linked-file">${fileArt(r)}<div><b>${escapeHTML(original)}</b><small>关联原件 · ${r.size}</small></div></div>`:''}
  <form data-editor="${r.id}" id="editor">
    ${r.type==='text'||task?`<textarea id="edit-title" aria-label="${task?'任务名称':'内容'}" rows="${task?2:4}" maxlength="1400" required>${escapeHTML(r.name)}</textarea>`:''}
    <button type="button" class="route" data-act="edit-project" data-id="${r.id}">${icon('folder',16)}${escapeHTML(pathName(r.p))}${icon('chevron',15)}</button>
    ${task?`<div class="field-pair">
      <label>处理状态<select id="timing">${['今天','稍后','已完成'].map((t,i)=>option(i,i,t,r.done?2:r.later?1:0)).join('')}</select></label>
      <label>优先级<select id="priority"><option value="0">普通</option><option value="1" ${r.priority?'selected':''}>重要</option></select></label></div>
      <label class="edit-date">截止时间<input id="due" value="${escapeHTML(r.due)}" maxlength="32" placeholder="可不填"></label>
      <div class="date-options">${['今天','明天','下周一','清除'].map((t,i)=>`<button type="button" data-act="date" data-id="${i}">${t}</button>`).join('')}</div>`:''}
    ${r.linked?`<label class="edit-date">原件关联 · 不移动源文件<input id="memo" value="${escapeHTML(r.note)}" maxlength="128" placeholder="补充备注"></label>`:''}
    ${task&&original!==r.name&&r.type==='text'?`<blockquote>${escapeHTML(original)}</blockquote>`:''}
    <div class="edit-actions"><button type="submit" class="blue-btn">${task?'保存任务':'保存'}</button>
    ${cap('purpose','layers','改用途',r.id)}${cap('sample-copy','copy','复制',r.id)}
    ${act('remove','trash','移除这条记录',r.id,17,'danger')}</div>
  </form>`;
}
function settingsHTML(){
  const key=state.key;
  return `<div class="settings-form">
  <label>来源筛选<select id="sourceFilter">${[['all','所有来源'],...Object.entries(sources)].map(([id,t])=>option(id,id,t,state.origin)).join('')}</select></label>
  <label>收藏键<select id="new-key" aria-label="收藏键">${['Alt','Control','Shift','F2','F4','F7','F8','F9','F10','F13','F14','F15','F16','F17','F18','F19','F20','F21','F22','F23','F24'].map(k=>option(k,k,k==='Control'?'Ctrl':k,key)).join('')}</select></label>
  <label>收剪贴板<select id="new-trigger">${option('double','double','连按两下',state.trigger)}${option('hold','hold','长按松开',state.trigger)}</select></label>
  <button id="trial" data-act="test-hotkey">${icon('key',16)}试按收藏键</button>
  <small id="trial-hint">只在本页试用。系统快捷键冲突需在客户端检测。</small>
  <label>背景透明度 <span id="alphaValue">${100-state.alpha}%</span></label>
  <input id="transparency" type="range" min="0" max="75" value="${100-state.alpha}" aria-label="背景透明度"></div>
  <div class="actions">
  ${menuLine('reset-pos','reset','恢复默认大小与位置')}
  ${menuLine('select-file','clip','关联样例文件')}
  ${menuLine('scratch','pencil','随手写')}
  ${menuLine('logs','log','日志管理')}
  ${menuLine('help','help','使用说明')}
  ${menuLine('exit','power','退出闪记')}</div>`;
}
function helpHTML(){
  return `<div class="help-content">
    <p>这是一个浏览器内的模拟桌面。先选「桌面」，试着在青禾的文档里写半句话。</p>
    <h3>收到另一个客户的消息</h3>
    <p>选中林工的原话，按住 <kbd>${shownKey()}</kbd> 左击，或直接点「收下」。输入 <kbd>宏达商务</kbd>，回车收为资料，Ctrl + 回车收为待办。</p>
    <h3>收图与文件</h3><p>「模拟截图」只更新页面里的剪贴板。${state.trigger==='double'?'连按两下':'长按半秒松开'} ${shownKey()}，或点击「收下」再归档。缩略图可放大，Esc 返回。文件只演示原件关联。</p>
    <h3>模糊联想</h3><p>输入「宏达商物」，Tab 先采纳「宏达商务」，再回车提交。直接回车按原字新建。拼音相同的客户请核对全名。</p>
    <h3>整理和评审</h3><p>「项目夹」和「资料带」使用同一批记录。可拖动标题空白处移动项目夹，未固定时拖到左右边缘收起。按 Esc 逐层返回。</p>
    <p>页面不连接微信、系统剪贴板或磁盘。试填资料只在当前页。圈选批注后，请在右上角导出带批注的 HTML。</p></div>`;
}
function openSheet(type,id=null){
  const r=id!==null?getItem(id):null;
  if(['detail','item-menu','move','purpose'].includes(type)&&!r){inform('该样例记录已移除');return}
  closeSheet();hideToast();trigger.reset();modal={type,id};
  const sheet=$('#sheet');
  let title='',body='',focus='';
  switch(type){
    case 'switch':case 'move':
      title=type==='move'?'移动到项目':'切换项目';body='<div id="projectPicker"></div>';break;
    case 'create-folder':{
      title='新建文件夹';
      const path=$('#folderQuery')?.value.trim()||'';
      const guess=ProjectSearch.search(state.projects,path,null,state.recent).draft;
      body=`<form id="newFolderForm"><label>上级目录<select id="parent-dir"><option value="-1">项目资料</option>${state.projects.filter(p=>!p.parent).map(p=>option(p.id,p.id,p.name,guess?.parent?.id)).join('')}</select></label><label>文件夹名称<input id="dir-name" maxlength="60" value="${escapeHTML(guess?.name||path)}" required></label>
        <p class="fine">只在模拟目录中建立关联，不写入电脑。</p><button class="blue-btn" type="submit">确认新建并关联</button></form>`;
      focus='#dir-name';break;
    }
    case 'item-menu':
      title='更多操作';body=`<div class="actions">${menuLine('detail','pencil','查看详情与编辑',id)}${menuLine('move','folder','移动到项目',id)}
        ${menuLine('purpose','layers','更改用途',id)}${menuLine('star','star',r.star?'取消收藏':'加入收藏',id)}
        ${menuLine('remove','trash','移除记录',id)}</div>`;break;
    case 'detail':
      title=r.mode==='todo'?'任务详情':'资料详情';body=detailHTML(r);break;
    case 'purpose':
      title='更改用途';body=`<p class="clip-title">${escapeHTML(r.name)}</p><div class="actions">
        ${[['data','layers','资料'],['todo','checkSquare','待办'],['star','star',r.star?'取消收藏':'加入收藏']].map(([key,i,n])=>
          menuLine('as-'+key,i,n,id,key===r.mode?icon('done',16):'')).join('')}</div>`;break;
    case 'new-task':
      title='新建待办';body=`<form id="newTask"><textarea id="taskTitle" placeholder="准备做什么？" aria-label="任务标题" required maxlength="500"></textarea>
        <div class="field-pair"><label>归属项目<select id="taskProject">${state.projects.map(p=>option(p.id,p.id,p.label,state.active)).join('')}</select></label><label>处理状态<select id="newTiming"><option value="0">今天</option><option value="1" ${id===1?'selected':''}>稍后</option></select></label></div>
        <label>截止时间<input id="due" placeholder="可不填" maxlength="32"></label><button class="blue-btn">保存任务</button></form>`;
      focus='#taskTitle';break;
    case 'menu':title='更多设置';body=settingsHTML();break;
    case 'logs':
      title='日志管理';body=`<p class="fine">本次试用 · 仅显示本页的模拟操作</p>
        <div class="actions logs">${state.logs.slice(0,25).map((x,i)=>`<p><time>${x.time}</time><b>${escapeHTML(x.action)}</b><span>成功</span></p>`).join('')}</div>`;break;
    case 'scratch':
      title='随手写';body=`<form id="scratchForm"><textarea id="scratchText" placeholder="暂存想法，随时补充" aria-label="随手写" rows="7" maxlength="1800">${escapeHTML(state.scratch||'')}</textarea>
        <button class="blue-btn" type="submit">收进闪记</button></form>`;focus='#scratchText';break;
    case 'help':title='试用说明';body=helpHTML();break;
    case 'reset':
      title='复位演示资料？';body=`<p class="fine">清除这次试填的示例，保留已写的界面批注。真实资料不受影响。</p>
        <div class="edit-actions">${cap('close-sheet','x','取消')}${cap('reset-yes','reset','复位样例','','blue-btn')}</div>`;break;
    case 'exit':
      title='退出闪记';body=`<p class="fine">演示将收回到桌面边缘，当前样例会保留。</p><div class="edit-actions">
      ${cap('close-sheet','pencil','继续编辑') }${cap('min','minus','收起窗口','','blue-btn')}</div>`;break;
    default:closeSheet();return;
  }
  sheet.className='dialog-'+type;
  sheet.innerHTML=`<header><h2 id="sheetHeading">${title}</h2>${act('close-sheet','close','关闭')}</header>${body}`;
  $('#modalLayer').hidden=false;sheet.scrollTop=0;
  if(type==='switch'||type==='move'){
    modalPicker=switcher($('#projectPicker'),'switch',p=>{
      if(type==='switch')project(p);else {
        const before=r.p;r.p=p;remember(p);historyRow(r,'移动到项目');closeSheet();redraw();
        inform('已归入 '+pathName(p),{undo:()=>{r.p=before;historyRow(r,'撤销移动');redraw()}});
      }
    },()=>closeSheet());
    modalPicker.focus();
  }else if(focus)$(focus)?.focus();
  else $('header button',sheet)?.focus({preventScroll:true});
}
function saveForms(e){
  const f=e.target, id=f.id;
  if(!['editor','newFolderForm','scratchForm','newTask'].includes(id))return;
  e.preventDefault();
  if(id==='newFolderForm'){
    const name=$('#dir-name').value.trim(),parent=getP($('#parent-dir').value);
    if(!name||/[\\/:*?"<>|]/.test(name)||name==='..'||name==='.')return inform('请使用有效的目录名称');
    const label=parent?parent.label+' / '+name:name;
    const dest=createProject({name,label,parent});finishCollect(dest,capture.mode);return;
  }
  if(id==='scratchForm'){
    state.scratch=$('#scratchText').value;
    if(!state.scratch.trim())return;
    closeSheet();collect({name:state.scratch,source:'manual',type:'text'},'note');return;
  }
  if(id==='newTask'){
    const t=$('#taskTitle').value.trim();if(!t)return;
    const v=addRecord({name:t,source:'manual',type:'text'},Number($('#taskProject').value),'todo');
    v.later=$('#newTiming').value==='1';v.due=$('#due').value.trim();closeSheet();project(v.p,'todo');receipt(v);return;
  }
  const v=getItem(f.dataset.editor);if(!v)return;
  if($('#edit-title')){
    const name=$('#edit-title').value.trim();if(!name)return;
    v.name=name;
  }
  if(v.mode==='todo'){
    v.priority=$('#priority').value==='1';v.due=$('#due').value.trim();
    v.later=$('#timing').value==='1';v.done=$('#timing').value==='2';
  }
  if(f.dataset.route!=null){v.p=Number(f.dataset.route);remember(v.p)}
  if($('#memo'))v.note=$('#memo').value;
  historyRow(v,'保存修改');closeSheet();redraw();inform('已保存修改');
}
