const welcome='点选一条消息、邮件或文件，试试闪记如何收下它。';
const splitExample=()=>`<div class="light-flow" aria-label="调光控制示意图">
  <div>${icon('sun',22)}<b>环境光</b></div>${icon('arrow',16)}
  <div>${icon('tune',22)}<b>调光驱动</b></div>${icon('arrow',16)}
  <div>${icon('light',22)}<b>LED 灯组</b></div></div>`;
function renderDesk(){
  $('#desk').innerHTML=`<article id="draftPage" class="desktop-paper">
    <header><div class="traffic"><i></i><i></i><i></i></div><span>${icon('doc',15)}青禾电器 · 设计说明</span><small>模拟文档</small></header>
    <div class="doc-wrap">
      <span class="eyebrow">产品设计部　 /　 第一轮样机评审</span>
      <h1>智能照明设计方案</h1>
      <h3>01　方案概述</h3>
      <textarea aria-label="青禾方案草稿" id="draft" spellcheck="false" data-source="doc">${escapeHTML(state.draft)}</textarea>
      <h3>02　调光控制</h3>
      ${splitExample()}
      <p class="doc-tail">复核光学参数，确认样机测试与寄送安排。</p>
    </div>
  </article>
  <div class="incomings">
    <div class="message-stack desk-item">
      <div class="alert-head"><span>${icon('wechat',21)}微信</span><small>10:42</small></div>
      <div class="note-line"><span class="avatar">林</span><div><b>林工 <small>宏达科技</small></b>
        <span data-source="message" tabindex="0" role="button" class="select-msg" aria-label="收取林工的消息">${askText}</span></div>
      </div>
      <div class="msg-actions">${cap('pretendCopy','copy','复制','message')}${cap('take','bolt','收下','message','take-now')}</div>
    </div>
    <div class="mail-sheet desk-item"><div class="alert-head"><span>${icon('mail',18)}邮件</span><small>10:24</small></div>
      <b>宏达科技 · 确认新版图纸</b>
      <p data-source="mail" role="button" tabindex="0">${escapeHTML(dataSamples.mail.name)}</p>
      ${cap('take','bolt','收下','mail','take-now')}
    </div>
    <div class="desk-files">
      <button data-source="bom" draggable="true" title="收取这份样例文件">${fileArt(blankFile)}<span>报价清单.xlsx</span></button>
      <button data-source="photo" draggable="true" title="收取样机照片"><img src="${images.board}" alt="控制板样机"><span>样机照片.png</span></button>
      <button data-act="pretendShot" title="模拟完成一次截图">${icon('focus',29)}<span>模拟截图</span></button>
    </div>
  </div>`;
  $('#draft').addEventListener('input',e=>state.draft=e.target.value);
}
function renderEdge(){
  const edge=$('#edge'),pins=state.pinned.length?state.pinned:[state.active],primary=pins.includes(state.active)?state.active:pins[0];
  edge.dataset.side=state.dock;
  edge.style.setProperty('--dock-top',Math.round(state.dockY*100)+'%');
  edge.innerHTML=`<div class="edge-peek">
    <div class="edge-top"><i class="bolt">${icon('bolt',16)}</i> 闪记 ${icon('dots',16)}</div>
    ${[primary,...pins.filter(p=>p!==primary)].map((id,k)=>{
       const p=getP(id);return `<button class="edge-card color-${k}" data-act="edgeOpen" data-id="${id}" style="--pc:${projectAccent(id)}">
         <span class="edge-book">${icon('folder',17)}</span>
         <span><b>${escapeHTML(cust(p))}</b><small>${escapeHTML(sub(p))} · ${countOf(id,'data')} 份资料</small></span>
         ${icon('chevron',14)}</button>`;
    }).join('')}
    <button class="edge-all" data-act="openAll">${icon('grid',14)} 全部项目 · ${state.projects.length}</button>
  </div><div class="edge-tags" aria-label="常用项目边签">
  ${[primary,...pins.filter(p=>p!==primary)].map((id,k)=>`<button data-act="edgeOpen" data-id="${id}" class="etag tag${k}" style="--pc:${projectAccent(id)}" title="${escapeHTML(pathName(id))}">${k===0?icon('bolt',18):''}<span>${escapeHTML(cust(getP(id)).slice(0,2))}</span></button>`).join('')}
  </div>`;
}
function prepare(key){
  state.clip=key;
  inform(key==='shot'?'截图已放入模拟剪贴板':'已复制到模拟剪贴板',{label:'收下',act:'takeClip',image:dataSamples[key]?.image});
  hint();
}
let deskFocus=null;
function keepWriting(){
  const f=document.activeElement;
  if(!f || !['draft','quick'].includes(f.id))return;
  deskFocus={field:f.id,start:f.selectionStart,end:f.selectionEnd,scroll:f.scrollTop,context:state.scene};
}
function rememberSelection(){
  const doc=$('#draft');if(doc)state.draft=doc.value;
  keepWriting();
  if(deskFocus?.context===state.scene)savedSelection={...deskFocus};
}
function restoreSelection(){
  const old=savedSelection;savedSelection=null;
  if(!old||old.context!==state.scene)return;
  const f=$('#'+old.field);
  if(f && !f.closest('[hidden]')){
    f.focus({preventScroll:true});
    f.setSelectionRange(old.start,old.end);
    f.scrollTop=old.scroll;
  }
}
function fromSource(key,node){
  const seed=key==='local'?state.copied:dataSamples[key];if(!seed)return;
  if(!node && ['message','mail'].includes(key))node=$('#desk [data-source="'+key+'"]');
  let value={...seed};
  if(key==='doc') {
    const field=$('#draft');
    value.name=field.value.slice(field.selectionStart,field.selectionEnd).trim()||field.value.trim();
  } else if(node&&value.type==='text') {
    const s=window.getSelection();
    if(s && s.rangeCount && node.contains(s.anchorNode)&&node.contains(s.focusNode)&&s.toString().trim()) value.name=s.toString().trim();
  }
  if(!value.name)return;
  if(value.type==='text'&&new TextEncoder().encode(value.name).byteLength>1000000){
    inform('文字超过 1 MB，请另存为文件后关联');return;
  }
  collect(value,key);
}
function hint(){
  const k='<kbd>'+shownKey()+'</kbd>';
  const info={
    desk:`按住 ${k} 左击样例收取 <i></i> ${state.trigger==='hold'?'长按':'连按两下'} ${k} 收下模拟剪贴板 <i></i> 悬停边签查看项目`,
    text:`输入 <kbd>hdsw</kbd> 查找宏达商务 <i></i> <kbd>Enter</kbd> 收为资料 <i></i> <kbd>Esc</kbd> 取消`,
    shot:'点图片放大 <i></i> 输入「宏达商物」后按 <kbd>Tab</kbd> 采纳联想，再按 <kbd>Enter</kbd> 收下',
    file:'输入文件夹名称或首拼 <i></i> 按 <kbd>Enter</kbd> 仅关联原件，原文件留在原处',
    folder:'点击上方项目页签切换客户 <i></i> 拖动标题栏移动 <i></i> 选择「资料带」对比横向布局',
    strip:'横向滚动浏览 <i></i> 点资料查看详情 <i></i> 选择「项目夹」回到展开视图'
  };
  $('#hintbar').innerHTML=`<span class="helper">${info[state.scene]||welcome}</span><span class="sample-badge"><i></i>离线样例</span>`;
}
function inform(text,opts={}){
  clearTimeout(toastTimer);
  const bar=$('#toast');bar.hidden=false;
  notice={...opts,text};undoAction=opts.undo||null;
  bar.innerHTML=`${opts.image&&images[opts.image]?`<img src="${images[opts.image]}" alt="本次预览">`:icon('circ',18)}
  <span>${escapeHTML(text)}</span>
  ${opts.act?`<button type="button" data-act="${opts.act}" data-id="${opts.id??''}">${escapeHTML(opts.label||'查看')}</button>`:''}
  ${opts.undo?'<button type="button" data-act="undo">撤销</button>':''}`;
  toastTimer=setTimeout(hideToast,opts.undo||opts.act?6700:2200);
}
function hideToast(){
  clearTimeout(toastTimer);$('#toast').hidden=true;notice=null;undoAction=null;
}
