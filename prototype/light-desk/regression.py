"""Offline checks for the full manager, persistent floating window and inline capture.

Usage: python -B prototype/light-desk/regression.py [capture|island|layout]
Only the bundled page and its in-memory examples are exercised.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import runpy
import sys

from PySide6.QtCore import QUrl
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
PAGE = HERE / 'index.html'
BASE = runpy.run_path(str(HERE.parent / 'folder-hover' / 'regression.py'))['Regression']
SIZES = ((1920, 1080), (1440, 900), (1280, 720), (1024, 768), (900, 700),
         (768, 600), (390, 844), (320, 600))
VISIBLE = """
const seen=s=>{
    const node=el(s);
    if(!node || !visible(node))return false;
    const rect=node.getBoundingClientRect();
    if(rect.width<=0||rect.height<=0)return false;
    for(let p=node;p;p=p.parentElement){
        const css=getComputedStyle(p);
        if(css.visibility!=='visible'||+css.opacity===0)return false;
    }
    return true;
};
"""


class LightDesktop(BASE):
    def start_floating(self, path=PAGE):
        # The inherited loader assumes a full manager and both thumbnails.
        # Check compact startup independently before opening the large window.
        self.view.resize(1440, 900)
        ready = QSignalSpy(self.view.loadFinished)
        self.view.load(QUrl.fromLocalFile(str(path.resolve())))
        assert ready.wait(30000) and ready.at(0)[0], path
        self.until("shown('#manager.light-island') && shown('#sourceApp') && shown('#samples')")
        QTest.qWait(350)
        self.floating_size()

    def expand(self):
        self.js("click('.island-core [data-act=manager-big]')")
        self.until("shown('#manager.light-library') && !shown('#islandToggle') && shown('#quick')")
        QTest.qWait(230)

    def fresh(self, path=PAGE):
        self.start_floating(path)
        self.expand()
        self.until("el('.is-board img')?.naturalWidth && el('.is-diagram img')?.naturalWidth")

    def records(self):
        return self.js("return all('#library [data-record]').map(n=>n.dataset.record)")

    def take(self, key):
        self.js(f"click('.source-row[data-source={key}] .take-source')")
        self.until("shown(field) && document.activeElement===el(field)")
        QTest.qWait(200)
        assert self.js(VISIBLE + """
          return ['#manager','#sourceApp','#drop','#previewPane',field].every(seen);
        """), key

    def capture(self):
        self.fresh()
        before = self.records()
        self.js("fill('#quick','原项目的未完成草稿');el('#quick').focus()")
        self.take('message')
        checks = self.js(VISIBLE + """
          const pins=all('#capturePick .pinned-group .pick-row');
          const recent=all('#capturePick .recent-group .pick-row');
          const distinct=new Set([...pins,...recent].map(r=>r.dataset.id)).size;
          const sample=el('#previewPane').textContent.includes('12V');
          fill(field,'hdsw');
          const short=seen('#capturePick .pick-row[data-id="7"]');
          fill(field,'宏达商物');
          const near=seen('#capturePick .pick-row[data-id="7"]');
          key(field,'Tab');
          const accepted=el(field).value.includes('商务');
          key(field,'Enter');
          return [pins.length,recent.length,distinct,sample,short,near,accepted];
        """)
        assert checks == [3, 3, 6, True, True, True, True], checks
        self.until("shown('#toast [data-act=view-saved]') && !shown('#drop')")
        assert self.records() == before, 'Saving to another project changed the open project'
        saved = self.js("""
          const b=el('#toast [data-act=view-saved]');
          const proof=[b.dataset.id,el('#toast').innerText,el('#quick').value];
          b.click();return proof;
        """)
        assert '商务' in saved[1] and saved[2] == '原项目的未完成草稿', saved
        assert saved[0] in self.records(), saved
        self.js("""click('#manager .file-tab[data-id="6"]')""")
        self.until("el('#quick')?.value==='原项目的未完成草稿'")
        assert self.records() == before
        self.take('mail')
        self.js("fill(field,'宏达门禁');key(field,'Enter')")
        self.until("shown('#toast [data-act=undo]')")
        after = self.records()
        assert set(before) < set(after) and len(after) == len(before) + 1, after
        self.js("act('undo','#toast')")
        assert self.records() == before
        self.take('shot')
        self.js("fill(field,'hdsw');act('zoom','#previewPane')")
        self.until("shown('#loupe img') && el('#loupe img').naturalWidth")
        self.js("esc()")
        self.until("!shown('#loupe') && shown(field)")
        assert self.js("return el(field).value==='hdsw' && document.activeElement===el(field)")
        self.js("esc()")
        self.until("!shown('#drop')")
        self.take('bom')
        assert self.js("return shown('#folderQuery') && el('#drop').textContent.includes('仅关联原件')")
        self.js("esc()")
        self.until("!shown('#drop')")
        assert before == self.records()
        print('Capture, 3+3, spelling, fuzzy Tab, project, draft, undo, zoom, link and cancel OK', flush=True)

    def floating_size(self):
        """The manager must be useful without hovering over it or toggling a shelf."""
        w, h, vw, vh, missing = self.js(VISIBLE + """
          const r=box('#manager');
          const required=['#manager.light-island','.island-core','#islandToggle',
              '.island-core [data-act=manager-big]','.orb-receive','.island-shelf',
              '#manager #library','#manager .reading-row','#manager #quick',
              ...['data','todo','star','history'].map(id=>'.category [data-id="'+id+'"]')];
          return [Math.round(r.width),Math.round(r.height),innerWidth,innerHeight,
              required.filter(s=>!seen(s))];
        """)
        assert not missing, (vw, vh, missing)
        assert 0 < w <= vw + 1 and h <= vh + 1, (w, h, vw, vh)
        if vw >= 1440 and vh >= 900:
            assert h >= 420, (w, h, vw, vh)
        if vw == 390 and vh == 844:
            assert h >= 280, (w, h, vw, vh)
        assert self.js("return box('#library').height >= box('#manager .reading-row').height"), (w, h)
        return w, h

    def shrink(self):
        self.js("act('min','#manager .window-bar')")
        self.until("shown('#manager.light-island .island-shelf')")
        QTest.qWait(300)
        return self.floating_size()

    def island(self):
        self.start_floating()
        initial = self.records()
        size = self.floating_size()
        # Dispatch only inside the test page. Never move the system pointer.
        self.js("""
          const manager=el('#manager'),source=el('#sourceApp');
          const point=(node,event)=>{
            const r=node.getBoundingClientRect();
            node.dispatchEvent(new PointerEvent(event,{pointerType:'mouse',bubbles:event==='pointermove',
                clientX:r.x+r.width/2,clientY:r.y+12,buttons:0}));
          };
          point(manager,'pointerenter');point(manager,'pointermove');
          point(manager,'pointerleave');point(source,'pointermove');
        """)
        QTest.qWait(550)
        assert self.floating_size() == size
        self.js("esc()")
        QTest.qWait(400)
        assert self.floating_size() == size
        assert self.records() == initial
        self.js("click('.orb-receive')")
        self.until("shown('#drop') && shown(field)")
        self.js("esc()")
        self.until("!shown('#drop')")
        assert self.floating_size() == size
        self.js("fill('#quick','门禁未完成草稿')")
        self.js("click('#islandToggle')")
        self.until("shown('#projectPicker input')")
        self.js("fill('#projectPicker input','青禾智能照明')")
        self.until("""shown('#projectPicker [data-id="1"] .pick-name')""")
        self.js("""click('#projectPicker [data-id="1"] .pick-name')""")
        self.until("!shown('#projectPicker input') && shown('#manager .reading-row')")
        other = self.records()
        assert other and other != initial and self.js("return el('#quick').value===''")
        self.js("fill('#quick','照明设计草稿')")
        self.expand()
        assert self.js("""return shown('.file-tab.chosen[data-id="1"]') && el('#quick').value==='照明设计草稿'""")
        assert self.records() == other
        assert self.js("return box('#manager').width") > size[0]
        self.js("""click('.file-tab[data-id="6"]')""")
        self.until("el('#quick')?.value==='门禁未完成草稿'")
        self.js("fill('#quick','切换前的草稿')")
        assert self.shrink() == size
        assert self.js("return el('#quick').value") == '切换前的草稿'
        assert self.records() == initial
        self.js("nav('todo')")
        self.until("shown('.task-line')")
        tasks = self.records()
        self.expand()
        assert self.records() == tasks and tasks != initial
        self.js("nav('data')")
        assert self.records() == initial
        assert self.js("return el('#quick').value") == '切换前的草稿'
        print('Floating window', size, 'pointer leave, Esc, receive, project, tasks and drafts OK', flush=True)

    def bounds(self, width, height, mode):
        report = self.js(VISIBLE + """
          const a=box('#manager'),b=box('#sourceApp');
          const gap=innerWidth>=760?a.left-b.right:Math.max(a.top-b.bottom,b.top-a.bottom);
          const checks=['#manager','#sourceApp','#library','#quick'];
          if(seen('#drop'))checks.push('#drop','#previewPane',field);
          if(shown('#islandToggle'))checks.push('.island-core','#islandToggle','.island-shelf',
              '.orb-receive','.island-core [data-act=manager-big]');
          const failures=checks.filter(s=>{
            if(!seen(s))return true;
            const r=box(s);
            return r.x < -1 || r.y < -1 || r.right > innerWidth+1 || r.bottom > box('#stage').bottom+1;
          });
          if(seen('#draftPage')){
            const d=box('#draftPage');
            if(Math.min(a.right,d.right)-Math.max(a.left,d.left)>1 &&
               Math.min(a.bottom,d.bottom)-Math.max(a.top,d.top)>1)failures.push('document overlap');
          }
          return [Math.round(gap),failures,document.documentElement.scrollWidth-innerWidth];
        """)
        gap, failures, scroll = report
        assert not failures and scroll <= 1, (width, height, mode, report)
        assert gap >= -1, (width, height, mode, report)
        return gap

    def layout(self):
        self.fresh()
        for w, h in SIZES:
            self.view.resize(w, h)
            QTest.qWait(300)
            gap = self.bounds(w, h, 'full')
            for source in ('message', 'shot', 'bom'):
                self.take(source)
                self.bounds(w, h, source)
                self.js("esc()")
                self.until("!shown('#drop')")
            size = self.shrink()
            floating_gap = self.bounds(w, h, 'floating')
            self.expand()
            print(f'{w}x{h} manager gap {gap}px, floating {size} gap {floating_gap}px, '
                  'all three palettes in bounds', flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Run without -O to enable assertions')
    if not PAGE.is_file():
        raise FileNotFoundError(PAGE)
    with TemporaryDirectory(prefix='Shanji-LightCheck-') as folder:
        os.environ.update(APPDATA=folder, LOCALAPPDATA=folder, TEMP=folder, TMP=folder)
        app = QApplication([])
        test = LightDesktop(folder)
        try:
            cases = {'capture': test.capture, 'island': test.island, 'layout': test.layout}
            for name in sys.argv[1:] or cases:
                cases[name]()
            assert not test.page.errors, test.page.errors
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(160)
            app.quit()


if __name__ == '__main__':
    main()
