function hideHelp(){$('guide').hidden=true;$('guideShade').hidden=true}
  function help(){
    if(m.review)return;
    controls.reset();quiet();hideMenu();stopTimers();
    const dialog=$('guide');dialog.hidden=false;$('guideShade').hidden=false;
    const top=el('header','formTop');top.append(el('h2','','用一个键收下内容'),tool('关闭说明','close',hideHelp));
    const body=el('div','formContent guideBody');
    const steps=[
      ['直接收下眼前的内容','按住 '+controls.key+'，用鼠标左键点一条消息、邮件或文件。选中一段文字再点，只收选区。此操作不会替换模拟剪贴板。'],
      ['收下刚才复制或截取的内容','点右侧「复制」，或点「微信截图」再完成截图。此时闪记保持安静。'+
        (controls.double?'快速按两下 '+controls.key:'按住 '+controls.key+' 约半秒再松开')+'，即可打开项目搜索。也能在下方的蓝色按键上模拟。文档内 Ctrl+C 和 Ctrl+V 只使用本页模拟剪贴板。'],
      ['核对图片','图片和截图在收藏框顶部显示缩略图。点图放大，点一下或按 Esc 返回搜索。普通图片只关联原件，截图预览只显示本次框选区域。'],
      ['选择归属','输入「宏达商务」、首拼 hdsw 或编号，按回车收下。输入「宏达商物」时，Tab 采纳「商务」再回车；直接回车按原字新建。Esc 或点击外部即可放弃。'],
      ['切换手感','在「按键设置」里选择一个共用键和一种剪贴板操作。若浏览器占用了 Alt，可换用 Ctrl 或 F8。此页面无法检查系统级冲突。'],
      ['评审与隐私','本页只用模拟材料，未接入微信、系统剪贴板或全局按键。演示资料刷新即重置。按键偏好和你保存的明文批注仅留在此浏览器，要分享意见请另存评审页。']
    ];
    for(const [title,note] of steps)body.append(el('h3','',title),el('p','',note));
    dialog.replaceChildren(top,body);top.querySelector('button').focus();
  }
  $('help').onclick=help;$('guideShade').onclick=hideHelp;
  document.addEventListener('keydown',e=>{
    if(!$('keyPanel').hidden||m.review||e.isComposing||e.keyCode===229||floating()||wechat.active())return;
    if(e.key==='Escape'){
      if(slider)endMove(true);
      else if(!$('guide').hidden)hideHelp();
      else if(!$('popupMenu').hidden)hideMenu();
      else if(m.dialog)closeForm();
      else if(m.drawer){m.drawer='';layout();}
      else if(finder.value){finder.value='';render('fresh');}
      else{m.multi=false;m.selected=[];m.focus=null;refreshSelection();}
      return;
    }
    if(modal())return;
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f'&&!win.hidden){
      e.preventDefault();finder.focus();finder.select();return;
    }
    if(e.target.closest('input,textarea,select'))return;
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();undo();}
  });
  function context(){
    const c=ui.getContext(),isCap=floating();
    const fixed=typeof m.nav==='number'&&m.nav>=50?'all':m.nav;
    const binding=controls.snapshot();
    if(binding)return {variant:'A',variantName:'同键收藏',scene:m.scene,sceneName:'按键设置',
      view:['binding',m.view,fixed,m.state,binding.key,binding.mode].join('/'),
      summary:'按键设置',sample:'',preset:''};
    const wx=wechat.snapshot(),shot=isCap&&!!chosenSource.shot;
    const board=isCap&&chosenSource.asset==='board';
    const pane=wx?'snip':shot?'picture':board?'board':isCap?'capture':m.state==='shown'?'library':m.state;
    const sample=isCap&&!shot&&!board?String(chosenSource.id):'';
    const summary=wx?'微信截图选区':isCap?'收集到项目':m.state==='shown'?'资料管理器 · '+viewLabels[m.view]:'模拟桌面';
    const rect=wx?.rect||(shot?chosenSource.region:null);
    return {variant:'A',variantName:'同键收藏',scene:m.scene,sceneName:isCap?sceneNames[chosenSource.scene]:summary,
      view:[pane,m.view,fixed,m.state,rect?.join(',')||''].join('/'),summary,sample,
      preset:isCap&&fixtures.includes(c.query)?c.query:''};
  }
  function saveReview(data){
    const original=$('reviewPayload'),safe=original.cloneNode(false);
    safe.textContent=JSON.stringify(data).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
    if(!cleanDocument.includes(original.outerHTML))return;
    const page=cleanDocument.replace(original.outerHTML,()=>safe.outerHTML);
    const link=el('a');link.download='闪记-同键收藏评审-'+new Date().toISOString().slice(0,19).replace(/[T:]/g,'-')+'.html';
    link.href=URL.createObjectURL(new Blob([page],{type:'text/html;charset=utf-8'}));
    document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  // display:none discards writes to scrollTop. Restore each pane when it has a box again.
  function keepScroll(node){
    let top=0,pending=false;
    function remember(){
      if(!m.review&&!pending&&node.clientHeight)top=node.scrollTop;
    }
    function apply(){
      if(!m.review&&pending&&node.clientHeight){
        node.scrollTop=top;
        pending=false;
      }
    }
    node.addEventListener('scroll',remember);
    new ResizeObserver(apply).observe(node);
    return {remember,restore(){pending=true;apply();}};
  }
  const reviewPanes=[$('samples'),$('docPage')].map(keepScroll);
  let documentWasExpanded=false;
  function reviewMode(active){
    controls.reset();
    stopTimers();stopSlide();
    if(active){
      media.collapse();
      documentWasExpanded=$('desktop').classList.contains('documentOpen');
      reviewPanes.forEach(p=>p.remember());
    }
    for(const b of all('#lab button:not(#annotate)'))b.disabled=active;
    m.review=active;$('surface').inert=active;
    if(!active&&savedFrame){
      const old=savedFrame;savedFrame=null;
      ui.close();wechat.end(false);controls.close(false);m=old.model;m.review=false;finder.value=old.query;
      render();showSamples(m.scene);syncWindows();items.scrollTop=old.top;
      if(old.modalNodes.length){
        $('formSheet').replaceChildren(...old.modalNodes);
        $('managerShade').hidden=false;$('formSheet').hidden=false;
        $('formSheet').querySelector('.formContent').scrollTop=old.formTop;
        formReturn=old.formReturn;
      }
      if(old.guide)help();
      if(old.binding)controls.restore(old.binding);
      if(old.wx)wechat.open({...old.wx,replay:true});
      if(old.cap)restoreCapture(old.cap,old.selected,old.returnTo);
      if(!old.cap&&old.modalNodes.length)requestAnimationFrame(()=>{if(m.dialog)$('formSheet').querySelector('textarea,input,select,button')?.focus({preventScroll:true})});
    }
    if(!active){
      expandDocument(documentWasExpanded);
      reviewPanes.forEach(p=>p.restore());
    }
    if(!active&&wechat.selecting())requestAnimationFrame(()=>{
      if(!m.review&&wechat.selecting())$('wxStage').focus({preventScroll:true});
    });
    if(!active&&floating())requestAnimationFrame(()=>{if(!m.review&&floating())$('capQuery').focus({preventScroll:true})});
  }
  function restoreCapture(conf,list,target=null){
    collect(list[0],conf.point||null,true,target);
    ui.restore(conf);
  }
  function restoreArea(c){
    if(!savedFrame)savedFrame={model:m,query:finder.value,top:items.scrollTop,selected:chosenSource?[chosenSource]:[],
      wx:wechat.snapshot(),returnTo:restoreFocus,binding:controls.snapshot(),
      cap:floating()?ui.getContext():null,guide:!$('guide').hidden,formReturn,
      modalNodes:m.dialog?[...$('formSheet').childNodes]:[],formTop:$('formSheet').querySelector('.formContent')?.scrollTop||0};
    ui.close();wechat.end(false);controls.close(false);m=newLibrary();m.review=true;
    const [surf,view,scope,state,region,mode]=c.view.split('/');
    if(Object.hasOwn(viewLabels,view))m.view=view;
    if(['edge','hidden','shown'].includes(state))m.state=state;
    if(m.state==='edge')m.dock='right';
    if(Object.hasOwn(paneNames,scope))m.nav=scope;
    else if(/^\d+$/.test(scope)&&category(+scope))m.nav=+scope;
    m.mode=({A:'type',B:'wheel',C:'columns'})[c.variant];
    finder.value='';hideMenu();closeForm(false);hideHelp();
    render();syncWindows();showSamples(c.scene);
    if(surf==='binding')controls.restore({key:region,mode});
    else if(surf==='snip'||surf==='picture'){
      wechat.open({replay:true,rect:(region||'').split(',').map(Number)});
      if(surf==='picture'){
        const sample={...wechat.source(),region:wechat.snapshot().rect};
        wechat.end(false);
        restoreCapture({mode:'type',query:c.preset},[sample]);
      }
    }else if(surf==='board'){
      restoreCapture({mode:'type',query:c.preset},[boardSample]);
    }else if(surf==='capture'){
      const s=demoSources[+c.sample]||demoSources[0];
      restoreCapture({mode:m.mode,query:c.preset},[s.scene==='doc'?{...s,text:draftText.split('。')[0]}:s]);
    }
    review.refresh();
  }
  function revealDesktopTarget(label){
    // The saved scene identifies the original context, even when another width
    // needs a different presentation. Only touch the layout for this review.
    const target=all('#desktop [data-review-label]').find(node=>node.dataset.reviewLabel===label);
    if(!target)return;
    if(target.closest('#editor'))expandDocument(true);
    else if(target.closest('#sourceApp'))expandDocument(false);
    else return;
    target.scrollIntoView({block:'nearest',inline:'nearest'});
  }
  review=SJReview.mount({stage,button:$('annotate'),context,onActive:reviewMode,onRestore:restoreArea,
    onSaveCopy:saveReview,onReveal:revealDesktopTarget});
    m.state='hidden';showSamples(m.scene);syncWindows();render('fresh');
  try{
    const data=JSON.parse($('reviewPayload').textContent);
    review.restore(data);
    const first=review.getNotes().notes[0];
    if(data.notes?.length&&first){
      const openReview=()=>{
        $('annotate').click();restoreArea(first.context);
        revealDesktopTarget(first.anchor?.label);
        stage.querySelector('.sjr-list').click();
      };
      if(first.context.view.startsWith('picture/')&&!$('wxImage').complete){
        $('wxImage').addEventListener('load',openReview,{once:true});
      }else openReview();
    }else if(location.hash==='#settings'){
      $('keySettings').click();
    }else if(location.hash==='#wechat'){
      hideManager();wechat.open();
    }
  }catch{notice('批注无法打开，已保留完整的演示页面');}
