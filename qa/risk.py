"""Run from repository root with python -m unittest qa.risk -v."""
import base64
import ctypes
import itertools
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QRect
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from shanji.desktop.docking import nearest, place
from shanji.storage.workspace import Workspace
from shanji.windows.hook import HotClick

app = QApplication.instance() or QApplication([])


def document(title="首条"):
    return json.dumps(dict(version=1, projects=["甲"], items=[dict(id=1, t=title, p=0)],
                           history=[], project=0, tab=0, serial=2, pinnedIds=[0],
                           usedIds=[0], mod="Alt"))


class Risk(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def workspace(self):
        store = Workspace(self.root)
        self.addCleanup(store.close)
        return store

    def test_snap_boundaries(self):
        for origin in (0, -1920):
            area = QRect(origin, 0, 1920, 1040)
            for distance in (15, 16, 17):
                for side, x, y in (("left", distance, 120), ("right", 1564-distance, 120),
                                   ("top", 500, distance), ("bottom", 500, 468-distance)):
                    rect = QRect(x+origin, y, 356, 572)
                    with self.subTest(origin=origin, distance=distance, side=side):
                        edge = nearest(rect, area)
                        self.assertEqual(edge, side if distance <= 16 else "")
                        expected = 0 if edge else distance
                        self.assertEqual(abs(getattr(place(rect, area, edge), side)()
                                             - getattr(area, side)()), expected)

    def test_modifier_matrix(self):
        # Invoke only the callback, never install a global hook or send mouse events.
        pt = wintypes.POINT(-80, 50)
        addr = ctypes.addressof(pt)
        for name, code in (("Alt", 18), ("Control", 17), ("Shift", 16)):
            for enabled, own, extra in itertools.product((True, False), (True, False),
                                                          (None, 91, 92, 16, 17, 18, "absent")):
                if extra == code:
                    continue
                hook = HotClick()
                hook.enabled, hook.modifier = enabled, name
                spy = QSignalSpy(hook.clicked)
                keys = set() if extra == "absent" else {extra, code}
                def owner(hwnd, ptr):
                    ptr._obj.value = os.getpid() if own else os.getpid() + 1
                with self.subTest(name=name, enabled=enabled, own=own, extra=extra), \
                     patch("shanji.windows.hook.key", side_effect=lambda k: 0x8000 if k in keys else 0), \
                     patch("shanji.windows.hook.at", return_value=1), \
                     patch("shanji.windows.hook.owner", side_effect=owner), \
                     patch("shanji.windows.hook.chain", return_value=0):
                    expected = int(enabled and not own and extra is None)
                    self.assertEqual(hook.mouse(0, 0x201, addr), 0)
                    self.assertEqual(hook.mouse(0, 0x202, addr), 0)
                    self.assertEqual(hook.mouse(0, 0x204, addr), expected)
                    self.assertEqual(hook.mouse(0, 0x205, addr), expected)
                    self.assertEqual(hook.mouse(0, 0x205, addr), 0)
                    self.assertEqual(spy.count(), expected)
                    if expected:
                        self.assertEqual(spy.at(0), [-80, 50])

    def test_lock_rollback_and_retry(self):
        store = self.workspace()
        store.save(document())
        blocker = sqlite3.connect(self.root / "shanji.sqlite3")
        try:
            blocker.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError):
                store.save(document("第二条"))
            self.assertEqual(store.data, json.loads(document()))
            self.assertEqual(blocker.execute("SELECT body FROM workspace").fetchone()[0], document())
        finally:
            blocker.close()
        store.save(document("第二条"))
        self.assertEqual(self.workspace().data, json.loads(document("第二条")))

    def test_same_name_chunk_boundaries(self):
        store = self.workspace()
        saved = {}
        step = 768 * 1024
        for size in (0, 1, step-1, step, step+1, 2*step):
            token = store.start_file("报告📎.txt")
            data = b"x" * size
            for i in range(0, max(size, 1), step):
                store.append(token, base64.b64encode(data[i:i+step]).decode(), i+step >= size)
            saved[token] = data
        self.assertEqual(len(saved), 6)
        reader = self.workspace()
        for token, data in saved.items():
            self.assertEqual(reader.resolve(token).read_bytes(), data)

    def test_bad_chunk_cleanup(self):
        store = self.workspace()
        token = store.start_file("CON.txt")
        store.append(token, "eA==", False)
        for invalid in ("!!", "A"*1500001):
            with self.assertRaises(ValueError):
                store.append(token, invalid, True)
            self.assertIsNone(store.resolve(token))
        store.close()
        self.assertFalse((store.files / token).exists())

    def test_abort_only_discards_its_own_unfinished_copy(self):
        store = self.workspace()
        failed = store.start_file("模拟附件.txt")
        intact = store.start_file("模拟附件.txt")
        store.append(failed, "eA==", False)
        store.append(intact, "YQ==", True)
        for token in (failed, failed, intact, "../"):
            store.abort(token)
        self.assertFalse((store.files / failed).exists())
        self.assertEqual(store.pending, {})
        self.assertEqual(store.resolve(intact).read_bytes(), b"a")

    def test_crash_partial_invisible(self):
        code = """from shanji.storage.workspace import Workspace
import sys, os
store = Workspace(sys.argv[1])
token = store.start_file("partial.dat")
store.append(token, "eA==", False)
print(token, flush=True)
os._exit(71)
"""
        child = subprocess.run([sys.executable, "-c", code, str(self.root)],
                               capture_output=True, text=True, timeout=15)
        self.assertEqual(child.returncode, 71, child.stderr)
        token = child.stdout.strip()
        self.assertRegex(token, "^[a-f0-9]{32}$")
        result = self.workspace().resolve(token)
        self.assertIsNone(result and result.name, "Uncommitted file resolved after crash")
        self.assertEqual((self.root / "attachments" / token / ".upload-part").read_bytes(), b"x")

    def test_invalid_history_rejected_before_commit(self):
        store = self.workspace()
        store.save(document())
        bad = json.loads(document())
        bad["history"] = [{"t": "测试", "value": "damaged"}]
        try:
            store.save(json.dumps(bad))
        except ValueError:
            self.assertEqual(self.workspace().data, json.loads(document()))
            return
        try:
            self.workspace().initial()
        except Exception as exc:
            self.fail(f"Invalid history committed, reopen preview failed with {type(exc).__name__}")
        self.fail("Invalid history committed")

    def test_legacy_history_recovery_preserves_original(self):
        store = self.workspace()
        token = store.start_file("simulated.png")
        store.append(token, "eA==", True)
        data = json.loads(document())
        data["history"] = [
            {"t": "模拟异常", "value": "damaged", "src": "示例"},
            {"t": "模拟图片", "value": {"t": "模拟图片", "k": "img", "attachment": token}},
            {"t": "手动记忆"},
        ]
        original = json.dumps(data, ensure_ascii=False, indent=2)
        with store.db:
            store.db.execute("INSERT INTO workspace VALUES (1, ?)", (original,))
        recovered = self.workspace()
        initial = json.loads(recovered.initial())
        data["history"][0]["value"] = None
        self.assertEqual(initial["data"], data)
        self.assertEqual(initial["previews"][token], recovered.resolve(token).as_uri())
        self.assertEqual(self.workspace().data, data)
        self.assertEqual(store.db.execute("SELECT body FROM workspace_recovery").fetchall(),
                         [(original,)])

    def test_failed_recovery_backup_leaves_original_active(self):
        store = self.workspace()
        data = json.loads(document())
        data["history"] = [{"t": "模拟异常", "value": []}]
        original = json.dumps(data)
        with store.db:
            store.db.execute("INSERT INTO workspace VALUES (1, ?)", (original,))
            store.db.execute("CREATE TABLE workspace_recovery(body TEXT CHECK(0))")
        with self.assertRaises(sqlite3.IntegrityError):
            Workspace(self.root)
        self.assertEqual(store.db.execute("SELECT body FROM workspace").fetchone(), (original,))

    def test_malformed_attachment_rejected_in_cards_and_history(self):
        store = self.workspace()
        store.save(document())
        for token in (["bad"], {"key": 42}, "", "not-a-token"):
            for location in ("items", "history"):
                with self.subTest(token=token, location=location):
                    data = json.loads(document())
                    card = dict(data["items"][0], k="img", attachment=token)
                    if location == "items":
                        data["items"][0] = card
                    else:
                        data["history"] = [{"t": "模拟截图", "value": card}]
                    with self.assertRaises(ValueError):
                        store.save(json.dumps(data))
        self.assertEqual(self.workspace().data, json.loads(document()))

    def test_legacy_attachment_repair_keeps_card_contents(self):
        store = self.workspace()
        data = json.loads(document())
        item = data["items"][0]
        item.update(k="img", attachment=["bad"], sub="模拟截图", todo=True, star=True)
        snapshot = dict(item, attachment={"bad": True})
        token = store.start_file("good.png")
        store.append(token, "eA==", True)
        data["history"] = [{"t": item["t"], "value": snapshot},
                           {"t": "模拟完整件", "value": dict(item, attachment=token)}]
        original = json.dumps(data)
        with store.db:
            store.db.execute("INSERT INTO workspace VALUES (1, ?)", (original,))
        del item["attachment"], snapshot["attachment"]
        recovered = self.workspace()
        self.assertEqual(json.loads(recovered.initial()),
                         {"data": data, "previews": {token: recovered.resolve(token).as_uri()},
                          "recoveryFiles": 0, "repairedFields": 2})
        self.assertEqual(self.workspace().data, data)
        self.assertEqual(store.db.execute("SELECT body FROM workspace_recovery").fetchall(),
                         [(original,)])
