'use strict';
const assets = {};
const symbols = [
  {
    "key": "A",
    "label": "夹口成「入」",
    "parts": [
      "项目夹",
      "交叠的纸带"
    ],
    "meaning": "文件夹的两片开口让出同一条纸带，交叠处刚好读成「入」。想强调的是把当下的内容收进项目。",
    "risk": "缩小后也可能被看成「人」。"
  },
  {
    "key": "B",
    "label": "装订成「册」",
    "parts": [
      "两本资料册",
      "装订束带"
    ],
    "meaning": "两本资料册立在一起，捆住它们的束带兼做「册」字中间的一横。适合强调把多份资料整理在一起。",
    "risk": "缩小后横带容易比书册更醒目。"
  },
  {
    "key": "C",
    "label": "引号与纸页",
    "parts": [
      "项目夹",
      "引号形纸页"
    ],
    "meaning": "两张纸从夹口翻出来，末端弯成一对引号。它让人想到选中客户说过的那句话，按原样收好。",
    "risk": "更偏向文字摘录，文件和图片的含义较弱。"
  },
  {
    "key": "D",
    "label": "书签成「页」",
    "parts": [
      "书签缺口",
      "页眉与下笔"
    ],
    "meaning": "上横像一条露出的页签，「页」字中间的纸片下缘留出书签缺口，强调给重要内容留个记号。",
    "risk": "缩小时更像「页」字，也可能看成奖章。"
  },
  {
    "key": "E",
    "label": "资料架成「归」",
    "parts": [
      "资料架",
      "归档的纸"
    ],
    "meaning": "橙色竖笔像准备归档的一叠纸，右侧的上下两层资料架兼作「归」的右半边。强调不同项目各有去处。",
    "risk": "右侧结构在小尺寸下有点像数字。"
  },
  {
    "key": "F",
    "label": "回形针与书签",
    "parts": [
      "回形针",
      "书签尾"
    ],
    "meaning": "同一条带子一端回绕成回形针，另一端裁出书签的尖角。它表达资料和项目之间的关联。",
    "risk": "也可能令人联想到添加附件。"
  },
  {
    "key": "G",
    "label": "折角与指针",
    "parts": [
      "文档",
      "指针折角"
    ],
    "meaning": "文档右下角翻起来，折角的尖端就是鼠标指针。对应你选中内容、按键点一下收取的动作。",
    "risk": "可能被误认为鼠标工具或文档编辑器。"
  },
  {
    "key": "H",
    "label": "对话成「回」",
    "parts": [
      "气泡外框",
      "字的内框"
    ],
    "meaning": "「回」字外框延长成气泡尾巴，内框圈住要点。意思是让当时的一句话，在需要时还找得到。",
    "risk": "容易被看作即时聊天工具。"
  },
  {
    "key": "I",
    "label": "纸页与飞鸟",
    "parts": [
      "折纸鸟身",
      "展开的纸页"
    ],
    "meaning": "一页资料折成一只飞鸟，纸的折线也是翅膀的边缘。它把重点放在动作轻快、收下即离开。",
    "risk": "也可能被理解为发送或分享。"
  },
  {
    "key": "J",
    "label": "书页与星光",
    "parts": [
      "翻开的书",
      "书缝里的光"
    ],
    "meaning": "左右两页向内弯曲，书缝留出一束光。它更接近在旧资料里重新发现有用线索的时刻。",
    "risk": "容易让人联想到智能阅读或知识库。"
  }
];
const $ = id => document.getElementById(id);
const url = path => assets[path] || path;
const art = id => 'art/' + id;
const caption = {
 floating:'悬浮窗显示项目名。试填的软件名显示在桌面图标下方。',
 library:'左上角试装图标与名称。长名称在侧栏内省略显示。',
 tiny:'上方是所选图标，下方可直接切换十款 24 px 小图。'
};
let selected = 0, style = 'color', view = 'floating', blind = false;
const glass = $('glass'), panel = $('window');
const mono = () => style === 'mono';
const graphic = id => url(art(id+(mono()?'-mono':'')+'.svg'));
const nameText = () => $('rename').value.trim();
function checked(el,on){el.setAttribute('aria-pressed',String(on));}
function label() {
  const value = nameText();
  $('deskname').textContent = value;
  $('title').textContent = value;
  $('trayTitle').textContent = (value ? value + '　·　' : '') + symbols[selected].key;
  $('trayTitle').title = value;
  $('shortcut').title = value;
  $('clear').disabled = !value && !$('rename').value;
}
function makeChoice(id, row, i) {
  const b = document.createElement('button');
  b.className = row ? '' : 'choice';
  const icon = new Image();
  icon.alt='';
  if(row){icon.width=24;icon.height=24;}
  const text = document.createElement(row?'span':'b');
  text.textContent = id;
  b.type='button';b.append(icon,text);
  b.onclick=()=>pick(i);
  return b;
}
function smallIcons(){
  const key=symbols[selected].key;
  for (const name of ['light','dark']){
    const strip=$(name);
    strip.replaceChildren(...[16,20,24,32,48].map(size=>{
      const pair=document.createElement('div');
      const img=new Image(size,size);
      img.src=graphic(key); img.alt='';
      img.classList.toggle('reverse',name==='dark' && mono());
      const cap=document.createElement('span');cap.textContent=size+' px';
      pair.append(img,cap);return pair;
    }));
  }
}
function drawStyle(){
  const item=symbols[selected], k=item.key;
  const split= style === 'split';
  $('studio').dataset.mode=style;
  $('big').hidden=style!=='color';
  $('big').src=url(art(k+'.svg'));
  $('duo').hidden=!mono();
  $('parts').hidden=!split;
  if(mono())for(const n of $('duo').children)n.src=graphic(k);
  if(split) {
    [...$('parts').querySelectorAll('.part')].forEach((n,i)=>{
      n.querySelector('img').src=url('parts/'+k+'-'+(i+1)+'.svg');
      n.querySelector('span').textContent=blind?'':item.parts[i];
    });
  }
  for(const button of $('looks').children)checked(button,button.dataset.mode===style);
  document.querySelector('.current').textContent=k;
  $('label').textContent=blind?'图标 '+k:item.label;
  $('meaning').textContent=blind?'':item.meaning;
  $('risk').textContent=blind?'':item.risk;
  $('story').classList.toggle('blind',blind);
  checked($('hideText'),blind);
  $('hideText').querySelector('span').textContent=blind?'显示说明':'隐藏说明';
  for(const [link,ext] of [['ico','.ico'],['svg','.svg'],['plain','-mono.svg']]){
    $(link).href=url(art(k+ext));
    $(link).download='图标-'+k+ext;
  }
  for (const id of ['choices','all']) {
    [...$(id).children].forEach((b,i)=>{
      const symbol=symbols[i];
      checked(b,i===selected);
      b.querySelector('img').src=graphic(symbol.key);
      b.title=blind?symbol.key:symbol.key+' · '+symbol.label;
      b.setAttribute('aria-label','图标 '+b.title);
    });
  }
  for (const id of ['shortcutMark','mark','task','tray']){
    $(id).src=graphic(k);
    $(id).classList.toggle('reverse',mono() && id!=='mark' && (id==='shortcutMark'||glass.classList.contains('night')));
  }
  smallIcons();label();
}
function fit() {
  if (view==='tiny')return;
  const space=$('desktop'), width=space.clientWidth,height=space.clientHeight;
  if(!width||!height)return;
  const isSmall=view==='floating';
  const w=isSmall?410:865,h=isSmall?548:701;
  const margin=Math.min(29,width*.047);
  const reserved=isSmall?Math.min(width*.31,174):0;
  const scale=Math.min((width-reserved-2*margin)/w,(height-2*margin)/h,1);
  panel.style.transform='scale('+scale+')';
  panel.style.left=(isSmall ? width-w*scale-margin : (width-w*scale)/2)+'px';
  panel.style.top=(height-h*scale)/2+'px';
}
function scene(next){
  view=next;
  glass.dataset.mode=view;
  const tiny=view==='tiny';
  $('desktop').hidden=tiny;$('bar').hidden=tiny;
  $('sizes').hidden=!tiny;$('theme').hidden=tiny;
  $('shortcut').hidden=view!=='floating';
  panel.dataset.view=view;
  if(!tiny){
    $('screen').src=url(view+'.png');
    $('screen').alt=view==='library'?'资料管理界面截图':'悬浮窗口截图';
  }
  for(const button of $('scenes').children)checked(button,button.dataset.view===view);
  $('hint').textContent=caption[view];
  fit();requestAnimationFrame(fit);
}
function pick(index) {
  selected=(index+symbols.length)%symbols.length;
  drawStyle();
}
function setBig(open) {
  if(open===glass.classList.contains('big'))return;
  glass.classList.toggle('big', open);
  $('exitBig').hidden=!open;
  for(const n of document.querySelectorAll('header, #choices, .piece, .previewbar, .foot, footer'))n.inert=open;
  if(open){
    glass.setAttribute('role','dialog');
    glass.setAttribute('aria-label','放大的试装预览');
    glass.setAttribute('aria-modal','true');
    $('exitBig').focus({preventScroll:true});
  }else{
    ['role','aria-label','aria-modal'].forEach(s=>glass.removeAttribute(s));
    $('expand').focus({preventScroll:true});
  }
  fit();
}
$('rename').addEventListener('input',label);
$('clear').onclick=()=>{$('rename').value='';label();$('rename').focus();};
$('theme').onclick=()=>{
 const on=glass.classList.toggle('night');
 checked($('theme'),on);$('theme').querySelector('span').textContent=on?'日间':'夜间';
 drawStyle();
};
$('expand').onclick=()=>setBig(true);
$('exitBig').onclick=()=>setBig(false);
$('hideText').onclick=()=>{blind=!blind;drawStyle();};
for (const b of $('looks').children)b.onclick=()=>{style=b.dataset.mode;drawStyle();};
for (const b of $('scenes').children)b.onclick=()=>scene(b.dataset.view);
symbols.forEach(({key},i)=>{
  $('choices').append(makeChoice(key,false,i));$('all').append(makeChoice(key,true,i));
});
document.addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.isComposing||e.keyCode===229||e.target=== $('rename'))return;
  if(e.key==='Escape'&&glass.classList.contains('big')){e.preventDefault();setBig(false);return;}
  const delta={ArrowRight:1,ArrowLeft:-1}[e.key];
  const next=delta ? selected+delta : symbols.findIndex(x=>x.key===e.key.toUpperCase());
  if(!delta && next<0)return;
  e.preventDefault();pick(next);
  for (const id of ['choices','all'])if($(id).contains(document.activeElement))$(id).children[selected].focus({preventScroll:true});
});
$('poster').href=url('comparison.png');
const start=symbols.findIndex(x=>x.key===location.hash.slice(1).toUpperCase());
pick(Math.max(0,start));scene('floating');
new ResizeObserver(fit).observe($('desktop'));
window.addEventListener('resize',fit);
window.addEventListener('pageshow',label);
