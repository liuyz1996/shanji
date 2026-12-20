'use strict';
const channels=hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));
function luminance(hex){
  return channels(hex).map(v=>v/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
    .reduce((x,c,i)=>x+c*[.2126,.7152,.0722][i],0);
}
function ratio(a,b){
  const x=luminance(a),y=luminance(b);
  return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);
}
function checks(t){
  return [['正文','ink','base'],['次要字','dim','base'],['输入提示','dim','field'],['强调','accent','base'],
    ['选中文字','accent','tint'],['警示','risk','layer'],['提示','noticeInk','notice'],['撤销','undo','notice']]
    .map(([name,a,b])=>[name,ratio(t[a],t[b])]);
}
// Test opaque tokens and conservative extremes for a flat, translucent base.
// Real highlights, blur, AA and backdrop variation still need visual review.
function blend(front,back,a){
  const rear=channels(back);
  return '#'+channels(front).map((c,i)=>Math.round(c*a+rear[i]*(1-a)).toString(16).padStart(2,'0')).join('');
}
function stackedChecks(t) {
  const dark=blend(t.base,'#000000',t.alpha/100);
  const light=blend(t.base,'#ffffff',t.alpha/100);
  const worstShade=(fg)=>{
    const v=luminance(fg);
    if(v>=luminance(dark) && v<=luminance(light))return 1;
    return Math.min(ratio(dark,fg),ratio(light,fg));
  };
  return [
    ['桌面上正文',worstShade(t.ink)],['桌面上辅助字',worstShade(t.dim)],['桌面上强调色',worstShade(t.accent)],
    ['选区次要字',ratio(t.dim,t.tint)],['浮层正文',ratio(t.ink,t.layer)],['键帽',ratio(t.accent,t.layer)],
    ['输入强调',ratio(t.accent,t.field)],['浅底警示',ratio(t.risk,blend(t.risk,t.base,.07))],
    ['日志错误',ratio(t.risk,blend(t.ink,t.base,.06))],['日志成功',ratio(t.good,blend(t.ink,t.base,.06))],
    ['警告标签',ratio(t.warnInk,t.warnBase)],['输入底次要字',ratio(t.dim,t.field)],
    ['选区正文',ratio(t.ink,t.tint)],['浮层次要字',ratio(t.dim,t.layer)]
  ];
}
function levels(t){
  const full=checks(t).concat(stackedChecks(t));
  const weakest=full.reduce((a,b)=>a[1]<b[1]?a:b);
  return {full,weakest};
}
