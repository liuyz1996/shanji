"""Regression checks for the two simulated windows. No desktop automation."""
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


HERE = Path(__file__).resolve().parent
PAGE = HERE / 'index.html'
BASE = runpy.run_path(str(HERE.parent / 'folder-hover' / 'regression.py'))['Regression']
SIZES = [(1600, 1000), (1440, 900), (1280, 720), (1152, 720),
         (1024, 768), (900, 700), (768, 600), (390, 844)]


class PairedDesktop(BASE):
    def take(self, source):
        self.js(f"click('.source-row[data-source={source}] .take-source')")
        self.until("shown(field)")
        QTest.qWait(200)
        assert self.js("return ['#manager','#desk','#sourceApp','#samples'].every(shown)"), source

    def picker(self):
        self.load(PAGE)
        self.js("fill('#quick','正在核对接线图');el('#quick').focus()")
        self.take('message')
        result = self.js("""
          const pins=all('#capturePick .pinned-group .pick-row');
          const recent=all('#capturePick .recent-group .pick-row');
          const unique=new Set([...pins,...recent].map(n=>n.dataset.id)).size;
          const autoFocus=document.activeElement===el(field);
          click('#capturePick .pick-all');
          const count=all('#capturePick .pick-row').length;
          click('#capturePick .pick-all');
          fill(field,'hdsw');
          const spelling=shown('#capturePick [data-id="7"]');
          fill(field,'宏达商物');
          const fuzzy=shown('#capturePick .pick-results.fuzzy');
          key(field,'Tab');
          const proposal=el(field).value;
          key(field,'Enter');
          return [autoFocus,pins.length,recent.length,unique,count,spelling,fuzzy,proposal];
        """)
        assert result == [True, 3, 3, 6, 50, True, True, '宏达科技 / 商务'], result
        self.until("shown('#toast [data-act=view-saved]') && !shown('#drop')")
        result = self.js("""
          return [title(),el('#quick').value,shown('#sourceApp'),el('#toast').innerText.includes('商务')];
        """)
        assert result == ['门禁', '正在核对接线图', True, True], result
        saved_id = self.js("""
          const receipt=el('#toast [data-act=view-saved]');
          const id=receipt.dataset.id;
          receipt.click();
          return id;
        """)
        self.until("title()==='商务' && shown('#sourceApp')")
        assert saved_id and saved_id in self.js("return all('#library [data-record]').map(n=>n.dataset.record)")
        self.js("click('.file-tab[data-id=\"6\"]')")
        self.until("title()==='门禁' && el('#quick').value==='正在核对接线图'")
        print('3 + 3, 50, initials, fuzzy Tab, destination, draft and view saved passed', flush=True)

    def transfers(self):
        self.load(PAGE)
        before = self.js("return all('#library [data-record]').map(n=>n.dataset.record)")
        self.take('mail')
        self.js("fill(field,'宏达门禁');key(field,'Enter')")
        self.until("shown('#toast [data-act=undo]')")
        after = self.js("return all('#library [data-record]').map(n=>n.dataset.record)")
        assert set(before) < set(after) and len(after) == len(before) + 1, (before, after)
        self.js("act('undo','#toast')")
        restored = self.js("return all('#library [data-record]').map(n=>n.dataset.record)")
        assert sorted(restored) == sorted(before), restored

        self.take('shot')
        self.js("fill(field,'hdsw');act('zoom','#previewPane')")
        self.until("shown('#loupe img') && el('#loupe img').naturalWidth")
        self.js("esc()")
        self.until("!shown('#loupe') && shown(field)")
        assert self.js("return el(field).value==='hdsw' && document.activeElement===el(field)")
        self.js("esc()")
        self.until("!shown('#drop')")

        self.take('bom')
        assert self.js("return el('#drop').textContent.includes('仅关联原件')")
        self.js("fill(field,'宏达门禁');key(field,'Enter')")
        self.until("shown('#toast [data-act=undo]')")
        linked = self.js("""
          return all('#library [data-record]').filter(n=>!%s.includes(n.dataset.record))
            .map(n=>n.textContent.includes('关联原件'));
        """ % json.dumps(before))
        assert linked == [True], linked
        self.js("act('undo','#toast');act('min','.tools')")
        self.until("shown('#manager .mini-item') && shown('#sourceApp') && !shown('#edge')")
        self.js("act('min','.tools')")
        self.until("shown('#edge .etag') && !shown('#manager') && shown('#sourceApp')")
        self.js("click('#edge .etag[data-id=\"6\"]')")
        self.until("shown('#manager') && shown('#sourceApp') && title()==='门禁'")
        assert self.js("return shown('#manager .mini-item')")
        self.js("act('manager-big','.tools')")
        self.until("shown('.tile-columns') && !shown('#manager .mini-item')")
        print('Mail, undo, zoom and back, file link, mini, dock and full return passed', flush=True)

    def layout(self):
        self.load(PAGE)
        failures = []
        for width, height in SIZES:
            self.view.resize(width, height)
            QTest.qWait(220)
            for source in ('idle', 'message', 'shot', 'bom'):
                if source != 'idle':
                    self.take(source)
                measurement = self.js("""
                  const panes=['#manager','#sourceApp'];
                  const nodes=[...panes,'#samples','#quick','#library'];
                  if(shown('#drop'))nodes.push('#drop','#previewPane','#capturePick .pick-field');
                  const absent=nodes.filter(s=>!shown(s));
                  const clipped=nodes.filter(shown).filter(s=>{
                    const r=box(s);
                    return r.width<1||r.height<1||r.left < -1||r.right>innerWidth+1||
                           r.top < -1||r.bottom>box('#stage').bottom+1;
                  });
                  const a=box('#manager'),b=box('#sourceApp');
                  const gap=innerWidth>=760?a.left-b.right:a.top-b.bottom;
                  const scroll=document.documentElement.scrollWidth-innerWidth;
                  return [Math.round(gap),absent,clipped,scroll];
                """)
                gap, absent, clipped, overflow = measurement
                if gap < -1 or absent or clipped or overflow > 1:
                    failures.append((width, height, source, measurement))
                if source == 'idle':
                    print(width, height, 'gap (px)', gap, flush=True)
                else:
                    self.js("esc()")
                    self.until("!shown('#drop')")
                    QTest.qWait(80)
        assert not failures, failures
        print('8 sizes × 4 states, placement and viewport bounds passed', flush=True)


def main():
    if not PAGE.is_file():
        raise FileNotFoundError(PAGE)
    if not __debug__:
        raise RuntimeError('Run without -O to enable validation')
    with TemporaryDirectory(prefix='shanji-pair-') as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder, TEMP=folder, TMP=folder)
        app = QApplication([])
        test = PairedDesktop(folder)
        try:
            cases = {'picker': test.picker, 'transfers': test.transfers, 'layout': test.layout}
            for name in sys.argv[1:] or cases:
                cases[name]()
            assert not test.page.errors, test.page.errors
        finally:
            test.view.hide()
            test.view.deleteLater()
            QTest.qWait(150)
            app.quit()


if __name__ == '__main__':
    main()
