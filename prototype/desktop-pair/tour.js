// The tour uses the same hit targets, material cards, live picker and previews.
// Its only data is the fixture state which is discarded when the tour ends.
const duration=19600;
function initTour(){
  restoreFeed(null);
  previousScroll=0;clearTransfer();
}
function resetTour(){
  hideToast();disposePickers();clearTransfer();trigger.reset();$('#demoPointer').classList.remove('alt-demo');
  $$('.demo-hot,.demo-selected,.demo-choice',stage).forEach(n=>n.classList.remove('demo-hot','demo-selected','demo-choice'));
}
function xy(a,b,t){
  const q=smooth(t);
  return {x:a.x+(b.x-a.x)*q,y:a.y+(b.y-a.y)*q};
}
function cueTour(){
  if(route){
    resetTour();disposePreview();
    state=initial();pendingReturn=null;capture=null;
    initTour();paintScene();
  }
  const source=$('.source-row[data-source=message]'),mail=$('.source-row[data-source=mail]');
  route={w:stage.clientWidth,h:stage.clientHeight,ms:-1,step:0,
    origin:{x:stage.clientWidth*.34,y:stage.clientHeight*.78},source,mail,
    grab:centerAt($('.src-grip',source)),mailPlus:centerAt($('.take-source',mail))};
}
const beats=[900,1370,3320,3880,5250,6420,7960,9180,10030,10560,11130,12260,13920,14940,16540,17100,18360];
function tourSize(compact){
  state.compact=compact;state.x=state.y=0;
  state.width=state.height=0;userPlaced=false;
  paintScene();
}
function advanceScene(index){
  const r=route;
  switch(index){
    case 0:r.source.classList.add('demo-hot');break;
    case 1:
      startTransfer([{...dataSamples.message}]);
      r.tile=$('.dest-zone[data-destination="6"][data-use=data]');
      r.target=centerAt(r.tile);break;
    case 2:
      trackTransfer(r.target,r.tile);dropHere();r.source.classList.remove('demo-hot');
      r.fresh=$('#library [data-record="30"]');
      r.fresh.classList.add('demo-selected');
      r.atRecord=centerAt(r.fresh,.54,.6);
      r.shrink=centerAt($('.window-bar [data-act=min]'));break;
    case 3:r.fresh.classList.remove('demo-selected');break;
    case 4:
      hideToast();tourSize(true);
      r.fresh=$('#library [data-record="30"]');
      r.atRecord=centerAt(r.fresh,.58,.54);
      r.press=centerAt($('.sample-text',r.mail),.31,.49);break;
    case 5:showPreview(r.fresh,r.atRecord,false,true);break;
    case 6:disposePreview();r.mail.classList.add('demo-hot');break;
    case 7:
      r.mail.classList.remove('demo-hot');originHint={...r.press,time:performance.now()};
      collect(dataSamples.mail,'mail');
      r.input=$('#capturePick input');r.field=centerAt(r.input,.27,.55);break;
    case 8:case 9:{
      r.input.value=index===8?'青':'青禾';
      r.input.dispatchEvent(new Event('input',{bubbles:true}));
      const button=$('#capturePick .pick-row[data-id="1"] [data-mode=todo]')||$('#capturePick .pick-row[data-id="1"] .pick-name');
      if(button)button.scrollIntoView({behavior:'instant',block:'nearest'});
      r.btn=button;r.save=button?centerAt(button):r.field;
      break;
    }
    case 10:r.btn?.classList.add('demo-choice');break;
    case 11:
      finishCollect(1,'todo');
      r.tab=$('.file-tab[data-id="1"]');r.atTab=centerAt(r.tab,.5,.5);
      break;
    case 12:hideToast();break;
    case 13:showPreview(r.tab,r.atTab,false,true);break;
    case 14:break;
    case 15:disposePreview();r.grow=centerAt($('.window-bar [data-act=manager-big]'));break;
    case 16:tourSize(false);break;
  }
}
function demoState(t){
  if(!route||t<route.ms||route.w!==stage.clientWidth||route.h!==stage.clientHeight)cueTour();
  const r=route;
  r.ms=t;
  while(r.step<beats.length&&t>=beats[r.step])advanceScene(r.step++);
  let p=r.origin;
  let label='左边处理工作，右边打开闪记';
  if(t<1370)p=xy(r.origin,r.grab,(t-180)/720);
  else if(t<3320){
    label='从左边拖到宏达，松手收为资料';
    p=xy(r.grab,r.target,(t-1380)/1500);
    const near=t>2610?r.tile:r.source;
    trackTransfer(p,near);
  }else if(t<5250){
    label=t<4090?'原消息还在，右边多了一条资料':'点减号，缩为悬浮管理窗';
    p=t<3900?xy(r.target,r.atRecord,(t-3320)/540):xy(r.atRecord,r.shrink,(t-3900)/1090);
  }else if(t<7960){
    label=t<6290?'小窗保留同一批资料':'悬停查看刚收下的内容';
    p=xy(r.shrink,r.atRecord,(t-5310)/850);
    if(activePeek){
      const leave=t>=7740;
      paintMotion(activePeek,leave?(7960-t)/220:(t-6420)/330,p,leave);
    }
  }else if(t<9180){
    label='按住 Alt 左击青禾邮件，快速导入';
    p=xy(r.atRecord,r.press,(t-7960)/930);
  }else if(t<12260){
    label=t<10990?'输入「青禾」，管理窗留在原位':'点「青禾 › 智能照明」的待办';
    p=t<10560?xy(r.press,r.field,(t-9210)/680):xy(r.field,r.save,(t-10580)/880);
  }else if(t<17100){
    label=t<14350?'邮件收进青禾，手上的门禁项目没变':'悬停青禾页签，核对这条待办';
    p=xy(r.save,r.atTab,(t-13410)/1230);
    if(activePeek){
      const leave=t>=16860;
      paintMotion(activePeek,leave?(17100-t)/240:(t-14940)/330,p,leave);
    }
  }else{
    label='点展开，回到完整项目夹';
    p=t<18360?xy(r.atTab,r.grow,(t-17130)/900):xy(r.grow,r.origin,(t-18450)/1010);
  }
  const ptr=$('#demoPointer');
  ptr.classList.toggle('down',(t>=1180&&t<3320)||(t>=5080&&t<5330)||(t>=9040&&t<9270)||(t>=12105&&t<12390)||(t>=18200&&t<18450));
  ptr.classList.toggle('alt-demo',t>8620&&t<9400);
  ptr.style.transform=`translate3d(${Math.round(p.x)-4}px,${Math.round(p.y)-3}px,0)`;
  if($('#playTitle').textContent!==label)$('#playTitle').textContent=label;
  $('#playLine i').style.transform='scaleX('+clamp(t/duration,0,1)+')';
}
