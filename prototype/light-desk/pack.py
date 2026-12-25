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
    once('register();paintBackdrop();renderDesk();',
         '\n;\n'.join(read(file) for file in (
             'frame.js','island.js','carry.js','routing.js','palette.js','intake.js'
         )) + '\n;\nregister();paintBackdrop();renderDesk();')
    once('wireDesktop();wireManagers();', 'wireDesktop();wireManagers();startLightDesk();')
    once("const extent=desktop?rect:boxFor($('#manager'));",
         "const extent=desktop?rect:boxFor(s.anchor.closest('.island-shelf')||$('#manager'));")
    once("e.target.closest('button,input,textarea,select'))return;",
         "(e.target.closest('button,input,textarea,select')&&!e.target.closest('#islandToggle')))return;")
    once("  view.feed=feedSnapshot();savedDemo=view;",
         "  view.intake=notice?.change;view.shelf=shelfOpen;view.held=shelfHeld;view.feed=feedSnapshot();savedDemo=view;")
    once("  if($('#library'))$('#library').scrollTop=view.scroll;",
         "  shelfOpen=!!view.shelf;shelfHeld=!!view.held;refreshIsland();if($('#library'))$('#library').scrollTop=view.scroll;")
    once("  putPreviewBack(view);\n  if(view.caret){",
         "  putPreviewBack(view);if(view.intake)showIntake(view.intake);\n  if(view.caret){")
    once('<style>', '<style>\n@layer legacy {\n')
    once('</style>', '\n}\n' + '\n'.join(read(file) for file in (
        'surface.css','frame.css','island.css','carry.css','compact.css','palette.css','clarity.css'
    )) + '\n</style>')
    if page.lower().count('</script>') != 2 or page.lower().count('</style>') != 1:
        raise ValueError('Unsafe bundle boundary')
    return page.encode('utf-8')


if __name__ == '__main__':
    output = build()
    (HERE/'index.html').write_bytes(output)
    print('Light desk', len(output), 'bytes')
