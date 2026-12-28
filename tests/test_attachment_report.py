"""Inspect synthetic backups without opening a live application workspace."""

import json
import sqlite3
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.attachment_report import inspect_copy


class AttachmentReport(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.db = self.folder / "shanji.sqlite3"
        self.root = self.folder / "attachments"
        self.root.mkdir()
        self.keys = [f"{i:012x}" + "a" * 20 for i in range(7)]
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE workspace (body TEXT)")
            db.execute("CREATE TABLE workspace_recovery (body TEXT)")
            db.execute(
                "CREATE TABLE attachment_manifest (id TEXT,name TEXT,size INT,committed INT)"
            )
            data = json.dumps(
                {
                    "items": [{"attachment": self.keys[0], "t": "secret-pricing"}],
                    "history": [{"value": {"attachment": self.keys[1]}}],
                }
            )
            db.execute("INSERT INTO workspace VALUES(?)", (data,))
            recovery = json.dumps(
                {"items": [{"attachment": self.keys[2]}], "history": []}
            )
            db.execute("INSERT INTO workspace_recovery VALUES(?)", (recovery,))
            for i in (0, 2, 3, 4):
                db.execute(
                    "INSERT INTO attachment_manifest VALUES(?,?,?,?)",
                    (self.keys[i], "secret.txt", 3, int(i != 3)),
                )
        db.close()

    def sample(self, i, name="secret.txt", content=b"abc"):
        place = self.root / self.keys[i]
        place.mkdir(exist_ok=True)
        (place / name).write_bytes(content)

    def fingerprint(self):
        return {
            p.relative_to(self.folder): sha256(p.read_bytes()).hexdigest()
            for p in self.folder.rglob("*")
            if p.is_file()
        }

    def test_audit_is_read_only_and_does_not_reveal_names(self):
        self.sample(0)
        self.sample(1)
        self.sample(1, "secret-second.txt")
        self.sample(2, content=b"other-size")
        self.sample(3, name=".upload-part")
        self.sample(5)
        (self.root / "unknown").mkdir()
        prior = self.fingerprint()
        report = inspect_copy(self.folder)
        self.assertEqual(prior, self.fingerprint())
        self.assertNotIn("secret", json.dumps(report))
        self.assertEqual(report["warnings"], {"unrecognized_entry": 1})
        rows = report["entries"]
        self.assertEqual(report["total"], 6)
        self.assertEqual(
            [r["check"] for r in rows],
            [
                "名称和长度匹配",
                "多个候选",
                "与清单不符",
                "存在临时分块",
                "缺少副本",
                "旧副本无清单",
            ],
        )
        self.assertEqual(rows[1]["sources"], ["当前历史"])
        self.assertEqual(rows[2]["sources"], ["恢复备份"])
        self.assertFalse(rows[3]["sources"])
        self.assertEqual(rows[3]["state"], "未确认")

    def test_never_creates_a_database_and_refuses_incomplete_copies(self):
        absent = self.folder / "empty"
        absent.mkdir()
        with self.assertRaises(OSError):
            inspect_copy(absent)
        self.assertEqual(list(absent.iterdir()), [])
        (self.folder / "shanji.sqlite3-wal").write_bytes(b"synthetic")
        with self.assertRaises(ValueError):
            inspect_copy(self.folder)

    def test_missing_manifest_and_unreadable_history_are_not_repaired(self):
        with sqlite3.connect(self.db) as db:
            db.execute("DROP TABLE attachment_manifest")
            db.execute("INSERT INTO workspace_recovery VALUES('invalid snapshot')")
        db.close()
        self.sample(0)
        prior = self.fingerprint()
        report = inspect_copy(self.folder)
        self.assertEqual(report["warnings"], {"invalid_snapshot": 1})
        self.assertEqual(report["entries"][0]["state"], "无清单")
        self.assertEqual(prior, self.fingerprint())
