"""Archive tests use only a new temporary directory and synthetic log files."""
from datetime import datetime, timedelta
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shanji.services.log_archive import LogArchive


NAME = "shanji_2022-09-14_14-40-36_123456_188.log"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "logs"
        self.archive = LogArchive(self.folder, self.folder / NAME)
        self.assertFalse(self.folder.exists())

    def create(self, name=NAME, body=""):
        self.folder.mkdir(exist_ok=True)
        file = self.folder / name
        file.write_bytes(body.encode("utf-8"))
        return file

    def test_empty_missing_and_vanished(self):
        self.assertEqual(self.archive.sessions(), [])
        self.assertEqual(self.archive.old_files(7), [])
        with self.assertRaises(FileNotFoundError):
            self.archive.directory()
        with self.assertRaises(FileNotFoundError):
            self.archive.entries(NAME)
        empty = self.create()
        self.assertEqual(self.archive.directory(), self.folder)
        self.assertEqual(self.archive.entries(NAME), {"rows": [], "more": False, "truncated": False})
        empty.unlink()
        with self.assertRaises(FileNotFoundError):
            self.archive.path(NAME)

    def test_newest_first_across_rollovers_and_filtered_pages(self):
        first = self.create(body="2022-09-14 14:41:04,200 WARNING staged\n"
                                 "2022-09-14 14:41:05,220 CRITICAL 保存失败 op=SAVE-2")
        second = self.create(NAME + ".1", "2022-09-14 14:41:02,990 ERROR op=save-1 保存失败\r\n"
                                          "OSError code=28 | source.py:42\r\n"
                                          "2022-09-14 14:41:03,111 DEBUG detail\r\n")
        third = self.create(NAME + ".5", "2022-09-14 14:41:01 INFO older")
        self.assertEqual(self.archive.sessions(), [dict(id=NAME, stamp="2022-09-14 14:40:36",
            size=sum(p.stat().st_size for p in (first, second, third)), parts=3, current=True)])
        self.assertEqual(self.archive.path(NAME), first)
        page = self.archive.entries(NAME, "error", " Op=Save-", limit=1)
        self.assertEqual(page["rows"][0]["level"], "CRITICAL")
        self.assertTrue(page["more"])
        tail = self.archive.entries(NAME, "error", "保存失败", offset=1, limit=1)
        self.assertEqual(tail["rows"][0]["time"], "14:41:02")
        self.assertIn("OSError code=28", tail["rows"][0]["text"])
        self.assertFalse(tail["more"])
        self.assertEqual([r["level"] for r in self.archive.entries(NAME)["rows"]],
                         ["CRITICAL", "WARNING", "DEBUG", "ERROR", "INFO"])
        self.assertEqual(len(self.archive.entries(NAME, "warning")["rows"]), 1)
        self.assertEqual(self.archive.entries(NAME, query="missing")["rows"], [])
        first.unlink()
        self.assertEqual(self.archive.path(NAME), second)

    def test_exact_names_current_first_and_test_run_isolation(self):
        current = self.create(NAME.replace("shanji", "smoke"))
        self.create(NAME)
        newer = self.create(NAME.replace("123456", "123457"))
        for name in ("other.log", NAME + ".0", NAME + ".6", NAME + ".10", NAME + ".1.log",
                     NAME + ".exe", NAME + ".log", NAME.replace("188", "abc"),
                     NAME.replace("09-14", "02-30"), NAME.replace("shanji", "reference"),
                     NAME.replace("188", "190").replace("shanji", "smoke")):
            self.create(name)
        archive = LogArchive(self.folder, current)
        self.assertEqual([s["id"] for s in archive.sessions()], [current.name, newer.name, NAME])
        self.assertEqual(len(self.archive.sessions()), 2)
        self.assertEqual(len(LogArchive(self.folder, self.root / current.name).sessions()), 2)
        for fake in ("../" + NAME, NAME + ".1", current.name, str(self.folder / NAME),
                     NAME + "\n", None, "other.log", NAME + ":stream"):
            with self.subTest(fake=fake), self.assertRaises(ValueError):
                self.archive.path(fake)
            with self.subTest(fake=fake), self.assertRaises(ValueError):
                self.archive.entries(fake)

    def test_cleanup_uses_both_timestamps_and_excludes_active_set(self):
        old_time = (datetime.now() - timedelta(days=60)).timestamp()
        old = NAME.replace("188", "189")
        recent = datetime.now().strftime("shanji_%Y-%m-%d_%H-%M-%S_%f_190.log")
        for name in (NAME, NAME + ".1", old, old + ".2", recent, "unrelated.txt"):
            os.utime(self.create(name), (old_time, old_time))
        self.create(old + ".1")
        self.assertCountEqual(self.archive.old_files(30), [self.folder / old, self.folder / (old + ".2")])
        self.assertEqual(len(list(self.folder.iterdir())), 7)
        for days in (0, -1, None, True, "7", 36501):
            with self.assertRaises(ValueError):
                self.archive.old_files(days)

    def test_bounded_index_preserves_the_current_session_and_all_its_parts(self):
        self.create()
        for part in range(1, 6):
            self.create(NAME + "." + str(part))
        recent = [self.create(NAME.replace("123456", str(200000 + n))) for n in range(24)]
        with patch("shanji.services.log_archive._SESSIONS", 2):
            current, newest = self.archive.sessions()
        self.assertEqual(current["parts"], 6)
        self.assertTrue(current["current"])
        self.assertEqual(newest["id"], recent[-1].name)

    def test_reparse_points_are_excluded_from_preview(self):
        file = self.create(NAME.replace("188", "189"))
        timestamp = (datetime.now() - timedelta(days=90)).timestamp()
        os.utime(file, (timestamp, timestamp))
        self.assertEqual(self.archive.old_files(30), [file])
        original = os.lstat

        def lstat(path, *args, **kwargs):
            info = original(path, *args, **kwargs)
            if Path(path) == file:
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=1, st_file_attributes=0x400)
            return info

        with patch("os.lstat", side_effect=lstat):
            self.assertEqual(self.archive.old_files(30), [])
            self.assertEqual(self.archive.sessions(), [])
            with self.assertRaises(FileNotFoundError):
                self.archive.path(file.name)

    def test_links_and_file_substitutions_are_not_read(self):
        external = self.root / "mock-target"
        external.write_text("external", encoding="utf-8")
        self.folder.mkdir()
        inside = self.folder / NAME
        os.link(external, inside)
        self.assertEqual(self.archive.sessions(), [])
        with self.assertRaises(FileNotFoundError):
            self.archive.entries(NAME)
        inside.unlink()
        original = self.create(body="test")
        with patch("os.fstat", return_value=external.stat()), self.assertRaises(OSError):
            self.archive.entries(NAME)
        original.unlink()
        try:
            inside.symlink_to(external)
        except OSError:
            # Windows can disallow creating symlinks without Developer Mode.
            with patch("shanji.services.log_archive._linked", return_value=True), \
                    self.assertRaises(PermissionError):
                self.archive.sessions()
        else:
            self.assertEqual(self.archive.sessions(), [])
            with self.assertRaises(FileNotFoundError):
                self.archive.path(NAME)

    def test_limits_and_partial_utf8(self):
        self.create(body="2022-09-14 14:41:02,990 INFO " + "x"*9000)
        self.assertTrue(self.archive.entries(NAME)["truncated"])
        self.assertLessEqual(len(self.archive.entries(NAME)["rows"][0]["text"]), 8192)
        self.create().write_bytes(b"x"*100 + b"\n2022-09-14 14:41:03 INFO \xe4\xaa")
        with patch("shanji.services.log_archive._MAX_BYTES", 60):
            page = self.archive.entries(NAME)
        self.assertTrue(page["truncated"])
        self.assertEqual(page["rows"][0]["time"], "14:41:03")
        for args in (dict(query="x"*257), dict(limit=101), dict(limit=False), dict(offset=-1),
                     dict(query=None), dict(level="debug"), dict(level=[])):
            with self.assertRaises(ValueError):
                self.archive.entries(NAME, **args)
