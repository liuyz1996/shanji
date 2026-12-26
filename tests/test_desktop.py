"""Run with python -m unittest discover -s tests. No clicks sent to other apps."""
import ctypes as c
import logging
import tempfile
import unittest
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QPoint, QLockFile
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from shanji.diagnostics import handler_for
from shanji.services.capture import CaptureService
from shanji.services.shortcuts import ShortcutCheck
from shanji.windows.hook import HotClick

app = QApplication.instance() or QApplication([])


class Tests(unittest.TestCase):
    def setUp(self):
        self.hook = HotClick()
        self.check = ShortcutCheck(self.hook)

    def test_probe_only_swallows_matching_click_and_never_imports(self):
        clicks = QSignalSpy(self.hook.clicked)
        self.check.begin("Control")
        self.assertEqual(self.hook.modifier, "Alt")
        pt = wintypes.POINT(1, 2)
        with patch("shanji.windows.hook.key", side_effect=lambda k: 0x8000 if k == 17 else 0), \
             patch("shanji.windows.hook.external", return_value=True), \
             patch("shanji.windows.hook.chain", return_value=17):
            self.assertEqual(self.hook.mouse(0, 0x204, c.addressof(pt)), 1)
            self.assertEqual(self.hook.mouse(0, 0x205, c.addressof(pt)), 1)
        app.processEvents()
        self.assertEqual(clicks.count(), 0)
        self.assertEqual(self.hook.modifier, "Control")
        self.assertIsNone(self.hook.probe)

    def test_timeout_cancel_and_stale_signal(self):
        self.check.begin("Shift")
        old = self.hook.probe[0]
        self.check.timeout()
        self.check.begin("Control")
        self.check.confirm(old)
        self.check.cancel()
        self.assertEqual(self.hook.modifier, "Alt")
        self.assertIsNone(self.hook.probe)

    def test_disabled_hook(self):
        self.hook.enabled = False
        spy = QSignalSpy(self.check.feedback)
        self.check.begin("Alt")
        self.assertEqual(spy.at(0)[0], "disabled")
        self.assertIsNone(self.hook.probe)

    def test_plain_click_tracking_is_limited_to_the_picker(self):
        pressed = QSignalSpy(self.hook.outside_pressed)
        clicked = QSignalSpy(self.hook.outside_clicked)
        pt = wintypes.POINT(20, 42)
        addr = c.addressof(pt)
        def send(*messages):
            for message in messages:
                self.assertEqual(self.hook.mouse(0, message, addr), 17)
        with patch("shanji.windows.hook.key", return_value=0), \
             patch("shanji.windows.hook.external", return_value=True) as external, \
             patch("shanji.windows.hook.chain", return_value=17):
            send(0x201, 0x200, 0x202, 0x204, 0x205, 0x207, 0x208)
            external.assert_not_called()
            self.hook.watch_picker(True)
            send(0x201)
            self.hook.watch_picker(False)
            self.hook.watch_picker(True)
            send(0x202, 0x205, 0x20A)
            self.assertEqual(clicked.count(), 0)
            send(0x201)
            pt.x += 1
            send(0x200, 0x202)
            self.assertEqual((pressed.count(), clicked.count()), (2, 1))
            self.hook.watch_picker(False)
            external.reset_mock()
            send(0x201, 0x202)
            external.assert_not_called()

    def test_left_click_never_confirms_a_shortcut_probe(self):
        self.check.begin("Shift")
        try:
            with patch("shanji.windows.hook.key", side_effect=lambda k: 0x8000 if k == 16 else 0), \
                 patch("shanji.windows.hook.external", return_value=True), \
                 patch("shanji.windows.hook.chain", return_value=17):
                pt = wintypes.POINT(5, 8)
                for message in (0x201, 0x202):
                    self.assertEqual(self.hook.mouse(0, message, c.addressof(pt)), 17)
                app.processEvents()
                self.assertIsNotNone(self.hook.probe)
                self.assertEqual(self.hook.modifier, "Alt")
        finally:
            self.check.cancel()

    def test_stale_capture_is_ignored(self):
        service = CaptureService(lambda x, y: "")
        spy = QSignalSpy(service.ready)
        service.active = (2, QPoint(3, 4), 0)
        service.finish(1, "old", "ok")
        service.finish(2, "new", "ok")
        service.finish(2, "", "timeout")
        self.assertEqual(spy.count(), 1)
        self.assertEqual(spy.at(0)[0], "new")

    def test_error_logging_and_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.log"
            handler = handler_for(path, 512)
            logger = logging.Logger("test")
            logger.addHandler(handler)
            try:
                for _ in range(40):
                    logger.info("rotation test")
                try:
                    raise RuntimeError("secret-selection")
                except RuntimeError:
                    logger.exception("capture.error")
            finally:
                handler.close()
            result = path.read_text(encoding="utf-8")
            self.assertIn("RuntimeError", result)
            self.assertIn("test_desktop.py", result)
            self.assertNotIn("secret-selection", result)
            self.assertTrue(path.with_suffix(".log.1").exists())
            self.assertLessEqual(len(list(Path(d).glob("*"))), 6)

    def test_duplicate_lock(self):
        with tempfile.TemporaryDirectory() as d:
            name = str(Path(d) / "desktop.lock")
            first, second = QLockFile(name), QLockFile(name)
            self.assertTrue(first.tryLock(0))
            try:
                self.assertFalse(second.tryLock(0))
            finally:
                first.unlock()

    def test_reader_error_falls_back_once(self):
        def fail(x, y):
            raise ValueError("private-text")
        service = CaptureService(fail)
        spy = QSignalSpy(service.ready)
        with self.assertLogs("shanji.services.capture", "WARNING"):
            service.request(1, 1, QPoint())
            from PySide6.QtCore import QEventLoop, QTimer
            loop = QEventLoop()
            service.ready.connect(loop.quit)
            QTimer.singleShot(1000, loop.quit)
            loop.exec()
        self.assertEqual(spy.count(), 1)
        self.assertEqual(spy.at(0)[0], "")
