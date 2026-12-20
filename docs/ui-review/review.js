'use strict';
const $=id=>document.getElementById(id);
const node=(tag,cls='',text='')=>{
  const n=document.createElement(tag);
  if(cls)n.className=cls;
  if(text)n.textContent=text;
  return n;
};
const button=(title,fn,cls='')=>{
  const b=node('button',cls,title);
  b.type='button';b.onclick=fn;return b;
};
const links=(name,url)=>{
  const a=node('a','',name);a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';
  a.insertAdjacentHTML('beforeend',glyph('external',13));return a;
};
const tintOptions=[['color','彩色壁纸'],['soft','浅灰桌面'],['paper','模拟表格'],['night','暗色桌面']];
const state={page:'board',scene:'home',backdrop:'color',flat:false,two:false,left:0,right:4,zoom:0,zoomScene:'home',guide:0,sketch:0};
let palettes=THEMES.map(t=>({...t}));
state.toneGroup='basic';state.full=0;
const isEdited=i=>Object.keys(palettes[i]).some(key=>palettes[i][key]!== (key==='size'?14:THEMES[i][key]));
const findScene=id=>SCENES.find(s=>s.id===id);
function selected(b,on){b.setAttribute('aria-pressed',String(on));}
function fillOptions(field,items,index){
  field.replaceChildren(...items.map(([v,t])=>new Option(t,v)));
  field.value=String(index);
}
function options(){
  const list=THEMES.map((t,i)=>[i,t.id+' · '+t.name]);
  fillOptions($('guideVersion'),list,state.guide);
  fillOptions($('leftVersion'),list,state.left);
  fillOptions($('rightVersion'),list,state.right);
  fillOptions($('zoomScene'),SCENES.map(s=>[s.id,s.name]),state.zoomScene);
}
function showPage(name){
  state.page=name;
  for(const n of document.querySelectorAll('nav [data-page]'))selected(n,n.dataset.page===name);
  for(const n of document.querySelectorAll('.page'))n.hidden=n.id!==name;
  render();
  window.scrollTo(0,0);
}
function render(){
  ({board:drawBoard,full:drawFull,guide:drawGuide,sources:drawReferences,concepts:drawSketch})[state.page]();
}
const scaleSamples=new ResizeObserver(entries=>entries.forEach(({target,contentRect})=>{
  if(contentRect.width<1||!target.firstElementChild)return;
  const scale=target.classList.contains('tallSample')?
    Math.min(1,(contentRect.width-34)/target.firstElementChild.offsetWidth,(contentRect.height-38)/target.firstElementChild.offsetHeight):
    Math.min((contentRect.width-14)/369,(contentRect.height-14)/306);
  target.style.setProperty('--canvas-scale',String(Math.max(.45,scale)));
}));
function sample(theme,scene,existing){
  const s=existing||node('div','sample');
  s.dataset.wall=state.backdrop;
  s.replaceChildren(specimen(theme,scene));
  scaleSamples.observe(s);
  return s;
}
function removeSamples(area){
  for(const child of area.querySelectorAll('.sample'))scaleSamples.unobserve(child);
  area.replaceChildren();
}
function updateGround(value){
  state.backdrop=value;
  for(const n of document.querySelectorAll('.circles button'))selected(n,n.dataset.wall===value);
  for(const s of document.querySelectorAll('.sample'))s.dataset.wall=value;
}
function buildGround(group){
  for(const [value,title] of tintOptions){
    const b=button('',()=>updateGround(value));
    b.dataset.wall=value;b.title=title;b.setAttribute('aria-label',title);
    group.append(b);
  }
}
function normalizeMaterial(t){
  return {...t,material:'plain',size:14,weight:460,line:1.7,blur:0,alpha:100,shadow:0,radius:16};
}
function tile(i,scene,label=''){
  const t=palettes[i];
  const card=button('',()=>openZoom(i,scene),'tile');
  card.dataset.theme=t.id;
  card.setAttribute('aria-label','放大 '+t.id+' '+t.name+' · '+findScene(scene).name);
  const head=node('div','tileTop'), name=node('div','tileName'), dots=node('div','tileDots');
  name.append(node('i','',t.id),label||t.name);
  if(isEdited(i))name.append(node('small','','已调色'));
  for(const slot of ['base','ink','accent','tint']){
    const dot=node('i');dot.style.background=t[slot];dot.title=t[slot];dots.append(dot);
  }
  dots.insertAdjacentHTML('beforeend',glyph('expand',15));
  head.append(name,dots);
  const plain=state.flat && state.page==='board';
  card.append(head,sample(plain?normalizeMaterial(t):t,scene));return card;
}
function drawBoard(){
  document.querySelectorAll('#scenes button').forEach(b=>selected(b,b.dataset.scene===state.scene));
  const wall=$('wall');
  removeSamples(wall);wall.classList.toggle('two',state.two);
  const chosen=state.two?[state.left,state.right]:THEMES.map((_,i)=>i);
  for (const i of chosen)wall.append(tile(i,state.scene));
  $('board').querySelector('h1').textContent=state.two?'两版并排看':'同一界面，六种配色';
  selected($('flat'),state.flat);
  wall.classList.toggle('pure',state.flat);
  $('flat').textContent=state.flat?'恢复材质':'只看颜色';
  document.querySelector('.backdrop').hidden=state.flat;
  $('subtitle').textContent=state.flat?'统一为实色底、16 px 圆角和相同字重。点样张可查看原材质。':'切换样张，对照文字、图标和浮层。点任一版可放大调色。';
  $('sceneNote').textContent=findScene(state.scene).focus;
  selected($('pair'),state.two);$('pair').textContent=state.two?'显示全部':'两版对照';
  $('pickTwo').hidden=!state.two;
  $('leftVersion').value=String(state.left);$('rightVersion').value=String(state.right);
  $('resetBoard').disabled=!palettes.some((_,i)=>isEdited(i));
}
function drawFull(){
  const t=palettes[state.full];
  for (const b of $('fullThemes').children)selected(b,+b.dataset.themeIndex===state.full);
  const grid=$('fullGallery');removeSamples(grid);
  const overlay=$('overlay').value;
  for(const mode of ['home','quick',overlay]){
    const display=node('section','largeCard');
    const head=node('div','fullLabel');
    head.append(node('b','',findScene(mode).name),node('span','',mode==='quick'?'372 × 436':'356 × 572'));
    const picture=node('div','sample tallSample');
    picture.dataset.wall=state.backdrop;
    picture.append(fullSpecimen(t,mode));
    display.append(head,picture);
    grid.append(display);
    scaleSamples.observe(picture);
  }
  $('largeCaption').textContent=t.id+' · '+t.name+'　'+t.note;
}
function choosePair(left,right,changed){
  if(left===right){
    if(changed==='left')right=state.left;
    else left=state.right;
  }
  state.left=left;state.right=right;drawBoard();
}
function showColors(group){
  state.toneGroup=group;
  for(const b of $('toneGroups').children)selected(b,b.dataset.tone===group);
  const tokens=group==='basic'?TOKENS.slice(0,8):TOKENS.slice(8);
  $('swatches').replaceChildren(...tokens.map(([k,n])=>fieldRow(editedTheme(),k,n,true)));
}
function editedTheme(){return palettes[state.zoom];}
function fieldRow(theme,key,name,editable){
  const item=node('div','colorField');
  if(!editable){
    const swatch=node('i','swatch');
    swatch.style.background=theme[key];item.append(swatch,node('span','',name),node('code','',theme[key]));
    return item;
  }
  const color=node('input'),hex=node('input'),txt=node('label','',name);
  color.type='color';color.value=theme[key];color.id='color-'+key;txt.htmlFor=color.id;
  hex.type='text';hex.spellcheck=false;hex.value=theme[key];hex.maxLength=7;hex.id='hex-'+key;
  hex.setAttribute('aria-label',name+' 十六进制色值');
  color.oninput=()=>{theme[key]=hex.value=color.value.toUpperCase();hex.removeAttribute('aria-invalid');refreshStyle();};
  hex.oninput=()=>{
    const s=hex.value.trim().toUpperCase();
    if(!/^#?[A-F0-9]{6}$/.test(s)){hex.setAttribute('aria-invalid','true');return;}
    hex.removeAttribute('aria-invalid');
    color.value=theme[key]=s.startsWith('#')?s:'#'+s;
    refreshStyle();
  };
  hex.onblur=()=>{hex.value=theme[key];hex.removeAttribute('aria-invalid');};
  hex.onkeydown=e=>{if(e.key==='Enter')hex.blur();};
  item.append(color,txt,hex);return item;
}
const PARAMS=[
  ['alpha','底色不透明度',20,100,1,'%'],['blur','背景模糊',0,32,1,' px'],
  ['radius','外框圆角',6,26,1,' px'],['line','图标线宽',1.25,2.25,.05,' px'],
  ['size','正文字号',13,16,1,' px'],['weight','正文字重',400,550,5,''],['shadow','阴影浓度',0,32,1,'%']
];
function control(theme,config){
  const [key,title,min,max,step,unit]=config;
  const row=node('label','control'),input=node('input'),result=node('output');
  input.type='range';input.min=min;input.max=max;input.step=step;
  input.id='control-'+key;input.value=theme[key]??14;
  result.htmlFor=input.id;
  const update=()=>{result.textContent=Number(input.value)+unit;input.setAttribute('aria-valuetext',result.textContent);};
  update();
  input.oninput=()=>{theme[key]=input.valueAsNumber;update();refreshStyle();};
  row.append(node('span','',title),input,result);return row;
}
function refreshStyle(){
  const t=editedTheme();
  paint($('bigSample').firstElementChild,t);
  const {full:check,weakest}=levels(t);
  $('legibility').classList.toggle('caution',weakest[1]<4.5);
  $('legibility').textContent='实色正文 '+check[0][1].toFixed(1)+'∶1 · 最低估算 '+weakest[1].toFixed(2)+'∶1（'+weakest[0]+'）'
    +(weakest[1]<4.5?'。含极端桌面背景，建议提高明暗差。':'');
  $('legibility').title='最低值包含从纯黑到纯白的桌面背景估算，实际呈现受模糊和高光影响。';
  $('resetOne').disabled=!isEdited(state.zoom);
}
function showZoom(index){
  state.zoom=(index+THEMES.length)%THEMES.length;
  const t=editedTheme();
  const name=node('div','largeName');
  name.append(node('i','',t.id),t.name,node('span','',t.short));
  $('zoomName').replaceChildren(name);
  $('zoomIdea').textContent=t.note+' '+t.trade;
  $('zoomScene').value=state.zoomScene;
  sample(t,state.zoomScene,$('bigSample'));
  $('zoomDots').replaceChildren(...THEMES.map((p,i)=>{
    const b=button(p.id,()=>showZoom(i));
    b.title=p.name;b.setAttribute('aria-label','查看 '+p.name);selected(b,state.zoom===i);return b;
  }));
  showColors(state.toneGroup);
  $('tune').replaceChildren(...PARAMS.map(params=>control(t,params)));
  refreshStyle();
}
function openZoom(i,scene){
  state.zoomScene=scene;
  showZoom(i);
  $('zoom').showModal();
  $('zoom').scrollTop=0;
}
function downloadTheme(){
  const t=editedTheme();
  const payload={name:t.name,revision:1,styleId:t.id,material:t.material,
    colors:Object.fromEntries(TOKENS.map(([key])=>[key,t[key]])),
    appearance:Object.fromEntries(PARAMS.map(([key])=>[key,t[key]??14])),
    contrastEstimates:Object.fromEntries(levels(t).full.map(([name,val])=>[name,+val.toFixed(3)]))};
  const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'});
  const a=node('a');a.download='闪记-'+t.id+'-'+t.name+'.json';a.href=URL.createObjectURL(blob);a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),8000);
}

const AUDIT=[
  ['主浮窗','底色、标题、标签和文件图标','固定窗口与项目名都有图标，线宽需要一致。'],
  ['快捷弹窗','焦点色、底色、联想、键帽','候选与新建应分出层次，原话保留足够对比。'],
  ['菜单','面板色、悬停、分隔线、投影','菜单盖在列表上仍要看清字，图标边缘不能发虚。'],
  ['移除与撤销','危险色、提示底、成功色','红色只提醒移除，撤销用高对比文字。'],
  ['待办与收藏','重要、完成、日期、星标','颜色配合勾选、字形和划线，不单靠颜色区别。'],
  ['文件与拖放','文件色、投放描边、选中底','浅色文件和深色文件的轮廓都要清楚。'],
  ['搜索和空态','提示字、高亮、空态插图','提示字在壁纸上保持可读，匹配色不压过正文。'],
  ['设置与托盘','开关、进度、禁用和偏好','开关滑块与轨道有明度差，最小化图标不能像装饰线。'],
  ['日志与报错','警告、错误、时间、等宽数字','低饱和标签配明确文字，时间戳基线对齐。'],
  ['窗口边缘','圆角、描边、透明度、阴影','贴边短条和外框在白色文档、暗色桌面上都能辨认。']
];
function drawGuide(){
  const t=palettes[state.guide], f=t.size??14;
  $('guideVersion').value=String(state.guide);
  const demo=$('guideDemo');removeSamples(demo);
  for(const id of ['home','quick','remove'])demo.append(tile(state.guide,id,findScene(id).name));
  $('guideColors').replaceChildren(...TOKENS.map(([k,n])=>fieldRow(t,k,n,false)));
  const type=$('guideType'), demoText=node('div','fontDemo');type.replaceChildren(demoText);
  paint(demoText,t);
  for(const [ex,role,size,weight] of [['宏达科技','标题',f+2,t.weight+125],['电源改成 12V，请重新报价。','正文',f,t.weight],['微信 · 林工　09:42','辅助文字',f-2,t.weight]]){
    const row=node('div','typeExample'),label=node('div','',ex);
    label.style.fontSize=size+'px';label.style.fontWeight=weight;
    if(role==='辅助文字')label.className='secondary';
    row.append(label,node('span','',role+'　'+size+' px / '+weight));demoText.append(row);
  }
  const iconLine=node('div','typeExample'),glyphs=node('div','glyphs');
  glyphs.innerHTML=['chat','sheet','pin','search','folder','star','trash'].map(id=>glyph(id,17)).join('');
  iconLine.append(glyphs,node('span','',t.line+' px 描边'));demoText.append(iconLine);
  const ratioTable=checks(t);
  const details=[['字体','Segoe UI / Noto Sans SC'],['窗口圆角与图标线宽',t.radius+' px / '+t.line+' px'],
    ['不透明度与模糊',t.alpha+'% / '+t.blur+' px'],['阴影浓度',t.shadow+'%'],
    ['正文与底色',ratioTable[0][1].toFixed(2)+'∶1'],['次要字与底色',ratioTable[1][1].toFixed(2)+'∶1']];
  for(const [n,v] of details){
    const row=node('div','specrow',n);row.append(node('span','',v));type.append(row);
  }
  const note=node('p','ratioNote','对比度根据实色色值估算。透明层受桌面影响，需另行目测。');
  note.append(links('计算参考','https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html'));type.append(note);
  $('stateTable').replaceChildren(...AUDIT.map(([name,parts,tip])=>{
    const row=node('div','listCheck');row.append(node('h3','',name),node('div','',parts),node('p','',tip));return row;
  }));
}
function drawReferences(){
  const grid=$('referenceGrid');removeSamples(grid);
  REFERENCES.forEach(ref=>{
    const t=THEMES.find(p=>p.source===ref.id);
    const box=node('article','refBox'),label=node('div','labelHead');
    label.append(node('i','',t.id),node('b','',ref.product),node('small','',ref.title));
    const show=sample(t,ref.id==='acrylic'?'menu':'home');
    show.title='闪记 '+t.id+' · '+t.name+' 设计样张';
    const linkRow=node('div','refLinks');
    linkRow.append(links('官方原图',ref.img),links('设计来源',ref.url));
    box.append(show,label,node('h3','',ref.learn),node('p','',ref.why),node('p','',ref.apply),linkRow);
    grid.append(box);
  });
}
function drawSketch(){
  const [file,title,copy]=SKETCHES[state.sketch];
  Array.from($('sketchBar').children).forEach((b,i)=>selected(b,state.sketch===i));
  $('conceptImage').src=window.SJ_SKETCHES?.[file] || 'sketches/'+file+'.png';
  $('conceptImage').alt=title+' · 闪记外观构想';
  $('caption').textContent=copy+'　点击图片可放大。';
}
function start(){
  $('brand').innerHTML=mark();
  document.querySelectorAll('nav [data-page]').forEach(b=>b.onclick=()=>showPage(b.dataset.page));
  for(const c of SCENES){
    const b=button(c.name,()=>{state.scene=c.id;drawBoard();});
    b.dataset.scene=c.id;$('scenes').append(b);
  }
  THEMES.forEach((t,i)=>{
    const b=button(t.id+' · '+t.name,()=>{state.full=i;drawFull();});
    b.dataset.themeIndex=i;$('fullThemes').append(b);
  });
  $('overlay').onchange=drawFull;
  for(const group of [$('desktops'),$('zoomWallpaper'),$('fullWall')])buildGround(group);
  updateGround(state.backdrop);options();
  $('flat').onclick=()=>{state.flat=!state.flat;drawBoard();};
  $('pair').onclick=()=>{state.two=!state.two;drawBoard();};
  $('leftVersion').onchange=e=>choosePair(+e.target.value,state.right,'left');
  $('rightVersion').onchange=e=>choosePair(state.left,+e.target.value,'right');
  $('swap').onclick=()=>choosePair(state.right,state.left);
  $('guideVersion').onchange=e=>{state.guide=+e.target.value;drawGuide();};
  $('resetBoard').onclick=()=>{palettes=THEMES.map(t=>({...t}));drawBoard();};
  $('prev').onclick=()=>showZoom(state.zoom-1);$('next').onclick=()=>showZoom(state.zoom+1);
  for(const b of $('toneGroups').children)b.onclick=()=>showColors(b.dataset.tone);
  $('resetOne').onclick=()=>{palettes[state.zoom]={...THEMES[state.zoom]};showZoom(state.zoom);};
  $('zoomScene').onchange=e=>{
    state.zoomScene=e.target.value;sample(editedTheme(),state.zoomScene,$('bigSample'));
  };
  $('zoom').onclose=()=>{
    const focused=document.activeElement;
    const pos=focused?.classList.contains('tile')?Array.from(focused.parentNode.children).indexOf(focused):-1;
    if(state.page==='guide')state.guide=state.zoom;
    render();
    if(pos>=0)document.querySelectorAll('#'+state.page+' .tile')[pos]?.focus({preventScroll:true});
  };
  $('export').innerHTML=glyph('export',16)+'导出这版色值';
  $('export').onclick=downloadTheme;
  SKETCHES.forEach(([,title],i)=>$('sketchBar').append(button(title,()=>{state.sketch=i;drawSketch();})));
  $('showImage').onclick=()=>{
    $('fullImage').src=$('conceptImage').src;$('fullImage').alt=$('conceptImage').alt;
    $('imageName').textContent=SKETCHES[state.sketch][1];$('lightbox').showModal();
  };
  for(const dlg of document.querySelectorAll('dialog')){
    const close=dlg.querySelector('[data-dismiss]');close.innerHTML=glyph('close',19);close.onclick=()=>dlg.close();
    dlg.addEventListener('click',e=>{
      if(e.target!==dlg)return;
      const r=dlg.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dlg.close();
    });
  }
  drawBoard();
}
start();
