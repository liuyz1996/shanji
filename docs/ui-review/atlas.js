'use strict';
// A fixed grid for export. Font, shapes, color definitions and specimens are shared with the live page.
const sheets=document.getElementById('sheets');
const part=(tag,cls,text='')=>{
  const n=document.createElement(tag);
  n.className=cls;
  if(text)n.textContent=text;
  return n;
};
const total=SCENES.length+THEMES.length+4;
const scenePairs={
  home:['base','ink','accent'], quick:['field','accent','tint'], menu:['layer','ink','tint'],
  remove:['layer','risk','dim'], undo:['notice','noticeInk','undo'], todo:['base','good','risk'],
  prefs:['layer','stroke','accent'], logs:['base','good','risk']
};
function plate(index,name,focus,foot){
  const sheet=part('section','plate'),head=part('header','plateHead');
  const group=part('div','captionLine');
  group.append(part('h1','',name),part('p','',focus));
  const brand=part('div','plateBrand');
  brand.innerHTML=mark()+'<b>闪记</b><span>视觉样张</span>';
  head.append(group,brand);
  const bottom=part('footer','plateFoot');
  bottom.append(part('span','',foot),part('strong','',String(index+1).padStart(2,'0')+' / '+total));
  const mid=part('div','plateBody');
  sheet.dataset.index=index;
  sheet.append(head,mid,bottom);sheets.append(sheet);
  return mid;
}
function title(t){
  const r=part('div','rowTitle');
  const titleBlock=part('div','artTitle');
  paint(titleBlock,t);
  titleBlock.append(part('span','letter',t.id),part('b','',t.name));
  const colors=part('div','tinyPalette');
  for (const k of ['base','stroke','dim','ink','accent','tint']){
    const c=part('i','');c.style.background=t[k];colors.append(c);
  }
  r.append(titleBlock,colors);return r;
}
function info(t,scene){
  const line=part('div','plateInfo');
  for (const k of scenePairs[scene]){
    const name=TOKENS.find(x=>x[0]===k)[1];
    const item=part('span','');
    item.style.setProperty('--dot',t[k]);
    item.append(part('em',''),name,part('code','',t[k]));
    line.append(item);
  }
  return line;
}
function putSample(t,scene){
  const panel=part('div','sample');
  panel.dataset.wall='color';panel.append(specimen(t,scene));
  return panel;
}
function scenePlate(s,i){
  const b=plate(i,s.name,s.focus,'每幅下方列出本页重点色。PDF 弱化桌面透色和阴影，实际质感请对照网页样张。');
  b.classList.add('panelGrid');
  for (const t of THEMES){
    const block=part('article','');
    block.append(title(t),putSample(t,s.id),info(t,s.id));
    b.append(block);
  }
}
function typePlate(i){
  const b=plate(i,'中文与图标','六种底色上的字形、线条、辅助文字与状态色。','中文采用 Noto Sans SC。数字与英文优先使用 Segoe UI。此页文字与图标为放大标本。');
  b.classList.add('panelGrid');
  for (const t of THEMES){
    const card=part('div','typeCard');
    const r=title(t);paint(card,t);
    const type=part('div','typeLine');
    type.append(part('div','letters','闪记 12V'),part('div','numbers','Aa  0O  1l  09:42'));
    const demo=part('div','typeDemo','电源改成 12V，请重新报价。');
    demo.append(part('small','','微信 · 林工　电源报价单.xlsx'));
    const line=part('div','lineDemo');
    line.innerHTML=['chat','folder','sheet','pin','search','star','trash','tune','more'].map(n=>glyph(n,21)).join('');
    const tags=part('div','tagDemo');
    tags.append(part('span','focusTone','选中'),part('span','','辅助文字'),part('span','fineTone','成功'),part('span','dangerTone','移除'));
    card.append(r,type,demo,line,tags);b.append(card);
  }
}
function tablePlate(i,color){
  const b=color?
    plate(i,'色号一览','方案自定的十六进制色值，主面板的底色为叠加透明度之前的颜色。','色值按 sRGB 表示。每一列对应一套配色，警示用于移除，警告字和警告底用于日志。'):
    plate(i,'材质与字阶','在同样的逻辑尺寸下对比字体、图标、边角和明暗关系。','对比度按实色色值计算，不包括桌面透色、抗锯齿与屏幕偏色。单位 px 为样式逻辑像素。');
  const grid=part('div','specTable'),metric=(t,k)=>ratio(t[k],t.base).toFixed(2)+'∶1';
  grid.append(part('div','titleCell',color?'颜色':'规格'));
  for(const t of THEMES){
    const h=part('div','titleCell');
    paint(h,t);
    h.append(part('b','',t.id),t.name);grid.append(h);
  }
  const rows=color?TOKENS:[
    [t=>t.alpha+'%','底色不透明度'],[t=>t.blur+' px','模糊半径'],[t=>t.radius+' px','外框圆角'],
    [t=>t.shadow+'%','主阴影浓度'],[t=>t.line+' px','图标线宽'],
    [()=>'16 px','项目标题'],[t=>t.weight+125,'标题字重'],[()=>'14 px','标准正文'],
    [t=>t.weight,'标准字重'],[()=>'12 px','辅助字号'],
    [t=>metric(t,'ink'),'正文对比度'],[t=>metric(t,'dim'),'辅助字对比度'],
    [t=>ratio(t.accent,t.tint).toFixed(2)+'∶1','选区对比度']
  ];
  for(const [key,label] of rows){
    grid.append(part('div','rowKey',label));
    for(const t of THEMES){
      if(color){
        const field=part('div','swatchText'),dot=part('i','');
        dot.style.background=t[key];
        field.append(dot,part('code','',t[key]));
        grid.append(field);
      }else grid.append(part('div','dataCell',String(key(t))));
    }
  }
  b.append(grid);
}
function link(text,src){
  const a=part('a','',text);a.href=src;a.target='_blank';a.rel='noopener noreferrer';
  a.insertAdjacentHTML('beforeend',glyph('external',14));return a;
}
function sourcesPlate(i){
  const grid=plate(i,'视觉参考','下方为闪记的原创样张。点击链接可对照各产品的官方图片与设计资料。','仅借鉴用色、材质和层次。各版色值为闪记自行调配，Windows 云母及玻璃效果均以网页模拟。');
  grid.classList.add('panelGrid');
  for (const ref of REFERENCES){
    const t=THEMES.find(p=>p.source===ref.id);
    const card=part('div','refs');
    const hero=putSample(t,ref.id==='acrylic'?'menu':'home');
    const actions=part('div','refFooter');
    actions.append(link('官方原图',ref.img),link('设计来源',ref.url));
    card.append(title(t),hero,part('strong','',ref.product+'  ·  '+ref.title),part('p','',ref.apply),actions);grid.append(card);
  }
}
function largePlate(t,i){
  const reference=REFERENCES.find(r=>r.id===t.source);
  const b=plate(i,t.id+' · '+t.name,t.note,
    '视觉参考　'+reference.product+' / '+reference.title+'　　底色不透明度 '+t.alpha+'%　　圆角 '+t.radius+' px　　图标线宽 '+t.line+' px');
  const grid=part('div','grownGrid');
  for(const [scene,name] of [['home','主浮窗'],['quick','快捷弹窗'],['menu','更多菜单']]){
    const piece=part('div','grown');
    const h=part('div','rowTitle');
    h.append(part('b','',name),part('small','',scene==='quick'?'372 × 436':'356 × 572'));
    const surface=part('div','sample largePaint');
    surface.dataset.wall='color';surface.append(fullSpecimen(t,scene));piece.append(h,surface);grid.append(piece);
  }
  const chips=part('div','keyTones');
  for(const color of ['base','ink','dim','accent','tint','risk']){
    const tier=part('div','tier');
    const dot=part('i','');dot.style.background=t[color];
    const cap=part('div','');
    cap.append(part('b','',TOKENS.find(row=>row[0]===color)[1]),part('code','',t[color]));
    tier.append(dot,cap);chips.append(tier);
  }
  const remark=part('p','comment');
  remark.append(part('strong','','视觉取舍'),t.trade);
  b.append(grid,chips,remark);
}
const renderers=SCENES.map(s=>i=>scenePlate(s,i))
  .concat(THEMES.map(t=>i=>largePlate(t,i)),typePlate,i=>tablePlate(i,true),i=>tablePlate(i,false),sourcesPlate);
function renderEdition(only=-1){
  sheets.replaceChildren();
  document.documentElement.classList.toggle('one',only>=0);
  if (only>=0) renderers[only](only);
  else renderers.forEach((render,i)=>render(i));
}
renderEdition();
