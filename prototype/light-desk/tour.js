// The tour and the video share the real desktop. All operations are local
// to a temporary copy of the state. Seeking is deterministic, even backwards.
const duration=30000;
const demoStops=[920,1250,2940,3350,4200,5350,7250,8090,9320,10700,12800,13600,15100,
  16400,18200,19500,21000,22500,23300,25300,26500,28500];
function initTour(){previousScroll=0;closeIsland(true);restoreFeed(null)}
function clearDemoSnippet(){
  const mark=$('#samples mark.demo-snippet');
  if(mark){const parent=mark.parentNode;mark.replaceWith(document.createTextNode(mark.textContent));parent.normalize()}
}
function resetTour(){
  clearDemoSnippet();
  clearTransfer();disposePreview();closeIsland(true);disposePickers();hideToast();trigger.reset();
  $$('.demo-hot,.demo-choice,.demo-highlight',stage).forEach(el=>el.classList.remove('demo-hot','demo-choice','demo-highlight'));
  $('#demoPointer').classList.remove('alt-demo');
}
function glide(a,b,t){
  const k=smooth(t);
  return {x:a.x+(b.x-a.x)*k,y:a.y+(b.y-a.y)*k};
}
function tourLayout(compact){
  closeIsland(true);state.compact=compact;
  userPlaced=false;state.width=state.height=state.x=state.y=0;
  paintScene();
}
function freshJourney(){
  if(route){
    resetTour();capture=null;pendingReturn=null;state=initial();initTour();tourLayout(false);
  }
  const first=$('#library [data-record="1"]');
  route={w:stage.clientWidth,h:stage.clientHeight,previous:-1,next:0,
    origin:{x:stage.clientWidth*.51,y:stage.clientHeight*.82},
    first,photo:centerAt(first,.31,.46),minus:centerAt($('.window-bar [data-act=min]'))};
}
function demoNext(i){
  const r=route;
  switch(i){
    case 0:break;
    case 1:showPreview(r.first,r.photo,false,true);break;
    case 2:break;
    case 3:disposePreview();break;
    case 4:
      tourLayout(true);
      r.pill=centerAt($('#islandToggle'));r.expand=centerAt($('.island-core [data-act=manager-big]'));
      r.source=$('.source-row[data-source="message"]');
      // Measure the exact text, leaving the actual selection and clipboard alone.
      const node=$('.sample-text',r.source).firstChild;
      const pos=node.textContent.indexOf('12V');
      const span=document.createRange();
      span.setStart(node,pos);span.setEnd(node,pos+3);
      const marker=document.createElement('mark');marker.className='demo-snippet';
      span.surroundContents(marker);
      r.message=centerAt(marker);
      break;
    case 5:expandIsland(false);break;
    case 6:break;
    case 7:closeIsland(true);r.source.classList.add('demo-hot');break;
    case 8:
      r.source.classList.remove('demo-hot');clearDemoSnippet();
      originHint={...r.message,time:performance.now()};
      collect({...dataSamples.message,name:'12V',excerpt:true},'message');
      r.starButton=$('#capturePick [data-purpose=star]');r.star=centerAt(r.starButton);
      r.input=$('#capturePick input');
      r.typing=centerAt(r.input,.33,.5);break;
    case 9:case 10:{
      if(i===9)r.starButton.click();
      r.input.value=i===9?'hdmj':'宏达门禁';
      r.input.dispatchEvent(new Event('input',{bubbles:true}));
      const opt=$('#capturePick .pick-row[data-id="6"] .pick-name');
      r.commit=opt?centerAt(opt):r.typing;
      break;
    }
    case 11:
      if(!$('#capturePick .pick-row.current[data-id="6"]'))throw Error('No confirmed demo route');
      finishCollect(6,capture.mode);break;
    case 12:
      hideToast();
      r.mail=$('.source-row[data-source="mail"]');
      r.hand=centerAt($('.src-grip',r.mail));
      r.receive=centerAt($('.orb-receive'));
      break;
    case 13:
      r.mail.classList.add('demo-hot');
      startTransfer([{...dataSamples.mail}]);break;
    case 14:
      r.mail.classList.remove('demo-hot');
      trackTransfer(r.receive);
      if(!carrying.target?.choose)throw Error('The strip did not receive the email');
      dropHere();
      r.todoButton=$('#capturePick [data-purpose=todo]');
      r.todo=centerAt(r.todoButton,.75,.5);
      r.clientButton=$('#capturePick .pick-row[data-id="1"] .pick-name');
      r.confirm=centerAt(r.clientButton);
      break;
    case 15:
      r.todoButton.click();
      r.clientButton=$('#capturePick .pick-row[data-id="1"] .pick-name');
      r.confirm=centerAt(r.clientButton);
      break;
    case 16:
      if(capture?.mode!=='todo')throw Error('The email should be a task');
      r.clientButton.click();
      r.expand=centerAt($('.island-core [data-act=manager-big]'));
      break;
    case 17:
      hideToast();tourLayout(false);
      r.client=$('.file-tab[data-id="1"]');r.project=centerAt(r.client,.47,.5);
      r.firstMessage=$('.source-row[data-source="message"]');
      r.firstGrip=centerAt($('.src-grip',r.firstMessage));
      r.folder=centerAt($('.file-tab[data-id="6"]'),.8,.5);
      break;
    case 18:showPreview(r.client,r.project,false,true);break;
    case 19:disposePreview();break;
    case 20:
      r.firstMessage.classList.add('demo-hot');startTransfer([{...dataSamples.message}]);break;
    case 21:
      r.firstMessage.classList.remove('demo-hot');
      trackTransfer(r.folder);
      if(carrying.target?.id!==6)throw Error('The folder did not receive the message');
      dropHere();break;
  }
}
function bloom(t){
  const opening=t<7250;
  const value=opening?(t-5350)/320:(7900-t)/260;
  const above=deskManager.classList.contains('above');
  $$('.island-shelf .category button').forEach((n,i)=>{
    const a=out((value-i*.105)*1.27);
    n.style.opacity=a;
    n.style.transform=`translate(${(1-a)*(1.5-i)*16}px,${(above?1:-1)*(1-a)*21}px) scale(${.5+a*.5})`;
  });
  const list=$('.island-shelf .sheet-paper'),a=out((value-.13)*1.15);
  list.style.opacity=a;list.style.transform=`translateY(${(1-a)*(above?1:-1)*24}px) scale(${.96+.04*a})`;
}
function demoState(t){
  if(!route||route.w!==stage.clientWidth||route.h!==stage.clientHeight||t<route.previous)freshJourney();
  const r=route;r.previous=t;
  while(r.next<demoStops.length&&t>=demoStops[r.next])demoNext(r.next++);
  let label='资料按时间排列，项目在侧边切换',point=r.origin;
  if(t<3350){
    point=glide(r.origin,r.photo,(t-120)/800);
    if(activePeek){
      label='悬停看原图，列表留在原位';
      const leave=t>=3010;
      paintMotion(activePeek,leave?(3270-t)/260:(t-1250)/340,point,leave);
    }
  }else if(t<4200){
    label='点减号，给手上的文档腾出空间';
    point=glide(r.photo,r.minus,(t-3350)/700);
  }else if(t<8090){
    label=t<5350?'常驻时只留一条悬浮工具栏':'鼠标靠近，展开最近资料和常用操作';
    point=glide(r.minus,r.pill,(t-4520)/615);
    if(t>=5350)bloom(t);
    if(t>=7250)point=glide(r.pill,r.message,(t-7250)/1510);
  }else if(t<9320){
    label='选中 12V，按住 Alt 左击';
    point=glide(r.pill,r.message,(t-7250)/1510);
  }else if(t<13600){
    label=t<10700?'选「收藏」，再指定项目':t<12800?'首拼相同，先核对客户':'输入「宏达门禁」，回车收下';
    if(t<10700)point=glide(r.message,r.star,(t-9440)/955);
    else if(t<12800)point=glide(r.star,r.typing,(t-10950)/660);
    else point=glide(r.typing,r.commit,(t-12800)/560);
  }else if(t<15100){
    label='收下选段，继续写原来的文档';
    point=glide(r.commit,r.pill,(t-13850)/1060);
  }else if(t<16400){
    label='青禾有一封邮件需要跟进';
    point=glide(r.pill,r.hand,(t-15100)/1050);
  }else if(t<18200){
    label='拖到悬浮条，松手后选去向';
    point=glide(r.hand,r.receive,(t-16400)/1410);
    trackTransfer(point);
  }else if(t<21000){
    label=t<19500?'收为「待办」':'选择「青禾 · 智能照明」';
    point=t<19500?glide(r.receive,r.todo,(t-18350)/920):glide(r.todo,r.confirm,(t-19500)/870);
  }else if(t<22500){
    label='需要整理时，再打开资料管理';
    point=glide(r.confirm,r.expand,(t-21200)/1060);
  }else if(t<25300){
    label='悬停青禾，查看新收下的待办';
    point=glide(r.expand,r.project,(t-22500)/600);
    if(activePeek)paintMotion(activePeek,t>24980?(25300-t)/320:(t-23300)/330,point,t>24980);
  }else if(t<26500){
    label='原消息还在，可以保留全文';
    point=glide(r.project,r.firstGrip,(t-25300)/950);
  }else if(t<28500){
    label='直接拖到现有的「宏达科技」文件夹';
    point=glide(r.firstGrip,r.folder,(t-26500)/1360);
    trackTransfer(point);
  }else{
    label='已收进宏达，仍停留在资料列表';
    point=glide(r.folder,r.origin,(t-28800)/990);
  }
  const pointer=$('#demoPointer');
  pointer.classList.toggle('alt-demo',t>8540&&t<9520);
  pointer.classList.toggle('down',(t>4070&&t<4250)||(t>9150&&t<9410)||(t>10580&&t<10820)||(t>16300&&t<18200)||
    (t>19390&&t<19610)||(t>20880&&t<21140)||(t>22370&&t<22680)||(t>26400&&t<28500));
  pointer.style.transform=`translate3d(${Math.round(point.x)-4}px,${Math.round(point.y)-3}px,0)`;
  if($('#playTitle').textContent!==label)$('#playTitle').textContent=label;
  $('#playLine i').style.transform='scaleX('+clamp(t/duration,0,1)+')';
}
