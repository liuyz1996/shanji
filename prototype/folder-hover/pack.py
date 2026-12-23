"""Bundle the folder-only study without touching the original UI or its prototype."""
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'forms'


def read(name):
    return (HERE / name).read_text(encoding='utf-8')


def single(page, key, replacement):
    if page.count(key) != 1:
        raise ValueError('Unexpected base version: ' + key[:70])
    return page.replace(key, replacement)


def build():
    html = runpy.run_path(str(BASE / 'pack.py'))['build']().decode('utf-8')
    html = single(html, '<title>闪记 · 从收取到整理</title>', '<title>闪记 · 项目夹</title>')
    a = html.index('<header class="demo-bar">')
    b = html.index('<template id="fontLicense">', a)
    html = html[:a]+html[b:]
    parts = read('desk.html.in').split('<!-- DOCK -->')
    if len(parts) != 2:
        raise ValueError('Expected a stage and a task bar')
    html = single(html,'</main>', parts[0]+'\n</main>'+parts[1])
    html = single(html,"['folder','项目夹','folderOpen'],['strip','资料带','strip']",
                       "['folder','项目夹','folderOpen']")
    html = single(html,'state.width=Math.max(816,','state.width=Math.max(784,')
    html = single(html,'register();paintBackdrop();renderDesk();',
        '\n;\n'.join(read(n) for n in ('shell.js','preview.js','motion.js','hover.js','play.js'))+
        '\n;\nregister();paintBackdrop();renderDesk();')
    html = single(html,'window.installFormFeedback({readView,restoreView,source:originalPage});',
        'window.installFormFeedback({readView:withPeek,restoreView:restorePeek,source:originalPage});\nstartStudy();')
    html = single(html,"'shanji.forms.review.1:'","'shanji.folders.review.1:'")
    html = single(html,'用底部输入框记一句，或从上方选择收取场景','在下方记一句，或者收下桌面的消息和图片')
    # The study owns the viewport. Client coordinates stay relative to #stage.
    css = '\n'.join(read(n) for n in ('folder.css','preview.css','motion.css','small.css'))
    html = single(html,'</style>','\n'+css+'\n</style>')
    if html.lower().count('</script>') != 2:
        raise ValueError('Unexpected script boundary')
    return html.encode('utf-8')


if __name__ == '__main__':
    page = build()
    (HERE/'index.html').write_bytes(page)
    print('Folder preview',len(page),'bytes')
