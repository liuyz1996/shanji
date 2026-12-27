// Folder stars belong to this workspace. They are independent of the three
// pinned projects and never create, change, or inspect a filesystem folder.
window.mountFolderStars = function (art,report) {
  const starred = new Set();
  const compactCount=3;
  let expanded=false, scope=null;
  const valid = id => Number.isInteger(id) && id>=0 && id<projects.length;
  const has = id => starred.has(id) && valid(id);
  const snapshot = () => [...starred].filter(valid);
  function load(ids) {
    scope=null;
    expanded=false;
    starred.clear();
    if (Array.isArray(ids)) ids.filter(valid).forEach(id=>starred.add(id));
  }
  function icon(id,star=has(id)) {
    return art.folder(window.sjProjectColor(id),star);
  }
  function placeMarker(target,id,always=false) {
    if (!target || !valid(id)) return;
    const mark=target.querySelector(':scope > .sj-folder-art');
    if (always || has(id)) {
      if (mark) art.saved(mark,has(id));
      else target.prepend(icon(id));
    } else mark?.remove();
  }
  function starButton(id) {
    const b=document.createElement('button');
    b.type='button';
    b.className='sj-star-folder';
    b.dataset.cmd='folderStar';
    b.dataset.folderId=String(id);
    b.innerHTML=ic('Star',18);
    paint(b,id);
    return b;
  }
  function paint(b,id) {
    const state=has(id);
    b.title=state?'取消收藏文件夹':'收藏文件夹';
    b.setAttribute('aria-pressed',String(state));
    b.setAttribute('aria-label',b.title+' · '+projectName(id));
  }
  function toggle(id) {
    if (!valid(id)) return;
    if (has(id)) starred.delete(id);
    else starred.add(id);
    render();
    report(has(id));
  }
  function viewSaved() {
    if (quickActive || !drop.hidden || popup.hidden || !starred.size ||
        popup.querySelector('#projectForm') || !popup.querySelector('#projectChooser .finder:not([hidden])')) return;
    popup.hidden=true;
    selectP(-1);
    go(2);
  }
  function addShortcut() {
    const all=document.createElement('button');
    all.type='button';
    all.className='sj-view-folders';
    all.dataset.cmd='showStarredFolders';
    all.onclick=viewSaved;
    const dismiss=popup.querySelector('#dismiss');
    if (dismiss) dismiss.before(all);
    function updateTotal() {
      const count=snapshot().length;
      all.hidden=!count;
      all.textContent='收藏夹 '+count;
      all.title='查看所有已收藏的文件夹和资料';
    }
    updateTotal();
    return updateTotal;
  }
  function attachChooser(root,interactive) {
    const body=root.querySelector('.fbody');
    if (!body || (!interactive && !starred.size)) return;
    const updateTotal=interactive ? addShortcut() : null;
    function sync() {
      for (const row of body.querySelectorAll('.frow[data-pid]')) {
        const id=Number(row.dataset.pid);
        const select=row.querySelector('button[data-to]');
        if (!select || !valid(id) || row.querySelector('.sj-star-folder')) continue;
        placeMarker(select,id,interactive);
        if (!interactive) continue;
        const b=starButton(id);
        b.onclick=e=>{
          e.stopPropagation();
          if (!row.isConnected || popup.hidden || root.querySelector('.finder').hidden) return;
          toggle(id);
          paint(b,id);
          art.saved(select.querySelector('.sj-folder-art'),has(id),true);
          updateTotal();
        };
        row.append(b);
      }
    }
    sync();
    // The existing chooser rebuilds its rows on search, paging and pinning.
    new MutationObserver(sync).observe(body,{childList:true});
  }

  function remove(id) {
    if (!has(id) || !popup.hidden || quickActive) return;
    const position=snapshot().indexOf(id);
    toggle(id);
    msg('已取消收藏文件夹',()=>{
      if (!valid(id) || has(id)) return;
      // Restore just this entry at its old position. Keep subsequent changes.
      const current=snapshot();
      current.splice(position,0,id);
      starred.clear();
      current.forEach(other=>starred.add(other));
      report(true);
    });
  }
  function rowFor(id) {
    const cell=document.createElement('div');
    cell.className='sj-saved-folder-row';
    const open=document.createElement('button');
    open.type='button';
    open.dataset.folderOpen=String(id);
    open.dataset.cmd='openStarredFolder';
    const label=document.createElement('span');
    label.textContent=projectName(id).replaceAll(' / ',' › ');
    open.title='在闪记中打开 · '+projectName(id);
    open.setAttribute('aria-label',open.title);
    open.append(icon(id),label);
    if (window.sjFolderRefs?.[id]) {
      const link=document.createElement('small');
      link.textContent='已关联';
      open.append(link);
    }
    open.onclick=()=>{
      if (!popup.hidden || quickActive || !valid(id)) return;
      selectP(id);
      go(0);
    };
    const star=starButton(id);
    star.onclick=()=>remove(id);
    cell.append(open,star);
    return cell;
  }
  function section() {
    if (tab!==2 || origin) {
      expanded=false;
      scope=null;
      return 0;
    }
    const query=search.value.trim();
    if (scope?.project!==project || scope.query!==query) expanded=false;
    scope={project,query};
    if (!starred.size) return 0;
    const matches=query?new Set(window.sjSuggestions.projectMatches(query,false).ids):null;
    const ids=snapshot().filter(id=>(project===-1 || project===id) &&
      (!matches || matches.has(id) || projectName(id).toLowerCase().includes(query.toLowerCase())));
    if (!ids.length) return 0;
    list.querySelector('#blank')?.remove();
    const group=document.createElement('section');
    group.className='sj-saved-folders';
    group.setAttribute('aria-label','已收藏的文件夹');
    const heading=document.createElement('div');
    heading.className='head';
    heading.textContent='收藏的文件夹 · '+ids.length;
    group.append(heading);
    const rows=document.createElement('div');
    const more=document.createElement('button');
    more.type='button';
    more.className='sj-more-folders';
    function display() {
      rows.replaceChildren(...(expanded?ids:ids.slice(0,compactCount)).map(rowFor));
      more.hidden=ids.length<=compactCount;
      more.setAttribute('aria-expanded',String(expanded));
      more.textContent=expanded?'收起':'显示全部 '+ids.length+' 个';
    }
    more.onclick=()=>{expanded=!expanded;display();};
    display();
    group.append(rows,more);
    list.prepend(group);
    return ids.length;
  }
  return {has,icon,load,snapshot,placeMarker,attachChooser,section};
};
