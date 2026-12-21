'use strict';
Object.assign(ICONS,{
  snip:'<circle cx="6" cy="6" r="3.2"/><circle cx="6" cy="18" r="3.2"/><path d="m8.4 8.2 12.1 11.1M8.4 15.8 20.5 4.7"/>',
  display:'<rect x="2" y="3.5" width="20" height="14" rx="2.5"/><path d="M12 18v3m-5 0h10"/>',
  library:'<rect x="2.5" y="4" width="19" height="16" rx="2.5"/><path d="M9 5v14m3-10h6m-6 4h4"/>',
  leftPanel:'<rect x="2.5" y="3.5" width="19" height="17" rx="3"/><path d="M9 4v16"/>',
  windows:'<rect x="8" y="8" width="13" height="12" rx="2"/><path d="M4 15a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11a2 2 0 0 1 2 2"/>',
  dock:'<path d="M19 3v18M4 12h11m-5-5 5 5-5 5"/>',
  prev:'<path d="m15 6-6 6 6 6"/>',
  multi:'<rect x="3" y="3" width="18" height="18" rx="4"/><path d="m7 12 3 3 7-7"/>',
  list:'<path d="M9 6h12M9 12h12M9 18h12"/><path stroke-width="2.6" d="M4 6h.1M4 12h.1M4 18h.1"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  filter:'<path d="M3 5h18M6 12h12M10 19h4"/>',
  wheel:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><path d="M12 3v6m8 7-5-2m-6 0-5 3"/>',
  wide:'<path d="M9 3h12v12m-6 6H3V9h12v12Z"/>',
  up:'<path d="m6 15 6-6 6 6"/>',
  checkBox:'<rect x="4" y="4" width="16" height="16" rx="4"/>'
});
function el(tag,cls='',text=''){
  const n=document.createElement(tag);n.className=cls;n.textContent=text;return n;
}
function ico(name,size=17,cls=''){
  const n=el('i',cls);n.innerHTML=glyph(name,size);return n;
}
function control(text,fn,cls='',sign='',size=17){
  const b=el('button',cls,text);b.type='button';b.onclick=fn;
  if(sign)b.prepend(ico(sign,size));
  return b;
}
function tool(name,sign,fn,cls=''){
  const b=control('',fn,'square '+cls,sign);b.title=name;b.setAttribute('aria-label',name);return b;
}
function labeled(node,label){node.dataset.reviewLabel=label;return node;}
function folderArt(p){
  const n=el('i','folderArt');
  n.style.setProperty('--folder',folders[p?.color??0]);
  n.innerHTML='<svg viewBox="0 0 24 22" aria-hidden="true"><path fill="currentColor" d="M2 5a2.5 2.5 0 0 1 2.5-2.5h5l2.4 2.6h7.6A2.5 2.5 0 0 1 22 7.6v9.5H2Z"/><path d="M3 8h18" fill="none" stroke="#fff" stroke-width="2"/><rect x="1.5" y="8.5" width="21" height="11.5" rx="2.3" fill="currentColor"/><rect x="1.5" y="8.5" width="21" height="11.5" rx="2.3" fill="#ffffff" opacity=".15"/></svg>';
  return n;
}
function thumb(r,large=false){
  const k=r.kind,box=el('div','thumb t-'+k+(large?' big':''));
  if(k==='image'&&r.shot){
    const pic=el('img');pic.alt=r.title;pic.src=r.shot.png;pic.draggable=false;
    box.classList.add('wxThumb');box.append(pic);
  }else if(k==='image'&&r.asset==='board'){
    const pic=el('img');pic.alt='12V 控制板样机示意照片';pic.src=BOARD_PHOTO;pic.draggable=false;box.append(pic);
  }else if(k==='image'&&r.asset==='graph'){
    box.innerHTML='<svg viewBox="0 0 280 160" aria-label="调光曲线样图" role="img"><rect x="0" y="0" width="280" height="160" fill="#eef5ff"/><g stroke="#d8e5f7"><path d="M22 28H258M22 54H258M22 80H258M22 106H258M22 132H258M22 28V132M81 28V132M140 28V132M199 28V132M258 28V132"/></g><path fill="none" stroke="#76cabf" stroke-width="3" d="M22 127C72 115 79 95 108 82S163 69 202 46L258 24"/><path stroke="#417ce9" stroke-width="4" fill="none" d="M22 132Q84 130 107 105T167 72T202 58T258 34"/><g fill="#2166d1"><circle cx="22" cy="132" r="4"/><circle cx="107" cy="105" r="4"/><circle cx="167" cy="72" r="4"/><circle cx="258" cy="34" r="4"/></g></svg>';
  }else if(k==='image'){
    box.innerHTML='<svg viewBox="0 0 180 112" role="img" aria-label="灯具样机示意"><rect width="180" height="112" fill="#e4e9ed"/><ellipse cx="90" cy="95" rx="53" ry="7" fill="#afb9c2"/><path d="M49 43h82l-10 39Q90 94 59 82Z" fill="#b5bfc6"/><ellipse cx="90" cy="44" rx="53" ry="29" fill="#f9fcff" stroke="#c6d1d7"/><ellipse cx="90" cy="43" rx="40" ry="20" fill="#e4e8e6"/><ellipse cx="90" cy="45" rx="33" ry="17" fill="#fffadd"/></svg>';
  }else if(large&&['sheet','pdf','doc'].includes(k)){
    const paper=el('div','paperPreview');paper.append(el('b','',r.title.replace(/\.[^.]*$/,'')));
    if(k==='sheet'){
      const table=el('table');
      table.innerHTML='<tr><th>品名</th><th>数量</th><th>单位</th></tr><tr><td>控制板</td><td>50</td><td>套</td></tr><tr><td>连接端子</td><td>100</td><td>个</td></tr><tr><td>包装</td><td>50</td><td>份</td></tr>';
      paper.append(table);
    }else paper.append(el('p','',r.body===r.raw?'客户项目文件 · 归档样本':r.body),el('div','lines'));
    box.append(paper);
  }else if(large){
    box.append(ico(({chat:'bubbles',mail:'mail',link:'web',note:'note'})[k]||'doc',21),
      el('p','',k==='note'?r.body:r.raw),el('small','',r.from));
  }else if(['sheet','pdf','doc'].includes(k)){
    box.innerHTML='<svg aria-hidden="true" viewBox="0 0 32 36"><path d="M6 5q0-3 3-3h11l9 9v19q0 3-3 3H9q-3 0-3-3Z" fill="currentColor" fill-opacity=".12" stroke="currentColor" stroke-opacity=".35"/><path d="M20 2v7q0 2 2 2h7" fill="currentColor" fill-opacity=".20"/><path d="M11 15h13M11 19h13M11 23h13M11 27h13" stroke="currentColor" opacity=".6"/><rect x="1" y="16" width="20" height="16" rx="3.5" fill="currentColor"/><text x="11" y="27.4" text-anchor="middle" fill="white" font-size="'+(k==='pdf'?7.6:10.5)+'" font-family="Segoe UI, sans-serif" font-weight="700">'+({pdf:'PDF',doc:'W',sheet:'X'})[k]+'</text></svg>';
  }else box.append(ico(({chat:'bubbles',mail:'mail',link:'web',note:'note'})[k]||'doc',19));
  return box;
}
