// The in-page tour and the optional recording both drive the actual preview
// DOM. The cursor below is an illustration. It never injects a system event.
const movie=location.hash==='#film';
let savedDemo=null,demoFrame=0,route=null;
const duration=19900;
const shots=[
  {sel:'.material[data-record="1"]',at:920,end:4160,txt:'停在样机照片上，原图从项目夹分离',x:.47,y:.41},
  {sel:'.material[data-record="3"]',at:4760,end:11900,txt:'移入预览，跨过其他资料时保持原图',x:.43,y:.52},
  {sel:'.material[data-record="4"]',at:12600,end:15190,txt:'表格也能先看一眼，再决定是否打开',x:.40,y:.52},
  {sel:'.file-tab[data-id="1"]',at:16000,end:18600,txt:'悬停看另一个项目，点击才切换',x:.48,y:.51}
];
function xy(a,b,t){const q=smooth(t);return {x:a.x+(b.x-a.x)*q,y:a.y+(b.y-a.y)*q}}
// Precompute the visible stops. Move the list during the cursor's flight,
// never after it has arrived on a scrolled-out tile.
function tourPath(){
  const list=$('#library'),viewport=boxFor(list),now=list.scrollTop;
  let scroll=0;
  const stops=shots.map((shot,i)=>{
    const node=$(shot.sel),b=boxFor(node),point=centerAt(node,shot.x,shot.y);
    if(list.contains(node)){
      const y=b.top+now-viewport.top;
      if(y<scroll || y+b.height>scroll+viewport.height){
        scroll=Math.round(clamp(y+(b.height-viewport.height)/2,0,list.scrollHeight-list.clientHeight));
      }
      point.y+=now-scroll;
    }
    const begin=i===2?11880:i?shots[i-1].end+190:250;
    return {point,scroll,begin};
  });
  return {stops,list,w:stage.clientWidth,h:stage.clientHeight};
}
function demoState(t){
  if(!route||route.w!==stage.clientWidth||route.h!==stage.clientHeight)route=tourPath();
  let scroll=0;
  route.stops.forEach((stop,i)=>{
    if(t>=stop.begin)scroll+=smooth((t-stop.begin)/(shots[i].at-stop.begin))*(stop.scroll-scroll);
  });
  if(Math.abs(scroll-route.list.scrollTop)>.5)route.list.scrollTop=Math.round(scroll);
  const origin={x:stage.clientWidth*.46,y:stage.clientHeight*.82};
  let former=origin,point=origin,label='从项目夹里，悬停查看一份资料',item=null,link=false;
  for(const [i,shot] of shots.entries()){
    let node=$(shot.sel);
    if(!node)continue;
    const start=route.stops[i].point;
    const b=boxFor(node);
    const finish={x:start.x+Math.min(45,b.width*.16),y:start.y-9};
    if(t<shot.at){
      const previous=shots[i-1];
      const last=previous?previous.end+190:250;
      point=t<last?former:xy(former,start,(t-last)/(shot.at-last));
      break;
    }
    if(t<shot.end+190 || i===1&&t<shots[2].at) {
      label=shot.txt;item=shot;
      point=xy(start,finish,(t-shot.at-460)/1260);
      if(i===1&&t>6420)link=true;
      break;
    }
    former=finish;
    if(i===3)point=xy(finish,origin,(t-shot.end-180)/720);
  }
  if(!item || t<item.at+210){
    if(activePeek)disposePreview();
  }else{
    const node=$(item.sel);
    if(activePeek?.anchor!==node){
      showPreview(node,point,false,true);
    }
    const s=activePeek;
    if(s){
      const enter=clamp((t-item.at-210)/326,0,1);
      const leave=clamp((item.end+180-t)/180,0,1);
      const p=link?centerAt(node,item.x+.16,.52-9/Math.max(1,node.getBoundingClientRect().height)):point;
      if(!s.home)s.home={x:s.box.x,y:s.box.y};
      const fixed=link&&t>=7880;
      if(fixed!==s.locked)lockPreview(fixed);
      const travel=link?smooth((t-8810)/1040):0;
      const moveY=s.home.y>78?-Math.min(s.home.y-16,146):Math.min(110,stage.clientHeight-s.home.y-s.box.h-16);
      place(s,s.home.x,s.home.y+moveY*travel);
      if(link)s.box.fromY=s.box.rect.cy-s.box.y-s.box.h/2;
      // Read the final, stationary buttons before shrinking the sheet. A cursor
      // heading to the next file must never chase a departing close button.
      if(link)paintMotion(s,1,p);
      else paintMotion(s,Math.min(enter,leave),p,leave<1);
      if(link){
        const dest=centerAt($('.hold-preview',peek));
        const header=centerAt($('.peek-head',peek),.56,.58);
        const close=centerAt($('.peek-head [data-peek="close"]',peek));
        const outside={x:Math.max(20,header.x-125),y:Math.min(stage.clientHeight-42,header.y+242)};
        if(t<7620)point=xy(p,dest,(t-6420)/1200);
        else if(t<8220)point=dest;
        else if(t<8730)point=xy(dest,header,(t-8220)/510);
        else if(t<9970)point=header;
        else if(t<10900)point=xy(header,outside,(t-9970)/930);
        else if(t<11750)point=xy(outside,close,(t-10900)/850);
        else point=close;
        $('.hold-preview',peek).classList.toggle('show-tip',t>=7560&&t<7900);
        if(t>=7640)label='固定预览，拖到顺手的位置';
        if(t>=10120)label='移开鼠标，固定的预览仍然留在桌面上';
        if(t>=11800)label='继续浏览项目文件';
        if(t>=11880){
          const next=shots[2];
          point=xy(close,route.stops[2].point,(t-11880)/(next.at-11880));
        }
        if(leave<1)paintMotion(s,leave,p,true);
        if(leave===0)node.classList.remove('floating-from');
        else node.classList.add('floating-from');
      }
    }
  }
  if(t>18630)label='移开收回，继续原来的工作';
  if(t>12010&&t<12600)label='继续浏览项目文件';
  if(t>15370&&t<16000)label='看看另一个项目';
  if(t>4330&&t<4760)label='换到电路图';
  const ptr=$('#demoPointer');
  ptr.classList.toggle('down',(t>7850&&t<8020)||(t>8800&&t<9900)||(t>11830&&t<12000));
  ptr.style.transform=`translate3d(${Math.round(point.x)-4}px,${Math.round(point.y)-3}px,0)`;
  const labelEl=$('#playTitle');
  if(labelEl.textContent!==label)labelEl.textContent=label;
  $('#playLine i').style.transform='scaleX('+clamp(t/duration,0,1)+')';
}
function pinnedPreview(){
  const s=activePeek;
  return s?.locked?{peekKey:s.meta.key,peekMoved:!!s.moved,peekAt:[s.box.x/stage.clientWidth,s.box.y/stage.clientHeight]}:{};
}
function putPreviewBack(view){
  if(!view.peekKey||modal||capture)return;
  const node=$$(targetRule).find(n=>visibleTarget(n)&&previewSource(n)?.key===view.peekKey);
  if(!node)return;
  const s=showPreview(node,null,true,true);
  if(s)s.moved=!!view.peekMoved;
  if(s&&Array.isArray(view.peekAt)&&view.peekAt.length===2&&view.peekAt.every(Number.isFinite))
    place(s,view.peekAt[0]*stage.clientWidth,view.peekAt[1]*stage.clientHeight);
}
function beginTour(){
  if(playing||reviewing())return;
  if(modal||!$('#loupe').hidden){inform('请先关闭详情，再播放演示');return}
  const field=capture?.folders?$('#folderQuery'):$('#capturePick input');
  const focused=document.activeElement;
  const caret=focused.matches('#quick,#find,#draft,#folderQuery,#capturePick input')?
    {sel:focused.id?'#'+focused.id:'#capturePick input',start:focused.selectionStart,end:focused.selectionEnd}:null;
  const view={state,capture,pendingReturn,savedSelection,deskFocus,userPlaced,caret,...pinnedPreview(),
    q:field?.value||'',scroll:$('#library')?.scrollTop||0};
  savedDemo=view;route=null;trigger.reset();
  playing=true;disposePreview();disposePickers();hideToast();
  capture=null;pendingReturn=null;userPlaced=false;
  state=initial();
  stage.classList.add('tour');
  document.body.classList.add('presenting');
  $('#demoPointer').hidden=false;$('.playback').hidden=false;
  $('#manager').inert=true;
  paintScene();
  if(movie)return;
  const begin=performance.now();
  function advance(time){
    if(!playing)return;
    const elapsed=time-begin;
    if(elapsed>=duration){endTour();return}
    demoState(elapsed);
    demoFrame=requestAnimationFrame(advance);
  }
  advance(begin);
}
function endTour(){
  if(!playing||!savedDemo)return;
  cancelAnimationFrame(demoFrame);
  disposePreview();trigger.reset();
  $('#demoPointer').hidden=true;$('.playback').hidden=true;$('#manager').inert=false;
  document.body.classList.remove('presenting');stage.classList.remove('tour');
  const view=savedDemo;
  ({state,capture,pendingReturn,savedSelection,deskFocus,userPlaced}=view);
  if(capture)capture[capture.folders?'fq':'query']=view.q;
  savedDemo=null;route=null;playing=false;paintScene();
  if($('#library'))$('#library').scrollTop=view.scroll;
  putPreviewBack(view);
  if(view.caret){
    const input=$(view.caret.sel);
    if(input){input.focus({preventScroll:true});input.setSelectionRange(view.caret.start,view.caret.end)}
  }
}
function withPeek(){
  const view=readView();
  const s=activePeek;
  if(s&&s.locked&&/^(?:r(?:[1-9]|1[0-9])|p\d{1,2}|s(?:photo|bom))$/.test(s.meta.key)){
    Object.assign(view,pinnedPreview());
    view.title+=' · 固定预览';
  }
  return view;
}
async function restorePeek(view){
  disposePreview();userPlaced=!!view.x||!!view.y;
  await restoreView(view);
  putPreviewBack(view);
}
function startStudy(){
  initShell();hookPreview();decorate();
  // Neither click belongs to the original document. A bubbling click on the
  // stop button would otherwise instantly dismiss the restored import.
  $('#play').onclick=e=>{e.stopPropagation();beginTour()};
  $('#stopPlay').onclick=e=>{e.stopPropagation();endTour()};
  $('#play').addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')e.preventDefault()});
  window.addEventListener('keyup',e=>{if(playing)e.stopImmediatePropagation()},true);
  document.addEventListener('pointerdown',e=>{
    if(playing&&!e.target.closest('#stopPlay')){e.preventDefault();e.stopImmediatePropagation();endTour();blockClick=true}
  },true);
  window.addEventListener('keydown',e=>{
    if(!playing)return;
    e.preventDefault();e.stopImmediatePropagation();if(e.key==='Escape')endTour();
  },true);
  window.addEventListener('resize',()=>{if(playing&&!movie)endTour()});
  if(movie){
    beginTour();
    window.__motionFilm={duration,seek(ms){demoState(clamp(ms,0,duration));return true}};
  }
  if(location.hash==='#demo')requestAnimationFrame(beginTour);
}
