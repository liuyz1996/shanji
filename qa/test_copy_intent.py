"""SJ-003: keep explicit per-offer copy choices across destination views."""

import struct
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.storage.references import COPY_LIMIT, LocalFile
from shanji.storage.workspace import Workspace


def png(length):
    """Put legal padding in a PNG tEXt chunk before IEND, not after it."""
    image = QImage(3, 4, QImage.Format_RGB32)
    image.fill(0x228844)
    buffer = QBuffer()
    assert buffer.open(QIODevice.WriteOnly) and image.save(buffer, "PNG")
    data = bytes(buffer.data())
    payload = b"tEXtNote\x00"
    payload += b"A" * (length - len(data) - len(payload) - 8)
    chunk = (
        struct.pack(">I", len(payload) - 4)
        + payload
        + struct.pack(">I", zlib.crc32(payload))
    )
    return data[:-12] + chunk + data[-12:]


class CopyIntent(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.area = Path(self.enterContext(TemporaryDirectory()))
        self.target = self.area / "商务"
        self.target.mkdir()
        for key in self.store.references.roots():
            self.store.references.forget_root(key)
        self.store.references.add_root(self.target)
        self.js("projects[1]='宏达 / 商务';syncKeys();")

    def tearDown(self):
        self.window.collection.pool.waitForDone(3000)
        self.js("if(!drop.hidden)click('#drop .cancel')")
        super().tearDown()
        self.assertFalse(list(self.target.iterdir()))

    def wait(self, expr):
        for _ in range(180):
            if self.js("return " + expr):
                return
            QTest.qWait(15)
        self.fail(expr)

    def offer(self, name, contents=b"sample"):
        path = self.area / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(contents)
        self.window.import_text(LocalFile.inspect(path))
        self.wait("!drop.hidden && !!el('#folderSearch') && !!el('.folder-choice')")
        # Each test replaces the root. The window intentionally caches the prior
        # folder list, so refresh through its visible control before selecting.
        self.js("click('.folder-foot button:nth-child(2)')")
        self.wait("!!el('.folder-choice') && !!el('.folder-foot button')")
        return path

    def verify(self, source, expected, copied):
        self.wait("drop.hidden && popup.hidden")
        self.assertTrue(self.flush())
        store = Workspace(self.store.folder)
        try:
            item = store.data["items"][0]
            self.assertEqual(store.references.source(item["sourceRef"]), source)
            self.assertEqual(source.read_bytes(), expected)
            self.assertEqual(bool(item.get("attachment")), copied)
            if copied:
                self.assertEqual(
                    store.resolve(item["attachment"]).read_bytes(), expected
                )
            return item
        finally:
            store.close()

    def test_switch_to_project_preserves_copy_and_locator_after_move(self):
        body = b"x" * 999999
        source = self.offer("边界.txt", body)
        self.js(
            """click('#keepSmall');click('#switchFolders');click('#drop [data-to="1"]')"""
        )
        card = self.verify(source, body, True)
        self.assertEqual(card["p"], 1)
        self.assertIn("副本", self.js("return el('#toast').innerText"))
        source.rename(self.area / "已移动.txt")
        self.js("detail(items[0])")
        self.wait("el('[data-cmd=locateOriginal]')?.disabled")
        self.assertTrue(self.js("return !!el('[data-cmd=locate]')?.offsetHeight"))
        with patch(
            "shanji.desktop.storage_bridge.reveal_file", return_value=True
        ) as locate:
            self.js("click('[data-cmd=locate]')")
            locate.assert_called_once()
            self.assertEqual(
                locate.call_args.args[0], self.store.resolve(card["attachment"])
            )

    def test_project_can_revoke_and_return_to_folder(self):
        source = self.offer("撤回.txt")
        self.js("click('#keepSmall');click('#switchFolders')")
        self.assertTrue(
            self.js(
                "return el('#keepSmall')?.checked && el('#keepSmall')?.offsetWidth>0"
            )
        )
        self.js("click('#keepSmall');click('#switchFolders')")
        self.wait("!!el('.folder-choice')")
        self.assertFalse(self.js("return el('#keepSmall').checked"))
        self.js("click('.folder-choice')")
        self.verify(source, b"sample", False)
        self.assertIn("仅关联", self.js("return el('#toast').innerText"))

    def test_cancel_then_reselect_same_name_requires_fresh_consent(self):
        self.offer("甲/同名.txt")
        self.js("click('#keepSmall');click('#switchFolders');click('#drop .cancel')")
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
        path = self.offer("乙/同名.txt")
        self.js("click('#switchFolders')")
        self.assertEqual(self.js("return el('#keepSmall')?.checked"), False)
        self.js("""click('#drop [data-to="0"]')""")
        self.verify(path, b"sample", False)

    def test_append_only_copies_the_approved_offer(self):
        first = self.offer("甲/报价.txt")
        self.js("click('#keepSmall');click('#switchFolders')")
        second = self.offer("乙/报价.txt", b"second")
        self.assertTrue(self.js("return el('#keepSmall')?.indeterminate"))
        self.js("""click('#switchFolders');click('#drop [data-to="0"]')""")
        self.assertTrue(self.flush())
        rows = {
            self.store.references.source(v["sourceRef"]): v
            for v in self.store.data["items"]
        }
        self.assertEqual(set(rows), {first, second})
        self.assertNotIn("attachment", rows[second])
        self.assertEqual(
            self.store.resolve(rows[first]["attachment"]).read_bytes(), b"sample"
        )

    def test_project_name_form_and_back_preserve_intent(self):
        path = self.offer("新建.txt")
        self.js(
            "click('#keepSmall');click('#switchFolders');click('#drop [data-cmd=new]')"
        )
        self.assertTrue(self.js("return el('#popup .folder-copy input')?.checked"))
        self.js("click('#backPick')")
        self.assertTrue(self.js("return el('#drop #keepSmall')?.checked"))
        self.js(
            "click('#drop [data-cmd=new]');input('#projectName','新客户');click('#okProject')"
        )
        self.verify(path, b"sample", True)

    def test_invalid_text_is_only_linked_and_reported(self):
        path = self.offer("假文本.txt", b"%PDF-data")
        self.js("click('#keepSmall');click('#switchFolders');click('#drop [data-to]')")
        self.verify(path, b"%PDF-data", False)
        self.assertIn("未保存副本", self.js("return el('#toast').innerText"))

    def test_project_split_approval_and_partial_status(self):
        first = self.offer("一.txt")
        second = self.offer("二.txt")
        self.js("""
          click('#switchFolders');el('.sj-review').open=true;click('.sj-clients');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('#keepSmall');click('#drop [data-to="1"]');
        """)
        self.assertTrue(self.flush())
        self.wait("el('#batchProgress')?.textContent.includes('已另存副本')")
        self.assertEqual(self.js("return el('#keepSmall')?.checked"), False)
        self.js("""click('#drop [data-to="2"]')""")
        self.assertTrue(self.flush())
        b, a = self.store.data["items"]
        self.assertEqual(self.store.references.source(a["sourceRef"]), first)
        self.assertEqual(self.store.references.source(b["sourceRef"]), second)
        self.assertTrue(a.get("attachment"))
        self.assertNotIn("attachment", b)

    def test_partial_copy_receipt_reports_both_outcomes(self):
        self.offer("真实.txt")
        self.offer("伪装.txt", b"%PDF-fake")
        self.js("click('#switchFolders');click('#keepSmall');click('#drop [data-to]')")
        self.assertTrue(self.flush())
        self.assertEqual(
            sum(bool(v.get("attachment")) for v in self.store.data["items"]), 1
        )
        self.assertIn(
            "已存副本 1 份，未保存副本 1 份", self.js("return el('#toast').innerText")
        )

    def test_size_matrix(self):
        for kind in ("txt", "png"):
            for size in (COPY_LIMIT - 1, COPY_LIMIT, COPY_LIMIT + 1):
                body = b"1" * size if kind == "txt" else png(size)
                self.assertEqual(len(body), size)
                for mode in ("folder", "project", "back"):
                    with self.subTest(kind=kind, size=size, mode=mode):
                        path = self.offer(f"{mode}-{size}.{kind}", body)
                        allowed = size <= COPY_LIMIT
                        self.assertEqual(self.js("return !!el('#keepSmall')"), allowed)
                        if allowed:
                            self.assertFalse(self.js("return el('#keepSmall').checked"))
                            self.js("click('#keepSmall')")
                        if mode != "folder":
                            self.js("click('#switchFolders')")
                            self.assertEqual(
                                self.js("return !!el('#keepSmall')?.checked"), allowed
                            )
                        if mode == "back":
                            self.js("click('#switchFolders')")
                            self.wait("!!el('.folder-choice')")
                        if mode == "project":
                            self.js("""click('#drop [data-to="1"]')""")
                        else:
                            self.js("click('.folder-choice')")
                        self.verify(path, body, allowed)

    def test_restore_all_after_narrowing_keeps_original_opt_ins(self):
        self.offer("甲.txt")
        self.offer("乙.txt")
        self.js("""
          click('#keepSmall');click('#switchFolders');el('.sj-review').open=true;
          click('.sj-clients');click('.sj-entry:nth-child(1) .sj-pick-entry');
          click('.sj-entry:nth-child(1) .sj-pick-entry');
        """)
        self.assertEqual(
            self.js(
                "return [queued.length,el('#keepSmall').checked,el('#keepSmall').indeterminate]"
            ),
            [2, True, False],
        )
        self.js("""click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(
            sum(bool(item.get("attachment")) for item in self.store.data["items"]), 2
        )

    def test_new_form_undo_removal_does_not_cancel_authorized_copy(self):
        self.offer("甲.txt")
        self.offer("乙.txt")
        self.js("""
          click('#keepSmall');click('#switchFolders');click('#drop [data-cmd=new]');
          input('#projectName','合成新目标');el('#popup .sj-review').open=true;
          click('#popup .sj-remove');click('#popup .sj-undo');
        """)
        self.assertTrue(
            self.js(
                "return el('#keepSmallDraft').checked && !el('#keepSmallDraft').indeterminate"
            )
        )
        self.js("click('#okProject')")
        self.assertTrue(self.flush())
        self.assertEqual(
            sum(bool(item.get("attachment")) for item in self.store.data["items"]), 2
        )

    def test_same_file_twice_same_copy_authorization_only_persists_once(self):
        previous_count = self.store.db.execute("SELECT count(*) FROM attachment_manifest").fetchone()[0]
        path = self.offer("重复副本.txt")
        self.window.import_text(LocalFile.inspect(path))
        self.wait("queued?.length===2")
        self.js(
            """click('#switchFolders');click('#keepSmall');click('#drop [data-to="1"]')"""
        )
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["items"]), 1)
        self.assertTrue(self.store.data["items"][0].get("attachment"))
        self.assertEqual(
            self.store.db.execute(
                "SELECT count(*) FROM attachment_manifest"
            ).fetchone(),
            (previous_count + 1,),
        )
        self.assertIn("跳过重复", self.js("return el('#toast').innerText"))

    def test_duplicates_do_not_mask_omitted_folders(self):
        from PySide6.QtCore import QMimeData, QUrl
        from shanji.services.clipboard import prepare, snapshot

        path = self.offer("原件.txt")
        self.js("""click('#switchFolders');click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p)) for p in (path, self.area)])
        self.window._deliver(prepare(snapshot(mime)))
        self.wait("!!el('#switchFolders')")
        self.js("""click('#switchFolders');click('#drop [data-to="1"]')""")
        self.assertTrue(self.flush())
        self.assertEqual(len(self.store.data["items"]), 1)
        note = self.js("return el('#toast').innerText")
        self.assertIn("未重复收取", note)
        self.assertIn("1 个文件夹", note)
