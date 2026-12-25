"""Build the lightweight, offline three-surface design. Previous prototypes stay intact."""
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / 'desktop-pair'


def read(name):
    return (HERE / name).read_text(encoding='utf-8')


def build():
    page = runpy.run_path(str(PREVIOUS / 'pack.py'))['build']().decode('utf-8')

    def once(pattern, replacement):
        nonlocal page
        if page.count(pattern) != 1:
            raise ValueError('Previous template changed at ' + pattern[:70])
        page = page.replace(pattern, replacement)

    def block(start, until, value):
        nonlocal page
        a = page.index(start)
        b = page.index(until, a + len(start))
        page = page[:a] + value + '\n' + page[b:]

    once('<title>闪记 · 模拟桌面</title>', '<title>闪记 · 轻量桌面</title>')
    once("'shanji.paired.review.1:'", "'shanji.light.review.1:'")
    # Reuse the controller for draft restoration, sorting, media and keyboard
    # behavior. Replace the complete frame markup and all visible list items.
    block('function renderWorkspace(){', "  $('#quick').addEventListener('input'",
          'function renderWorkspace(){\n  renderFrame();')
    block('function paintBackdrop(){', '// Embed assets once.', read('backdrop.js'))
    block('// The tour uses the same hit targets', 'function pinnedPreview(){', read('tour.js'))
    # Keep this edition's destination safety rules out of the archived pages.
    once('const data = ProjectSearch.search(projects,query,null,[...pins,...recent]);',
         'const data = routeSearch(projects,query,[...pins,...recent]);')
    once('      highlight(filtered && rows.length ? 0 : -1, false);',
         '''      const items=rows.map(row=>row.p);
      const start=routeIndex(query,items,fuzzy);
      highlight(start, false);
      markChoice(root,items,query,fuzzy,start);''')
    once("node('span','pick-path',shortPath(p))","node('span','pick-path',shortRoute(p))")
    once("      if (e.key==='Tab' && (e.shiftKey",
         """      if (e.key==='Tab' && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey &&
          swap==null && input.value.trim() && cursor<0 && rows.length===1) highlight(0,true);
      if (e.key==='Tab' && (e.shiftKey""")
    once('function highlight(index, scroll) {',
         'function highlight(index, scroll) { clearRouteCaption(root);')
    once('else if (rows.length) onChoose(rows[Math.max(0,cursor)].p.id,mode);',
         'else if (rows[cursor]) onChoose(rows[cursor].p.id,mode); else needDestination(root,input.value);')
    block("      const path=$('#folderQuery')?.value.trim()||'';", "      focus='#dir-name';",
          "      body=folderForm();")
    block("    const name=$('#dir-name').value.trim(),parent=getP(", "  if(id==='scratchForm'){",
          '    saveFolderForm();return;\n  }')
    once('const r=state.rows.find(row=>row.feedKey===key);',
         'const r=state.rows.find(row=>row.feedKey===key&&!row.excerpt);')
    once('const saved=state.rows.find(v=>v.feedKey===key);',
         'const saved=state.rows.find(v=>v.feedKey===key&&!v.excerpt);')
    once("  return v;\n}\nfunction batchValues()",
         "  if(v.type==='text'&&v.name!==sample.name)v.excerpt=true;\n  return v;\n}\nfunction batchValues()")
    once("state.projects.map(p=>option(p.id,p.id,p.label,state.active)).join('')", "taskDestinations()")
    block('  const kind=modeName[how]', 'finishCollect=function(', '  showIntake({rows,how});\n}')
    once("  const displayed=listFor();", "  stage.dataset.part=state.section;\n  const displayed=listFor();")
    # Keep the value copied at that instant, even if its record changes later.
    once("state.clip='local';state.copied=v;", "state.clip='local';state.copied={...v};")
    # Isolated template adapters do not change the earlier studies.
    for module in ('batch', 'editor'):
        adapter = HERE / (module + '_build.py')
        runpy.run_path(str(adapter))['install'](once, block)
    # Return to the control the user was actually using, including searches.
    once("!['draft','quick'].includes(f.id)", "!['draft','quick','find'].includes(f.id)")
    once("const focus=deskFocus?.field==='quick'&&deskFocus.context==='folder'?",
         "const focus=['quick','find'].includes(deskFocus?.field)&&deskFocus.context==='folder'?")
    once("    const input=$('#quick');\n    input.focus({preventScroll:true});input.setSelectionRange(focus.start,focus.end);",
         "    const input=$('#'+focus.field);\n    input.focus({preventScroll:true});input.setSelectionRange(focus.start,focus.end);")
    once("    if(!userPlaced)state.dock='right';", "    state.dock=nearestEdge();")
    once("  const list=boxFor($('#samples'));\n  const node=$$('.source-row').find(n=>{",
         """  const selection=islandSelection();
  if(selection){
    originHint={...centerAt(selection.node),time:performance.now()};
    fromSource(selection.key,selection.node);return;
  }
  const list=boxFor($('#samples'));
  const node=$$('.source-row').find(n=>{""")
    # The management surface is already a folder tree and a list. Remove
    # the older prototype's dedicated drop screen, including its event code.
    block('#transferTargets{position:absolute;', '#stage .just-in{', '')
    block('@media(max-height:655px){\n #transferTargets', '@media(max-width:1380px){', '')
    block(' #stage #transferTargets{', ' #scenes button span{', '')
    block('#stage.compact-manager #transferTargets{', '@media(max-width:1150px){.taskbar', '')
    once(' #stage.compact-manager #manager .dest-zone{min-height:24px}', '')
    block('function startTransfer(values){', 'function clearTransfer(){', read('carry.js'))
    block('function dropHere(){\n  const current=carrying;\n  clearTransfer();if',
          'function wireDesktop(){', '')
    block('  document.addEventListener(\'dragstart\',e=>{\n    if(reviewing())return;',
          '// Only known demo terms', """  // Real desktop files and clipboard data are out of scope.
  document.addEventListener('dragover',e=>e.preventDefault());
  document.addEventListener('drop',e=>e.preventDefault());
}""")
    block('    <div class="src-grip" title="拖到指定项目">', '    <div class="src-main">',
          '    <div class="src-grip">${sampleArt(v)}</div>')
    block('    `<span class="feed-guide">${icon(\'move\',15)}', 'function feedSnapshot(){',
          '''    `<span class="feed-guide"><strong>${shownKey()} + 右键</strong> 收取文件或选中文字</span>`;
}''')
    block('helpHTML=()=>`<div class="help-content">\n  <h3>三个界面',
          '// Three presentations share', '')
    once('    const node=forRow(e);\n    if(!node||e.button!==0)return;', """    const item=e.target.closest('.light-library .reading-row .record-art,.light-library .record-name b');
    if(item&&e.button===0&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){
      const node=item.closest('.reading-row');
      if(!node||e.pointerType==='touch'&&!item.matches('.record-art'))return;
      const record=getItem(node.dataset.record);
      if(record)pendingDrag={node,id:e.pointerId,start:viewPoint(e),record};
      return;
    }
    const node=forRow(e);
    if(!node||e.button!==0)return;""")
    block("      if(choosing&&!selectedSources.has(p.key))", "      if(!values[0])",
          """      const values=p.record?[p.record]:
        choosing&&selectedSources.has(p.key)?batchValues():[pickedValue(p.key,p.node)];""")
    once("  $('#transferTargets')?.remove();ghost.hidden=true;", "  ghost.hidden=true;")
    once('      startTransfer(values);', '      startTransfer(values,p.record);')
    once("if(e.target.closest?.('#samples'))", "if(e.target.closest?.('#samples,#library .reading-row'))")
    # Keep earlier studies untouched. Only a modified secondary click can
    # use the input shortcut. Selection and drag begin with the primary one.
    block('  const take=trigger.pointer(e.button,', '  if(e.button!==0||modal||',
          '  if(receivePointer(e))return;')
    once('    fromSource(key,row);', """    if(!plus&&!e.target.closest('.retake-source')){
      selectSourceRow(row);return;
    }
    fromSource(key,row);""")
    page = page.replace('悬浮管理窗', '悬浮窗口')
    once("if(e.button!==0||!e.target.closest('[data-source]'))return;",
         "if(e.button!==2||!e.target.closest('[data-source]'))return;")
    once("    else if(isPane())navigate('desk');", "    else if(isPane()&&!state.compact)navigate('desk');")
    once("if(e.target.id==='new-key')managerControls();", """if(e.target.id==='new-key'){managerControls();syncFeed()}""")
    page = page.replace('左击', '右击').replace(' + 左键', ' + 右键')
    once('register();paintBackdrop();renderDesk();',
         '\n;\n'.join(read(file) for file in (
             'frame.js','island.js','shortcut.js','routing.js','palette.js','intake.js',
             'batch.js','editor.js','comfort.js'
         )) + '\n;\nregister();paintBackdrop();renderDesk();')
    once("if(modal?.type==='menu'&&e.key===state.key)", "if(modal?.type==='preferences'&&e.key===state.key)")
    once("!modal||['menu','detail','new-task','scratch'].includes(modal.type)",
         "!modal||['menu','preferences','detail','new-task','scratch'].includes(modal.type)")
    once("if(reviewing()||capture||(modal&&!['menu','detail','new-task','scratch'].includes(modal.type)))",
         "if(reviewing()||capture||(modal&&!['menu','preferences','detail','new-task','scratch'].includes(modal.type)))")
    once('wireDesktop();wireManagers();', 'wireDesktop();wireManagers();startLightDesk();hookCaptureGesture();initComfort();')
    once("const extent=desktop?rect:boxFor($('#manager'));",
         "const extent=previewExtent(s,rect,desktop);")
    once("  const height=peek.offsetHeight;\n  x=clamp(Math.round(x),margin,w-width-margin);", """  ({x,y,place,width}=avoidWorkArea(s,{x,y,width,place},rect));
  const height=peek.offsetHeight;
  x=clamp(Math.round(x),margin,w-width-margin);""")
    block("    case 'exit':", "    default:closeSheet();", """    case 'preferences':title='偏好设置';body=preferencesPage();break;
    case 'exit':title='退出闪记？';body=exitPrompt();break;""")
    once("case 'menu':title='更多设置';body=settingsHTML();", "case 'menu':title='更多操作';body=actionMenu();")
    once("'menu','help','logs','scratch','switch'", "'menu','preferences','help','logs','scratch','switch'")
    once("    const {w,h}=dragging.resize;", """    if(state.compact){userPlaced=true;resizeFloating(dragging,dx,dy);return}
    const {w,h}=dragging.resize;""")
    once("  view.feed=feedSnapshot();savedDemo=view;",
         "  view.intake=notice?.change;view.feed=feedSnapshot();savedDemo=view;")
    once("  putPreviewBack(view);\n  if(view.caret){",
         "  putPreviewBack(view);if(view.intake)showIntake(view.intake);\n  if(view.caret){")
    once('<style>', '<style>\n@layer legacy {\n')
    once('</style>', '\n}\n' + '\n'.join(read(file) for file in (
        'surface.css','frame.css','carry.css','compact.css','palette.css','clarity.css',
        'batch.css','editor.css','comfort.css','preferences.css','island.css'
    )) + '\n</style>')
    if page.lower().count('</script>') != 2 or page.lower().count('</style>') != 1:
        raise ValueError('Unsafe bundle boundary')
    return page.encode('utf-8')


if __name__ == '__main__':
    output = build()
    (HERE/'index.html').write_bytes(output)
    print('Light desk', len(output), 'bytes')
