"""Synthetic rotating logs and local drops. No clipboard, hooks or external files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, current_thread, main_thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from shanji.desktop.file_view import FileView
from shanji.services.log_archive import LogArchive
from shanji.storage.references import LocalFile


NAME = "shanji_2026-12-12_12-30-01_123456_88.log"
app = QApplication.instance() or QApplication([])


def lines(start, stop):
    return "".join(f"2026-12-12 12:30:03 ERROR match {i}\n"
                   f"2026-12-12 12:30:03 INFO other {i}\n" for i in range(start, stop))


class Pagination(unittest.TestCase):
    def test_active_log_pages(self):
        for extra in (5, 60):
            with self.subTest(extra=extra), TemporaryDirectory() as folder:
                file = Path(folder, NAME)
                file.write_text(lines(0, 65))
                archive = LogArchive(folder, file)
                first = archive.entries(NAME, "error", "match")
                with file.open("a") as stream:
                    stream.write(lines(65, 65+extra))
                tail = archive.entries(NAME, "error", "match", 60)
                self.assertEqual([int(row["text"].split()[-1]) for row in first["rows"] + tail["rows"]],
                                 list(reversed(range(65))))
                self.assertFalse(tail["more"])
                refreshed = archive.entries(NAME, "error", "match")
                self.assertTrue(refreshed["rows"][0]["text"].endswith(f" {64+extra}"))

    def test_rotation_preserves_independent_identical_rows(self):
        with TemporaryDirectory() as folder:
            file = Path(folder, NAME)
            older = Path(folder, NAME+".1")
            older.write_text(lines(0, 1) * 2)
            file.write_text(lines(1, 61))
            archive = LogArchive(folder, file)
            self.assertTrue(archive.entries(NAME, "error")["more"])
            older.rename(Path(folder, NAME+".2"))
            file.rename(older)
            file.write_text(lines(61, 68))
            tail = archive.entries(NAME, "error", offset=60)
            self.assertEqual([row["text"].split()[-1] for row in tail["rows"]], ["0","0"])


class Drops(unittest.TestCase):
    def setUp(self):
        self.window = QWidget()
        self.window.js = Mock()
        self.window.storage = SimpleNamespace(store=SimpleNamespace(references=Mock()))
        self.window.exit_started = None
        self.window.smoke = True
        self.view = FileView(self.window)
        self.addCleanup(self.window.deleteLater)

    def test_slow_metadata_never_blocks_gui(self):
        inspected, release = Event(), Event()
        self.addCleanup(release.set)
        def blocked(path):
            inspected.set()
            self.assertIsNot(current_thread(), main_thread())
            release.wait(3)
            return LocalFile(path, 3, "test", 1)

        with patch.object(LocalFile, "inspect", side_effect=blocked):
            self.view._send([Path(f"test{i}.txt") for i in range(250)])
            self.assertTrue(inspected.wait(2))
            tick = []
            QTimer.singleShot(0, lambda: tick.append(True))
            QTest.qWait(20)
            self.assertTrue(tick)
            self.view.cancel_batch()
            release.set()
            QTest.qWait(100)
            self.window.storage.store.references.offer.assert_not_called()
