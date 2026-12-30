"""Regression checks for the observed clipboard and character-boundary failures."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.services.clipboard import prepare, snapshot
from shanji.storage.workspace import Workspace


class IntakeCases(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.js("q.value='';q.dispatchEvent(new Event('input'))")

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

    def submit(self, *paths):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        self.window._deliver(prepare(snapshot(mime)))
        for _ in range(110):
            if self.js("return !!el('#switchFolders')"):
                self.js("click('#switchFolders')")
                return
            QTest.qWait(20)
        self.fail("No transition from folders to projects")

    def test_visible_characters_and_restart(self):
        for i, end in enumerate(("🔌终", "🔌", "👩🏽‍💻", "e\\u0301", "🇨🇳")):
            with self.subTest(end=end):
                sample = "样" * (1998 if not i else 1999) + end.replace(
                    "\\u0301", "\u0301"
                )
                self.js("input('#quick input'," + json.dumps(sample) + ")")
                self.assertIn("上限", self.js("return el('#quickLimit').textContent"))
                self.js("q.form.requestSubmit()")
                self.assertEqual(self.reopen()["items"][0]["t"], sample)
                self.assertFalse(self.js("return q.value"))

    def test_over_limit_draft_stays_editable(self):
        self.js("""
          input('#quick input','样'.repeat(1999)+'🔌终');q.form.requestSubmit();
        """)
        self.assertTrue(
            self.js("""
          return q.value.endsWith('🔌终')&&q.getAttribute('aria-invalid')==='true'&&
            !items.length&&el('#quickLimit').innerText.includes('超出');
        """)
        )
        self.js("""
          q.setSelectionRange(0,1);
          q.setRangeText('');q.dispatchEvent(new Event('input'));
          q.form.requestSubmit();
        """)
        self.assertEqual(self.reopen()["items"][0]["t"], "样" * 1998 + "🔌终")

    def test_empty_file_directory_and_missing(self):
        empty = self.root / "empty.txt"
        normal = self.root / "normal.pdf"
        empty.write_bytes(b"")
        normal.write_bytes(b"test" * 3072)
        self.submit(empty, normal, self.root, self.root / "missing.pdf")
        labels = self.js("""
          el('.sj-review').open=true;
          return [...drop.querySelectorAll('.sj-size')].map(n=>n.dataset.size);
        """)
        self.assertEqual(labels, ["0 B", "12 KB"])
        before = self.js("return el('#folderWarning')?.textContent||''")
        self.assertIn("1 个文件夹", before)
        self.assertIn("1 个失效", before)
        self.js("""click('#drop [data-to="1"]')""")
        state = self.reopen()
        self.assertEqual(len(state["items"]), 2)
        self.assertIn("1 个文件夹", self.js("return el('#toast').innerText"))
        self.assertIn(
            "0 B", next(r for r in state["items"] if r["t"] == empty.name)["sub"]
        )
        self.assertEqual(empty.stat().st_size, 0)
        self.assertEqual(normal.stat().st_size, 12288)

    def test_large_clipboard_selection_survives_and_is_distinct(self):
        prior = self.store.db.execute("SELECT count(*) FROM file_links").fetchone()[0]
        paths = [self.root / f"test-{i:04}.txt" for i in range(500)]
        for file in paths:
            file.write_bytes(b"x")
        for count in (99, 100, 101, 500):
            with self.subTest(count=count):
                try:
                    self.submit(*paths[:count])
                    self.assertEqual(
                        self.js("return queued.map(row=>row.t)"),
                        [p.name for p in paths[:count]],
                    )
                    self.assertFalse(self.js("return !!el('#folderWarning')"))
                finally:
                    self.js("if(!drop.hidden)click('#drop .cancel')")
        self.assertFalse(self.reopen()["items"])
        self.submit(*paths, self.root, self.root / "missing.txt")
        self.assertEqual(self.js("return queued.length"), 500)
        self.js("""click('#drop [data-to="1"]')""")
        state = self.reopen()
        self.assertCountEqual([r["t"] for r in state["items"]], [p.name for p in paths])
        self.assertTrue(
            all(r["p"] == 1 and not r.get("attachment") for r in state["items"])
        )
        self.assertEqual(len({r["sourceRef"] for r in state["items"]}), 500)
        self.assertEqual(
            self.store.db.execute("SELECT count(*) FROM file_links").fetchone(),
            (prior + 500,),
        )
        actual = {
            r["t"]: self.store.references.source(r["sourceRef"]) for r in state["items"]
        }
        self.assertEqual(actual, {p.name: p for p in paths})
        self.assertTrue(all(p.read_bytes() == b"x" for p in paths))
        self.assertIn("1 个文件夹", self.js("return el('#toast').innerText"))

    def test_limit_and_rejection_reasons_are_not_conflated(self):
        from shanji.services.clipboard import MAX_FILES

        fixture = self.root / "sample.txt"
        fixture.write_bytes(b"1")
        url = QUrl.fromLocalFile(str(fixture))
        for n in (99, 100, 101, 500, MAX_FILES + 1):
            with self.subTest(selected=n):
                mime = QMimeData()
                urls = [url] * n + [
                    QUrl.fromLocalFile(str(self.root)),
                    QUrl("https://example.invalid"),
                ]
                urls.insert(0, urls.pop(-2))
                mime.setUrls(urls)
                selection = prepare(snapshot(mime))
                detail = selection.omissions
                self.assertEqual(len(selection.value), min(n, MAX_FILES - 1))
                self.assertEqual(detail["folders"], 1)
                self.assertEqual(detail["unsupported"], 1)
                overflow = max(0, n + 1 - MAX_FILES)
                self.assertEqual(selection.skipped, 2 + overflow)
                self.assertEqual(detail.get("overflow", 0), overflow)
                message = self.js(
                    "return sjFileBatch.describe(" + json.dumps(detail) + ")"
                )
                self.assertEqual("未加入" in message, bool(overflow))
                self.assertNotIn(str(self.root), message)
                if overflow:
                    self.assertIn(fixture.name, message)

    def test_replacing_one_character_keeps_the_rest(self):
        self.js("""
          input('#quick input','试'.repeat(1998)+'🔌终');
          q.focus();q.setSelectionRange(1998,2000);
        """)
        self.assertTrue(
            self.js(
                "return document.activeElement===q && q.selectionStart===1998 && q.selectionEnd===2000"
            )
        )
        QTest.keyClicks(self.window.view.focusProxy(), "a")
        for _ in range(50):
            if self.js("return q.value.endsWith('a终')"):
                break
            QTest.qWait(15)
        self.assertEqual(self.js("return q.value.slice(-2)"), "a终")
        self.js("q.form.requestSubmit()")
        self.assertEqual(self.reopen()["items"][0]["t"], "试" * 1998 + "a终")

    def test_sizes_are_exact_at_zero_kib_and_the_copy_boundary(self):
        labels = self.js("""
          return [0,1,1023,1024,999999,1000000,1000001,12288].map(fileSizeLabel);
        """)
        self.assertEqual(
            labels,
            [
                "0 B",
                "1 B",
                "1023 B",
                "1 KB",
                "999999 B",
                "1000000 B",
                "1000001 B",
                "12 KB",
            ],
        )

    def test_long_paste_cannot_be_saved_and_quit_as_a_valid_draft(self):
        self.js("""
          input('#quick input','样'.repeat(2000)+'尾');
          click('#pin');click('#quitApp');
        """)
        self.assertTrue(
            self.js("""
          return el('#saveAndQuit').hidden && el('#quitHint').innerText.includes('上限');
        """)
        )
        self.js("click('#keepEditing')")
        self.assertTrue(
            self.js("return q.value.endsWith('尾')&&document.activeElement===q")
        )
        self.js("input('#quick input','')")
