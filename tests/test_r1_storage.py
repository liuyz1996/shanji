"""Regression probes on synthetic files. No global hooks, live database or real clipboard."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shanji.desktop.collection_bridge import CollectionBridge
from shanji.desktop.storage_bridge import StorageBridge
from shanji.storage.references import LocalFile
from shanji.storage.workspace import Workspace, validate


def state(rows=(), **opts):
    return dict(
        dict(
            version=1,
            items=list(rows),
            history=[],
            projects=["测试"],
            tab=0,
            project=0,
            serial=len(rows) + 1,
            pinnedIds=[],
            usedIds=[],
            mod="Alt",
        ),
        **opts,
    )


class StorageRegression(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = Workspace(self.root / "db")
        self.addCleanup(self.store.close)
        self.bridge = StorageBridge(self.store, None)
        self.refs = self.store.references

    def offer(self, path):
        return self.refs.offer(LocalFile.inspect(path))["ref"]

    def test_in_place_change_and_old_links_are_preserved(self):
        path = self.root / "样例.pdf"
        path.write_bytes(b"initial")
        key = self.offer(path)
        path.write_bytes(b"updated")
        record = state([dict(id=1, p=0, t=path.name, sourceRef=key)])
        self.assertTrue(self.bridge.save(json.dumps(record)))
        self.assertEqual(self.refs.source(key), path)
        path.rename(self.root / "moved.pdf")
        self.assertTrue(self.bridge.save(json.dumps(dict(record, tab=1))))
        self.assertIsNone(self.refs.source(key))

    def test_pending_original_replaced_rejects_snapshot_and_allows_retry(self):
        path = self.root / "图纸.pdf"
        path.write_bytes(b"before")
        key = self.offer(path)
        prev = state()
        self.store.save(json.dumps(prev))
        payload = json.dumps(state([dict(id=1, p=0, t=path.name, sourceRef=key)]))
        old = path.rename(self.root / "original.pdf")
        path.write_bytes(b"new")
        self.assertFalse(self.bridge.save(payload))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [key])
        self.assertEqual(self.store.data, prev)
        self.assertIsNone(self.refs.source(key))
        path.rename(self.root / "new.pdf")
        old.rename(path)
        path.write_bytes(b"edited-in-place")
        self.assertTrue(self.bridge.save(payload))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [])
        self.assertEqual(self.refs.source(key), path)
        self.assertEqual(path.read_bytes(), b"edited-in-place")
        path.rename(self.root / "moved.pdf")
        self.assertTrue(
            self.bridge.save(payload), "old references cannot block other updates"
        )

    def test_full_database_rolls_back_links_manifest_view_and_body_before_retry(self):
        initial = state([dict(id=1, p=0, k="text", t="已保存")])
        self.store.save(json.dumps(initial))
        self.store.save_view(json.dumps(dict(project=0, tab=1, usedIds=[0])))
        original = self.root / "原件.txt"
        original.write_bytes(b"abc")
        ref = self.offer(original)
        token = self.bridge.begin(original.name)
        self.assertTrue(self.bridge.write(token, "YWJj", True))
        item = dict(id=2, p=0, k="file", t=original.name, sourceRef=ref, attachment=token)
        body = json.dumps(state([*initial["items"], item], paper="copy" * 80000))
        db = self.store.db
        maximum = db.execute("PRAGMA max_page_count").fetchone()[0]
        pages = db.execute("PRAGMA page_count").fetchone()[0]
        try:
            db.execute(f"PRAGMA max_page_count={pages}")
            with self.assertRaises(sqlite3.OperationalError) as error:
                self.store.save(body)
            self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
        finally:
            db.execute(f"PRAGMA max_page_count={maximum}")
        self.assertEqual(len(self.store.data["items"]), 1)
        self.assertIn(ref, self.refs.pending)
        self.assertEqual(db.execute("SELECT count(*) FROM file_links").fetchone()[0], 0)
        self.assertEqual(self.store.attachments.uncommitted_count(), 1)
        self.assertEqual(self.store.resolve(token).read_bytes(), b"abc")
        reopened = Workspace(self.store.folder)
        try:
            self.assertEqual(reopened.data["items"], initial["items"])
            self.assertEqual(reopened.data["tab"], 1)
        finally:
            reopened.close()

        self.store.save(body)
        self.assertEqual(db.execute("SELECT count(*) FROM file_links").fetchone()[0], 1)
        self.assertEqual(self.store.attachments.uncommitted_count(), 0)
        self.assertIsNone(db.execute("SELECT body FROM workspace_view").fetchone())
        self.assertEqual(self.refs.source(ref), original)
        self.assertEqual(original.read_bytes(), b"abc")
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_crash_between_stage_and_rename_preserves_unconfirmed_copy(self):
        token = self.bridge.begin("文档.txt")
        with patch.object(Path, "rename", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.store.append(token, "YWJj", True)
        partial = self.store.files / token / ".upload-part"
        other = Workspace(self.store.folder)
        try:
            self.assertEqual(other.attachments.uncommitted_count(), 1)
            self.assertIsNone(other.resolve(token))
            self.assertEqual(partial.read_bytes(), b"abc")
        finally:
            other.close()

    def test_atomic_mixed_pending_references(self):
        original = self.root / "one.txt"
        original.write_text("one")
        more = self.root / "two.txt"
        more.write_text("two")
        valid, stale = self.offer(original), self.offer(more)
        more.rename(self.root / "old.txt")
        rows = [
            dict(id=1, p=0, t="1", sourceRef=valid),
            dict(id=2, p=0, t="2", sourceRef=stale),
        ]
        self.assertFalse(self.bridge.save(json.dumps(state(rows))))
        self.assertEqual(json.loads(self.bridge.rejectedOffers()), [stale])
        self.assertEqual(
            self.store.db.execute("SELECT count(*) FROM file_links").fetchone()[0], 0
        )
        self.assertTrue(self.bridge.save(json.dumps(state(rows[:1]))))
        self.assertEqual(self.refs.source(valid), original)

    def test_new_offer_has_only_parent_label(self):
        parent = self.root / "客户甲"
        parent.mkdir()
        path = parent / "报价.pdf"
        path.write_bytes(b"test")
        offer = self.refs.offer(LocalFile.inspect(path))
        self.assertEqual(offer.get("parentLabel"), "客户甲")
        self.assertNotIn(str(self.root), str(offer))

    def test_long_names_retain_final_suffix_and_unchanged_bytes(self):
        for n in (149, 150, 151, 160):
            name = "甲" * (n - 4) + ".txt"
            token = self.bridge.begin(name)
            self.assertTrue(self.bridge.write(token, "YWJj", True), n)
            saved = self.store.resolve(token)
            self.assertEqual(saved.suffix, ".txt")
            self.assertEqual(saved.read_bytes(), b"abc")

    def test_ambiguous_legacy_attachment_not_resolved(self):
        token = "a" * 32
        folder = self.store.files / token
        folder.mkdir(parents=True)
        first = folder / "one.png"
        first.write_bytes(b"1")
        self.assertEqual(self.store.resolve(token), first)
        (folder / "two.png").write_bytes(b"2")
        self.assertIsNone(self.store.resolve(token))

    def test_reconcile_failed_manifest_without_deleting(self):
        token = self.bridge.begin("a.txt")
        self.assertTrue(self.bridge.write(token, "YWJj", True))
        file = self.store.resolve(token)
        new_row = dict(id=1, p=0, t="a", attachment=token)
        self.store.db.execute(
            "CREATE TEMP TRIGGER abort_save BEFORE INSERT ON workspace "
            "BEGIN SELECT RAISE(ABORT, 'simulated'); END"
        )
        self.assertFalse(self.bridge.save(json.dumps(state([new_row]))))
        reopened = Workspace(self.store.folder)
        try:
            self.assertEqual(json.loads(reopened.initial()).get("recoveryFiles"), 1)
            self.assertEqual(file.read_bytes(), b"abc")
            reopened.save(json.dumps(state(history=[dict(t="history", value=new_row)])))
            self.assertEqual(json.loads(reopened.initial()).get("recoveryFiles"), 0)
            self.assertEqual(file.read_bytes(), b"abc")
        finally:
            reopened.close()

    def test_invalid_view_fields_and_card_scopes_repaired(self):
        for broken in (-1, True, 0.0, -7, 2, "0"):
            with self.subTest(value=broken):
                row = dict(id=1, p=broken, t="a")
                doc = state([row], history=[dict(t="a", p=broken, value=dict(row))])
                with self.assertRaises(ValueError):
                    validate(doc)
                self.assertGreater(validate(doc, recover=True), 0)
                self.assertEqual(row["p"], -2)
                self.assertEqual(doc["history"][0]["p"], -2)
                self.assertEqual(doc["history"][0]["value"]["p"], -2)
        for opts in (
            dict(project=True),
            dict(tab=False),
            dict(tab=0.0),
            dict(version=True),
        ):
            with self.assertRaises(ValueError):
                validate(state(**opts))
        self.assertEqual(validate(state([dict(id=1, p=-2, t="a")], project=-1)), 0)

    def test_locked_refresh_completes_and_unlock_retries(self):
        from qa.surface import app
        from PySide6.QtTest import QSignalSpy

        self.assertIsNotNone(app)
        self.refs.add_root(self.root)
        bridge = CollectionBridge(None, self.refs)
        spy = QSignalSpy(bridge.listed)
        with patch.object(
            self.refs, "roots", side_effect=sqlite3.OperationalError("busy")
        ):
            bridge.scan(1)
        self.assertEqual(spy.count(), 1)
        self.assertTrue(json.loads(spy.at(0)[1])["error"])
        bridge.scan(2)
        from PySide6.QtTest import QTest

        for _ in range(200):
            if spy.count() == 2:
                break
            QTest.qWait(20)
        self.assertEqual(spy.count(), 2)
        self.assertEqual(spy.at(1)[0], 2)
        self.assertTrue(json.loads(spy.at(1)[1])["rows"])
        bridge.pool.waitForDone(2000)

    def test_references_are_queried_in_batches(self):
        n = 1200
        rows = [
            dict(id=i, p=0, t=str(i), sourceRef=f"{i:032x}") for i in range(1, n + 1)
        ]
        with self.store.db:
            self.store.db.executemany(
                "INSERT INTO file_links VALUES(?,?,?)",
                [(r["sourceRef"], "mock", "unused") for r in rows],
            )
        data = state(rows, history=[dict(t="a", value=r.copy()) for r in rows])
        statements = []
        self.store.db.set_trace_callback(
            lambda sql: (
                statements.append(1)
                if "FROM file_links" in sql
                and sql.lstrip().upper().startswith("SELECT")
                else None
            )
        )
        self.store.save(json.dumps(data))
        self.assertEqual(self.refs.recover(data), 0)
        self.store.db.set_trace_callback(None)
        self.assertLessEqual(len(statements), 6)
        self.assertGreaterEqual(len(statements), 2)

    def test_manifest_uses_saved_name_and_size_even_after_card_rename(self):
        token = self.bridge.begin("drawing.txt")
        self.assertTrue(self.bridge.write(token, "YWJj", True))
        actual = self.store.resolve(token)
        other = actual.parent / "000.txt"
        other.write_bytes(b"def")
        row = dict(id=1, p=0, k="file", t="renamed", attachment=token)
        self.store.save(json.dumps(state([row])))
        reader = Workspace(self.store.folder)
        self.addCleanup(reader.close)
        self.assertEqual(reader.resolve(token), actual)
        actual.write_bytes(b"different-size")
        self.assertIsNone(reader.resolve(token))
        actual.rename(actual.parent / "old.txt")
        self.assertIsNone(reader.resolve(token))
        self.assertEqual(other.read_bytes(), b"def")
        reader.save(json.dumps(state()))
        self.assertEqual(json.loads(reader.initial())["recoveryFiles"], 0)

    def test_old_scope_repair_is_backed_up_once(self):
        row = dict(id=1, p=-1, t="unknown")
        old = json.dumps(
            state(
                [row],
                tab=True,
                project=1.0,
                history=[dict(t="bad", p=True, value=dict(row, p="0")), dict(t="old")],
            )
        )
        with self.store.db:
            self.store.db.execute("INSERT INTO workspace VALUES(1,?)", (old,))
        for changes in (5, 0):
            reopened = Workspace(self.store.folder)
            try:
                initial = json.loads(reopened.initial())
                self.assertEqual(initial["repairedFields"], changes)
                self.assertEqual(reopened.data["items"][0]["p"], -2)
                self.assertEqual(reopened.data["project"], -1)
                self.assertEqual(reopened.data["tab"], 0)
                self.assertNotIn("p", reopened.data["history"][1])
                self.assertEqual(
                    reopened.db.execute(
                        "SELECT body FROM workspace_recovery"
                    ).fetchall(),
                    [(old,)],
                )
            finally:
                reopened.close()

    def test_reconcile_recovery_only_copy_and_uncommitted_after_restart(self):
        keys = []
        for name in ("stored.txt", "interrupted.txt"):
            token = self.bridge.begin(name)
            self.assertTrue(self.bridge.write(token, "YWJj", True))
            keys.append(token)
        backup = state(
            history=[dict(t="backup", value=dict(t="other", attachment=keys[0]))]
        )
        with self.store.db:
            self.store.db.execute("CREATE TABLE workspace_recovery(body TEXT)")
            self.store.db.execute(
                "INSERT INTO workspace_recovery VALUES(?)", (json.dumps(backup),)
            )
        reopened = Workspace(self.store.folder)
        self.addCleanup(reopened.close)
        self.assertEqual(json.loads(reopened.initial())["recoveryFiles"], 1)
        for token in keys:
            self.assertEqual(reopened.resolve(token).read_bytes(), b"abc")
        reopened.save(
            json.dumps(state([dict(id=1, p=0, t="retry", attachment=keys[1])]))
        )
        self.assertEqual(json.loads(reopened.initial())["recoveryFiles"], 0)

    def test_scan_worker_and_late_failures_are_reported_once(self):
        from qa.surface import app
        from PySide6.QtTest import QSignalSpy, QTest

        self.assertIsNotNone(app)
        bridge = CollectionBridge(None, self.refs)
        spy = QSignalSpy(bridge.listed)
        with patch(
            "shanji.desktop.collection_bridge.list_folders",
            side_effect=RuntimeError("io"),
        ):
            bridge.scan(7)
            for _ in range(150):
                if spy.count():
                    break
                QTest.qWait(20)
        self.assertEqual(spy.count(), 1)
        self.assertEqual(spy.at(0)[0], 7)
        self.assertTrue(json.loads(spy.at(0)[1])["error"])
        with patch.object(
            self.refs, "roots", side_effect=sqlite3.OperationalError("busy")
        ):
            bridge._complete(bridge.sequence - 1, [], False)
            self.assertEqual(spy.count(), 1)
            bridge.request = 8
            bridge._complete(bridge.sequence, [], False)
            self.assertEqual(spy.count(), 2)
            self.assertEqual(spy.at(1)[0], 8)
            self.assertTrue(json.loads(spy.at(1)[1])["error"])

    def test_unicode_suffix_and_unsupported_content(self):
        token = self.bridge.begin("📎" * 90 + ".version.TXT")
        self.assertTrue(self.bridge.write(token, "YWJj", True))
        saved = self.store.resolve(token)
        self.assertTrue(saved.name.endswith(".TXT"))
        self.assertLess(len(str(saved).encode("utf-16-le")) // 2, 260)
        self.assertFalse(
            self.bridge.write(self.bridge.begin("文" * 160 + ".txt"), "JVBERi0=", True)
        )
