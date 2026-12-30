"""Real WebChannel acknowledgements for large document edits, without global input."""

import json
from threading import Event
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.workspace import Workspace, commit_snapshot
from shanji.storage.segments import Edit
from shanji.storage.references import LocalFile


class Transfer(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          if (document.body.classList.contains('library-mode')) click('#hide');
          items=Array.from({length:4090},(_,i)=>({
            id:i+1,p:i%2,k:'text',t:'标记-'+i+'-🔌',src:'手动',time:'10:20'
          }));
          serial=4091;history=[];
          paper.value='';q.value='';selectP(0);go(0);
        """)
        self.assertTrue(self.flush())
        self.assertIsNone(self.store.segments)

    def verify(self):
        self.assertTrue(self.flush())
        saved = Workspace(self.store.folder)
        try:
            self.assertEqual(saved.data, self.store.data)
            self.assertEqual(
                saved.db.execute("PRAGMA integrity_check").fetchone(), ("ok",)
            )
            return saved.data
        finally:
            saved.close()

    def grow(self):
        self.js("""
            for(let i=0;i<12;i++)add(asText('输入批次'+i),0,true);
            render();el('#toast').hidden=true;
        """)
        self.assertTrue(self.flush())
        self.assertIsNotNone(self.store.segments)

    def test_view_after_star_and_undo_never_leaves_search(self):
        self.grow()
        self.js("""
          selectP(-1);go(0);click('#find');
          input('#search input','标记-214-🔌');
          q.value='待续写';
          click('#list [data-act=star]');
        """)
        saved = self.verify()
        self.assertTrue(next(r for r in saved["items"] if r["id"] == 215)["star"])
        self.assertEqual(
            self.js("return [project,tab,search.value,q.value]"),
            [-1, 0, "标记-214-🔌", "待续写"],
        )
        self.js("click('#starReceipt [data-act=undo-favorite]')")
        self.assertFalse(
            next(r for r in self.verify()["items"] if r["id"] == 215).get("star")
        )
        self.assertEqual(
            self.js("return [project,tab,search.value,q.value]"),
            [-1, 0, "标记-214-🔌", "待续写"],
        )

    def test_only_changed_chunks_cross_the_bridge_and_preview_is_not_persisted(self):
        self.grow()
        packets = []

        def save(*args):
            packets.append(args[-1])
            return commit_snapshot(*args)

        with patch("shanji.storage.writer.commit_snapshot", save):
            self.js("""
              const card=items.at(-1);card.memo='校对后';card.img='blob:private';
              card.extra={img:'blob:internal',code:'12V'};
              history[0].value.original='带空格的 备注';
              log(card.t,'编辑',card);render();
            """)
            data = self.verify()
        self.assertEqual(len(packets), 1)
        self.assertIsInstance(packets[0], Edit)
        body = json.loads(packets[0].body)
        self.assertNotIn("blob:", packets[0].body)
        self.assertEqual(sum(chunk is not None for chunk in body["items"]), 1)
        self.assertEqual(sum(chunk is not None for chunk in body["history"]), 1)
        self.assertEqual(data["items"][-1]["extra"], {"code": "12V"})
        self.assertEqual(data["items"][-1]["memo"], "校对后")
        self.assertEqual(data["history"][1]["value"]["original"], "带空格的 备注")
        self.assertIn("blob:private", self.js("return items.at(-1).img"))

    def test_return_to_small_and_back_to_segmented_does_not_reuse_stale_data(self):
        self.grow()
        before = self.store.generation
        self.js("items=items.slice(0,2);history=[];render()")
        self.assertEqual(len(self.verify()["items"]), 2)
        self.assertIsNone(self.store.segments)
        self.js("""
          const extra=Array.from({length:4100},()=>({t:'清空后'+serial,id:serial++,p:0,k:'text'}));
          items=items.concat(extra);render();
        """)
        saved = self.verify()
        self.assertTrue(self.store.segments)
        self.assertGreater(self.store.generation, before)
        self.assertEqual(len(saved["items"]), 4102)
        self.assertTrue(saved["items"][-1]["t"].startswith("清空后"))

    def test_failed_then_retried_change_is_not_optimistically_accepted(self):
        self.grow()
        with patch(
            "shanji.storage.writer.commit_snapshot", side_effect=OSError("synthetic")
        ):
            self.js("items[1].memo='失败重试';render()")
            self.assertFalse(self.flush())
            self.assertNotIn("memo", self.store.data["items"][1])
        self.assertEqual(self.verify()["items"][1]["memo"], "失败重试")

    def test_delayed_writer_keeps_subsequent_edits_and_hides_false_success(self):
        self.grow()
        entered, release = Event(), Event()

        def save(*args):
            entered.set()
            if not release.wait(12):
                raise TimeoutError("fixture wait")
            return commit_snapshot(*args)

        with patch("shanji.storage.writer.commit_snapshot", save):
            try:
                self.js("click('#list [data-act=star]')")
                for _ in range(70):
                    if entered.is_set():
                        break
                    QTest.qWait(25)
                self.assertTrue(entered.is_set())
                QTest.qWait(365)
                self.assertTrue(
                    self.js(
                        "return !!el('#starReceipt [data-pending-save]')?.offsetHeight "
                        "&& !el('#starReceipt button') && el('#toast').hidden"
                    )
                )
                self.js("items.at(-1).memo='延后内容';render()")
            finally:
                release.set()
            result = self.verify()
        self.assertEqual(result["items"][-1]["memo"], "延后内容")
        self.assertTrue(result["items"][0]["star"])
        self.assertFalse(self.js("return !!el('[data-pending-save]')"))
        self.assertTrue(self.js("return !!el('#starReceipt [data-act=undo-favorite]')"))

    def test_new_file_in_large_library_stays_linked_after_reload(self):
        self.grow()
        tmp = Path(self.enterContext(TemporaryDirectory()))
        raw = tmp / "报价.zip"
        raw.write_bytes(b"test")
        self.window.import_text(LocalFile.inspect(raw))
        for _ in range(75):
            if self.js("return !!el('#switchFolders')"):
                break
            QTest.qWait(20)
        self.js("""click('#switchFolders');click('#drop [data-to="1"]')""")
        saved = self.verify()
        self.assertEqual(
            self.store.references.source(saved["items"][0]["sourceRef"]), raw
        )
        self.assertNotIn("attachment", saved["items"][0])
        self.assertEqual(raw.read_bytes(), b"test")
