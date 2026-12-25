// The selection/IME logic still belongs to the shared picker. Only this
// temporary surface has a single purpose selector above a row of candidates.
(function installInlinePalette(){
  const purposeModes=Object.keys(purposeGlyphs);
  const titleFor=(value)=>{
    if(capture.bundle?.length>1)return capture.bundle.map(v=>entryFor(v.feedKey)?.title||v.name).join('、');
    return value.name;
  };
  picturePane=function(value){
    const batch=capture.bundle?.length>1;
    const linked=!!value.linked||!!capture.bundle?.some(v=>v.linked);
    const title=capture.correction?pathName(capture.correction.rows[0].p)+' · '+titleFor(value):titleFor(value);
    const kind=capture.correction?'改归属':batch?'共 '+capture.bundle.length+' 条':value.image?'':value.person||'';
    let art='';
    if(batch)art=`<span class="light-type">${icon('batch',18)}</span>`;
    else if(value.image)art=`<button class="polaroid" type="button" data-act="zoom" data-id="incoming" title="放大预览">
        <img src="${images[value.image]}" alt="${escapeHTML(value.name)}" draggable="false"></button>`;
    else art=`<span class="light-type s-${value.source}">${icon(sourceIcons[value.source]||'note',18)}</span>`;
    const flag=linked?`<small class="light-link">${icon('link',12)}仅关联原件</small>`:
      value.image&&!batch?`<button type="button" data-act="relabel" class="light-label" title="切换图片与截图">${value.source==='snap'?'截图':'图片'} ${icon('down',12)}</button>`:'';
    return `<div class="light-excerpt" data-drag="window">
      ${art}${kind?`<b>${escapeHTML(kind)}</b>`:''}<p title="${escapeHTML(title)}">${escapeHTML(title)}</p>${flag}
      ${act('close-pick','x','取消收取','',16,'light-close')}</div>`;
  };

  function purposes(root){
    const group=document.createElement('div');
    group.className='light-use';
    group.setAttribute('role','group');
    group.setAttribute('aria-label','收取用途');
    group.innerHTML=purposeModes.map(mode=>
      `<button type="button" data-purpose="${mode}" aria-pressed="${capture.mode===mode}">${icon(purposeGlyphs[mode],19)}<span>${modeName[mode]}</span></button>`
    ).join('');
    function select(button){
      if(!button||!capture)return;
      capture.mode=button.dataset.purpose;
      for(const item of group.children)item.setAttribute('aria-pressed',String(item===button));
    }
    // Keep the caret and the current IME composition when using a pointer.
    group.addEventListener('mousedown',e=>{
      if(e.button===0&&e.target.closest('button'))e.preventDefault();
    });
    group.addEventListener('click',e=>{
      const button=e.target.closest('[data-purpose]');
      if(!button)return;
      select(button);
      pick?.focus();
    });
    group.addEventListener('keydown',e=>{
      if(e.isComposing||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
      if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
      const current=purposeModes.indexOf(e.target.dataset.purpose);
      if(current<0)return;
      e.preventDefault();e.stopPropagation();
      const step=e.key==='ArrowRight'?1:-1;
      const next=group.children[(current+step+purposeModes.length)%purposeModes.length];
      select(next);
      next.focus({preventScroll:true});
    });
    root.prepend(group);
  }
  function placeHints(root){
    // Keep the actual buttons in place, including through IME composition.
    const results=$('.pick-results',root);
    const decorate=()=>{
      for(const [name,glyph,title] of [['pinned-group','pin','置顶'],['recent-group','clock','最近使用']]){
        const label=$('.'+name+' .pick-heading',results);
        if(label&&!label.dataset.icon){
          label.innerHTML=icon(glyph,14);label.title=title;
          label.dataset.icon=glyph;label.setAttribute('aria-label',title);
        }
      }
      for(const row of $$('.pick-row',results)){
        const button=$('.pick-name',row);
        const project=getP(row.dataset.id);
        if(project&&button){
          button.setAttribute('aria-label',project.label);
          button.title=project.label;
          const name=$('.pick-path',button);
          if(name&&!name.querySelector('.light-gap')){
            name.textContent=shortRoute(project);
            const pieces=name.textContent.split(' › ');
            if(pieces.length>1){
              const child=pieces.pop();
              name.textContent=pieces.join(' › ');
              const separator=document.createElement('span');
              separator.className='light-gap';
              separator.textContent=' › ';
              name.append(separator,child);
            }
          }
          row.style.setProperty('--tag-color',$('.pick-dot',row).style.getPropertyValue('--dot'));
        }
      }
      for(const item of $$('.swap-project',results)){
        if(item.dataset.replace==='back'){item.textContent='取消';continue}
        const project=getP(item.dataset.replace);
        if(!project)continue;
        item.title=project.label;
        item.setAttribute('aria-label','替换 '+project.label);
        item.textContent=shortRoute(project).replaceAll(' › ','·');
      }
      const folderHint=$('#dirs .pick-heading',results);
      if(folderHint&&folderHint.textContent.startsWith('相似目录'))folderHint.classList.add('light-hint');
      for(const dir of $$('.dir',results)){
        const project=getP(dir.dataset.id);
        if(!project)continue;
        dir.title=project.label;
        const b=$('b',dir);
        b.textContent=shortRoute(project);
      }
      const field=$('input',root);
      field.placeholder=field.getAttribute('aria-invalid')==='true'&&!field.value?'先输入名称或选择去向':capture.folders?'搜索文件夹或首拼':
        $('.pick-field.creating',root)?'输入名称，回车新建':'输入项目名或首拼';
    };
    const watcher=new MutationObserver(decorate);
    watcher.observe($('#dirs',root)||results,{childList:true});
    decorate();
    const cleanup=pick.destroy;
    pick.destroy=()=>{watcher.disconnect();cleanup()};
  }
  // A fixed candidate height prevents the input jumping as matches narrow.
  reservePicker=function(){};
  showDrop=function(){
    const surface=$('#drop');
    pick?.destroy();pick=null;
    surface.className='inline-palette';
    surface.hidden=false;
    surface.innerHTML=`<div id="previewPane">${picturePane(capture.value)}</div><div class="capture-pick" id="capturePick"></div>`;
    const root=$('#capturePick');
    if(capture.folders){
      drawFolderPicker();
    }else{
      pick=switcher(root,'capture',(id,mode)=>finishCollect(id,mode==='todo'?'todo':capture.mode),()=>endCapture(),capture.query||'');
      $('.pick-foot',root).insertAdjacentHTML('beforeend',cap('by-folder','folder','文件夹','','light-folder'));
    }
    purposes(root);
    placeHints(root);
    pick.focus();
  };
})();
