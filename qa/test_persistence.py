"""Regression probes for delayed undo and interrupted attachment imports."""
from unittest.mock import patch

from qa.surface import SurfaceHarness
from shanji.storage.workspace import Workspace


class Persistence(SurfaceHarness):
    def test_undo_star_keeps_subsequent_completion(self):
        self.js("""
          sjDesktop.importText('模拟待办');
          click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="0"][data-mode="0"]');
          if(project!==0 || tab!==0)throw Error('Import changed the active project or tab');
          click('#shelf nav [data-tab="1"]');
          click('#list [data-act="star"]');
          click('#list [data-act="check"]');
        """)
        self.assertTrue(self.flush())
        self.assertTrue(self.store.data["items"][0]["done"])
        self.js("click('#toast [data-act=undo-favorite]')")
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertFalse(item.get("star"))
        self.assertTrue(item["done"])
        self.assertTrue(self.store.data["history"][0]["value"]["done"])

    def test_undo_star_keeps_edited_text(self):
        self.js("add(asText('原文')); click('#list [data-act=star]')")
        self.assertTrue(self.flush())
        self.js("""
          click('#list [data-act=options]'); click('#popup [data-option=more]');
          input('#edit','改过的正文'); click('#update');
          click('#toast [data-act=undo-favorite]');
        """)
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertFalse(item.get("star"))
        self.assertEqual(item["t"], "改过的正文")

    def test_new_change_disables_old_undo_until_commit(self):
        self.js("add(asText('保留此卡片'))")
        self.assertTrue(self.flush())
        self.assertTrue(self.js("""
          click('#list [data-act=star]');
          return el('#toast').hidden && !el('#starReceipt button');
        """))
        self.assertTrue(self.flush())
        self.js("click('#starReceipt [data-act=undo-favorite]')")
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertFalse(item.get("star"))

    def import_with_failure(self):
        self.js("""
          const transfer=new DataTransfer();
          transfer.items.add(new File(['sample'],'模拟中断.txt'));
          ingest(transfer,0,0);
        """)
        self.assertFalse(self.flush())
        self.assertTrue(self.js("return !!el('#toast button') && !el('#toast').hidden"))
        self.assertFalse(self.store.pending)

    def test_removing_failed_file_unblocks_other_saves(self):
        with patch.object(self.store, "append", side_effect=OSError("simulated")), \
                self.assertLogs("shanji.desktop.storage_bridge", "ERROR"):
            self.import_with_failure()
            self.js("""
              detail(items[0]); click('#remove');
              input('#quick input','独立文字'); el('#quick').requestSubmit();
            """)
            self.assertTrue(self.flush())
        reopened = Workspace(self.store.folder)
        self.addCleanup(reopened.close)
        item, = reopened.data["items"]
        self.assertEqual(item["t"], "独立文字")
        archived = reopened.data["history"][-1]
        self.assertEqual(archived["t"], "模拟中断.txt")
        self.assertNotIn("upload", archived.get("value") or {})
        self.assertNotIn("attachment", archived.get("value") or {})

    def test_undo_failed_removal_can_retry_original_attachment(self):
        with patch.object(self.store, "append", side_effect=OSError("simulated")), \
                self.assertLogs("shanji.desktop.storage_bridge", "ERROR"):
            self.import_with_failure()
            self.js("detail(items[0]); click('#remove')")
            self.assertTrue(self.flush())
            self.assertEqual(self.js("return el('#toast button').textContent"), "撤销")
            self.js("click('#toast button')")
            self.assertFalse(self.flush())
        self.js("click('#toast button')")
        self.assertTrue(self.flush())
        item, = self.store.data["items"]
        token = item["attachment"]
        self.assertEqual(self.store.resolve(token).read_bytes(), b"sample")
        self.assertEqual(self.store.data["history"][0]["value"]["attachment"], token)

    def test_batch_keeps_other_file_and_discards_incomplete_copy(self):
        append = self.store.append

        def fail_last_chunk(token, encoded, final):
            if self.store.pending[token].name == "中断.txt" and final:
                raise OSError("simulated")
            append(token, encoded, final)

        with patch.object(self.store, "append", side_effect=fail_last_chunk), \
                self.assertLogs("shanji.desktop.storage_bridge", "ERROR"):
            self.js("""
              const transfer=new DataTransfer();
              transfer.items.add(new File(['a'.repeat(800000)],'中断.txt'));
              transfer.items.add(new File(['kept'],'完整.txt'));
              ingest(transfer,1,0);
            """)
            self.assertFalse(self.flush())
            self.assertFalse(self.store.pending)
            self.assertFalse(list(self.store.files.glob("*/.upload-part")))
            self.js("detail(items.find(item=>item.original==='中断.txt')); click('#delT')")
            self.assertTrue(self.flush())
        item, = self.store.data["items"]
        self.assertEqual(self.store.resolve(item["attachment"]).read_bytes(), b"kept")
        self.assertFalse(any("upload" in entry["value"] for entry in self.store.data["history"]))
