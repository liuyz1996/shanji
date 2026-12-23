// View adapter for the single project-folder presentation. All actions and
// mock data remain in the prototype. The native client is never loaded.
const clamp=(v,min,max)=>Math.min(Math.max(v,min),Math.max(min,max));
const peek=$('#peek'), surface=$('#peekMain'), peekActions=$('#peekActions');
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const peekSize=()=>clamp(Math.round(stage.clientWidth*.28),338,426);
let userPlaced=false,playing=false;
const stockOffset=offsetWindow,stockView=paintScene,stockRender=renderWorkspace,
  stockSheet=openSheet,stockAct=actOn,stockPane=contentPane;
Object.assign(ICONS,{
  eye:'<path d="M2 12S5.5 5 12 5s10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/>',
  peek:'<path d="M12 5H4q-2 0-2 2v10q0 2 2 2h8M17 4h3q2 0 2 2v12q0 2-2 2h-3q-2 0-2-2V6q0-2 2-2Z"/><path d="M6 12h5m-2-2 2 2-2 2"/>',
  plane:'<path d="m21 3-9 18-2-7-7-3zM10 14 21 3"/>',
  play:'<path d="M6 4.1c0-1.1 1.1-1.6 2-1l12 7.8a1.3 1.3 0 0 1 0 2.2L8 20.9c-.9.6-2 .1-2-1Z" fill="currentColor" stroke="none"/>',
  window:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18M8 9v11"/>'
});

scenes.splice(0,scenes.length,['desk','桌面','monitor'],['folder','项目夹','folderOpen'],
  ['text','消息','wechat'],['shot','截图','focus'],['file','文件','doc']);
const oldButtons=cardButtons;
cardButtons=v=>{
  const preview=`<button type="button" class="ico alt-eye" data-preview-open="${v.id}" title="分离预览" aria-label="分离预览">${icon('eye',16)}</button>`;
  return oldButtons(v).replace('class="item-tools">','class="item-tools">'+preview);
};
function decorate(){
  for(const node of $$('#library article[data-record],.file-tab,#edge .etag')){
    node.setAttribute('aria-controls','peek');
    node.removeAttribute('title');
    if(node.matches('.file-tab,.etag')){
      const name=pathName(Number(node.dataset.id));
      node.setAttribute('aria-label',name);
    }
  }
  for(const row of $$('#library article[data-record]')){
    const v=getItem(row.dataset.record);
    if(v) row.dataset.previewKind=v.type;
  }
}
offsetWindow=function(){
  if(isPane() && !userPlaced && !dragging){
    const spare=stage.clientWidth-$('#manager').offsetWidth;
    state.x=spare>=365 ? -Math.round(Math.min((peekSize()+24)/2,spare/2-23)) : 0;
    state.y=0;
  }
  stockOffset();
};
paintScene=function(){
  disposePreview();
  stockView();
  decorate();
  document.body.dataset.view=state.scene;
  if(state.scene==='desk'){
    for(const tag of $$('#edge .etag'))tag.setAttribute('tabindex','0');
  }
};
renderWorkspace=function(){
  disposePreview();
  stockRender();
  decorate();
  const btn=$('.window-bar .tools');
  if(btn){
    btn.insertAdjacentHTML('afterbegin',act('toggle-preview','peek','悬停预览','',18,'toggle-peek'));
    updatePreviewButton();
  }
};
contentPane=function(){ disposePreview();stockPane();decorate() };
openSheet=function(...args){disposePreview();return stockSheet(...args)};
actOn=function(a,id,btn){
  if(a==='toggle-preview'){
    preferences.active=!preferences.active;
    disposePreview();updatePreviewButton();
    inform(preferences.active?'悬停预览已开启':'悬停预览已暂停，点眼睛仍可查看');
    return;
  }
  if(['min','ascene','edgeOpen','reset-pos','reset-yes'].includes(a))userPlaced=false;
  if(a==='reset-yes'){
    preferences.active=true;preferences.follow=true;preferences.delay=210;
  }
  return stockAct(a,id,btn);
};
function updatePreviewButton(){
  const button=$('.toggle-peek');
  if(!button)return;
  button.setAttribute('aria-pressed',String(preferences.active));
  button.title=preferences.active?'暂停悬停预览':'开启悬停预览';
  button.setAttribute('aria-label',button.title);
}
hint=function(){
  // Only the desktop simulation shows demo controls. The manager stays free of banners.
  $('#hintbar').replaceChildren();
};
helpHTML=function(){
  return `<div class="help-content">
  <h3>把鼠标停在一份资料上</h3>
  <p>停留片刻，预览会从卡片旁边展开。直接移进预览即可放大、查看详情或收藏。移开后自动收回，点图钉可以让它一直留在桌面上。按 Esc 收回。</p>
  <h3>快速切换项目</h3>
  <p>悬停客户页签能预览最新消息和待办，点击才切换。按减号收回桌面后，移到屏幕边签也能预览。没有鼠标时点卡片上的眼睛，或用 Tab 聚焦卡片、空格预览。</p>
  <h3>试收一条消息</h3>
  <p>点底部「桌面」，在青禾文档中留一段草稿。按住 <kbd>${shownKey()}</kbd> 左击右侧消息，输入「宏达商务」按回车。输入「宏达商物」可用 Tab 采纳近音建议。图片和文件也能通过底部入口试收。</p>
  <h3>只在此页内演示</h3>
  <p>不监听微信、系统鼠标或剪贴板，不读取电脑上的真实资料。图纸和文件均为样例。点「看动效」播放演示，随时按 Esc 停止。</p>
  <p>要批注预览，请先点它的图钉固定，再点右下角「批注」。在批注列表导出带意见的 HTML 副本。</p></div>`;
};
const stockSettings=settingsHTML;
settingsHTML=()=>`<div class="hover-settings"><label>分离预览 <input type="checkbox" id="hoverEnabled" ${preferences.active?'checked':''}></label>
 <label>轻微跟随鼠标 <input type="checkbox" id="hoverFollows" ${preferences.follow?'checked':''}></label>
 <label>悬停多久展开 <select id="hoverTime">${[[120,'灵敏 · 0.12 秒'],[210,'默认 · 0.21 秒'],[420,'从容 · 0.42 秒']].map(([ms,name])=>option(ms,ms,name,preferences.delay)).join('')}</select></label></div>`+stockSettings();
function updateClock(){
  const d=movie?new Date(2026,11,23,10,48,0):new Date();
  $('#barTime').textContent=num(d.getHours())+':'+num(d.getMinutes());
  $('#barDate').textContent=[d.getFullYear(),num(d.getMonth()+1),num(d.getDate())].join('/');
}
function initShell(){
  $('#desktopSamples').innerHTML=`<button type="button" class="shortcut" data-source="bom" draggable="true" aria-label="报价清单示例">
      ${fileArt(blankFile)}<span>报价清单.xlsx</span>
    </button><button type="button" class="shortcut" data-source="photo" draggable="true" aria-label="样机照片示例">
      <img draggable="false" src="${images.board}" alt="样机"><span>样机照片.png</span></button>
    <button type="button" class="shortcut" data-act="pretendShot" aria-label="生成模拟截图">${icon('focus',26)}<span>模拟截图</span></button>`;
  const tray=$('#scenes');
  for(const b of $$('button',tray)){
    b.title={desk:'模拟工作桌面',folder:'打开项目夹',text:'收取一条模拟消息',shot:'收取一张模拟截图',file:'关联示例文件'}[b.dataset.sceneBtn];
  }
  updateClock();setInterval(updateClock,15000);
  document.addEventListener('change',e=>{
    const t=e.target;
    if(t.id==='hoverEnabled') preferences.active=t.checked;
    else if(t.id==='hoverFollows') preferences.follow=t.checked;
    else if(t.id==='hoverTime') preferences.delay=Number(t.value);
    updatePreviewButton();
  });
  // The original pointer move listener was registered at boot. Track the first
  // drag using its pointer-down position before it re-centers the folder.
  window.addEventListener('pointermove',e=>{
    if(dragging&&dragging.node===$('#manager')&&
       Math.hypot(e.clientX-dragging.startX,e.clientY-dragging.startY)>=4) userPlaced=true;
  },true);
}
