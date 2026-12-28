"""Rehearse 180 short interruptions while the user works in a fourth project.

No global hook, chat window, clipboard, or user database participates.
"""

import re
import unittest
from collections import Counter

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from qa.test_storage_trace import record
from shanji.storage.workspace import Workspace


class RepeatedIntake(SurfaceHarness):
    def test_interruptions_and_rapid_saves(self):
        self.js("""
          projects.splice(0,6,'在写的 A 方案','宏达科技 / 商务','HD01','青禾电器 / 智能照明','HD-01','宏达商务机');
          pinnedIds=[1,2,3];usedIds=[0,5,4];syncKeys();selectP(0);go(0);
          paper.value='原工作内容'.repeat(30000);
          q.value='原来未提交的草稿';
          window.qaIntake = i => {
            const owner=i%3, type=Math.floor(i/3)%3;
            const label=['宏达商务','HD01','青禾智能照明'][owner];
            sjDesktop.importText('sample-only-'+i);
            document.querySelector('#drop [data-purpose="'+type+'"]').click();
            const fld=document.querySelector('#drop .fsearch input');
            fld.value=label;fld.dispatchEvent(new Event('input'));
            const id=document.querySelector('#drop .focus')?.dataset.pid;
            fld.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
            return [id,project,tab,drop.hidden,q.value,projects.length];
          };
        """)
        self.assertTrue(self.flush())
        expected = {}
        duplicates = 0
        with record(self.store) as path:
            for i in range(180):
                route = i % 3 + 1
                expected[f"sample-only-{i}"] = (route, (i // 3) % 3)
                state = [str(route), 0, 0, True, "原来未提交的草稿", 50]
                self.assertEqual(self.js(f"return qaIntake({i})"), state, i)
                if i % 15 == 0:
                    self.assertEqual(self.js(f"return qaIntake({i})"), state)
                    duplicates += 1
                if i % 30 == 29:
                    self.assertTrue(self.flush())
                    self.assertEqual(len(self.store.data["items"]), i + 1)
                QTest.qWait(12)
            self.assertTrue(self.flush())
        paths = [path, *path.parent.glob(path.name + ".*")]
        trace = "\n".join(p.read_text(encoding="utf-8") for p in paths)
        self.assertNotIn("sample-only-", trace)
        self.assertNotIn("宏达科技", trace)
        actions = re.findall(r"op=(ui-\d+) .*web.activity event=import\d", trace)
        confirmed = re.findall(
            r"workspace.import_result command=(ui-\d+) added=1 submitted=1", trace
        )
        self.assertEqual(len(actions), len(expected))
        self.assertCountEqual(confirmed, actions)
        reopened = Workspace(self.store.folder)
        try:
            data = reopened.data
            self.assertEqual(len(data["items"]), len(expected))
            self.assertEqual(len({r["id"] for r in data["items"]}), len(expected))
            self.assertEqual(
                (data["project"], data["tab"], len(data["projects"])), (0, 0, 50)
            )
            self.assertEqual(data["paper"], "原工作内容" * 30000)
            actual = {
                r["t"]: (r["p"], 1 if r.get("todo") else 2 if r.get("star") else 0)
                for r in data["items"]
            }
            self.assertEqual(actual, expected)
            self.assertEqual(
                reopened.db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
        finally:
            reopened.close()
        print(
            "saved",
            len(expected),
            "duplicates",
            duplicates,
            "results",
            len(confirmed),
            "per combination",
            sorted(Counter(actual.values()).values()),
            flush=True,
        )


if __name__ == "__main__":
    unittest.main()
