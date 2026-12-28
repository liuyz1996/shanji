"""Synthetic delayed file checks. Never open a real chooser or use a user library."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness, app
from shanji.desktop.collection_bridge import CollectionBridge
from shanji.storage.references import LocalFile


def until(predicate, timeout=5):
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        if predicate():
            return
        QTest.qWait(10)
    raise AssertionError("No result before deadline")


class BackgroundOffers(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(app)
        self.files = {f"{i:032x}": object() for i in range(250)}
        self.bridge = CollectionBridge(None, SimpleNamespace(pending=self.files))
        self.addCleanup(self.bridge.check_pool.waitForDone, 3000)
        self.results = []
        self.bridge.offersChecked.connect(lambda n, ok: self.results.append((n, ok)))
        self.packet = json.dumps(list(self.files))

    def test_delayed_batch_leaves_event_loop_running(self):
        workers, ticks = [], []
        clock = time.perf_counter

        def inspect(_):
            workers.append(threading.get_ident())
            time.sleep(0.002)
            return True

        loop = QEventLoop()
        timer = QTimer(loop)
        timer.timeout.connect(lambda: ticks.append(clock()))
        timeout = QTimer(loop)
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        self.bridge.offersChecked.connect(loop.quit)
        with patch("shanji.storage.references._same_file", inspect):
            timer.start(10)
            timeout.start(8000)
            start = clock()
            self.bridge.confirmOffers(1, self.packet)
            dispatched = clock()
            loop.exec()
            end = clock()
        gaps = [b - a for a, b in zip([start] + ticks, ticks + [end])]
        print(f"offers={len(workers)} dispatch_ms={(dispatched-start)*1000:.2f} "
              f"elapsed_ms={(end-start)*1000:.2f} ticks={len(ticks)} max_gap_ms={max(gaps)*1000:.2f}")
        self.assertEqual(self.results, [(1, True)])
        self.assertEqual(len(workers), 250)
        self.assertEqual(len(set(workers)), 1)
        self.assertNotIn(threading.get_ident(), workers)
        self.assertGreater(len(ticks), 10)
        self.assertLess(dispatched - start, 0.2)

    def test_cancel_replacement_and_released_offers(self):
        started = threading.Event()
        release = threading.Event()

        def delayed(_):
            started.set()
            return release.wait(2)

        with patch("shanji.storage.references._same_file", delayed):
            self.bridge.confirmOffers(1, self.packet)
            until(started.is_set)
            self.bridge.confirmOffers(2, self.packet)
            self.bridge.cancelCheck(2)
            self.bridge.confirmOffers(3, self.packet)
            self.files.popitem()
            release.set()
            until(lambda: self.results)
            self.assertEqual(self.results, [(3, False)])
            self.bridge.confirmOffers(4, self.packet)
            self.assertEqual(self.results[-1], (4, False))


class ShutdownOffers(unittest.TestCase):
    def test_destroy_before_worker_finishes(self):
        bridge = CollectionBridge(None, SimpleNamespace(pending={"key": object()}))
        replies = []
        started = threading.Event()
        bridge.offersChecked.connect(lambda *args: replies.append(args))
        closed = bridge._closed

        def pending(_):
            started.set()
            return closed.wait(1)

        with patch("shanji.storage.references._same_file", pending):
            bridge.confirmOffers(9, '["key"]')
            until(started.is_set)
            bridge.deleteLater()
            until(closed.is_set)
            QTest.qWait(50)
        self.assertEqual(replies, [])


class CancelOfferPicker(SurfaceHarness):
    def test_cancel_before_check_returns_does_not_assign_folder(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        original = root / "原件.txt"
        original.write_text("sample", encoding="utf8")
        scope = root / "项目"
        scope.mkdir()
        self.store.references.add_root(scope)
        self.window.import_text(LocalFile.inspect(original))
        until(lambda: self.js("return !!el('.folder-choice')"))
        started = threading.Event()
        release = threading.Event()

        def delayed(_):
            started.set()
            return release.wait(3)

        with patch("shanji.storage.references._same_file", delayed):
            self.js("click('.folder-choice')")
            until(started.is_set)
            self.assertTrue(self.js("return el('.folder-panel').inert"))
            self.js("click('#drop .cancel')")
            until(lambda: self.js("return drop.hidden"))
            release.set()
            until(lambda: not self.window.collection.check_pool.activeThreadCount())
            QTest.qWait(150)
        self.assertTrue(self.flush())
        self.assertFalse(self.store.data["items"])
        self.assertFalse(list(scope.iterdir()))
        self.assertEqual(original.read_bytes(), b"sample")
