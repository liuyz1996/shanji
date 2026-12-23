// One set of captions and three circular destinations per project. Entering
// a destination tells the user exactly what release will do.
startTransfer=function(values){
  if(!values.length)return;
  disposePreview();hideToast();
  if(state.compact)closeIsland(true);
  carrying={values,target:null,hot:null};fileCarry='internal';
  const panel=document.createElement('div');
  panel.id='transferTargets';panel.className='light-drop';
  const projects=lightProjects().filter(id=>id!==-1);
  const uses=[['data','inboxFlow'],['todo','circ'],['star','star']];
  panel.innerHTML=`<div class="drop-columns"><b>收进项目</b>${uses.map(([mode])=>'<span>'+modeName[mode]+'</span>').join('')}</div>
   ${projects.map(id=>`<div class="drop-flow">
      <header data-destination="${id}" data-use="data">${folderMark(id,25)}<b>${escapeHTML(pathName(id))}</b></header>
      ${uses.map(([mode,glyph])=>`<div class="dest-zone" data-destination="${id}" data-use="${mode}">${icon(glyph,21)}</div>`).join('')}
    </div>`).join('')}
    <div class="dest-search" data-destination="search">${icon('search',17)}其他项目或新建</div>`;
  if(isPane()){
    if(state.compact){
      stage.append(panel);panel.classList.add('for-island');
      const b=boxFor(deskManager);
      const x=clamp(b.right-panel.offsetWidth,7,stage.clientWidth-panel.offsetWidth-7);
      const y=b.top>panel.offsetHeight+14?b.top-panel.offsetHeight-10:b.bottom+10;
      panel.style.left=x+'px';panel.style.top=clamp(y,6,stage.clientHeight-panel.offsetHeight-6)+'px';
    }else $('.sheet-paper').append(panel);
  }
  ghost.hidden=false;
  ghost.innerHTML=sampleArt(values[0])+'<span>'+escapeHTML(values.length>1?values.length+' 条资料':values[0].name)+'</span>';
  stage.classList.add('transferring');
};
const normalTarget=targetFor;
targetFor=function(node){
  if(!node)return null;
  if(node.closest('.light-drop')&&!node.closest('[data-destination]'))return null;
  if(state.compact&&node.closest('.island-core')&&state.active!==-1)return {el:$('.island-core'),id:state.active,how:'data'};
  return normalTarget(node);
};
const normalArrival=markArrival;
markArrival=function(row){
  if(!mayFloat()||shelfOpen){normalArrival(row);return}
  const orb=$('.orb-logo');
  if(orb&&!reduced.matches&&!playing)orb.animate([{scale:.92},{scale:1.17},{scale:1}],{duration:370,easing:'ease-out'});
};
