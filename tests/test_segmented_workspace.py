"""Release regressions for ordered partial transfers and version-1 readback."""

import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from shanji.file_policy import LocalFile
from shanji.storage import segments
from shanji.storage.references import StaleOfferError
from shanji.storage.workspace import Workspace, commit_snapshot


def example(n):
    rows = [
        {"id": i, "p": i % 2, "t": f'报价 {i} " 逗号, ] }} 🔌'} for i in range(1, n + 1)
    ]
    return {
        "version": 1,
        "items": rows,
        "history": [{"value": r, "t": r["t"]} for r in rows],
        "projects": ["甲", "乙"],
        "project": 0,
        "tab": 0,
        "serial": n + 1,
        "pinnedIds": [],
        "usedIds": [],
        "mod": "Alt",
        "paper": '[] {"a":"data"}',
    }


def transmit(data, previous):
    out = {"header": {k: v for k, v in data.items() if k not in ("items", "history")}}
    for key in ("items", "history"):
        sections = []
        for end in range(len(data[key]), 0, -segments.WIDTH):
            rows = data[key][max(0, end - segments.WIDTH) : end]
            old = getattr(previous, key) if previous else ()
            same = len(sections) < len(old) and tuple(rows) == old[len(sections)].rows
            sections.append(None if same else json.dumps(rows))
        out[key] = sections
    return out


class SegmentedWorkspace(TestCase):
    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.store = Workspace(path)
        self.addCleanup(self.store.close)
        self.expected = example(3357)
        self.store.save(json.dumps(self.expected))
        initial = json.loads(self.store.initial(segmented=True))
        self.assertEqual(initial["data"], self.expected)
        self.assertEqual(initial["blockSize"], segments.WIDTH)

    def edit(self, change):
        store = self.store
        request = segments.Edit(store.segments, json.dumps(change))
        result = commit_snapshot(store.db, store.references, store.attachments, request)
        store.accept_commit(result)

    def check(self):
        db = self.store.db
        kind, text = db.execute(
            "SELECT typeof(body),body FROM workspace WHERE id=1"
        ).fetchone()
        self.assertEqual(kind, "text")
        self.assertEqual(json.loads(text), self.expected)
        self.assertEqual(self.store.data, self.expected)
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_prepend_modify_remove_and_rollback(self):
        data = self.expected
        for i in range(257):
            row = {"id": data["serial"], "t": f"追加{i}", "p": 1}
            data["serial"] += 1
            data["items"].insert(0, row)
            data["history"].insert(0, {"t": row["t"], "value": row.copy()})
        data["items"][-1]["star"] = True
        diff = transmit(data, self.store.segments)
        self.assertLessEqual(sum(v is not None for v in diff["items"]), 4)
        self.edit(diff)
        self.check()
        data["items"].pop(1234)
        data["history"][-3]["value"]["t"] = "已编辑"
        data["tab"] = 2
        self.edit(transmit(data, self.store.segments))
        self.check()
        rejected = transmit(data, self.store.segments)
        rejected["items"][0] = json.dumps(
            [{"id": 3, "t": "duplicate", "p": 1}] * segments.WIDTH
        )
        with self.assertRaises(ValueError):
            self.edit(rejected)
        self.check()

    def test_bad_reuse_or_scope_cannot_replace_a_good_document(self):
        for key, value in [
            ("items", [None] * 100),
            ("history", [[]]),
            ("items", ["[]"]),
        ]:
            with self.subTest(field=key):
                edit = transmit(self.expected, self.store.segments)
                edit[key] = value
                with self.assertRaises(ValueError):
                    self.edit(edit)
        changes = transmit(self.expected, self.store.segments)
        changes["header"]["projects"] = ["甲"]
        with self.assertRaises(ValueError):
            self.edit(changes)
        self.check()

    def test_unknown_reference_and_moved_original_rejected(self):
        source = self.store.folder / "test.txt"
        source.write_bytes(b"sample")
        ref = self.store.references.offer(LocalFile.inspect(source))["ref"]
        self.expected["items"][0]["sourceRef"] = "c" * 32
        with self.assertRaises(ValueError):
            self.edit(transmit(self.expected, self.store.segments))
        self.expected["items"][0]["sourceRef"] = ref
        moved = source.rename(self.store.folder / "old.txt")
        with self.assertRaises(StaleOfferError):
            self.edit(transmit(self.expected, self.store.segments))
        self.assertNotIn("sourceRef", self.store.data["items"][0])
        moved.rename(source)
        self.edit(transmit(self.expected, self.store.segments))
        self.check()

    def test_read_only_failure_and_retry_keep_last_ack(self):
        current = self.store.segments
        self.expected["items"][1]["memo"] = "更正"
        changes = transmit(self.expected, current)
        self.store.db.execute("PRAGMA query_only=ON")
        try:
            with self.assertRaises(sqlite3.OperationalError):
                self.edit(changes)
        finally:
            self.store.db.execute("PRAGMA query_only=OFF")
        self.assertIs(current, self.store.segments)
        self.assertNotIn("memo", self.store.data["items"][1])
        self.edit(changes)
        self.check()

    def test_reload_does_not_reissue_an_old_base_or_mix_clients(self):
        from unittest.mock import patch
        from shanji.desktop.storage_bridge import StorageBridge

        bridge = StorageBridge(self.store, None)
        initial = json.loads(bridge.load())
        old = initial["generation"]
        stale = json.loads(json.dumps(self.expected))
        stale["items"][0]["t"] = "obsolete"
        request = json.dumps(transmit(stale, self.store.segments))
        self.expected["items"][0]["t"] = "confirmed-first"
        self.expected["items"][-1]["t"] = "confirmed-last"
        self.edit(transmit(self.expected, self.store.segments))
        now = json.loads(bridge.load())["generation"]
        self.assertGreater(now, old)
        self.assertEqual(json.loads(bridge.load())["generation"], now)
        with (
            patch.object(bridge.writer, "submit") as submit,
            self.assertLogs("shanji", "ERROR"),
        ):
            bridge.saveSegments(2, old, request)
            bridge.saveDeferred(3, json.dumps(stale), old)
            self.assertFalse(bridge.save(json.dumps(stale), old))
            self.assertFalse(bridge.saveView('{"project":0,"tab":1,"usedIds":[]}', old))
            submit.assert_not_called()
        self.check()
        bridge.writer.active = 7
        try:
            self.assertEqual(bridge.load(), "")
        finally:
            bridge.writer.active = None
        self.assertTrue(bridge.save(json.dumps(self.expected), now))
        self.assertIsNone(self.store.segments)
        next_load = json.loads(bridge.load())
        self.assertGreater(next_load["generation"], now)
        self.assertEqual(next_load["data"], self.expected)
        self.check()
