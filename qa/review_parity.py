"""Compare the five targeted prototype gaps and collect isolated UI evidence.

Run python -B -m qa.review_parity NEW_OUTPUT_DIRECTORY. Only generated data
and local project examples are used. No global mouse or keyboard hooks.
"""

from pathlib import Path
import json
import sys
import unittest

from PySide6.QtTest import QTest

from qa import desktop_parity


class Comparison(desktop_parity.PanelComparison):
    def setup_examples(self):
        self.html("click('.island-core [data-act=min]')")
        QTest.qWait(450)
        self.assertEqual(
            self.html("return document.querySelectorAll('#edge .etag').length"), 3
        )
        self.snap("edge", False, None, "#edge .edge-tags")
        self.html("""click('.etag[data-id="6"]')""")
        QTest.qWait(350)
        art = self.html("""
          return ['.is-board img','.is-diagram img'].map(sel=>{
            const source=el(sel),canvas=document.createElement('canvas');
            canvas.width=source.naturalWidth;canvas.height=source.naturalHeight;
            canvas.getContext('2d').drawImage(source,0,0);
            return canvas.toDataURL('image/png');
          })
        """)
        self.js("const assets=" + json.dumps(art) + ";" + desktop_parity.FIXTURES)
        QTest.qWait(600)

    def compare_search(self):
        self.html("click('.category [data-id=todo]');input('#find','12V')")
        self.js("go(1);click('#find');input('#search input','12V')")
        self.pair("filtered-tasks", {})
        self.assertEqual(
            self.html("return document.querySelectorAll('#library article').length"), 0
        )
        self.assertEqual(self.js("return list.querySelectorAll('article').length"), 0)
        self.html("click('.category [data-id=data]');input('#find','')")
        self.js("go(0)")
        QTest.qWait(260)

    def compare_editor(self):
        self.html("""click('#library article[data-record="2"]')""")
        self.js("""click('#list article[data-id="2"]')""")
        QTest.qWait(450)
        self.assertTrue(
            self.js(
                "return !!el('#recordFields') && !!el('#recordStar') && !!el('#epPick')"
            )
        )
        self.snap("edit-fields", False, None, "#sheet")
        self.snap("edit-fields", True, None, "#popup")
        self.html("click('#sheet [data-act=close-sheet]')")
        self.js("click('#dismiss')")
        QTest.qWait(220)

    def compare_correction(self):
        self.html("click('.source-row[data-source=message] .take-source')")
        QTest.qWait(280)
        self.html("""
          input('#capturePick input','宏达门禁');
          el('#capturePick input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
        """)
        self.js("putMany([asText('电源从24V改成12V，请按新方案重新报价。')],0,0)")
        self.assertTrue(self.flush())
        QTest.qWait(440)
        self.html("click('#toast [data-act=reroute]')")
        self.js("click('#toast .doit')")
        QTest.qWait(430)
        self.snap("correction", False, None, "#drop")
        self.snap("correction", True, None, "#popup")
        self.html(
            "document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true,cancelable:true}))"
        )
        self.js("click('#dismiss')")
        QTest.qWait(250)
        self.assertTrue(
            self.html("return !!el('#toast [data-act=undo]')?.getClientRects().length")
        )
        self.assertTrue(self.js("return !el('#toast').hidden && !!el('#toast button')"))
        self.html("click('#toast [data-act=undo]')")
        self.js("click('#toast button:not(.doit)')")
        self.assertTrue(self.flush())

    def compare_overlays(self):
        self.html("click('.island-core [data-act=manager-big]')")
        self.js("click('#sjSwitch')")
        QTest.qWait(510)
        self.html("""
          const node=el('.file-tab.chosen'),b=node.getBoundingClientRect();
          node.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse',clientX:b.x+b.width/2,clientY:b.y+b.height/2}));
        """)
        self.js("""
          el('.sj-folder[data-project="0"]').dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerType:'mouse'}));
        """)
        QTest.qWait(720)
        self.assertTrue(self.window.peek.isVisible())
        self.assertFalse(self.html("return el('#peek').hidden"))
        self.assertTrue(
            self.window.peek.grab().save(
                str(self.directory / "project-peek-desktop.png")
            )
        )
        self.assertTrue(self.html("return el('#peek').innerText.includes('7 份资料')"))
        self.assertIn("7 份资料", self.window.peek.counts.text())
        self.snap("project-peek", False, None, "#peek")
        self.window.peek.dismiss()
        self.js("click('#hide')")
        QTest.qWait(300)
        edge = self.window.dock.tab
        edge.setWindowOpacity(0)
        self.window.dock.show_tab("right")
        QTest.qWait(450)
        self.assertTrue(edge.grab().save(str(self.directory / "edge-desktop.png")))
        edge.hide()
        self.window.show()
        QTest.qWait(340)

    def collect_batch(self):
        self.js("""
          sjDesktop.importText('门禁控制板需要更改电源。');
          sjDesktop.importText('周五前寄出照明样板。');
          sjDesktop.importText('发一份新的门禁报价单。');
          el('#drop .sj-review').open=true;
          click('#drop .sj-clients');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('.sj-entry:nth-child(3) .sj-pick-entry');
        """)
        self.js("""
          window.reviewPainted=false;
          requestAnimationFrame(()=>requestAnimationFrame(()=>{window.reviewPainted=true;}));
        """)
        for _ in range(100):
            if self.js("return window.reviewPainted"):
                break
            QTest.qWait(30)
        self.assertTrue(self.js("return window.reviewPainted && quickActive"))
        QTest.qWait(850)
        self.assertEqual(self.js("return queued.length"), 2)
        self.snap("batch-check")
        self.js("""
          click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('.sj-entry:nth-child(3) .sj-pick-entry');
          const controls=drop.querySelectorAll('.sj-client');
          ['宏达科技','青禾电器','宏达科技'].forEach((name,i)=>{
            controls[i].value=name;controls[i].dispatchEvent(new Event('change'));
          });
        """)
        QTest.qWait(710)
        self.snap("batch")
        self.js("click('#drop .batch-only')")
        QTest.qWait(800)
        self.snap("batch-selected")
        self.js("""click('#drop [data-to="0"]')""")
        self.assertTrue(self.flush())
        QTest.qWait(850)
        self.snap("batch-next")
        self.assertTrue(
            self.js("""
          const b=drop.querySelector('.fbody').getBoundingClientRect();
          const rows=[...drop.querySelectorAll('.sj-pick-row [data-to][data-mode="0"]')];
          return rows.length===6 && rows.every(row=>{
            const rect=row.getBoundingClientRect();return rect.top>=b.top-1 && rect.bottom<=b.bottom+1;
          });
        """)
        )
        self.js("sjDesktop.dismissPicker()")

    def test_compare(self):
        self.setup_examples()
        self.compare_search()
        self.compare_editor()
        self.compare_correction()
        self.compare_overlays()
        self.collect_batch()


if __name__ == "__main__":
    Comparison.directory = Path(sys.argv[1]).resolve()
    Comparison.directory.mkdir(parents=True, exist_ok=False)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
