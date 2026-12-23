// The source window is a fixture. No entries come from the user's computer.
Object.assign(ICONS,{
  clipboard:'<rect x="5" y="5" width="14" height="16" rx="2"/><rect x="9" y="3" width="6" height="4" rx="1" fill="#f9fcff"/><path d="M9 12h6m-6 4h4"/>',
  tray:'<path d="M3 13 6 5h12l3 8v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M3 13h5l2 3h4l2-3h5"/>',
  batch:'<rect x="3" y="4" width="14" height="15" rx="3"/><path d="m7 11 2 2 4-4M20 7h1v12q0 3-3 3H7"/>',
  hook:'<path d="M20 5v6q0 3-3 3H4m5-5-5 5 5 5"/>',
  noteedit:'<path d="M13 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6"/><path d="m10 16 1-4 8-8a2 2 0 1 1 3 3l-8 8z"/>'
});
const archiveSamples={...dataSamples};
const feed=[
  ['message','10:52','宏达科技','林工',{...dataSamples.message}],
  ['mail','10:49','青禾电器','样板寄送安排',{source:'mail',type:'text',person:'王经理',name:'照明样板需要两套，周五前寄出，附测试报告。'}],
  ['pdf','10:43','宏达科技','12V 电源原理图.pdf',{...dataSamples.pdf,name:'12V 电源原理图.pdf',size:'286 KB'}],
  ['lock','10:38','恒大电子','周工',{source:'wechat',type:'text',person:'周工',name:'门锁主板尺寸不变，连接器换成卧式。'}],
  ['shot','10:32','宏达科技','电源输入保护 · 截图',{...shot,name:'输入端滤波电路 · 客户批注'}],
  ['bom','10:26','青禾电器','照明项目报价单.xlsx',{...blankFile,name:'照明项目报价单.xlsx',size:'148 KB'}],
  ['review','10:21','宏达科技','电源变更确认',{source:'mail',type:'text',person:'林工',name:'请以新确认的 12V 方案为准，下周二评审。'}],
  ['photo','10:18','恒大电子','门锁控制器样机.png',{...photo,name:'门锁控制器样机.png'}],
  ['explain','10:12','青禾电器','智能照明设计说明.docx',{source:'file',type:'file',name:'智能照明设计说明.docx',size:'372 KB',linked:true,ext:'docx'}],
  ['diagramRequest','10:06','宏达科技','林工',{source:'wechat',type:'text',person:'林工',name:'把修改后的原理图也一起发给我。'}],
  ['quote','09:58','宏达科技','门禁打样报价单.xlsx',{...blankFile,name:'门禁打样报价单.xlsx'}],
  ['notes','09:43','青禾电器','评审纪要 · 设计部',{source:'word',type:'text',name:'首轮试产暂定 50 台，出货前确认低亮度调光表现。'}]
].map(([key,time,company,title,sample])=>{
  dataSamples[key]={...sample,when:time,feedKey:key};
  return {key,time,company,title,v:dataSamples[key]};
});
const entryFor=key=>feed.find(r=>r.key===key);
const baseInitial=initial;
initial=function(){
  const activeSamples={...dataSamples};
  Object.assign(dataSamples,archiveSamples);
  const model=baseInitial();
  Object.assign(dataSamples,activeSamples);
  // Keep the pending request distinct from yesterday's archived messages.
  Object.assign(model.rows.find(r=>r.id===2),{name:'样机已收到，控制板的接口位置合适。'});
  Object.assign(model.rows.find(r=>r.id===6),{name:'请在周三前核对外壳尺寸，方便安排开模。'});
  Object.assign(model.rows.find(r=>r.id===7),{name:'确认第一轮试产排期',original:'确认第一轮试产排期'});
  model.logs.find(r=>r.id===2).title=model.rows.find(r=>r.id===2).name;
  model.dock='right';model.compact=false;model.locations={};
  return model;
};
state=initial();
const selectedSources=new Set();
let choosing=false;
function sampleArt(v){
  if(v.image==='board')return `<i class="src-photo"><img draggable="false" src="${images.board}" alt=""></i>`;
  if(v.type==='file')return fileArt(v);
  const source=v.source==='photo'?'snap':v.source;
  return `<i class="src-art src-${source}">${icon(sourceIcons[source]||'note',20)}</i>`;
}
function summaryOf(v){
  if(v.type==='text')return v.name;
  const kind=v.image?(v.source==='snap'?'屏幕截图':'PNG 图片'):({xlsx:'Excel 表格',docx:'Word 文档',pdf:'PDF 文档'}[v.ext]||'文件');
  return kind+' · '+v.size;
}
function sourceItem(e){
  const {key,time,company,title,v}=e;
  return `<article class="source-row" role="listitem" data-source="${key}" aria-label="${escapeHTML(title+'，'+company)}">
    <div class="src-grip" title="拖到指定项目">${sampleArt(v)}<span>${icon('dots',19)}</span></div>
    <div class="src-main">
      <div class="src-heading"><b>${escapeHTML(title)}</b><small>${escapeHTML(company)}</small><time>${time}</time></div>
      <div class="src-sub"><span class="sample-text${v.type==='text'?' can-select':''}">${escapeHTML(summaryOf(v))}</span><span class="saved-where"></span></div>
    </div>
    <button class="take-source" type="button" aria-label="收取${escapeHTML(title)}">${icon('plus',18)}</button>
  </article>`;
}
const baseDesk=renderDesk;
renderDesk=function(){
  baseDesk();
  selectedSources.clear();choosing=false;
  const root=$('.incomings');
  root.id='sourceApp';
  root.setAttribute('aria-label','模拟桌面待收资料');
  root.innerHTML=`<header class="feed-header">
    <div>${icon('tray',19)}<b>待收资料</b><span id="remaining"></span></div>
    <section class="feed-tools">
      <button data-act="pretendShot" title="模拟截图，只更新模拟剪贴板" aria-label="模拟截图">${icon('focus',17)}</button>
      <button data-act="takeClip" title="收取模拟剪贴板" aria-label="收取剪贴板">${icon('clipboard',16)}</button>
      <button id="multi" type="button" aria-pressed="false"></button>
    </section>
  </header><div class="scroll" id="samples" role="list" aria-label="按时间排列的消息和文件">${feed.map(sourceItem).join('')}</div>
  <footer id="sourceFoot"></footer>`;
  syncFeed();
};
function syncFeed(){
  const panel=$('#sourceApp');if(!panel)return;
  panel.classList.toggle('choosing',choosing);
  let remaining=0;
  for(const node of $$('.source-row',panel)){
    const key=node.dataset.source,entry=entryFor(key);
    const r=state.rows.find(row=>row.feedKey===key);
    if(!r)remaining++;
    const tagged=selectedSources.has(key);
    node.classList.toggle('was-saved',!!r);
    node.classList.toggle('chosen-source',tagged);
    node.classList.toggle('collecting',!!capture&&(capture.key===key||capture.bundle?.some(v=>v.feedKey===key)));
    const button=$('.take-source',node);
    const route=r?pathName(r.p)+' · '+(r.star?'收藏':modeName[r.mode]):'';
    button.title=choosing?(tagged?'取消选择':'选择此条'):r?'查看已收资料 · '+route:'选择项目收取';
    button.setAttribute('aria-label',entry.title+'，'+button.title);
    if(choosing)button.setAttribute('aria-pressed',String(tagged));
    else button.removeAttribute('aria-pressed');
    button.innerHTML=icon(choosing?(tagged?'check':'plus'):r?'check':'plus',17);
    $('.saved-where',node).textContent=r?'已收至 '+route:'';
  }
  $('#remaining').textContent=remaining;
  const multi=$('#multi');
  multi.innerHTML=choosing?'取消':icon('batch',15)+'多选';
  multi.setAttribute('aria-pressed',String(choosing));
  $('#sourceFoot').innerHTML=choosing?
    `<span>已选 ${selectedSources.size} 条</span><button id="takeMany" type="button" ${selectedSources.size?'':'disabled'}>选择项目 ${icon('arrow',15)}</button>`:
    `<span class="feed-guide">${icon('move',15)}<span class="drag-directions">拖到右侧项目，或点</span><span class="touch-directions">拖到下方项目，或点</span><strong>＋</strong><span>选择去向</span></span>`;
}
function feedSnapshot(){
  return {scroll:$('#samples').scrollTop,choosing,items:[...selectedSources]};
}
function restoreFeed(value){
  selectedSources.clear();
  for(const k of value?.items||[])if(entryFor(k))selectedSources.add(k);
  choosing=!!value?.choosing;syncFeed();
  $('#samples').scrollTop=Number(value?.scroll)||0;
}
function readFeedView(view){
  view.feed=feedSnapshot();view.compact=!!state.compact;
  if(capture?.anchor)view.invoke=[capture.anchor.x,capture.anchor.y];
  view.showFolder=capture?pendingReturn?.scene==='folder':isPane();
  view.bundle=capture?.bundle?.map(v=>v.feedKey).filter(k=>!!entryFor(k))||[];
  if(view.showFolder&&capture)view.folderPos=[pendingReturn.x,pendingReturn.y];
}
function restoreFeedView(view){
  if(capture&&pendingReturn&&view.showFolder){
    pendingReturn.scene='folder';
    if(Array.isArray(view.invoke)&&view.invoke.length===2&&view.invoke.every(Number.isFinite))capture.anchor={x:view.invoke[0],y:view.invoke[1]};
    if(Array.isArray(view.folderPos)&&view.folderPos.length===2&&view.folderPos.every(Number.isFinite)){
      [pendingReturn.x,pendingReturn.y]=view.folderPos;
    }
    if(Array.isArray(view.bundle)&&view.bundle.length>1)capture.bundle=view.bundle.filter(entryFor).map(key=>({...dataSamples[key]}));
    paintScene();
    pick?.revive?.(view.picker);
  }
  if($('#library')&&Number.isFinite(view.scroll))$('#library').scrollTop=view.scroll;
  if(capture&&$('#capturePick .pick-results'))$('#capturePick .pick-results').scrollTop=Number(view.pickTop)||0;
  restoreFeed(view.feed);
}
function toggleSource(key){
  if(selectedSources.has(key))selectedSources.delete(key);else selectedSources.add(key);
  syncFeed();
}
function pickedValue(key,node=null){
  const sample=key==='local'?state.copied:dataSamples[key];
  if(!sample)return null;
  const v={...sample};
  if(node&&sample.type==='text'){
    const sel=window.getSelection(),text=$('.sample-text',node);
    if(sel?.rangeCount&&sel.toString().trim()&&text?.contains(sel.anchorNode)&&text.contains(sel.focusNode))v.name=sel.toString().trim();
  }
  if(v.type==='text'&&new TextEncoder().encode(v.name).byteLength>1000000){
    inform('文字超过 1 MB，请另存为文件后关联');return null;
  }
  return v;
}
function batchValues(){
  return feed.filter(({key})=>selectedSources.has(key)).map(e=>({...e.v}));
}
function openBatch(values){
  if(!values?.length)return;
  const primary=values.find(v=>v.linked)||values[0];
  collect(primary,primary.feedKey);
  capture.bundle=values;
  if(values.length>1){capture.folders=false;showDrop();offsetWindow()}
  syncFeed();
}
const previousSource=fromSource;
fromSource=function(key,node){
  if(!entryFor(key))return previousSource(key,node);
  const row=node?.closest('.source-row')||$('#samples [data-source="'+key+'"]');
  const sample=pickedValue(key,row);
  if(sample)collect(sample,key);
};
