"""Produce a portable two-window desktop study, keeping the folder study intact."""
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'folder-hover'


def read(file):
    return (HERE / file).read_text(encoding='utf-8')


def build():
    page = runpy.run_path(str(BASE / 'pack.py'))['build']().decode('utf-8')

    def replace(old, new):
        nonlocal page
        if page.count(old) != 1:
            raise ValueError('Upstream structure changed: ' + old[:60])
        page = page.replace(old, new)

    replace('<title>闪记 · 项目夹</title>', '<title>闪记 · 模拟桌面</title>')
    replace("'shanji.folders.review.1:'", "'shanji.paired.review.1:'")
    replace('state.width=Math.max(784,', 'state.width=Math.max(minFolderWidth(),')
    # Old shortcuts duplicated items in the source window. Keep the live
    # document, project picker, annotations, animation and simulated clipboard.
    start = page.index("  $('#desktopSamples').innerHTML=")
    end = page.index('  updateClock();', start)
    page = page[:start] + page[end:]
    replace('  <div id="desktopSamples" aria-label="模拟桌面图标"></div>',
            '  <div id="carryLabel" aria-hidden="true" hidden></div>')
    page = page.replace('播放分离悬浮演示','观看同屏收取演示').replace('>看动效</span>','>看演示</span>')
    # Include the folder preview engine but use this desk's own tour.
    start = page.index('const duration=19900;')
    end = page.index('function pinnedPreview(){', start)
    page = page[:start] + read('tour.js') + '\n\n' + page[end:]
    replace('  savedDemo=view;route=null;trigger.reset();',
            '  view.feed=feedSnapshot();savedDemo=view;route=null;trigger.reset();')
    replace('  savedDemo=null;route=null;playing=false;paintScene();',
            '  resetTour();savedDemo=null;route=null;playing=false;paintScene();restoreFeed(view.feed);')
    replace('  state=initial();\n  stage.classList.add(\'tour\');',
            "  state=initial();initTour();\n  stage.classList.add('tour');")
    replace('  const view=readView();', '  const view=readView();readFeedView(view);')
    replace('  await restoreView(view);', '  restoreManagerMode(view);await restoreView(view);restoreFeedView(view);')
    js = '\n;\n'.join(read(name) for name in ('feed.js', 'desktop.js', 'manager.js', 'transfer.js'))
    css = '\n'.join(read(name) for name in ('desktop.css','transfer.css','compact.css','manager.css'))
    replace('</style>', '\n' + css + '\n</style>')
    replace('register();paintBackdrop();renderDesk();',
            js + '\n;\nregister();paintBackdrop();renderDesk();')
    replace('initShell();hookPreview();decorate();','initShell();hookPreview();decorate();wireDesktop();wireManagers();')
    if page.lower().count('</script>') != 2 or page.lower().count('</style>') != 1:
        raise ValueError('Unexpected script or style boundary')
    return page.encode('utf-8')


if __name__ == '__main__':
    output = build()
    (HERE / 'index.html').write_bytes(output)
    print('Paired desktop', len(output), 'bytes')
