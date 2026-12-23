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
    once('register();paintBackdrop();renderDesk();',
         '\n;\n'.join(read(file) for file in (
             'frame.js','island.js','carry.js','palette.js'
         )) + '\n;\nregister();paintBackdrop();renderDesk();')
    once('wireDesktop();wireManagers();', 'wireDesktop();wireManagers();startLightDesk();')
    once("const extent=desktop?rect:boxFor($('#manager'));",
         "const extent=desktop?rect:boxFor(s.anchor.closest('.island-shelf')||$('#manager'));")
    once("e.target.closest('button,input,textarea,select'))return;",
         "(e.target.closest('button,input,textarea,select')&&!e.target.closest('#islandToggle')))return;")
    once("  view.feed=feedSnapshot();savedDemo=view;",
         "  view.shelf=shelfOpen;view.held=shelfHeld;view.feed=feedSnapshot();savedDemo=view;")
    once("  if($('#library'))$('#library').scrollTop=view.scroll;",
         "  shelfOpen=!!view.shelf;shelfHeld=!!view.held;refreshIsland();if($('#library'))$('#library').scrollTop=view.scroll;")
    once('<style>', '<style>\n@layer legacy {\n')
    once('</style>', '\n}\n' + '\n'.join(read(file) for file in (
        'surface.css','frame.css','island.css','carry.css','compact.css','palette.css'
    )) + '\n</style>')
    if page.lower().count('</script>') != 2 or page.lower().count('</style>') != 1:
        raise ValueError('Unsafe bundle boundary')
    return page.encode('utf-8')


if __name__ == '__main__':
    output = build()
    (HERE/'index.html').write_bytes(output)
    print('Light desk', len(output), 'bytes')
