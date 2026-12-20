"""Cross-layout checks, using only simulated samples and the isolated local page."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from check import QApplication, QTest, Qt, Stage, HERE
from check_feedback import Feedback, QEvent, QPoint


class Paths(Feedback):
    def start(self,variant='A'):
        self.activate(variant)

    def type(self,s):
        QTest.keyClicks(self.stage.view.focusProxy(),s)
        QTest.qWait(120)

    def press_sample(self,selector,mods=Qt.NoModifier):
        x,y=self.js("const b=one('"+selector+"').getBoundingClientRect();return [Math.round(b.x+b.width/2),Math.round(b.y+b.height/2)]")
        self.pointer(QEvent.MouseButtonPress,QPoint(x,y),mods)
        self.pointer(QEvent.MouseButtonRelease,QPoint(x,y),mods)
        QTest.qWait(120)

    def anchored(self):
        self.start()
        self.click('#cancel')
        left,right,y=self.js("""
          const body=one('[data-sample="0"] .excerpt').firstChild;
          const start=body.textContent.indexOf('12V'),range=document.createRange();
          range.setStart(body,start);range.setEnd(body,start+3);
          const b=range.getBoundingClientRect();
          return [Math.round(b.left+1),Math.round(b.right-1),Math.round(b.top+b.height/2)];
        """)
        self.pointer(QEvent.MouseButtonPress,QPoint(left,y))
        for i in range(1,6):
            self.pointer(QEvent.MouseMove,QPoint(round(left+(right-left)*i/5),y))
        self.pointer(QEvent.MouseButtonRelease,QPoint(right,y))
        self.check("only selected voltage", """open() && quote()==='12V' && document.activeElement===query""")
        self.press_sample('.highlight',Qt.AltModifier)
        self.check("Alt click after mouse selection keeps the fragment","quote()==='12V'")
        self.js("one('[data-sample=\"3\"]').click()")
        QTest.qWait(120)
        y=self.js("return query.getBoundingClientRect().y")
        self.search('恒大门禁')
        self.check("A typing does not shift the query or cover the selected message", """
          Math.abs(query.getBoundingClientRect().y-%f)<2 &&
          one('#picker').getBoundingClientRect().right<one('[data-sample="3"]').getBoundingClientRect().left+1
        """%y)
        self.press_sample('#document .wordIcon')
        self.check("background click dismisses without saving","!open() && count(0)")

    def drafts(self):
        for variant in 'ABC':
            self.start(variant)
            self.click('#cancel')
            self.click('#scene-doc')
            self.js(r"""
              const d=one('#draft');d.value='照明方案内容很长。\n'.repeat(60);
              d.dispatchEvent(new Event('input'));d.setSelectionRange(212,219);
              d.scrollTop=388;d.dispatchEvent(new Event('scroll'));
              window.__before=[d.value,d.selectionStart,d.selectionEnd,d.scrollTop];
            """)
            self.click('#scene-chat')
            self.press_sample('[data-sample="0"]',Qt.AltModifier)
            self.check(variant+" picks a message without replacing A", "open() && quote().includes('12V')")
            self.search('宏达商务')
            self.key(Qt.Key_Return)
            self.check(variant+" restores document focus, scroll and selection", """
              (()=>{const d=one('#draft'),r=window.__before;return count(1)&&!open()&&d===document.activeElement &&
                d.value===r[0] && d.selectionStart===r[1] && d.selectionEnd===r[2] &&
                Math.abs(d.scrollTop-r[3])<2 && r[3]>250;})()
            """)
        self.start('B')
        self.type('hdsw')
        target=self.js('return label(rows()[1]).split(" · ")[0]')
        QTest.keyClick(self.stage.view.focusProxy(),Qt.Key_2,Qt.AltModifier)
        QTest.qWait(130)
        self.check("Alt plus 2 files to the second ranked customer","count(1) && !open()")
        self.click('#openRecords')
        self.check("record shows selected result path", "one('[data-record] strong').textContent==="+repr(target))
        self.click('#recordsClose')

    def groups(self):
        self.start('C')
        self.click('[data-purpose="待办"]')
        self.search('宏达商务')
        self.click('#scene-mail')
        self.click('[data-sample="4"]')
        self.click('#scene-files')
        self.js("""
          const dt=new DataTransfer(),n=one('[data-sample="8"]');
          for (const [el,type] of [[n,'dragstart'],[one('#picker'),'dragover'],[one('#picker'),'drop'],[n,'dragend']])
            el.dispatchEvent(new DragEvent(type,{dataTransfer:dt,bubbles:true,cancelable:true}));
        """)
        self.check("chat+email+internal file drop", """
          state.pending==='3' && all('.staged').length===3 &&
          one('#batch').textContent.includes('报价单.xlsx') && query.value==='宏达商务'
        """)
        self.click('[data-sample="8"]')
        self.check("duplicate sample not added twice","state.pending==='3'")
        self.click('#scene-chat')
        self.click('[data-sample="2"]')
        self.check("empty query highlights the current client", "has(picked(),'青禾电器') && !query.value")
        self.search('青禾')
        self.key(Qt.Key_Tab)
        self.click('[data-purpose="收藏"]')
        self.click('[data-sample="3"]')
        self.search('恒大门禁')
        self.check("three clients have three independent buckets", "all('[data-group]').length===3 && state.pending==='5' && count(0)")
        self.click('[data-group="青禾电器"]')
        self.check("scope and intent restored on switching back", """
          one('#scope').textContent.includes('青禾') && one('[data-purpose="收藏"]').getAttribute('aria-pressed')==='true' &&
          one('#batch').textContent.includes('照明样板')
        """)
        self.click('[data-group="宏达科技"]')
        self.check("earlier batch restored exactly", """
          query.value==='宏达商务' && all('.staged').length===3 && one('[data-purpose="待办"]').getAttribute('aria-pressed')==='true'
        """)
        self.key(Qt.Key_Return)
        self.check("only current customer is collected", "count(3) && state.pending==='2' && !open()")
        self.click('#held')
        self.check("switch to the next draft without losing the other", "open() && all('[data-group]').length===2")
        self.click('#openRecords')
        self.check("only the intended 3 items are included", """
          all('[data-record]').length===3 && all('[data-record]').every(x=>x.textContent.includes('宏达科技') && x.textContent.includes('待办')) &&
          one('#records').textContent.includes('仅关联原件')
        """)
        self.click('.checkTask')
        self.check("complete a task","!!one('[data-record].done')")
        self.click('.recordMore')
        self.click('.recordActions .danger')
        self.check("remove single card","count(2) && all('[data-record]').length===2")
        self.click('#undo')
        self.check("undo restores task state","count(3) && !!one('[data-record].done')")
        self.click('.recordMore')
        self.click('.recordActions button')
        self.search('宏达门禁')
        self.key(Qt.Key_Return)
        self.check("reassignment does not duplicate", "count(3) && visible(one('#records')) && one('[data-record] strong').textContent.includes('门禁')")
        self.click('#recordsClose')
        self.check("unfinished batch survives moving a record", "open() && state.pending==='2'")
        self.click('#openRecords')
        self.js("const f=one('#searchRecords');f.value='报价单.xlsx';f.dispatchEvent(new Event('input'))")
        self.check("filter by filename","all('[data-record]').length===1")
        self.click('#recordsClose')
        self.stage.ready(375,730)
        self.click('#moreSources')
        self.check("phone can fold without discarding","!open() && visible(one('#resumeBatch')) && state.pending==='2'")
        self.click('#resumeBatch')
        self.check("reopen phone shelf","open() && state.pending==='2'")

    def resumed_capture(self):
        self.stage.ready(1280,800)
        self.start('A')
        self.search('宏达商务')
        self.key(Qt.Key_Return)
        self.click('[data-sample="2"]')
        self.search('青禾照明')
        self.click('#openRecords')
        self.click('.recordMore')
        self.click('.recordActions button')
        self.click('#openRecords')
        self.click('#recordsClose')
        self.check('reopening records cancels move without replacing the pending item', """
          count(1) && open() && query.value==='青禾照明' && quote().includes('照明样板') &&
            !one('#picker').classList.contains('moving')
        """)
        self.key(Qt.Key_Return)
        self.click('#openRecords')
        self.check('pending capture appends, not overwrites', """
          count(2) && all('[data-record]')[0].textContent.includes('青禾') &&
          all('[data-record]')[1].textContent.includes('宏达') &&
          all('[data-record]')[1].textContent.includes('12V')
        """)
        self.click('#recordsClose')

    def cross_layout_batches(self):
        self.stage.ready(1280,800)
        self.start('C')
        self.click('[data-sample="1"]')
        self.search('宏达商务')
        self.click('#variantA')
        self.click('#scene-mail')
        self.click('#scene-chat')
        self.click('[data-sample="0"]')
        self.click('#variantC')
        self.check("reselecting a parked message never duplicates its batch", """
          state.pending==='2' && all('.staged').length===2 && query.value==='宏达商务' &&
          all('#batchTabs [data-group="宏达科技"]').length<=1 && !visible(one('#held'))
        """)
        self.key(Qt.Key_Return)
        self.click('#openRecords')
        self.check("one record per unique original", """
          count(2) && all('[data-record]').length===2 &&
          new Set(all('[data-record] .recordLine').map(n=>n.textContent)).size===2
        """)
        self.click('#recordsClose')
        self.start('C')
        self.click('[data-sample="1"]')
        self.click('#variantA')
        self.click('#scene-mail')
        self.click('[data-sample="4"]')
        self.click('#variantC')
        self.check("merging a new message into a held client yields one collection", """
          state.pending==='3' && all('.staged').length===3 && !visible(one('#held')) &&
          one('#batch').textContent.includes('下周二')
        """)

    def run(self):
        self.anchored()
        self.drafts()
        self.groups()
        self.resumed_capture()
        self.cross_layout_batches()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html',nargs='?',type=Path,default=HERE/'index.html')
    args=parser.parse_args()
    with TemporaryDirectory(prefix='Shanji-Paths-') as folder:
        os.environ.update(LOCALAPPDATA=folder,APPDATA=folder)
        app=QApplication([])
        stage=Stage(args.html,1280,800,offscreen=True)
        try:
            probe=Paths(stage,Path(folder))
            probe.run()
            stage.assert_clean()
            print(probe.passed,'path checks passed')
        finally:
            stage.close()
            app.processEvents()


if __name__=='__main__':
    main()
