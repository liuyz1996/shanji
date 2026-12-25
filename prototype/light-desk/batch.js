// Confirmed captures consume only their own full-source selections.
// A cancelled picker or a partial excerpt must not change the set.
function releaseCommitted(values){
  for(const item of values){
    if(item.feedKey&&!item.excerpt)selectedSources.delete(item.feedKey);
  }
  choosing=choosing&&selectedSources.size>0;
}

(function installBatch(){
  const defaults=new WeakMap();
  function updateQuick(){
    const button=$('#scenes [data-act=manager-quick]');
    if(!button)return;
    const wide=$('.mode-long',button),short=$('.mode-short',button);
    if(!defaults.has(button))defaults.set(button,{
      label:button.getAttribute('aria-label'),title:button.title,
      wide:wide?.textContent,short:short?.textContent
    });
    const original=defaults.get(button);
    const multiple=choosing&&!capture;
    const count=selectedSources.size;
    const label=count?'导入已选 '+count+' 条':'先选择资料';
    button.disabled=multiple&&!count;
    button.classList.toggle('batch-ready',multiple);
    button.title=multiple?label:original.title;
    button.setAttribute('aria-label',multiple?label:original.label);
    if(wide)wide.textContent=multiple?label:original.wide;
    if(short)short.textContent=multiple?(count?'导入 '+count:'待选择'):original.short;
  }

  const paintControls=managerControls,paintFeed=syncFeed,launchDefault=openHotkeyExample;
  managerControls=function(){paintControls();updateQuick()};
  syncFeed=function(){
    paintFeed();
    for(const row of $$('.source-row')){
      const saved=!choosing&&row.classList.contains('was-saved');
      const repeat=$('.retake-source',row);
      if(!saved){repeat?.remove();continue}
      if(repeat)continue;
      const btn=document.createElement('button');
      btn.type='button';btn.className='retake-source';btn.textContent='再次收取';
      btn.setAttribute('aria-label','再次收取 '+entryFor(row.dataset.source).title);
      $('.src-sub',row).append(btn);
    }
    updateQuick();
  };
  openHotkeyExample=function(){
    if(!capture&&choosing){openBatch(batchValues());return}
    launchDefault();
  };

  function byClient(values){
    const groups=new Map();
    for(const item of values){
      const company=entryFor(item.feedKey)?.company||'其他来源';
      if(!groups.has(company))groups.set(company,[]);
      groups.get(company).push(item);
    }
    return groups;
  }
  function itemTitleInBatch(item){
    const name=entryFor(item.feedKey)?.title;
    return name&&item.type==='text'?name+' · '+item.name:item.name;
  }

  // Refine the capture's working subset. Only a successful receipt changes
  // the source selection, so the other customers remain ready for later.
  function changeSubset(session,subset){
    if(!subset.length||session!==capture||session.correction)return;
    session.query=session.fq=pick?.value()||'';
    // A proposed folder is valid only for the remaining customer. A
    // manually typed route survives narrowing the selection.
    const suggested=getP(session.suggestedFolder);
    if(suggested&&session.query===suggested.label&&!byClient(subset).has(suggested.path[0].name)){
      session.query=session.fq='';
      delete session.suggestedFolder;
    }
    session.bundle=subset;
    session.value={...(subset.find(v=>v.linked)||subset[0])};
    session.key=session.value.feedKey;
    session.reviewOpen=false;
    showDrop();offsetWindow();syncFeed();
  }
  function addReview(session){
    const values=session.bundle;
    if(!(values?.length>1))return;
    const preview=$('#previewPane'),summary=$('.light-excerpt',preview);
    const groups=byClient(values),mixed=groups.size>1;
    const review=document.createElement('section');
    review.id='batchReview';review.className='bundle-review';
    review.setAttribute('aria-label','本次收取的客户和资料');
    const locked=!!session.correction;
    const toggle=document.createElement('button');
    toggle.type='button';toggle.className='batch-toggle';toggle.setAttribute('aria-controls',review.id);
    const sourceNames=Array.from(groups.keys()).join('、');
    const prefix=locked?'改归属 · ':'';
    const qty='共 '+values.length+' 条';
    const title=mixed?groups.size+' 家客户':sourceNames;
    toggle.classList.toggle('is-mixed',mixed);
    toggle.title=prefix+qty+' · '+sourceNames;
    toggle.innerHTML=`<span>${prefix}${qty} · ${escapeHTML(title)}</span><strong></strong>${icon('littleArrow',15)}`;
    const close=$('.light-close',summary);
    const link=$('.light-link',summary);
    const caption=document.createElement('span');
    caption.className='batch-names';
    caption.textContent=locked?pathName(session.correction.rows[0].p):mixed?sourceNames:values.map(v=>entryFor(v.feedKey)?.title).join('、');
    caption.title=values.map(v=>(entryFor(v.feedKey)?.company||'')+' · '+itemTitleInBatch(v)).join('\n');
    summary.replaceChildren(toggle,caption,...(link?[link]:[]),close);
    const note=document.createElement('p');
    note.textContent=locked?'统一更改这批资料的归属。':mixed?'可合收，也可分客户收取。':'本次移出的资料仍保留勾选。';
    review.append(note);
    for(const [company,items] of groups){
      const sub=document.createElement('div');sub.className='batch-client';
      sub.innerHTML=`<div><b>${escapeHTML(company)}</b><span>${items.length} 条</span></div>`;
      if(mixed&&!locked){
        const only=document.createElement('button');
        only.type='button';only.className='batch-only';only.textContent='只收这家';
        only.setAttribute('aria-label','只收'+company+'的 '+items.length+' 条资料');
        only.onclick=()=>changeSubset(session,items);
        sub.firstChild.append(only);
      }
      for(const v of items){
        const row=document.createElement('div');row.className='batch-item';
        const label=itemTitleInBatch(v);
        row.innerHTML=`${icon(sourceIcons[v.source]||'note',16)}<span>${escapeHTML(label)}</span>`;
        if(!locked){
          const omit=document.createElement('button');
          omit.type='button';omit.className='batch-omit';
          omit.innerHTML=icon('x',15);omit.title='本次不收，保留勾选';
          omit.setAttribute('aria-label','本次不收 '+label);
          omit.onclick=()=>changeSubset(session,values.filter(value=>value!==v));
          row.append(omit);
        }
        sub.append(row);
      }
      review.append(sub);
    }
    preview.append(review);
    function show(open){
      session.reviewOpen=open;review.hidden=!open;
      toggle.setAttribute('aria-expanded',String(open));
      $('strong',toggle).textContent=open?'收起':'核对';
      offsetWindow();
    }
    toggle.onclick=()=>{show(review.hidden);pick?.focus()};
    show(!!session.reviewOpen);
  }
  const renderPicker=showDrop;
  showDrop=function(){
    renderPicker();
    if(capture)addReview(capture);
  };

  // Duplicates are exact matches within one source, destination and purpose.
  // A different customer, different fragment or different purpose is allowed.
  const contentKey=row=>row.type==='text'?row.name:(row.original??row.name);
  function duplicate(v,p,how,exclude=[]){
    if(!v.feedKey&&v.type!=='text')return null;
    return state.rows.find(row=>!exclude.includes(row)&&row.p===p&&
      row.feedKey===v.feedKey&&row.type===v.type&&
      (v.feedKey||(row.source===v.source&&row.person===v.person))&&
      contentKey(row)===contentKey(v)&&
      (how==='star'?row.star:how==='todo'?row.mode==='todo':row.mode==='data'&&!row.star));
  }
  const commit=commitIncoming,accept=finishCollect;
  commitIncoming=function(values,p,how){
    if(!values.length||(!getP(p)&&p!==-2))return;
    const saved=values.find(v=>duplicate(v,p,how));
    if(!saved)return commit(values,p,how);
    const keep=values.filter(v=>!duplicate(v,p,how));
    if(!keep.length){
      const existing=duplicate(saved,p,how);
      closeSheet();if(capture)endCapture();
      inform(pathName(p)+' · 已有相同'+modeName[how]+'，未重复收取',
        {act:'view-saved',id:existing.id,label:'查看'});
      return;
    }
    commit(keep,p,how);
    const count=values.length-keep.length;
    const text=$('#toast>span');
    if(text)text.textContent+=' · 跳过重复 '+count+' 条';
  };
  finishCollect=function(p,how='data'){
    const correcting=capture?.correction;
    if(correcting&&correcting.rows.some(v=>duplicate(v,p,how,correcting.rows))){
      if(modal?.type==='create-folder')closeSheet();
      inform('该项目已有相同'+modeName[how]+'，请换个去向');
      pick?.focus();return;
    }
    return accept(p,how);
  };
})();
