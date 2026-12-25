// The tour and the video share the real desktop. All operations are local
// to a temporary copy of the state. Seeking is deterministic, even backwards.
const duration=22800;
const demoStops=[920,1250,2940,3350,4200,5350,7250,8090,9320,10700,12800,13600,15100,16000,16900,17900,19700,20500,22020];
function initTour(){previousScroll=0;closeIsland(true);restoreFeed(null)}
function resetTour(){
  const mark=$('#samples mark.demo-snippet');
  if(mark){const parent=mark.parentNode;mark.replaceWith(document.createTextNode(mark.textContent));parent.normalize()}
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
      r.source.classList.remove('demo-hot');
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
      hideToast();tourLayout(false);
      r.fresh=$('#library [data-record="30"]');
      r.fresh.classList.add('demo-highlight');
      r.arrived=centerAt(r.fresh,.35,.52);
      r.mail=$('.source-row[data-source="mail"]');r.hand=centerAt($('.src-grip',r.mail));break;
    case 13:r.fresh.classList.remove('demo-highlight');r.mail.classList.add('demo-hot');break;
    case 14:break;
    case 15:
      startTransfer([{...dataSamples.mail}]);
      r.drop=$('.dest-zone[data-destination="1"][data-use="todo"]');
      r.target=centerAt(r.drop);break;
    case 16:
      r.mail.classList.remove('demo-hot');
      trackTransfer(r.target,r.drop);dropHere();
      r.client=$('.file-tab[data-id="1"]');r.project=centerAt(r.client,.47,.5);
      break;
    case 17:hideToast();showPreview(r.client,r.project,false,true);break;
    case 18:disposePreview();break;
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
    label='如需调整，可直接点「改归属」';
    point=glide(r.commit,r.pill,(t-13850)/1040);
    point=glide(point,r.expand,(t-14890)/180);
  }else if(t<17900){
    label=t<16000?'回到管理窗，刚收的消息排在最上方':'再从左边拖一封邮件';
    point=t<16000?glide(r.expand,r.arrived,(t-15100)/700):glide(r.arrived,r.hand,(t-16000)/1020);
  }else if(t<19700){
    label='松手，把这封邮件记为青禾的待办';
    point=glide(r.hand,r.target,(t-17900)/1400);trackTransfer(point,t>19000?r.drop:r.mail);
  }else if(t<22020){
    label='悬停另一个项目，先看它的待办';
    point=glide(r.target,r.project,(t-19700)/590);
    if(activePeek)paintMotion(activePeek,t>21700?(22020-t)/320:(t-20500)/330,point,t>21700);
  }else{
    label='移开收回，当前项目保持不变';
    point=glide(r.project,r.origin,(t-22020)/750);
  }
  const pointer=$('#demoPointer');
  pointer.classList.toggle('alt-demo',t>8540&&t<9520);
  pointer.classList.toggle('down',(t>4070&&t<4250)||(t>9150&&t<9410)||(t>10580&&t<10820)||(t>14990&&t<15150)||(t>17620&&t<19700));
  pointer.style.transform=`translate3d(${Math.round(point.x)-4}px,${Math.round(point.y)-3}px,0)`;
  if($('#playTitle').textContent!==label)$('#playTitle').textContent=label;
  $('#playLine i').style.transform='scaleX('+clamp(t/duration,0,1)+')';
}
