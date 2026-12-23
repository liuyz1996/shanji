// All event handling is scoped to the sample page. No native integrations.
const reviewing=()=>document.body.classList.contains('reviewing');
const stage=$('#stage');
const sceneName=key=>scenes.find(x=>x[0]===key)?.[1]||'桌面';
function applyDimensions(){
  const manager=$('#manager');
  if(state.width)manager.style.setProperty('--folder-width',state.width+'px');
  else manager.style.removeProperty('--folder-width');
  if(state.height)manager.style.setProperty('--sheet-height',state.height+'px');
  else manager.style.removeProperty('--sheet-height');
}
function offsetWindow(){
  const node=isPane()?$('#manager'):$('#drop');
  const x=Math.max(0,(stage.clientWidth-node.offsetWidth)/2);
  const anchor=capture && node.classList.contains('by-source') && innerWidth>=1000
    ?$('.incomings').getBoundingClientRect():null;
  const shift=anchor?Math.max(-x,Math.min(x-15,anchor.left+anchor.width/2-stage.clientWidth/2)):0;
  const y=Math.max(0,(stage.clientHeight-node.offsetHeight)/2-16);
  state.x=state.scene==='strip'?0:Math.max(-x-shift,Math.min(x-shift,state.x||0));
  state.y=state.scene==='strip'?0:Math.max(-y,Math.min(y,state.y||0));
  node.style.setProperty('--move-x',(state.x+shift)+'px');
  node.style.setProperty('--move-y',state.y+'px');
}
function paintScene(){
  const s=state.scene;
  stage.dataset.scene=s;
  stage.classList.toggle('in-context',!!(capture?.context && capture.value.type==='text'));
  stage.dataset.part=state.section;
  $('#edge').hidden=s!=='desk';
  $('#manager').hidden=!isPane();
  $('#desk').hidden=!['desk','strip'].includes(s) && !(capture?.context);
  $('#curtain').hidden=!capture?.context;
  $('#drop').hidden=!capture;
  if(!capture)$('#drop').replaceChildren();
  if(isPane())renderWorkspace();
  else $('#manager').replaceChildren();
  if(capture)showDrop();
  if(s==='desk')renderEdge();
  if(s==='strip')$('#hintbar').classList.add('strip-tip');else $('#hintbar').classList.remove('strip-tip');
  for(const b of $$('[data-scene-btn]'))b.setAttribute('aria-current',String(b.dataset.sceneBtn===s));
  hint();offsetWindow();
}
function navigate(next){
  if(!scenes.some(s=>s[0]===next))return;
  closeImage();hideToast();trigger.reset();
  if(next==='shot'||next==='text'||next==='file'){
    const key={shot:'shot',text:'message',file:'photo'}[next];
    collect(dataSamples[key],key,true);return;
  }
  closeSheet();
  if(capture)endCapture(true);
  if(next!==state.scene)deskFocus=savedSelection=null;
  state.scene=next;state.x=state.y=0;paintScene();
}
function enterFromDesk(id){
  state.active=id;state.section='data';remember(id);state.search='';state.origin='all';
  navigate('folder');
}
function shiftOrigin(mode){
  if(!capture)return;
  if(capture.folders)capture.fq=$('#folderQuery')?.value??'';
  else capture.query=pick?.value()??'';
  capture.folders=mode==='by-folder';showDrop();offsetWindow();
}
function removeRow(v){
  if(!v)return;
  const pos=state.rows.indexOf(v);state.rows.splice(pos,1);
  historyRow(v,'移除记录');closeSheet();redraw();
  inform('已移除，原件不受影响',{undo:()=>{
    state.rows.splice(pos,0,v);historyRow(v,'恢复记录');redraw();inform('已恢复');
  }});
}
function changePurpose(v,how){
  if(!v)return;
  const before={mode:v.mode,star:v.star,done:v.done};
  if(how==='star')v.star=!v.star;else {v.mode=how;v.done=false;}
  closeSheet();historyRow(v,'更改用途');redraw();
  inform(v.mode==='todo'?'已转为待办':v.star?'已收藏资料':'已归入资料',{undo:()=>{
    Object.assign(v,before);historyRow(v,'撤销更改');redraw();
  }});
}
function chosenDate(i){
  const d=new Date(),add=[0,1,(8-d.getDay())%7||7][i];
  d.setDate(d.getDate()+(add||0));
  $('#due').value=i===3?'':d.getFullYear()+'-'+num(d.getMonth()+1)+'-'+num(d.getDate());
}
function actOn(a,raw,b){
  const id=Number(raw),v=getItem(id);
  if(a==='ascene')return navigate(raw);
  if(['help','reset','logs','menu','switch','move','item-menu','detail','purpose','new-task','scratch','exit'].includes(a))
    return openSheet(a,raw==null||raw===''?null:id);
  switch(a){
    case 'openAll':openSheet('switch');break;
    case 'reset-yes':closeSheet();disposePickers();capture=null;state=initial();savedSelection=null;pendingReturn=null;
      trigger=SJPress.create();renderDesk();navigate('folder');inform('已复位演示资料');break;
    case 'take':fromSource(raw);break;
    case 'takeClip':fromSource(state.clip);break;
    case 'pretendShot':prepare('shot');break;
    case 'pretendCopy':prepare(raw);break;
    case 'edgeOpen':enterFromDesk(id);break;
    case 'min':navigate('desk');break;
    case 'section':state.section=raw;state.search='';state.searching=false;state.origin='all';paintScene();break;
    case 'project':project(id);break;
    case 'pin-window':state.lock=!state.lock;redraw();inform(state.lock?'已固定，贴边时保持展开':'已取消固定');break;
    case 'reset-pos':state.x=state.y=state.width=state.height=0;state.dock='right';state.dockY=.45;state.alpha=96;closeSheet();paintScene();break;
    case 'select-file':closeSheet();collect({...blankFile},'bom');break;
    case 'star':case 'complete':
      if(modal?.type==='detail'&&a==='star'){
        v.star=!v.star;
        b.classList.toggle('starred',v.star);
        b.setAttribute('aria-label',v.star?'取消收藏':'加入收藏');
        b.title=b.getAttribute('aria-label');historyRow(v,v.star?'加入收藏':'取消收藏');redraw();break;
      }
      if(modal)closeSheet();toggleRecord(id,a==='star'?'star':'done');break;
    case 'end-search':state.search='';state.searching=false;renderWorkspace();break;
    case 'close-pick':endCapture();break;
    case 'edit-project':chooseEditorRoute();break;
    case 'return-edit':returnEditor();break;
    case 'close-sheet':cancelSheet();break;
    case 'relabel':{
      const val=capture.value;
      val.source=val.source==='snap'?'photo':'snap';
      $('#previewPane').innerHTML=picturePane(val);pick?.focus();break;
    }
    case 'zoom':openImage(raw);break;
    case 'unzoom':closeImage();break;
    case 'remove':removeRow(v);break;
    case 'as-data':case 'as-todo':case 'as-star':changePurpose(v,a.slice(3));break;
    case 'by-folder':case 'by-project':shiftOrigin(a);break;
    case 'new-dir':openSheet('create-folder');break;
    case 'choose-dir':finishCollect(id,capture.mode);break;
    case 'file-mode':capture.mode=raw;$$('.file-mode button').forEach(c=>c.setAttribute('aria-pressed',String(c===b)));$('#folderQuery').focus();break;
    case 'date':chosenDate(id);break;
    case 'sample-copy':state.clip='local';state.copied=v;inform('已复制到模拟剪贴板');break;
    case 'test-hotkey':$('#trial-hint').textContent='在本页试按 '+shownKey()+'，不会收取资料。';$('#trial').focus();break;
    case 'view-saved':if(v){hideToast();project(v.p,v.mode==='todo'?'todo':v.star?'star':'data');}break;
    case 'undo':{const saved=undoAction;hideToast();saved?.();break}
  }
}
let dragging=null,blockClick=false,fileCarry=null;
function pressed(e) {
  blockClick=false;
  if(reviewing()||e.target.closest('.review-buttons,[data-form-review]'))return;
  if(!capture && !modal){
    keepWriting();
    const selected=window.getSelection();
    if(e.target.closest('[data-act="take"]') && selected?.toString() && $('.incomings').contains(selected.anchorNode))e.preventDefault();
  }
  const take=trigger.pointer(e.button,performance.now()) || (state.key==='Alt'&&e.altKey&&!e.ctrlKey&&!e.shiftKey&&!e.metaKey);
  const hit=e.target.closest('[data-source]');
  if(take&&e.button===0&&hit&&!capture&&!modal){
    e.preventDefault();blockClick=true;fromSource(hit.dataset.source,hit);return;
  }
  if(e.button!==0||modal||!$('#loupe').hidden||e.target.closest('button,input,textarea,select'))return;
  const a=e.target.closest('[data-drag]');
  if(!a||state.scene==='strip')return;
  const target=isPane()?$('#manager'):$('#drop');
  dragging={node:target,startX:e.clientX,startY:e.clientY,x:state.x||0,y:state.y||0,dist:0};
  if(a.dataset.drag==='resize'){
    dragging.resize={w:target.offsetWidth,h:$('.sheet-paper',target).offsetHeight};
  }
  a.setPointerCapture(e.pointerId);
}
function moveWindow(e) {
  if(!dragging)return;
  const dx=e.clientX-dragging.startX,dy=e.clientY-dragging.startY;
  dragging.dist=Math.max(dragging.dist,Math.hypot(dx,dy));if(dragging.dist<4)return;
  if(dragging.resize) {
    const {w,h}=dragging.resize;
    state.width=Math.max(816,Math.min(w+dx,stage.clientWidth-40-2*Math.max(0,dragging.x)));
    state.height=Math.max(306,Math.min(h+dy,stage.clientHeight-142-2*Math.max(0,dragging.y)));
    applyDimensions();
    state.x=dragging.x+(dragging.node.offsetWidth-w)/2;
    state.y=dragging.y+($('.sheet-paper',dragging.node).offsetHeight-h)/2;
  }else{
    state.x=dragging.x+dx;state.y=dragging.y+dy;
  }
  offsetWindow();
}
function finishMove(){
  const drag=dragging;dragging=null;
  if(!drag||drag.dist<4)return;
  blockClick=true;
  if(drag.resize||capture||state.lock||innerWidth<1010)return;
  const b=drag.node.getBoundingClientRect();
  if(b.left<9||innerWidth-b.right<9){
    state.dock=b.left<9?'left':'right';navigate('desk');
  }
}
function handleClick(e){
  if(reviewing()||e.target.closest('[data-form-review],#annotate,#notes'))return;
  // Ignore only the click paired with a handled gesture. New presses and
  // keyboard activation must never be disabled by an elapsed-time guard.
  if(blockClick&&e.detail>0){blockClick=false;return}
  const button=e.target.closest('[data-act]');
  if(!$('#loupe').hidden&&!e.target.closest('#loupe')){closeImage();return}
  if(e.target===$('#modalLayer')){cancelSheet();return}
  if(button?.dataset.act==='ascene'){navigate(button.dataset.id);return}
  if(capture&&!modal&&!e.composedPath().includes($('#drop'))&&!e.target.closest('#toast,#loupe,.review-buttons')){endCapture();return}
  if(button){actOn(button.dataset.act,button.dataset.id,button);return}
  const shown=e.target.closest('[data-source]');
  if(shown&&shown.id!=='draft'&&!window.getSelection()?.toString())fromSource(shown.dataset.source,shown);
}
function keyboard(e){
  if(reviewing()||e.isComposing||e.keyCode===229||e.target.closest?.('[data-form-review]'))return;
  const value=e.key;
  if(value==='Escape'){
    if(!$('#loupe').hidden)closeImage();
    else if(modal)cancelSheet();
    else if(capture)endCapture();
    else if(state.searching){state.search='';state.searching=false;renderWorkspace()}
    else if(isPane())navigate('desk');
    e.preventDefault();return;
  }
  if((e.ctrlKey||e.metaKey)&&value.toLowerCase()==='f'&&isPane()&&!modal){
    trigger.reset();e.preventDefault();$('#find').focus();$('#find').select();return;
  }
  if(e.target.matches?.('button,input,textarea,select')&&e.target.closest('[data-form-review]'))return;
  if(['Enter',' '].includes(value)&&e.target.matches?.('article[data-record],[data-source][tabindex]')){
    e.preventDefault();e.target.click();return;
  }
  if(!capture&&(!modal||['menu','detail','new-task','scratch'].includes(modal.type))){
    if(value===state.key&&state.key!=='Shift'&&state.key!=='Control'&&!e.ctrlKey&&!e.shiftKey&&!e.metaKey)e.preventDefault();
    trigger.down(e,performance.now());
  }
}
function keyboardUp(e){
  if(reviewing()||capture||(modal&&!['menu','detail','new-task','scratch'].includes(modal.type))){trigger.reset();return}
  const fired=trigger.up(e,performance.now());
  if(modal?.type==='menu'&&e.key===state.key){
    $('#trial-hint').textContent=fired?'已识别本页按键，未读取内容。':state.trigger==='double'?'再按一次 '+shownKey():'请长按半秒松开';return;
  }
  if(fired)fromSource(state.clip);
}
function register(){
  for(const s of $$('[data-i]'))s.innerHTML=icon(s.dataset.i,18);
  $('#scenes').innerHTML=scenes.map(([key,n,i])=>`<button data-scene-btn="${key}" data-act="ascene" data-id="${key}">${icon(i,16)}<span>${n}</span></button>`).join('');
  document.addEventListener('pointerdown',pressed,true);
  window.addEventListener('pointermove',moveWindow);
  window.addEventListener('pointerup',finishMove);
  window.addEventListener('pointercancel',()=>{dragging=null;trigger.reset()});
  window.addEventListener('resize',()=>{reservePicker();offsetWindow()});
  window.addEventListener('blur',()=>{dragging=null;trigger.reset();blockClick=false});
  document.addEventListener('click',handleClick);
  document.addEventListener('submit',saveForms);
  document.addEventListener('keydown',keyboard);
  document.addEventListener('keyup',keyboardUp);
  document.addEventListener('input',e=>{
    if(e.target.id==='transparency'){
      state.alpha=100-Number(e.target.value);
      $('#alphaValue').textContent=e.target.value+'%';$('#manager').style.setProperty('--alpha',state.alpha/100);
    }
    if(e.target.id==='scratchText')state.scratch=e.target.value;
  });
  document.addEventListener('change',e=>{
    if(e.target.id==='sourceFilter'){state.origin=e.target.value;contentPane();}
    if(['new-key','new-trigger'].includes(e.target.id)){
      state.key=$('#new-key').value;state.trigger=$('#new-trigger').value;
      trigger=SJPress.create({key:state.key,mode:state.trigger});hint();
      $('#trial-hint').textContent='当前只在演示页内生效。';
    }
  });
  document.addEventListener('dragstart',e=>{
    if(reviewing())return;
    const node=e.target.closest('[data-source]');
    if(!node){e.preventDefault();return}
    fileCarry=node.dataset.source;e.dataTransfer.setData('text/plain','闪记演示资料');
    e.dataTransfer.effectAllowed='copy';stage.classList.add('holding');
  });
  document.addEventListener('dragover',e=>{e.preventDefault();if(fileCarry)e.dataTransfer.dropEffect='copy'});
  document.addEventListener('drop',e=>{
    e.preventDefault();stage.classList.remove('holding');
    if(fileCarry&&!reviewing()){const key=fileCarry;fileCarry=null;fromSource(key)}
    else if(!reviewing())inform('此原型只接受页面里的样例');
  });
  document.addEventListener('dragend',()=>{fileCarry=null;stage.classList.remove('holding')});
}
// Only known demo terms and numeric positions can cross the feedback boundary.
const examples=new Set(['宏达','青禾','恒大','宏达商务','宏达门禁','宏达商物','宏达法务','商务','报价','12V','12v','hd','hdsw','hdmj','qhdq','18','018','门禁','恒大商务','试制','法务','研发','采购','']);
for(const p of state.projects) {examples.add(p.label);examples.add(p.name)}
const safeTerm=word=>examples.has(word)?word:'';
const safeChoice=(k,obj)=>typeof k==='string'&&Object.hasOwn(obj,k)?k:null;
function readView(){
  const scene=state.scene;
  const overlay=!$('#loupe').hidden;
  const refs=arr=>arr.filter(n=>Number.isInteger(n)&&n>=0&&n<50);
  return {scene,title:sceneName(scene)+(isPane()?' · '+modeName[state.section]:'')+(modal?' · '+($('#sheetHeading')?.textContent||''):''),
    section:state.section,active:state.active<50?state.active:6,x:state.x,y:state.y,width:state.width,height:state.height,
    pinned:refs(state.pinned),recent:refs(state.recent),
    source:safeChoice(capture?.key,dataSamples),tag:capture?.value.source==='photo',mode:capture?.mode,
    folders:!!capture?.folders,context:!!capture?.context,dialog:modal?.type||'',id:modal?.id<30?modal?.id:null,
    route:!!modal?.route,query:safeTerm(pick?.value()),picker:pick?.state?.(),
    modalQuery:safeTerm(modalPicker?.value()),modalPicker:modalPicker?.state?.(),
    folderName:safeTerm($('#dir-name')?.value),search:safeTerm(state.search),origin:state.origin,
    scroll:$('#library')?.scrollTop||0,left:$('.film')?.scrollLeft||0,
    pickTop:$('#capturePick .pick-results')?.scrollTop||0,dirTop:$('#dirs')?.scrollTop||0,
    projectTop:$('#projectPicker .pick-results')?.scrollTop||0,menuScroll:$('#sheet').scrollTop||0,
    magnified:overlay};
}
async function restoreView(view){
  if(!scenes.some(s=>s[0]===view.scene))return;
  closeImage();closeSheet();if(capture)endCapture(true);
  state.section=sections.some(s=>s[0]===view.section)?view.section:'data';
  state.active=getP(view.active)?.id??([-2,-1].includes(view.active)?view.active:6);
  const validIds=a=>Array.isArray(a)?[...new Set(a.filter(id=>Number.isInteger(id)&&getP(id)))]:null;
  state.pinned=(validIds(view.pinned)||state.pinned).slice(0,3);state.recent=validIds(view.recent)||state.recent;
  state.search=safeTerm(view.search);state.origin=safeChoice(view.origin,sources)||'all';
  if(['text','shot','file'].includes(view.scene))state.scene='desk';
  state.width=Math.max(0,Math.min(2000,Number(view.width)||0));
  state.height=Math.max(0,Math.min(1800,Number(view.height)||0));
  navigate(view.scene);
  if(capture){
    const key=safeChoice(view.source,dataSamples);
    if(key){capture.value={...dataSamples[key]};capture.key=key}
    if(view.tag&&capture.value.source==='snap')capture.value.source='photo';
    capture.context=!!view.context;capture.folders=!!view.folders;
    capture.mode=['todo','star'].includes(view.mode)?view.mode:'data';
    capture.query=capture.fq=safeTerm(view.query);
    paintScene();pick?.revive?.(view.picker);
  }
  if(['menu','help','logs','scratch','switch','detail','move','purpose','new-task','item-menu','exit','create-folder'].includes(view.dialog)){
    if(view.dialog!=='create-folder'||capture?.folders)openSheet(view.dialog,Number.isInteger(view.id)?view.id:null);
    if(view.route && $('#editor'))chooseEditorRoute();
    if(modalPicker){
      const box=$('#projectPicker input');box.value=safeTerm(view.modalQuery);
      modalPicker.revive(view.modalPicker);
    }
    if($('#dir-name'))$('#dir-name').value=safeTerm(view.folderName);
  }
  if(view.magnified)openImage(capture?'incoming':Number(view.id));
  state.x=Number(view.x)||0;state.y=Number(view.y)||0;offsetWindow();
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  const put=(selector,name,prop='scrollTop')=>{
    const el=$(selector);if(el)el[prop]=Number(view[name])||0;
  };
  put('#library','scroll');put('.film','left','scrollLeft');put('#sheet','menuScroll');
  put('#capturePick .pick-results','pickTop');put('#dirs','dirTop');put('#projectPicker .pick-results','projectTop');
}
register();paintBackdrop();renderDesk();
const initialScene=location.hash.slice(1);
navigate(scenes.some(s=>s[0]===initialScene)?initialScene:'folder');
window.installFormFeedback({readView,restoreView,source:originalPage});
