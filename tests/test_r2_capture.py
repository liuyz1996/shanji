"""PY-02: source isolation, bounded readers and late request handling."""

from threading import Event
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from shanji.services.capture import CaptureService
from shanji.services.clipboard import Clip


app = QApplication.instance() or QApplication([])


class CaptureLifetime(unittest.TestCase):
    def wait(self, condition):
        for _ in range(200):
            QTest.qWait(10)
            if condition():
                return
        self.fail("timed out waiting for synthetic worker")

    def observe(self, reader):
        seen = []
        service = CaptureService(reader, timeout_ms=200)
        service.ready.connect(lambda value, point: seen.append((point.x(), value)))
        return service, seen

    def point_blocked(self, cancel):
        entered, release = Event(), Event()
        starts = []

        def read(x, y):
            starts.append(x)
            if x == 1:
                entered.set()
                release.wait(10)
            return "selected"

        service, seen = self.observe(read)
        try:
            service.request(1, 1, QPoint(1, 1))
            self.assertTrue(entered.wait(1))
            if cancel:
                service.cancel()
            self.wait(lambda: service.active is None)
            seen.clear()
            for x in (2, 3):
                service.request_clipboard(Clip("text", "new"), QPoint(x, 1))
                self.wait(lambda: service.active is None)
            self.assertEqual(seen, [(2, Clip("text", "new")), (3, Clip("text", "new"))])
            # No replacement point workers are launched while a point read is stuck.
            service.request(4, 4, QPoint(4, 4))
            self.wait(lambda: service.active is None)
            self.assertEqual(starts, [1])
        finally:
            release.set()
            self.wait(lambda: not service.lock.locked())
        service.request(5, 5, QPoint(5, 5))
        self.wait(lambda: service.active is None)
        self.assertNotIn((1, "selected"), seen)
        self.assertEqual(seen[-1], (5, "selected"))

    def test_cancelled_point_does_not_block_clipboard(self):
        self.point_blocked(True)

    def test_timed_out_point_does_not_block_clipboard(self):
        self.point_blocked(False)

    def test_cancelled_clipboard_does_not_block_point(self):
        service, seen = self.observe(lambda x, y: "point")
        entered, release, done = Event(), Event(), Event()

        def blocked(snapshot):
            entered.set()
            release.wait(10)
            done.set()
            return snapshot

        with patch("shanji.services.capture.prepare", side_effect=blocked) as prepare:
            try:
                service.request_clipboard(Clip("text", "old"), QPoint(1, 1))
                self.assertTrue(entered.wait(1))
                service.cancel()
                service.request(2, 2, QPoint(2, 2))
                self.wait(lambda: service.active is None)
                self.assertEqual(seen, [(2, "point")])
                service.request_clipboard(Clip("text", "more"), QPoint(3, 3))
                self.wait(lambda: service.active is None)
                self.assertEqual(prepare.call_count, 1)
                self.assertEqual(seen[-1], (3, Clip("error", "busy")))
            finally:
                release.set()
                self.assertTrue(done.wait(1))
                QTest.qWait(50)
        service.request_clipboard(Clip("text", "new"), QPoint(4, 4))
        self.wait(lambda: service.active is None)
        self.assertEqual(seen[-1], (4, Clip("text", "new")))
        self.assertNotIn((1, Clip("text", "old")), seen)

    def test_launch_failure_allows_clean_retry(self):
        service, seen = self.observe(lambda x, y: "point")
        with (
            patch("threading.Thread.start", side_effect=RuntimeError("synthetic")),
            self.assertLogs("shanji.services.capture", "ERROR"),
        ):
            service.request_clipboard(Clip("text", "new"), QPoint(1, 1))
        self.assertEqual(seen, [(1, Clip("error", "busy"))])
        service.request_clipboard(Clip("text", "retry"), QPoint(2, 2))
        self.wait(lambda: service.active is None)
        self.assertEqual(seen[-1], (2, Clip("text", "retry")))
