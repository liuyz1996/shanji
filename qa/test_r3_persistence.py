"""Navigation is cheap even with many links; content still commits before exit."""

import json
from unittest.mock import patch
from threading import get_ident

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.workspace import Workspace


class NavigationTransactions(SurfaceHarness):
    def seed(self, count):
        self.js(
            """
          items=Array.from({length:%d},(_,i)=>({
            id:i+1,t:'模拟资料-'+i+'补充资料'.repeat(20),k:'text',
            p:i%%2,src:'手动',time:'09:15'
          }));
          serial=items.length+1;selectP(0);go(0);render();
        """
            % count
        )
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["items"]), count)

    def readback(self):
        other = Workspace(self.store.folder)
        try:
            return other.data
        finally:
            other.close()

    def test_view_changes_do_not_serialize_store_or_check_references(self):
        self.seed(1500)
        log = []
        payload = self.store.db.execute(
            "SELECT body FROM workspace WHERE id=1"
        ).fetchone()
        self.store.db.set_trace_callback(log.append)
        try:
            self.js("""
              window.qaCalls=0;window.backupString=JSON.stringify;
              JSON.stringify=function(v,...args){
                if(v?.version===1&&v?.items&&v?.projects)qaCalls++;
                return backupString(v,...args);
              };
              click('#pickP');click('#projectChooser [data-to="1"]');click('nav [data-tab="1"]');
            """)
            QTest.qWait(400)
            self.assertTrue(self.flush())
            calls = self.js("return qaCalls")
        finally:
            self.store.db.set_trace_callback(None)
            self.js("JSON.stringify=backupString")
        self.assertEqual(calls, 0)
        self.assertNotIn("file_links", " ".join(log))
        self.assertEqual(
            payload,
            self.store.db.execute("SELECT body FROM workspace WHERE id=1").fetchone(),
        )
        saved = self.readback()
        self.assertEqual(
            [saved["project"], saved["tab"], saved["usedIds"][0]], [1, 1, 1]
        )
        self.assertEqual(self.store.data, saved)

    def test_large_edits_are_committed_elsewhere_and_last_edit_wins(self):
        self.seed(2400)
        import shanji.storage.workspace as ws

        seen = []
        original = ws.validate

        def record(*args, **kw):
            seen.append(get_ident())
            return original(*args, **kw)

        with patch.object(ws, "validate", side_effect=record):
            self.js("""
              add(asText('第一条'));window.pendingTest=flushWorkspace();
              setTimeout(()=>{add(asText('第二条'));items[0].memo='备注';render();window.qaEditDone=true},5);
            """)
            for _ in range(90):
                if self.js("return window.qaEditDone"):
                    break
                QTest.qWait(20)
            self.assertTrue(self.flush())
        self.assertTrue(seen)
        self.assertNotIn(get_ident(), seen)
        saved = self.readback()
        self.assertEqual([x["t"] for x in saved["items"][:2]], ["第二条", "第一条"])
        self.assertEqual(saved["items"][0]["memo"], "备注")

    def test_content_failure_cannot_be_masked_by_view_change(self):
        self.seed(4)
        with (
            patch.object(self.store, "save", side_effect=OSError("test failure")),
            self.assertLogs("shanji", "ERROR"),
        ):
            self.js("add(asText('保留待保存正文'))")
            self.assertFalse(self.flush())
            self.js("""click('nav [data-tab="1"]')""")
            self.assertFalse(self.flush())
        self.assertEqual(len(self.readback()["items"]), 4)
        self.assertTrue(self.flush())
        saved = self.readback()
        self.assertEqual(saved["tab"], 1)
        self.assertEqual(saved["items"][0]["t"], "保留待保存正文")

    def test_legacy_writer_invalidates_stale_view_and_bad_view_is_optional(self):
        self.seed(3)
        self.js("""click('nav [data-tab="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(self.readback()["tab"], 1)
        old = dict(self.store.data, tab=3, project=0)
        with self.store.db:
            self.store.db.execute(
                "INSERT OR REPLACE INTO workspace VALUES (1,?)", (json.dumps(old),)
            )
        self.assertEqual(self.readback()["tab"], 3)
        with self.store.db:
            self.store.db.execute(
                "INSERT OR REPLACE INTO workspace_view VALUES (1,?)", ('{"tab":true}',)
            )
        self.assertEqual(self.readback()["tab"], 3)
