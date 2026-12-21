function hideHelp(){$('guide').hidden=true;$('guideShade').hidden=true}
  function help(){
    if(m.review)return;
    ui.close();quiet();hideMenu();stopTimers();
    const dialog=$('guide');dialog.hidden=false;$('guideShade').hidden=false;
    dialog.innerHTML='<header class="formTop"><h2>两个窗口，分别试用</h2></header>';
    $('guide').firstElementChild.append(tool('关闭说明','close',hideHelp));
    const body=el('div','formContent guideBody');
    body.innerHTML='<h3>资料管理器</h3><p>点击左侧项目，切换列表、卡片和分栏。单击资料看详情，双击或按空格放大。Ctrl + F 搜索，按住 Ctrl 或 Shift 多选，也可拖到左侧分类。右键条目可移动、编辑或移除；回收站可以恢复。</p>'+
      '<h3>贴边隐藏</h3><p>拖标题栏空白处到屏幕边缘，移开鼠标后收起。也可点靠右的贴边按钮。悬停或点击蓝色短条唤回。图钉会保持展开，拖离边缘解除停靠。双击标题栏最大化，右下角可调大小。</p>'+
      '<h3>模拟微信截图</h3><p>点顶栏「微信截图」。示例电路图默认整张选中，想截局部可在图上拖动或调整绿色边框。点「完成」或按回车后，闪记自动打开项目搜索框。输入「宏达商务」并回车，点「查看」核对图片。按 Esc 或点空白处放弃。此过程只裁剪内置示意图，不会监听真实微信或读取剪贴板。</p>'+
      '<h3>独立导入浮窗</h3><p>点「试用导入」，或在「模拟桌面」直接点任意消息、邮件或文件。点右侧加号可多选，同一客户的内容能一起导入。文档选区可直接收下，窄窗口点「展开文档」。用打字搜索、方向快投或分栏点选，导入后主窗保持原状。先放未分类的内容可在「待整理」找到。</p>'+
      '<p>打字试「宏达商务」「hdsw」「宏达商物」。出现模糊联想时，Tab 采纳，再回车确认。直接回车按原字新建。方向快投可从中心拖出，也可以按住 Alt 加鼠标左键从样本直接拖向目标。</p>'+
      '<h3>演示与反馈</h3><p>所有资料均为虚构样例。窗口和文件关联都在本页模拟，不接管全局按键，不读取个人文档。刷新会重置演示。</p>'+
      '<h3>保存与分享批注</h3><p>点「圈选批注」，单击或拖框后输入意见，按回车保存。用同一浏览器重开原文件即可恢复，点右上角数字查看。批注以明文保存在本机，不会自动发送。换路径、隐私浏览或清理浏览器数据可能无法恢复。请另存评审页或导出 JSON 备份，副本只带意见和位置，不带草稿和资料改动。</p>'+
      '<h3>设计参考</h3>';
    const links=el('div','sourceLinks');
    const sites=[['访达视图','https://support.apple.com/zh-cn/guide/mac-help/mchldaafb302/27/mac/27'],['Kando 方向手势','https://kando.menu/usage/'],['SimplyFile','https://www.techhit.com/SimplyFile/help/QuickPick-window.html'],['Edge Drop','https://www.edgedrop.app/'],['Eagle','https://en.eagle.cool/blog/post/how-to-quickly-organize-files-in-eagle-app']];
    for(const [name,url] of sites){
      const a=el('a','',name);a.href=url;a.target='_blank';a.rel='noreferrer noopener';links.append(a);
    }
    body.append(links);dialog.append(body);dialog.querySelector('button').focus();
  }
  $('help').onclick=help;$('guideShade').onclick=hideHelp;
  document.addEventListener('keydown',e=>{
    if(m.review||e.isComposing||e.keyCode===229||floating()||wechat.active())return;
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
    if(e.altKey&&e.key.toLowerCase()==='c'){e.preventDefault();m.state==='shown'?hideManager():showManager();}
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();undo();}
  });
  function context(){
    const c=ui.getContext(),isCap=floating();
    const fixed=typeof m.nav==='number'&&m.nav>=50?'all':m.nav;
    const wx=wechat.snapshot();
    if(wx){
      return {variant:'A',variantName:'微信截图',scene:'chat',sceneName:'微信',
        view:['wx-'+wx.phase,m.view,fixed,m.state,wx.rect.join(',')].join('/'),
        summary:isCap?'截图后选择项目':'微信截图选区',sample:'',preset:isCap&&fixtures.includes(c.query)?c.query:''};
    }
    const surf=isCap?'capture':m.state==='shown'?'library':m.state;
    const view=[surf,m.view,fixed,m.state].join('/');
    return {variant:({type:'A',wheel:'B',columns:'C'})[m.mode],
      variantName:isCap?actions[m.mode]:m.state==='shown'?'资料管理器':'模拟桌面',
      // Earlier copies could launch a chat example while the file tab was open.
      // During replay preserve their original scene key for matching and anchoring.
      scene:isCap&&!savedFrame?chosenSource.scene:m.scene,
      sceneName:isCap?sceneNames[chosenSource.scene]:m.state==='shown'?'资料库':m.scene==='doc'?'文档':'桌面',view,
      summary:isCap?'导入浮窗 · '+actions[m.mode]:m.state==='shown'?'资料管理器 · '+viewLabels[m.view]:'模拟桌面',
      sample:isCap?String(chosenSource.id):'',preset:isCap&&fixtures.includes(c.query)?c.query:''};
  }
  function saveReview(data){
    const original=$('reviewPayload'),safe=original.cloneNode(false);
    safe.textContent=JSON.stringify(data).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
    if(!cleanDocument.includes(original.outerHTML))return;
    const page=cleanDocument.replace(original.outerHTML,()=>safe.outerHTML);
    const link=el('a');link.download='闪记-双窗评审-'+new Date().toISOString().slice(0,19).replace(/[T:]/g,'-')+'.html';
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
    stopTimers();stopSlide();
    if(active){
      documentWasExpanded=$('desktop').classList.contains('documentOpen');
      reviewPanes.forEach(p=>p.remember());
    }
    for(const b of all('#lab button:not(#annotate)'))b.disabled=active;
    m.review=active;$('surface').inert=active;
    if(!active&&savedFrame){
      const old=savedFrame;savedFrame=null;
      ui.close();wechat.end(false);m=old.model;m.review=false;finder.value=old.query;
      render();showSamples(m.scene);syncWindows();items.scrollTop=old.top;
      if(old.modalNodes.length){
        $('formSheet').replaceChildren(...old.modalNodes);
        $('managerShade').hidden=false;$('formSheet').hidden=false;
        $('formSheet').querySelector('.formContent').scrollTop=old.formTop;
        formReturn=old.formReturn;
      }
      if(old.guide)help();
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
    launch(list,conf.point||null,target,true);
    ui.restore(conf);
  }
  function restoreArea(c){
    if(!savedFrame)savedFrame={model:m,query:finder.value,top:items.scrollTop,selected:currentBatch.slice(),
      wx:wechat.snapshot(),returnTo:restoreFocus,
      cap:floating()?ui.getContext():null,guide:!$('guide').hidden,formReturn,
      modalNodes:m.dialog?[...$('formSheet').childNodes]:[],formTop:$('formSheet').querySelector('.formContent')?.scrollTop||0};
    ui.close();wechat.end(false);m=newLibrary();m.review=true;
    const [surf,view,scope,state,region]=c.view.split('/');
    if(Object.hasOwn(viewLabels,view))m.view=view;
    if(['edge','hidden','shown'].includes(state))m.state=state;
    if(m.state==='edge')m.dock='right';
    if(Object.hasOwn(paneNames,scope))m.nav=scope;
    else if(/^\d+$/.test(scope)&&category(+scope))m.nav=+scope;
    m.mode=({A:'type',B:'wheel',C:'columns'})[c.variant];
    finder.value='';hideMenu();closeForm(false);hideHelp();
    render();syncWindows();showSamples(c.scene);synchronizeMode(m.mode);
    if(surf==='wx-select'||surf==='wx-pick'){
      wechat.open({replay:true,phase:surf.slice(3),rect:(region||'').split(',').map(Number)});
      if(surf==='wx-pick')restoreCapture({mode:'type',query:c.preset},[wechat.source()]);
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
  synchronizeMode(m.mode);showSamples(m.scene);syncWindows();render('fresh');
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
      if(first.context.view.startsWith('wx-pick/')&&!$('wxImage').complete){
        $('wxImage').addEventListener('load',openReview,{once:true});
      }else openReview();
    }else if(location.hash==='#wechat'){
      hideManager();wechat.open();
    }
  }catch{notice('批注无法打开，已保留完整的演示页面');}
