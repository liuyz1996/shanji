"""Render the same four synthetic workflows against a trusted old or current tree.

Use a new output directory. Only Qt's own isolated widget is captured. Run with
python -B -m qa.repair_scenes OUTPUT from the matching source tree.
"""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPoint, QRect
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji import __version__
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace


class RepairScenes(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects=['宏达科技 / 门禁','青禾电器 / 智能照明','恒大电子 / 门锁主板'];
          usedIds=[];pinnedIds=[0,1,2];syncKeys();selectP(0);go(0);
        """)

    def capture(self, name):
        self.assertTrue(self.flush())
        self.js("""
          el('#toast').hidden=true;
          window.qaPainted=false;
          document.fonts.ready.then(()=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
            window.qaPainted=true;
          })));
        """)
        for _ in range(120):
            QTest.qWait(30)
            if self.js("return window.qaPainted"):
                break
        self.assertTrue(self.js("return window.qaPainted"))
        QTest.qWait(800)
        x, y, w, h = self.js("""
          const r=el('#shelf').getBoundingClientRect();
          return [r.x,r.y,r.width,r.height].map(Math.round);
        """)
        start = self.window.view.mapTo(self.window, QPoint(x, y))
        frame = self.window.grab(QRect(start.x(), start.y(), w, h))
        self.assertFalse(frame.isNull())
        self.assertGreater(
            frame.toImage().pixelColor(frame.width() - 40, 50).alpha(), 0
        )
        self.assertTrue(frame.save(str(self.output / (name + ".png"))))
        print(name, w, h, flush=True)

    def reopen(self):
        self.assertTrue(self.flush())
        other = Workspace(self.store.folder)
        try:
            self.assertEqual(
                other.db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
            return other.data
        finally:
            other.close()

    def test_exact_code(self):
        self.js("""
          projects=['HD-01','HD01','在写的方案'];syncKeys();selectP(2);
          q.value='审批 12V 电源变更';el('#quick').requestSubmit();
          click('#list [data-act=options]');click('#popup [data-option=project]');
          input('#projectChooser input','HD01');
        """)
        self.capture("exact")
        self.js("""
          el('#projectChooser input').dispatchEvent(new KeyboardEvent('keydown',
            {key:'Enter',code:'Enter',bubbles:true,cancelable:true}));
        """)
        data = self.reopen()
        actual = data["projects"][data["items"][0]["p"]]
        self.evidence["movedTo"] = actual
        self.assertEqual(actual, "HD-01" if self.baseline else "HD01")

    def test_identical_tasks(self):
        self.js("""
          for(const p of [0,1]){
            selectP(p);go(1);q.value='确认样机电源电压';el('#quick').requestSubmit();
          }
          selectP(-1);go(1);el('#toast').hidden=true;
        """)
        self.capture("tasks")
        self.assertEqual({v["p"] for v in self.reopen()["items"]}, {0, 1})
        lines = self.js(
            "return [...list.querySelectorAll('article')].map(v=>v.innerText)"
        )
        self.assertEqual(len(lines), 2)
        visible = all(any(name in line for line in lines) for name in ("宏达", "青禾"))
        self.evidence["bothCustomersShown"] = visible
        self.assertEqual(visible, not self.baseline)

    def test_duplicate_files(self):
        with TemporaryDirectory() as folder:
            offers = []
            for name in ("宏达", "青禾"):
                path = Path(folder, name, "报价单.pdf")
                path.parent.mkdir()
                path.write_bytes(b"%PDF-synthetic")
                offers.append(self.store.references.offer(LocalFile.inspect(path)))
            self.js("sjDesktop.importFiles({files:" + json.dumps(offers) + "})")
            for _ in range(160):
                if self.js("return !!el('#switchFolders')"):
                    break
                QTest.qWait(15)
            self.js("click('#switchFolders');el('.sj-review').open=true")
            self.capture("files")
            rows = self.js(
                "return [...drop.querySelectorAll('.sj-label')].map(v=>v.textContent)"
            )
            self.assertEqual(len(rows), 2)
            self.assertNotIn(folder, "".join(rows))
            self.evidence["visibleLabels"] = rows
            self.assertEqual(len(set(rows)), 1 if self.baseline else 2)
            self.js("click('#drop .cancel')")

    def test_url_edit(self):
        self.js("""
          q.value='https://example.invalid/a';el('#quick').requestSubmit();
          click('#list article .bodytext');input('#edit','请更新样机电源参数');click('#update');
          el('#toast').hidden=true;
        """)
        self.capture("text")
        shown = self.js("return list.innerText.includes('undefined')")
        self.evidence["undefinedTitle"] = shown
        self.assertEqual(shown, self.baseline)
        self.assertEqual(self.reopen()["items"][0]["t"], "请更新样机电源参数")


if __name__ == "__main__":
    RepairScenes.output = Path(sys.argv[1]).resolve()
    RepairScenes.output.mkdir(parents=True, exist_ok=False)
    RepairScenes.baseline = __version__ == "0.9.2"
    RepairScenes.evidence = {"version": __version__}
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RepairScenes)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    (RepairScenes.output / "checks.json").write_text(
        json.dumps(RepairScenes.evidence, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    sys.exit(not result.wasSuccessful())
