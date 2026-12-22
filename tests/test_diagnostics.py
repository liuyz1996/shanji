"""Code-location, redaction and event loop tests. No global hooks or personal data."""
from contextlib import contextmanager
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QWidget

from shanji.desktop.docking import Dock
from shanji.desktop.health import UiWatchdog
from shanji.diagnostics import LOG, current_number, handler_for, operation, set_debug, trace_call
from shanji.services.capture import CaptureService

app = QApplication.instance() or QApplication([])


@contextmanager
def trace_file():
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "test.log"
        handler = handler_for(path)
        level = LOG.level
        LOG.setLevel(logging.INFO)
        LOG.addHandler(handler)
        try:
            yield path
        finally:
            LOG.removeHandler(handler)
            LOG.setLevel(level)
            handler.close()


@trace_call
def action(value):
    if value:
        raise RuntimeError(value)
    return "private-result"


class Diagnostics(unittest.TestCase):
    def test_code_locations_chain_and_cached_trace_are_safe(self):
        with trace_file() as path:
            try:
                try:
                    raise OSError(28, "private-message", "private-name.txt")
                except OSError as cause:
                    raise ValueError("private-body") from cause
            except ValueError:
                LOG.exception("test.error")
            record = LOG.makeRecord("shanji", logging.ERROR, __file__, 75, "test.cached",
                                    (), None, func="example")
            record.exc_text = "private-cached-trace"
            record.stack_info = "private-source-line"
            LOG.handle(record)
            log = path.read_text("utf-8")
        self.assertEqual(len(log.splitlines()), 2)
        self.assertRegex(log, r"test_diagnostics.py:\d+ test_code_locations_chain_and_cached_trace_are_safe")
        self.assertIn("ValueError", log)
        self.assertIn("caused_by=OSError errno=28", log)
        self.assertNotIn("private-", log)
        self.assertNotIn(str(Path(__file__).parent), log)

    def test_trace_switch_and_nested_operations(self):
        with trace_file() as path:
            self.assertEqual(action(None), "private-result")
            self.assertFalse(path.read_text("utf-8"))
            set_debug(True)
            with operation("capture", 8):
                with operation("save") as number:
                    self.assertIsNone(current_number("capture"))
                    self.assertEqual(action(None), "private-result")
                self.assertEqual(current_number("capture"), 8)
                with self.assertRaisesRegex(RuntimeError, "private-input"):
                    action("private-input")
            set_debug(False)
            action(None)
            text = path.read_text("utf-8")
        self.assertEqual(text.count("call.enter"), 2)
        self.assertEqual(text.count("call.exit"), 2)
        self.assertRegex(text, rf"op=save-{number} .*test_diagnostics.py:\d+ action .*status=returned")
        self.assertRegex(text, r"op=capture-8 .*status=raised elapsed_ms=")
        self.assertNotIn("private-", text)
        self.assertIsNone(current_number("capture"))

    def test_normal_mode_only_writes_recent_calls_on_error(self):
        with trace_file() as path, operation("save", 24):
            for _ in range(16):
                action(None)
            LOG.info("test.success")
            LOG.error("test.fault")
            lines = path.read_text("utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertNotIn("recent_calls=", lines[0])
        self.assertIn("recent_calls=save-24/", lines[1])
        self.assertEqual(lines[1].count(" in action@"), 12)
        self.assertNotIn("private-result", lines[1])

    def test_unhandled_exceptions_are_safe_in_a_separate_process(self):
        code = """
import sys, threading, types
from shanji.diagnostics import configure
configure('desktop')
def fail():
    raise LookupError('private-detail')
worker = threading.Thread(target=fail, name='private-thread')
worker.start()
worker.join()
try:
    fail()
except Exception:
    kind, value, tb = sys.exc_info()
    sys.unraisablehook(types.SimpleNamespace(exc_type=kind, exc_value=value, exc_traceback=tb))
fail()
"""
        with tempfile.TemporaryDirectory() as root:
            result = subprocess.run([sys.executable, "-c", code], capture_output=True,
                                    env={**os.environ, "LOCALAPPDATA": root}, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            path, = (Path(root) / "Shanji/logs").glob("*.log")
            text = path.read_text("utf-8")
        for event in ("python.unhandled", "thread.unhandled", "callback.unhandled"):
            self.assertRegex(text, re.escape(event) + r" .*LookupError")
        self.assertNotIn("private-", text)
        self.assertNotIn(root, text)

    def test_capture_correlates_worker_and_late_cancellation(self):
        started, unblock = threading.Event(), threading.Event()

        def read(x, y):
            started.set()
            unblock.wait(2)
            return "private-content"

        service = CaptureService(read)
        spy = QSignalSpy(service.ready)
        with trace_file() as path:
            service.request(34567, 12345, QPoint())
            try:
                self.assertTrue(started.wait(1))
                service.cancel()
            finally:
                unblock.set()
            for _ in range(100):
                QTest.qWait(10)
                text = path.read_text("utf-8")
                # The worker posts its reply before writing the completion log.
                # Either line can reach the log first under parallel test load.
                if "capture.late_result" in text and "capture.read_end" in text:
                    break
        self.assertEqual(spy.count(), 0)
        for event in ("capture.start", "capture.read_end", "status=cancelled", "capture.late_result"):
            self.assertRegex(text, r"op=capture-1 .*" + re.escape(event))
        self.assertIn("UIAutomation:", text)
        self.assertNotIn("private-content", text)
        self.assertNotIn("34567, 12345", text)

    def test_worker_launch_failure_releases_capture_lock(self):
        service = CaptureService(lambda x, y: "")
        ready = QSignalSpy(service.ready)
        with trace_file() as path, patch("threading.Thread.start", side_effect=RuntimeError("private-failure")):
            service.request(0, 0, QPoint())
            self.assertFalse(service.lock.locked())
            self.assertIsNone(service.active)
            self.assertEqual(ready.count(), 1)
            text = path.read_text("utf-8")
        self.assertIn("capture.worker_start_failed", text)
        self.assertNotIn("private-failure", text)

    def test_capture_delivery_is_queued_before_slow_completion_log(self):
        writing, resume, finished = threading.Event(), threading.Event(), threading.Event()

        def slow_log(message, *args):
            if message.startswith("capture.read_end"):
                writing.set()
                resume.wait(3)
                finished.set()

        service = CaptureService(lambda x, y: "sample", timeout_ms=1000)
        ready = QSignalSpy(service.ready)
        with patch("shanji.services.capture.log.info", side_effect=slow_log):
            service.request(0, 0, QPoint())
            try:
                self.assertTrue(writing.wait(1))
                self.assertTrue(ready.count() or ready.wait(500))
                self.assertEqual(ready.at(0)[0], "sample")
            finally:
                resume.set()
                finished.wait(1)

    def test_invalid_dock_setting_cannot_be_logged_as_a_direction(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "window.ini").write_text("[General]\nside=private-value\n", encoding="utf-8")
            window = QWidget()
            window.reopen = lambda: None
            dock = Dock(window, root)
            dock.poll.stop()
            self.assertEqual(dock.side, "")
            dock.side = "private-value"
            self.assertFalse(dock.can_fold())

    def test_stalled_loop_reports_once_and_recovers(self):
        monitor = UiWatchdog(app, interval_ms=20, threshold=.25)
        with trace_file() as path:
            monitor.start()
            try:
                # Hold this test's Qt loop, not the desktop or other processes.
                time.sleep(.5)
                QTest.qWait(150)
            finally:
                monitor.stop()
            text = path.read_text("utf-8")
        self.assertFalse(monitor.worker.is_alive())
        self.assertEqual(text.count("ui.heartbeat_late"), 1)
        self.assertEqual(text.count("ui.heartbeat_resumed"), 1)
        self.assertIn("test_stalled_loop_reports_once_and_recovers", text)
        self.assertNotIn(str(Path(__file__).parent), text)
