"""Exercise confirmation and retry in a synthetic window and store."""

import sqlite3
import tempfile
from pathlib import Path

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import LocalFile


class FolderRecovery(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.sandbox = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.scope = self.sandbox / "客户"
        self.scope.mkdir()
        for key in self.store.references.roots():
            self.store.references.forget_root(key)
        self.store.references.add_root(self.scope)
        self.path = self.sandbox / "示例.txt"
        self.path.write_text("sample", encoding="utf8")
        self.window.import_text(LocalFile.inspect(self.path))
        self.await_js("!!el('#folderSearch') && !!el('.folder-foot button')")
        self.js("click('.folder-foot button:nth-child(2)')")
        self.await_js("!!el('.folder-choice')")
        self.js("input('#folderSearch','客户')")
        self.assertTrue(self.flush())

    def await_js(self, expression):
        for _ in range(150):
            if self.js("return " + expression):
                return
            QTest.qWait(20)
        self.fail(expression)

    def tearDown(self):
        self.window.collection.pool.waitForDone(3000)
        self.js("if(!drop.hidden)click('#drop .cancel')")
        super().tearDown()

    def test_replaced_source_keeps_draft_and_scope_until_reselected(self):
        source = self.path.rename(self.sandbox / "原始.txt")
        self.path.write_text("replaced", encoding="utf8")
        self.js("click('#keepSmall');click('.folder-choice')")
        self.await_js(
            "drop.hidden || el('.folder-status').textContent.includes('原件')"
        )
        self.assertTrue(self.flush())
        self.assertTrue(
            self.js("""
            return !drop.hidden && !items.length && el('#folderSearch').value==='客户' &&
              el('#keepSmall').checked && el('.folder-status').textContent.includes('原件');
        """)
        )
        self.assertFalse(self.store.data["items"])
        self.assertEqual(self.path.read_text(encoding="utf8"), "replaced")
        self.assertFalse(list(self.scope.iterdir()))
        self.path.rename(self.sandbox / "替代.txt")
        source.rename(self.path)
        self.js("click('.folder-choice')")
        self.await_js("drop.hidden")
        self.assertTrue(self.flush())
        (card,) = self.store.data["items"]
        self.assertEqual(self.store.references.source(card["sourceRef"]), self.path)
        self.assertEqual(self.store.resolve(card["attachment"]).read_bytes(), b"sample")

    def test_database_lock_refresh_recovers_in_same_window(self):
        conn = sqlite3.connect(self.store.folder / "shanji.sqlite3")
        try:
            conn.execute("BEGIN EXCLUSIVE")
            self.js("click('.folder-foot button:nth-child(2)')")
            QTest.qWait(1350)
        finally:
            conn.rollback()
            conn.close()
        self.assertTrue(
            self.js("""
          return !drop.hidden && !!el('#retryFolders') && !el('.folder-choice') &&
                 el('.folder-status').textContent.includes('重试');
        """)
        )
        self.js("click('#retryFolders')")
        self.await_js("!!el('.folder-choice')")
        self.assertTrue(
            self.js("return !items.length && el('#folderSearch').value==='客户'")
        )
        self.assertFalse(list(self.scope.iterdir()))

    def test_choose_new_file_after_replacement_keeps_search_and_requires_new_copy_consent(
        self,
    ):
        from unittest.mock import patch

        self.path.rename(self.sandbox / "before.txt")
        self.path.write_text("replacement", encoding="utf8")
        self.js("click('#keepSmall');click('.folder-choice')")
        self.await_js("!!el('.folder-status button')")
        with patch.object(
            self.window.collection, "_choose", return_value=str(self.path)
        ):
            self.js("click('.folder-status button')")
            self.await_js("!!el('.sj-review')")
        self.js("click('.sj-review summary');click('.sj-remove')")
        self.assertTrue(
            self.js("""
            return !drop.hidden && el('#folderSearch').value==='客户' && !el('#keepSmall').checked;
        """)
        )
        self.js("click('.folder-choice')")
        self.await_js("drop.hidden")
        self.assertTrue(self.flush())
        (card,) = self.store.data["items"]
        self.assertEqual(self.store.references.source(card["sourceRef"]), self.path)
        self.assertNotIn("attachment", card)
        self.assertEqual(
            (self.sandbox / "before.txt").read_text(encoding="utf8"), "sample"
        )
        self.assertEqual(self.path.read_text(encoding="utf8"), "replacement")
