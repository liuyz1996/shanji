// Geometry is sampled at activation. The document and all hit targets stay put.
const preferences={active:true,follow:true,delay:210};
const boxFor=node=>{
  const r=node.getBoundingClientRect(),p=stage.getBoundingClientRect();
  return {left:r.left-p.left,top:r.top-p.top,right:r.right-p.left,bottom:r.bottom-p.top,
    width:r.width,height:r.height,cx:(r.left+r.right)/2-p.left,cy:(r.top+r.bottom)/2-p.top};
};
const viewPoint=e=>{
  const r=stage.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top};
};
const centerAt=(node,rx=.5,ry=.5)=>{
  const r=boxFor(node);return {x:r.left+rx*r.width,y:r.top+ry*r.height};
};
const motionShell=$('.peek-motion');
function positionOf(s){
  const w=stage.clientWidth,h=stage.clientHeight;
  const rect=boxFor(s.anchor);
  const margin=w<650?10:16;
  const gap=20;
  const desktop=s.anchor.matches('.etag,.shortcut');
  const extent=desktop?rect:boxFor($('#manager'));
  const roomRight=w-extent.right-gap-margin;
  const roomLeft=extent.left-gap-margin;
  let width=Math.min(peekSize(),w-2*margin);
  if(desktop&&s.meta.mode==='project')width=Math.min(width,342);
  const sideMax=Math.max(roomRight,roomLeft);
  if(!desktop && sideMax>=305)width=Math.min(width,sideMax);
  const sideGap=14;
  const rightSpace=Math.floor(w-rect.right-sideGap-margin),leftSpace=Math.floor(rect.left-sideGap-margin);
  const atCard=Math.max(rightSpace,leftSpace);
  let place,x,y;
  if(roomRight>=width-1&&roomRight>=roomLeft){
    place='right';x=extent.right+gap;
  }else if(roomLeft>=width-1){
    place='left';x=extent.left-gap-width;
  }else if(atCard>=Math.min(276,width)){
    // On a smaller desktop reserve enough room beside the source itself.
    width=Math.min(width,atCard);
    place=rightSpace>=width?'right':'left';
    x=place==='right'?rect.right+sideGap:rect.left-sideGap-width;
  }else{
    place=rect.cy<h/2?'below':'above';
    x=rect.cx-width/2;
  }
  peek.style.width=width+'px';
  peek.classList.toggle('tight',width<322);
  peek.style.removeProperty('--page-limit');
  peek.style.removeProperty('--image-limit');
  if(place==='above'||place==='below'){
    const free=place==='below'?h-rect.bottom:rect.top;
    const room=Math.max(130,Math.floor(free-margin-12-55));
    peek.style.setProperty('--page-limit',room+'px');
    peek.style.setProperty('--image-limit',Math.max(92,room-137)+'px');
    y=place==='below'?rect.bottom+12:rect.top-peek.offsetHeight-12;
  }
  const height=peek.offsetHeight;
  x=clamp(Math.round(x),margin,w-width-margin);
  y=clamp(Math.round(y??(rect.cy-height*.49)),margin,h-height-margin);
  const fromX=rect.cx-x-width/2;
  const fromY=rect.cy-y-height/2;
  peek.dataset.side=place;
  s.box={x,y,w:width,h:height,fromX,fromY,place,rect,viewWidth:w,viewHeight:h};
  return s.box;
}
function place(s,x,y){
  const b=s.box;
  b.x=clamp(x,8,stage.clientWidth-b.w-8);
  b.y=clamp(y,8,stage.clientHeight-b.h-8);
  peek.style.left=Math.round(b.x)+'px';peek.style.top=Math.round(b.y)+'px';
}
function followOffset(s,point){
  if(!point||!preferences.follow||s.locked||reduced.matches&&!playing||stage.clientWidth<800)return {x:0,y:0};
  const b=s.box,r=b.rect;
  const dx=clamp((point.x-r.cx)/Math.max(40,r.width*.5),-1,1);
  const dy=clamp((point.y-r.cy)/Math.max(40,r.height*.5),-1,1);
  return {x:clamp(dx*5,8-b.x,stage.clientWidth-b.x-b.w-8),
    y:clamp(dy*12,8-b.y,stage.clientHeight-b.y-b.h-8)};
}
function smooth(t){t=clamp(t,0,1);return t*t*(3-2*t)}
function out(t){return 1-Math.pow(1-clamp(t,0,1),3)}
function paintMotion(s,progress,point,leaving=false,phase=null){
  const b=s.box,v=followOffset(s,point),t=clamp(progress,0,1);
  const a=phase??(leaving?smooth(t):1-Math.pow(1-t,2.35)),q=1-a;
  s.lift=a;
  peek.classList.toggle('launching',t<.55);
  const dx=b.fromX*q+v.x*a,dy=b.fromY*q+v.y*a-Math.sin(a*Math.PI)*16;
  const scale=1-q*.54;
  const rotation=q*(b.place==='left'?4:-4);
  const xx=t>=1?Math.round(dx):dx, yy=t>=1?Math.round(dy):dy;
  motionShell.style.transform=`translate3d(${xx.toFixed(2)}px,${yy.toFixed(2)}px,0) scale(${scale.toFixed(4)}) rotate(${rotation.toFixed(2)}deg)`;
  motionShell.style.opacity=String(smooth(t*2.8));
  peekActions.style.opacity=String(smooth((t-.38)/.56));
  peekActions.style.transform=`translateY(${(1-out((t-.3)/.7))*-16}px) scale(${.91+.09*out((t-.3)/.7)})`;
  s.anchor.style.setProperty('--lift-step',String(a));
  s.progress=t;
}
function slide(s,to,finish){
  cancelAnimationFrame(s.frame);
  motionShell.classList.remove('follows');
  const from=s.progress||0,ms=reduced.matches?0:Math.round((to?326:190)*Math.abs(to-from));
  const start=performance.now(),lift=s.lift||0;
  function advance(now){
    if(s!==activePeek)return;
    const u=ms?clamp((now-start)/ms,0,1):1;
    // When the direction reverses, start from the exact current position.
    const phase=to?1-(1-lift)*Math.pow(1-u,2.35):lift*(1-smooth(u));
    paintMotion(s,from+(to-from)*u,s.pointer,!to,phase);
    if(u<1)s.frame=requestAnimationFrame(advance);
    else {
      s.frame=0;
      if(to&&!s.locked&&!reduced.matches)requestAnimationFrame(()=>{
        if(activePeek===s&&!s.exiting&&!s.locked)motionShell.classList.add('follows');
      });
      finish?.();
    }
  }
  advance(start);
}
function livePoint(s,point){
  s.pointer=point;
  if(!s.frame&&s.progress===1)paintMotion(s,1,point);
}
