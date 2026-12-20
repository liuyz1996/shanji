// These are specimens, not controls for the installed app.
'use strict';
const ICONS = {
  bolt: '<path fill="currentColor" stroke="none" d="M13.1 1.8a1 1 0 0 1 1.8.9l-1.7 6.4h5.7a1.1 1.1 0 0 1 .8 1.9L10.6 22a1 1 0 0 1-1.8-.9l1.8-6.6H4.9a1.1 1.1 0 0 1-.8-1.9z"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  next:'<path d="m9 6 6 6-6 6"/>',
  search:'<circle cx="10.7" cy="10.7" r="7.6"/><path d="m16.1 16.1 5 5"/>',
  pin:'<path d="M7.6 3h8.8a1 1 0 0 1 .8 1.6L16 6.3V11l2.5 2.5a1 1 0 0 1-.7 1.7H6.2a1 1 0 0 1-.7-1.7L8 11V6.3L6.8 4.6A1 1 0 0 1 7.6 3ZM12 16v5"/>',
  more:'<g fill="currentColor" stroke="none"><circle cx="4.6" cy="12" r="1.9"/><circle cx="12" cy="12" r="1.9"/><circle cx="19.4" cy="12" r="1.9"/></g>',
  minus:'<path d="M5 12h14"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  star:'<path d="M12 2.7 15 9l6.9.8-5 4.8 1.3 6.8-6.2-3.3-6.2 3.3 1.3-6.8-5-4.8L9 9Z"/>',
  note:'<path d="M5 21h10l4-4V5q0-2-2-2H6Q4 3 4 5v14q0 2 1 2Zm9 0v-5h5M8 8h7m-7 4h5"/>',
  chat:'<path d="M21 11.2a8.7 8.7 0 0 1-9 8.6 9 9 0 0 1-4-.9l-5 1.6 1.5-4.7A8 8 0 0 1 3 11.2a9 8.6 0 0 1 18 0Z"/><path stroke-width="2.6" d="M8.5 11.3h.1m3.4 0h.1m3.4 0h.1"/>',
  sheet:'<path d="M6 2.5h8l5 5v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-15a2 2 0 0 1 2-2Zm8 0V8h5M8 12h7m-7 3h7m-7 3h7m-4-6v6"/>',
  send:'<path stroke-width="2.1" d="M12 20V4m-7 7 7-7 7 7"/>',
  folder:'<path d="M4.5 5h5.1l2 2h7.9a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm-2 5h19"/>',
  plus:'<path d="M4 12h16M12 4v16"/>',
  done:'<path d="m5 12 4.5 4.5L19 7"/>',
  circ:'<circle cx="12" cy="12" r="9"/><path d="m7.5 12 3 3 6-6"/>',
  exit:'<path d="M10 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5M8 12h13m-5-5 5 5-5 5"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  link:'<path d="m9 15 6-6M10 7l2.5-2.5a5 5 0 0 1 7 7L17 14m-3 3-2.5 2.5a5 5 0 0 1-7-7L7 10"/>',
  tray:'<path d="m2.5 13 3-8h13l3 8v5a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2ZM3 13h5l2 3h4l2-3h5"/>',
  key:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M9 15h6"/>',
  trash:'<path d="M3 6h18m-16 0 1 13a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-13M9 6V4q0-1.5 1.5-1.5h3Q15 2.5 15 4v2m-5 4v7m4-7v7"/>',
  log:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h8m-8 4h4"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
  cursor:'<path d="m4 3 16 7-7 2 4 7-2.8 1.6-4-7L6 19Z"/>',
  export:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  expand:'<path d="M14 4h6v6M10 20H4v-6M4 10V4h6m4 16h6v-6"/>',
  external:'<path d="M14 4h6v6m0-6L9 15M9 5H5v14h14v-4"/>',
  tune:'<path d="M4 6h9m4 0h3M4 18h3m4 0h9M4 12h5m4 0h7"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="18" r="2"/><circle cx="11" cy="12" r="2"/>'
};
function glyph(name,size=17){
  return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" stroke="currentColor" stroke-width="var(--line,1.7)" fill="none" stroke-linejoin="round" stroke-linecap="round">'+ICONS[name]+'</svg>';
}
function mark(){return '<i class="appmark">'+glyph('bolt',21)+'</i>';}
function topbar(mode){
  return '<div class="appbar">'+mark()+'<b>宏达科技</b>'+glyph('down',14)+
    '<span class="grow"></span>'+['search','pin','more','minus'].map(id=>
      '<i class="tool '+(mode==='menu' && id==='more'?'emph':'')+'">'+glyph(id,18)+'</i>').join('')+'</div>';
}
function sectionTabs(mode){
  return '<div class="sections">'+['资料','待办','收藏','记忆'].map((s,i)=>
    '<span class="'+(i===(mode==='todo'?1:0)?'chosen':'')+'">'+s+(i===1?'<small>2</small>':'')+'</span>').join('')+'</div>';
}
function composer(){
  return '<div class="composer"><span>记一句，或粘贴内容…</span><i>'+glyph('send',18)+'</i></div>';
}
function dataList(mode){
  const file='<div class="rowItem fileRow '+(mode==='remove'?'emph':'')+'"><i class="itemPic">'+glyph('sheet',20)+
    '</i><div class="itemText"><strong>电源报价单.xlsx</strong><span>文件关联 · 128 KB</span></div>'+
    '<i class="tool '+(mode==='remove'?'emph':'')+'">'+glyph('more')+'</i></div>';
  const quote='<div class="rowItem quoteRow"><i class="itemPic">'+glyph('chat',19)+
    '</i><div class="itemText"><strong>电源改成 12V，请重新报价。</strong><span>微信 · 林工 &nbsp; 09:42</span></div>'+
    '<i class="tool">'+glyph('star')+'</i></div>';
  const toast='<div class="alertbar">'+glyph('circ',17)+'<span>已移除卡片</span><b>撤销</b></div>';
  if (mode==='remove')return file+quote;
  return quote+(mode==='undo'?toast:file);
}
function taskList(){
  return '<div class="tasks">'+[
    ['核对 12V 供电方案','今天','urgent'],
    ['更新客户报价单','明天','plain'],
    ['确认寄样地址','已完成','finished']
  ].map(([title,due,kind])=>'<div class="task '+kind+'"><i>'+(kind==='finished'?glyph('done',13):'')+'</i>'+
    '<span>'+title+'</span><small>'+due+'</small></div>').join('')+'</div>';
}
function popover(mode){
  const menus=mode==='menu'?
    [['link','关联本地文件'],['tray','待整理'],['key','快捷键'],['log','日志管理'],['exit','退出闪记']]:
    [['folder','定位原件'],['circ','转为待办'],['trash','从闪记移除']];
  return '<div class="pop '+(mode==='remove'?'itemMenu':'globalMenu')+'">'+menus.map(([g,t],i)=>
    '<div class="command '+(g==='trash'?'danger':'')+(mode==='menu' && i===1?' over':'')+'">'+glyph(g,16)+'<span>'+t+'</span>'+
    (g==='tray'?'<small>3</small>':g==='trash'?'<small>原件保留</small>':'')+'</div>').join('')+'</div>';
}
function quick(){
  return '<div class="excerpt">'+mark()+'<b>电源改成 12V，请重新报价。</b>'+glyph('close',16)+'</div>'+
    '<div class="typebox">'+glyph('search',18)+'<span>宏达商物<i></i></span></div>'+
    '<div class="subheading">你可能想找</div>'+
    '<div class="answer">'+glyph('folder',18)+'<div>宏达科技 '+glyph('next',12)+' <b>商务</b></div><kbd>Tab</kbd> 采纳</div>'+
    '<div class="divide"></div>'+
    '<div class="answer emph">'+glyph('plus',18)+'<div>宏达科技 '+glyph('next',12)+' <b>商物</b></div><kbd>Enter</kbd> 新建并收下</div>';
}
function settings(){
  return '<div class="sheetHead">外观与偏好'+glyph('close',17)+'</div>'+
    '<div class="options"><div class="pref">'+glyph('sun',18)+'<b>背景透明度</b><span class="alphaPercent"></span></div>'+
    '<div class="track"><i></i></div><div class="pref">'+glyph('key',18)+'<b>导入按键</b><kbd>Alt</kbd></div>'+
    '<div class="pref">'+glyph('pin',18)+'<b>固定窗口</b><i class="flip on"></i></div>'+
    '<div class="pref">'+glyph('cursor',18)+'<b>跟随鼠标</b><i class="flip"></i></div></div>';
}
function logView(){
  return '<div class="sheetHead">日志管理'+glyph('close',17)+'</div><div class="logbox">'+glyph('search',16)+
    '搜索事件或操作编号</div><div class="events">'+[
    ['09:42:06','信息','已保存记录','ok'],
    ['09:41:58','警告','未获取选中内容','warn'],
    ['09:40:11','错误','原件路径不可用','danger'],
    ['09:32:17','信息','快捷键已启用','ok']
  ].map(([time,level,label,k])=>'<div class="event"><time>'+time+'</time><b class="'+k+'">'+level+'</b><span>'+label+'</span></div>').join('')+'</div>';
}
function specimen(theme,mode){
  const view=document.createElement('div');
  view.className='mock '+mode+' '+theme.material;
  view.setAttribute('aria-hidden','true');
  const inner=mode==='quick'?quick():mode==='prefs'?settings():mode==='logs'?logView():
    topbar(mode)+sectionTabs(mode)+'<div class="contents">'+(mode==='todo'?taskList():dataList(mode))+'</div>'+
    composer()+(['menu','remove'].includes(mode)?popover(mode):'');
  view.innerHTML=inner;
  paint(view,theme);
  return view;
}
function paint(element,theme){
  for(const [name] of TOKENS) element.style.setProperty('--'+name,theme[name]);
  for(const name of ['line','weight','alpha','shadow'])element.style.setProperty('--'+name,theme[name]);
  element.style.setProperty('--onAccent',luminance(theme.accent)>.179?'#101820':'#FFFFFF');
  element.style.setProperty('--radius',theme.radius+'px');
  element.style.setProperty('--blur',theme.blur+'px');
  element.style.setProperty('--opacity',theme.alpha/100);
  element.style.setProperty('--size',(theme.size||14)+'px');
  element.style.setProperty('--alphaPos',((100-theme.alpha)/80*100)+'%');
  const label=element.querySelector('.alphaPercent');
  if(label)label.textContent=(100-theme.alpha)+'%';
}

// Full-height visual specimens follow the 0.6.0 desktop window proportions.
// These illustrations deliberately do not invoke any system operations.
Object.assign(ICONS,{
  mail:'<rect x="2.5" y="4.5" width="19" height="15" rx="2.5"/><path d="m4 7 8 6 8-6"/>',
  picture:'<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="1.7"/><path d="m4 18 4-4 3 2 5-6 5 6"/>',
  web:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18"/>'
});
const richList=[
  ['今天','chat','电源改成 12V，请重新报价。','微信 · 林工','09:42'],
  ['今天','sheet','电源报价单.xlsx','文件关联 · 128 KB','09:18'],
  ['今天','mail','第二批样品周五寄出','邮件 · 周经理','08:56'],
  ['昨天','picture','接口尺寸标注.png','截图 · 246 KB','15:20'],
  ['昨天','note','评审前更新物料清单','手动记录','11:30']
];
function richRows(mode){
  let last='',html='';
  for(const [day,g,title,meta,time] of richList){
    if(mode==='undo' && g==='sheet')continue;
    if(day!==last)html+='<div class="dayLabel">'+day+'</div>';
    last=day;
    const selected=mode==='remove' && g==='sheet';
    const detail=g==='chat'?'<i class="saveStar">'+glyph('star',16)+'</i>':'';
    html+='<div class="richRow '+(selected?'emph':'')+'">'+
      '<i class="itemPic pic-'+g+'">'+glyph(g,20)+'</i><div class="itemText"><strong>'+title+
      '</strong><span>'+meta+' <time>'+time+'</time></span></div>'+detail+
      '<i class="tool">'+glyph('more',16)+'</i></div>';
  }
  return '<div class="tallList">'+html+'</div>';
}
function fullQuick(){
  const folders=[['宏达科技','客户','001'],['商务','子类','009'],['门禁','子类','008'],
    ['智能控制器','子类','018'],['蓝牙音箱','子类','019'],['智能门锁','子类','021']];
  return '<div class="excerpt">'+mark()+'<b>电源改成 12V，请重新报价。</b>'+glyph('close',17)+'</div>'+
    '<div class="typebox">'+glyph('search',18)+'<span>宏达<i></i></span></div>'+
    '<div class="subheading">宏达科技 · 5 个子分类</div><div class="folderList">'+
    folders.map(([name,kind,num],i)=>'<div class="folderRow '+(i===1?'emph':'')+(i?' child':'')+'">'+
      glyph('folder',18)+(i?'<span>宏达科技 '+glyph('next',11)+'</span>':'')+'<b>'+name+
      '</b><small>'+(i?'':kind)+'</small><code>'+num+'</code></div>').join('')+'</div>'+
    '<div class="keyrail"><kbd>↑ ↓</kbd> 选择 <kbd>Tab</kbd> 补全 <kbd>Enter</kbd> 收下 <kbd>Esc</kbd> 取消</div>';
}
function fullSpecimen(t,scene){
  const v=document.createElement('div');
  v.className='mock fullSize '+scene+' '+t.material;
  v.setAttribute('aria-hidden','true');
  const overlay=['menu','remove'].includes(scene)?popover(scene):'';
  const undo=scene==='undo'?'<div class="alertbar">'+glyph('circ',17)+'<span>已移除卡片</span><b>撤销</b></div>':'';
  v.innerHTML=scene==='quick'?fullQuick():'<i class="grip"></i>'+topbar(scene)+sectionTabs('home')+
    richRows(scene)+undo+composer()+overlay;
  paint(v,t);
  return v;
}
