  // Resolve only the current selection. No image is taken from the host clipboard.
  function imageUrl(item){
    if(item?.shot)return item.shot.png;
    if(item?.kind!=='image')return '';
    if(item.asset==='board')return BOARD_PHOTO;
    const image=thumb({kind:'image',asset:item.asset||'lamp'}).firstElementChild;
    const svg=new XMLSerializer().serializeToString(image);
    return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
  }
  function mediaHeader(root){
    const picture=$('capShot'),heading=$('capText'),source=$('capFrom');
    const meta=el('div','mediaMeta');
    heading.after(meta);
    const small=control('',()=>expand(true),'mediaThumb');
    small.id='mediaThumb';
    small.hidden=true;
    picture.removeAttribute('data-review-label');
    picture.before(small);
    small.append(picture,ico('expand',12,'mediaExpand'));
    small.setAttribute('aria-controls','mediaLarge');
    small.setAttribute('aria-expanded','false');
    const large=control('',()=>expand(false),'mediaLarge');
    large.id='mediaLarge';large.hidden=true;
    large.title='点击缩小或按 Esc';large.setAttribute('aria-label','收起图片，返回项目搜索');
    const full=el('img');
    full.draggable=picture.draggable=false;
    large.append(full,el('span','','点击缩小 · Esc'));
    root.append(large);
    function expand(show,refocus=true){
      if(show&&(small.hidden||m.review||root.hidden))return;
      if(show){full.src=picture.src;full.alt=picture.alt;}
      large.hidden=!show;
      small.setAttribute('aria-expanded',String(show));
      for(const child of root.children)if(child!==large)child.inert=show;
      if(!show)full.removeAttribute('src');
      if(refocus)(show?large:$('capQuery')).focus({preventScroll:true});
    }
    // Escape dismisses the enlargement first, leaving the draft and search intact.
    window.addEventListener('keydown',e=>{
      if(large.hidden||root.hidden||m.review||e.isComposing)return;
      if(e.key==='Escape'||e.key==='Tab'){
        e.preventDefault();e.stopImmediatePropagation();
        if(!e.repeat)expand(false);
      }
    },true);
    function reset(){
      if(!large.hidden)expand(false,false);
      root.removeAttribute('data-media');
      small.hidden=true;meta.hidden=true;meta.textContent='';
      picture.hidden=true;picture.removeAttribute('src');picture.alt='';
    }
    function show(item){
      const url=imageUrl(item);
      if(!url){reset();return;}
      const shot=!!item.shot,kind=shot?'截图':'图片';
      root.dataset.media=shot?'shot':'image';
      picture.alt=shot?'本次微信截图的选区':item.text;
      small.dataset.reviewLabel=shot?'微信截图缩略图':'图片缩略图';
      if(picture.getAttribute('src')!==url)picture.src=url;
      small.hidden=picture.hidden=meta.hidden=false;
      small.title='点击放大预览';
      small.setAttribute('aria-label','放大预览'+kind+' · '+picture.alt);
      const label=el('span','mediaType',shot?'微信截图':kind);
      label.prepend(ico(shot?'snip':'picture',13));
      source.replaceChildren(label,el('span','mediaOrigin',shot?'PNG':'仅关联原件'));
      const size=shot?item.shot.info:item.title.split(' · ').pop();
      heading.textContent=shot?'收进哪个项目？':item.text;
      heading.title=heading.textContent;
      meta.textContent=shot?size:item.client+' · '+size;
      meta.title=meta.textContent;
    }
    reset();
    return {show,reset,collapse:()=>{if(!large.hidden)expand(false,false);}};
  }
