"""Offline checks for the full manager, resting island and inline capture.

Usage: python -B prototype/light-desk/regression.py [capture|island|layout]
Only the bundled page and its in-memory examples are exercised.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import runpy
import sys

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
PAGE = HERE / 'index.html'
BASE = runpy.run_path(str(HERE.parent / 'folder-hover' / 'regression.py'))['Regression']
SIZES = ((1440, 900), (1280, 720), (1024, 768), (900, 700), (390, 844))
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
    def fresh(self):
        self.view.resize(1440, 900)
        self.load(PAGE)
        self.until("shown('#islandToggle') && shown('#sourceApp')")
        self.js("click('.island-core [data-act=manager-big]')")
        self.until("shown('#manager.light-library') && shown('#quick')")
        QTest.qWait(230)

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

    def shrink(self):
        self.js("act('min','#manager .tools')")
        self.until("shown('#stage.compact-manager #islandToggle')")
        QTest.qWait(420)
        values = self.js(VISIBLE + """
          const r=box('#manager');
          return [Math.round(r.width),Math.round(r.height),seen('#islandToggle'),seen('.island-shelf')];
        """)
        w, h, live, shelf = values
        assert live and not shelf and 0 < w < 330 and 0 < h < 80, values
        return w, h

    def island(self):
        self.fresh()
        self.js("fill('#quick','切换前的草稿')")
        initial = self.records()
        size = self.shrink()
        self.js("click('#islandToggle')")
        self.until("shown('.island-shelf') && shown('#library [data-record]')")
        QTest.qWait(320)
        assert self.js(VISIBLE + "return seen('.island-shelf') && seen('#library [data-record]')")
        assert set(self.records()) & set(initial), 'Island shows no records from the full manager'
        self.js("act('manager-big','#manager')")
        self.until("!shown('#islandToggle') && shown('#quick')")
        assert self.records() == initial
        assert self.js("return el('#quick').value") == '切换前的草稿'
        print('Resting island', size, 'expanded shelf and shared draft OK', flush=True)

    def bounds(self, width, height, mode):
        report = self.js(VISIBLE + """
          const a=box('#manager'),b=box('#sourceApp');
          const gap=innerWidth>=760?a.left-b.right:Math.max(a.top-b.bottom,b.top-a.bottom);
          const checks=['#manager','#sourceApp'];
          if(seen('#drop'))checks.push('#drop','#previewPane',field);
          if(shown('#islandToggle'))checks.push('#islandToggle');
          else checks.push('#library','#quick');
          const failures=checks.filter(s=>{
            if(!seen(s))return true;
            const r=box(s);
            return r.x < -1 || r.y < -1 || r.right > innerWidth+1 || r.bottom > box('#stage').bottom+1;
          });
          return [Math.round(gap),failures,document.documentElement.scrollWidth-innerWidth];
        """)
        gap, failures, scroll = report
        assert not failures and scroll <= 1, (width, height, mode, report)
        if mode != 'island':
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
            self.bounds(w, h, 'island')
            self.js("act('manager-big','#manager')")
            self.until("!shown('#islandToggle') && shown('#quick')")
            print(f'{w}x{h} full gap {gap}px, island {size}, all three palettes in bounds', flush=True)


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
