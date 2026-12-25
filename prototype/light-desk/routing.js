// Make an explicit project path authoritative. A client's short name may
// describe a child, but must not consume a different company's legal suffix.
const routeKey=s=>String(s||'').normalize('NFKC').trim().toLowerCase().replace(/\s+/g,'');
const routeSegments=text=>text.trim().split(/\s*[\/\\›>／]\s*/).filter(Boolean);
const clientSuffix=/(?:科技|电子|电器|制造|光电|电气|技术|实业|智能|照明|集团|有限公司|股份公司)$/;
function clientShort(p){return p.name.replace(clientSuffix,'')||p.name}
function shortRoute(p){
  const root=p.path[0],short=clientShort(root);
  const similar=state.projects.some(q=>!q.parent&&q.id!==root.id&&clientShort(q)===short);
  return [similar||!p.parent?root.name:short,...p.path.slice(1).map(v=>v.name)].join(' › ');
}
function resolveParentStep(projects,parent,part){
  const children=projects.filter(p=>p.parent===parent),key=routeKey(part);
  const literal=children.find(p=>routeKey(p.name)===key);
  if(literal||parent)return literal;
  const short=children.filter(p=>routeKey(clientShort(p))===key);
  return short.length===1?short[0]:null;
}
function routePlan(projects,raw,defaultPlan){
  const parts=routeSegments(raw);
  if(parts.length<2){
    if(!defaultPlan?.parent)return defaultPlan;
    const root=defaultPlan.parent.path[0],key=routeKey(raw);
    const usedAlias=!key.startsWith(routeKey(root.name));
    // “宏达电子” is a new customer. “宏达商务” remains a branch of 宏达科技.
    if(usedAlias&&clientSuffix.test(key))return {name:raw.trim(),label:raw.trim(),parent:null};
    return defaultPlan;
  }
  const name=parts.pop(),missing=[];
  let parent=null;
  for(const part of parts){
    const match=!missing.length&&resolveParentStep(projects,parent,part);
    if(match)parent=match;else missing.push(part);
  }
  const label=[parent?.label,...missing,name].filter(Boolean).join(' / ');
  return {name,label,parent,missing};
}
// A shortened client name may cease to be unique when a new customer
// is added. An explicit slash does not make the prefix any less ambiguous.
function duplicatePrefix(projects,raw){
  const head=routeKey(routeSegments(raw)[0]);
  if(!head)return [];
  const roots=projects.filter(p=>!p.parent);
  if(roots.some(root=>head.startsWith(routeKey(root.name))))return [];
  const candidates=roots.filter(root=>{
    const alias=routeKey(clientShort(root));
    return alias.length>=2&&head.startsWith(alias);
  });
  return candidates.length>1?candidates:[];
}
function routeSearch(projects,raw,order){
  const data=ProjectSearch.search(projects,raw,null,order);
  const parts=routeSegments(raw);
  const ties=duplicatePrefix(projects,raw);
  if(ties.length&&(parts.length>1||!clientSuffix.test(routeKey(raw)))){
    const matches=data.matches.filter(m=>ties.includes(m.p.path[0]));
    return {matches,draft:null,fuzzy:false};
  }
  if(parts.length>1){
    const plan=routePlan(projects,raw,null);
    const exact=projects.find(p=>routeKey(p.label)===routeKey(plan.label));
    if(exact)return {matches:[{p:exact,exact:true}],draft:null,fuzzy:false};
    // A typed hierarchy is not a search across unrelated customers.
    if(plan.missing.length)return {matches:[],draft:plan,fuzzy:false};
    const inside=data.matches.filter(m=>m.p.parent===plan.parent);
    return {matches:inside,draft:plan,fuzzy:!!data.fuzzy&&inside.length>0};
  }
  const draft=routePlan(projects,raw,data.draft);
  return {...data,draft};
}
function routeIndex(query,items,fuzzy){
  if(!query.trim()||!items.length||duplicatePrefix(state.projects,query).length)return -1;
  if(fuzzy||items.length===1)return 0;
  const key=ProjectSearch.compact(query);
  const exact=items.filter(p=>{
    if(ProjectSearch.compact(p.label)===key)return true;
    const abbreviated=[clientShort(p.path[0]),...p.path.slice(1).map(t=>t.name)].join('');
    return ProjectSearch.compact(abbreviated)===key;
  });
  if(exact.length===1)return items.indexOf(exact[0]);
  return -1;
}
function routeCaption(root,message){
  if(!root)return;
  const input=$('input',root);
  if(!input)return;
  input.setAttribute('aria-invalid','true');
  if(!input.value.trim())input.placeholder='请先输入名称或选择去向';
  const label=$('.ambiguous .pick-heading',root);
  if(label)label.setAttribute('role','status');
  input.setAttribute('aria-description',message);
  input.focus({preventScroll:true});
}
function clearRouteCaption(root){
  $('input',root)?.removeAttribute('aria-description');
  $('input',root)?.removeAttribute('aria-invalid');
}
function markChoice(root,items,query,fuzzy,index){
  clearRouteCaption(root);
  const group=$('.pick-results',root);
  if(!group)return;
  const shared=!!duplicatePrefix(state.projects,query).length;
  const ambiguous=!!query.trim()&&index<0&&(shared||(!fuzzy&&items.length>1));
  group.classList.toggle('ambiguous',ambiguous);
  group.classList.toggle('show-all',!query.trim()&&items.length>6);
  const longPaths=items.some(p=>p.path.length>2||shortRoute(p).length>13);
  group.classList.toggle('long-paths',longPaths);
  group.classList.toggle('needs-room',(longPaths&&items.length>1)||(ambiguous&&items.length>3));
  const lines=longPaths?items.length:Math.ceil(items.length/3);
  group.style.setProperty('--route-rows',String(clamp(lines+(ambiguous||fuzzy?1:0),2,6)));
  const label=$('.match-group .pick-heading,#dirs .pick-heading',group);
  if(ambiguous&&label)label.textContent=shared?'客户简称相同 · 请补全公司名或点选':items.length+' 个匹配 · 点选或用 ↑ ↓ 选择后回车';
  if(!items.length&&label&&shared&&!$('.pick-create',group)){
    label.textContent='有多个同名客户，请输入完整公司名';
  }
}
function needDestination(root,query){
  const kind=root.querySelector('#folderQuery')?'文件夹':'项目';
  routeCaption(root,query.trim()?'请选择一个明确的'+kind+'后再收取':'先输入'+kind+'名，或用 ↑ ↓ 选择');
}
function addLevel(parent,name){
  const id=state.projects.length;
  state.projects.push(ProjectSearch.project(id,parent,name,id+1,parent?.color??id%6));
  return id;
}
createProject=function(plan){
  let parent=plan.parent||null;
  for(const name of plan.missing||[]){
    const p=state.projects.find(p=>p.parent===parent&&routeKey(p.name)===routeKey(name));
    parent=p||getP(addLevel(parent,name));
  }
  // Only siblings may share an identity, even if their compressed labels match.
  const existing=state.projects.find(p=>p.parent===parent&&routeKey(p.name)===routeKey(plan.name));
  return existing?existing.id:addLevel(parent,plan.name);
};
shiftOrigin=function(mode){
  if(!capture)return;
  const raw=pick?.value()||'';
  capture.fq=capture.query=raw;capture.folders=mode==='by-folder';
  showDrop();offsetWindow();
};
function folderForm(){
  const path=$('#folderQuery')?.value.trim()||'';
  const guess=path?routeSearch(state.projects,path,state.recent).draft:null;
  const parent=guess?.parent||null;
  const multiple=!guess&&duplicatePrefix(state.projects,path).length>0;
  const full=[parent?.label,...(guess?.missing||[])].filter(Boolean).join(' / ');
  const hasMissing=!!guess?.missing?.length;
  if(hasMissing)modal.missingPath=guess;
  const initial=multiple?'':hasMissing?'new':parent?.id??-1;
  const choices=[option(-1,-1,'项目资料',initial)];
  if(multiple)choices.unshift('<option value="" selected disabled>请选择上级客户或目录</option>');
  if(hasMissing)choices.push(option('new','new',full+'（新建）',initial));
  for(const p of state.projects)choices.push(option(p.id,p.id,p.label,initial));
  const purpose=capture.folderIntent||capture.mode;
  modal.folderIntent=purpose;delete capture.folderIntent;
  return `<form id="newFolderForm">
    <label>上级目录<select id="parent-dir" required>${choices.join('')}</select></label>
    <label>文件夹名称<input id="dir-name" maxlength="64" value="${escapeHTML(guess?.name??(multiple?routeSegments(path).at(-1):path))}" required></label>
    <p class="fine">收为${modeName[purpose]} · 仅演示目录关联，原件不动。</p>
    <button class="blue-btn" type="submit">确认新建并关联</button></form>`;
}
function saveFolderForm(){
  if(!capture||modal?.type!=='create-folder')return;
  const name=$('#dir-name').value.trim(),value=$('#parent-dir').value;
  const parent=value==='new'?modal.missingPath?.parent:value==='-1'?null:getP(value);
  const missing=value==='new'?modal.missingPath?.missing:[];
  if(!value||(!parent&&value!=='-1'&&value!=='new')||!missing)return inform('请选择上级目录');
  if([name,...missing].some(v=>!v||/[\\/:*?"<>|]/.test(v)||v==='..'||v==='.'))return inform('请使用有效的目录名称');
  const id=createProject({name,parent,missing});
  finishCollect(id,modal.folderIntent||capture.mode);
}
function openNewDirectory(purpose){
  capture.folderIntent=purpose;
  openSheet('create-folder');
}

// Folder search uses the same explicit-choice policy and preserves the
// selected purpose. Ctrl+Enter applies to one submission, never the next one.
drawFolderPicker=function(){
  const root=$('#capturePick');
  root.innerHTML=`<div class="pick-field">${icon('search',18)}<input aria-label="搜索文件夹" id="folderQuery" autocomplete="off" maxlength="64" placeholder="搜索文件夹或首拼"></div>
    <div class="pick-results dir-area"><div id="dirs" class="scroll"></div></div>
    <div class="pick-foot">${cap('by-project','grid','切到项目') }${cap('new-dir','plus','新建文件夹')}<span class="dir-link-label">${icon('link',13)}仅关联原件</span></div>`;
  const input=$('#folderQuery'),list=$('#dirs'),listening=new AbortController();
  let index=-1,available=[],fuzzy=false,plan=null;
  function highlight(){
    clearRouteCaption(root);
    $$('.dir',list).forEach((node,i)=>{
      node.classList.toggle('on',i===index);
      node.setAttribute('aria-pressed',String(i===index));
      if(i===index)node.scrollIntoView({block:'nearest',inline:'nearest'});
    });
  }
  function draw(query,pending){
    const found=query?routeSearch(state.projects,query,[...state.pinned,...state.recent]):null;
    plan=pending?null:found?.draft;
    fuzzy=!!found?.fuzzy;
    available=found?found.matches.map(m=>m.p):[...new Set([...state.pinned.slice(0,3),...state.recent])].map(getP).filter(Boolean).slice(0,6);
    index=routeIndex(query,available,fuzzy);
    list.classList.toggle('resting',!query.trim());
    const heading=fuzzy?'相似目录 · Tab 采纳，回车按原字新建':available.length?'匹配目录':'未找到目录';
    const create=plan&&!available.length?`<button class="pick-create" data-act="new-dir">${icon('plus',14)}<span>新建「${escapeHTML(plan.label)}」</span></button>`:'';
    list.innerHTML=`<div class="pick-heading">${heading}</div>`+
      available.map(p=>`<button class="dir" data-act="choose-dir" data-id="${p.id}" title="${escapeHTML(p.label)}">
      ${icon('folder',15)}<span><b>${escapeHTML(shortRoute(p))}</b></span></button>`).join('')+create;
    $('.pick-results',root).scrollTop=0;
    highlight();markChoice(root,available,query,fuzzy,index);
  }
  function keys(e){
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      if(!available.length)return;
      e.preventDefault();
      const step=e.key==='ArrowDown'?1:-1,len=available.length;
      index=index<0?(step===1?0:len-1):(index+step+len)%len;
      highlight();return;
    }
    if(e.repeat||e.shiftKey||e.altKey||e.metaKey)return;
    if(e.key==='Tab'&&!e.ctrlKey&&input.value&&index<0&&available.length===1)index=0;
    if(e.key==='Tab'&&!e.ctrlKey&&input.value&&available[index]){
      e.preventDefault();input.value=available[index].label;refresh();return;
    }
    if(e.key!=='Enter')return;
    e.preventDefault();e.stopPropagation();
    const purpose=e.ctrlKey?'todo':capture.mode;
    if(plan&&(fuzzy||!available.length))openNewDirectory(purpose);
    else if(index>=0&&available[index])finishCollect(available[index].id,purpose);
    else needDestination(root,input.value);
  }
  const refresh=window.connectProjectInput(input,list,draw,keys,listening.signal);
  pick={value:()=>input.value,focus:()=>input.focus({preventScroll:true}),destroy:()=>listening.abort()};
  input.value=capture.fq||'';refresh();pick.focus();
};

// Keep the search field in place when “全部项目” is explicitly expanded.
const priorImportOffset=importOffset;
importOffset=function(L){
  const result=priorImportOffset(L);
  const expanded=$('.pick-results.show-all,.pick-results.needs-room',collector);
  if((L.stack||!capture?.anchor)&&expanded){
    const style=getComputedStyle(expanded);
    const rowHeight=parseFloat(style.getPropertyValue('--strip'));
    const lines=parseInt(style.getPropertyValue('--rest-lines'),10)||2;
    result.y+=Math.max(0,expanded.offsetHeight-lines*rowHeight)/2;
  }
  return result;
};
const paletteSizeObserver=new ResizeObserver(()=>{
  if(capture&&!dragging&&!collector.hidden)offsetWindow();
});
paletteSizeObserver.observe(collector);
