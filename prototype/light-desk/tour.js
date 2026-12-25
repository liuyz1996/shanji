// The film and the in-page tour use the same temporary, reversible state.
// All coordinates come from the current layout. No real desktop input.
const duration=32000;
const demoStops=[1250,2560,3040,4490,5780,7260,8300,9220,10100,11250,12150,13500,
  14600,15650,17100,18800,20100,21600,23400,24400,26400,27700,30100];
function initTour(){previousScroll=0;state.compact=true;restoreFeed(null)}
function clearDemoSnippet(){
  const mark=$('#samples mark.demo-snippet');
  if(mark){const parent=mark.parentNode;mark.replaceWith(document.createTextNode(mark.textContent));parent.normalize()}
}
function resetTour(){
  clearDemoSnippet();clearTransfer();disposePreview();disposePickers();hideToast();trigger.reset();
  $$('.demo-hot,.demo-choice,.demo-highlight',stage).forEach(el=>el.classList.remove('demo-hot','demo-choice','demo-highlight'));
  $('#demoPointer').classList.remove('alt-demo');
}
function glide(a,b,t){
  const k=smooth(t);
  return {x:a.x+(b.x-a.x)*k,y:a.y+(b.y-a.y)*k};
}
function tourLayout(compact){
  state.compact=compact;userPlaced=false;
  state.width=state.height=state.x=state.y=0;
  paintScene();
}
function freshJourney(){
  if(route){
    resetTour();capture=null;pendingReturn=null;state=initial();initTour();tourLayout(true);
  }
  route={w:stage.clientWidth,h:stage.clientHeight,previous:-1,next:0,
    origin:{x:stage.clientWidth*.48,y:stage.clientHeight*.56},
    tasks:centerAt($('.category [data-id=todo]')),data:centerAt($('.category [data-id=data]'))};
}
function demoSource(key){
  const node=$('.source-row[data-source="'+key+'"]');
  const list=$('#samples'),p=boxFor(node),area=boxFor(list);
  if(p.bottom>area.bottom-6||p.top<area.top)list.scrollTop+=p.cy-area.cy;
  return node;
}
function demoQuery(text){
  const input=$('#capturePick input');
  input.value=text;
  input.dispatchEvent(new Event('input',{bubbles:true}));
}
function demoNext(i){
  const r=route;
  switch(i){
    case 0:case 1:state.section=i?'data':'todo';renderWorkspace();break;
    case 2:
      r.file=demoSource('pdf');r.file.classList.add('demo-hot');
      r.atFile=centerAt(r.file,.81,.72);break;
    case 3:
      r.file.classList.remove('demo-hot');
      originHint={...r.atFile,time:performance.now()};
      fromSource('pdf',r.file);
      r.folderField=centerAt($('#folderQuery'),.29,.55);break;
    case 4:
      demoQuery('宏达门禁');
      r.folderHit=centerAt($('#dirs .dir.on[data-id="6"]'),.83,.5);break;
    case 5:
      if(!$('#dirs .dir.on[data-id="6"]'))throw Error('Unexpected file destination');
      finishCollect(6,capture.mode);r.arrival=centerAt($('#library [data-record="30"]'),.72,.5);
      break;
    case 6:{
      hideToast();r.source=demoSource('message');
      const node=$('.sample-text',r.source).firstChild;
      const pos=node.textContent.indexOf('12V');
      const span=document.createRange();
      span.setStart(node,pos);span.setEnd(node,pos+3);
      const marker=document.createElement('mark');marker.className='demo-snippet';
      span.surroundContents(marker);r.message=centerAt(marker);
      break;
    }
    case 7:r.source.classList.add('demo-hot');break;
    case 8:
      r.source.classList.remove('demo-hot');clearDemoSnippet();
      originHint={...r.message,time:performance.now()};
      collect({...dataSamples.message,name:'12V',excerpt:true},'message');
      r.starButton=$('#capturePick [data-purpose=star]');r.star=centerAt(r.starButton,.78,.5);
      r.typing=centerAt($('#capturePick input'),.32,.5);break;
    case 9:r.starButton.click();break;
    case 10:demoQuery('hdmj');break;
    case 11:
      demoQuery('宏达门禁');
      r.commit=centerAt($('#capturePick .pick-row.current[data-id="6"] .pick-name'),.85,.5);
      break;
    case 12:
      finishCollect(6,capture.mode);r.collected=centerAt($('#library [data-record="31"]'),.75,.5);break;
    case 13:
      hideToast();r.mail=demoSource('mail');r.hand=centerAt($('.src-grip',r.mail));
      r.receive=centerAt($('.orb-receive'),.3,.58);break;
    case 14:
      r.mail.classList.add('demo-hot');
      startTransfer([{...dataSamples.mail}]);break;
    case 15:
      r.mail.classList.remove('demo-hot');trackTransfer(r.receive);
      if(!carrying.target?.choose)throw Error('The floating window did not receive the email');
      dropHere();
      r.todoButton=$('#capturePick [data-purpose=todo]');
      r.todo=centerAt(r.todoButton,.75,.5);break;
    case 16:
      r.todoButton.click();
      r.clientButton=$('#capturePick .pick-row[data-id="1"] .pick-name');
      r.confirm=centerAt(r.clientButton,.82,.5);break;
    case 17:
      if(capture?.mode!=='todo')throw Error('The email should be a task');
      r.clientButton.click();r.expand=centerAt($('.island-core [data-act=manager-big]'));break;
    case 18:
      hideToast();tourLayout(false);
      r.client=$('.file-tab[data-id="1"]');r.project=centerAt(r.client,.56,.52);break;
    case 19:showPreview(r.client,r.project,false,true);break;
    case 20:
      disposePreview();
      r.note=demoSource('lock');r.noteGrip=centerAt($('.src-grip',r.note));
      r.folder=centerAt($('.file-tab[data-id="2"]'),.8,.5);break;
    case 21:
      r.note.classList.add('demo-hot');startTransfer([{...dataSamples.lock}]);break;
    case 22:
      r.note.classList.remove('demo-hot');trackTransfer(r.folder);
      if(carrying.target?.id!==2)throw Error('The existing folder did not receive the note');
      dropHere();break;
  }
}
function demoState(t){
  if(!route||route.w!==stage.clientWidth||route.h!==stage.clientHeight||t<route.previous)freshJourney();
  const r=route;r.previous=t;
  while(r.next<demoStops.length&&t>=demoStops[r.next])demoNext(r.next++);
  let label,point;
  if(t<3040){
    label=t<1250?'悬浮窗口始终留在文档旁':'在小窗里直接查看待办和资料';
    point=t<1800?glide(r.origin,r.tasks,(t-120)/1000):glide(r.tasks,r.data,(t-1800)/570);
  }else if(t<4490){
    label='鼠标停在文件旁，按住 Alt 点右键';
    point=glide(r.data,r.atFile,(t-3040)/930);
  }else if(t<7260){
    label=t<5780?'快速导入在光标旁打开':'输入「宏达门禁」，回车关联原件';
    point=t<5780?glide(r.atFile,r.folderField,(t-4730)/850):glide(r.folderField,r.folderHit,(t-5810)/790);
  }else if(t<8300){
    label='小窗里直接看到新收的文件';
    point=glide(r.folderHit,r.arrival,(t-7260)/890);
  }else if(t<10100){
    label='选中「12V」，按住 Alt 点右键';
    point=glide(r.arrival,r.message,(t-8300)/1000);
  }else if(t<14600){
    label=t<12150?'只收选中的部分，标为收藏':t<13500?'同首拼时核对客户':'输入「宏达门禁」，回车收下';
    point=t<11250?glide(r.message,r.star,(t-10200)/875):
      t<13500?glide(r.star,r.typing,(t-11250)/750):glide(r.typing,r.commit,(t-13500)/680);
  }else if(t<15650){
    label='原消息还在，选段已收藏';point=glide(r.commit,r.collected,(t-14600)/850);
  }else if(t<17100){
    label='青禾有一封邮件需要跟进';point=glide(r.collected,r.hand,(t-15650)/1150);
  }else if(t<18800){
    label='拖到悬浮窗口，松手后选去向';
    point=glide(r.hand,r.receive,(t-17100)/1340);trackTransfer(point);
  }else if(t<21600){
    label=t<20100?'收为「待办」':'选择「青禾 · 智能照明」';
    point=t<20100?glide(r.receive,r.todo,(t-18900)/880):glide(r.todo,r.confirm,(t-20100)/890);
  }else if(t<23400){
    label='仍在宏达，需要整理时打开大窗';point=glide(r.confirm,r.expand,(t-21900)/1140);
  }else if(t<26400){
    label='在资料管理里预览青禾的待办';
    point=glide(r.expand,r.project,(t-23400)/790);
    if(activePeek)paintMotion(activePeek,t>26080?(26400-t)/320:(t-24400)/330,point,t>26080);
  }else if(t<27700){
    label='还有一条恒大的消息';point=glide(r.project,r.noteGrip,(t-26400)/1030);
  }else if(t<30100){
    label='直接拖到现有的「恒大电子」项目';
    point=glide(r.noteGrip,r.folder,(t-27700)/1610);trackTransfer(point);
  }else{
    label='资料已收好，管理窗留在原处';point=glide(r.folder,r.origin,(t-30300)/1000);
  }
  const pointer=$('#demoPointer');
  pointer.classList.toggle('alt-demo',(t>3880&&t<4650)||(t>9350&&t<10260));
  pointer.classList.toggle('down',[1250,2560,4490,10100,11250,20100,21600,23400].some(ms=>Math.abs(t-ms)<93)||
    (t>=17040&&t<18800)||(t>=27620&&t<30100));
  pointer.style.transform=`translate3d(${Math.round(point.x)-4}px,${Math.round(point.y)-3}px,0)`;
  if($('#playTitle').textContent!==label)$('#playTitle').textContent=label;
  $('#playLine i').style.transform='scaleX('+clamp(t/duration,0,1)+')';
}
