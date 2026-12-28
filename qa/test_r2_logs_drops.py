"""WebEngine checks for stable logs and cancellable native file offers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import patch

from PySide6.QtCore import QPointF, QTimer
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from shanji.services.log_archive import LogArchive
from shanji.storage.references import LocalFile


class HostBatches(SurfaceHarness):
    def until(self, condition):
        for _ in range(800):
            if condition():
                return
            QTest.qWait(10)
            sleep(.001)
        self.fail("timed out waiting for batch")

    def test_active_filter_and_refresh(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        file = root / "shanji_2026-12-12_12-30-01_123456_88.log"
        file.write_text("".join(f"2026-12-12 12:30:03 ERROR match {n}\n" for n in range(65)))
        controls = self.window.controls
        self.enterContext(patch.object(controls, "archive", LogArchive(root, file)))
        self.addCleanup(controls.pool.waitForDone, 3000)
        self.js("click('#pin');click('#openLogs')")
        self.until(lambda: self.js("return !!el('.logsMore')"))
        with file.open("a") as stream:
            stream.write("2026-12-12 12:30:03 ERROR new\n")
        self.js("click('[data-level=error]')")
        self.until(lambda: self.js("return !el('.logsMore')?.disabled && !!el('.logsMore')"))
        self.js("click('.logsMore')")
        self.until(lambda: self.js("return !el('.logsMore')"))
        self.assertEqual(self.js("return [...document.querySelectorAll('.logEntry pre')].map(x=>Number(x.textContent.split(' ').at(-1)))"),
                         list(reversed(range(65))))
        self.js("click('#refreshLogs')")
        self.until(lambda: self.js("return el('.logEntry pre').textContent.includes('new')"))
        self.js("click('#dismiss')")

    def test_order_and_responsiveness(self):
        view = self.window.view
        refs = self.store.references
        checked = []
        offered = []
        def inspect(path):
            sleep(.002)
            checked.append((path, current_thread() is main_thread()))
            if path.name == "20.txt":
                raise OSError("synthetic")
            return LocalFile(path, 1, path.name, 1)

        original = refs.offer
        def offer(file):
            offered.append(current_thread() is main_thread())
            return original(file)

        self.js("window.received=[]; window.originalImport=sjDesktop.importFiles; sjDesktop.importFiles=p=>received.push(p)")
        try:
            with patch.object(LocalFile, "inspect", side_effect=inspect), patch.object(refs, "offer", side_effect=offer):
                for n in (100, 250):
                    expected = [Path(f"{i}.txt") for i in range(n)]
                    point = QPointF(*self.js("const r=shelf.getBoundingClientRect();return [r.left+10,r.top+20]"))
                    ticks = [monotonic()]
                    timer = QTimer(view, interval=10)
                    timer.timeout.connect(lambda: ticks.append(monotonic()))
                    timer.start()
                    view._send(expected, point)
                    self.until(lambda: self.js("return !!el('#sjFileProgress')"))
                    feedback = monotonic()-ticks[0]
                    self.until(lambda: self.js("return !!received.length"))
                    timer.stop()
                    self.assertGreater(len(ticks), 3)
                    print(n, "feedback ms", round(feedback*1000), "max interval ms",
                          round(1000*max(b-a for a,b in zip(ticks,ticks[1:]))))
                    packet = self.js("return received.shift()")
                    self.assertEqual(packet["skipped"], 1)
                    self.assertEqual([entry["name"] for entry in packet["files"]],
                                     [path.name for path in expected if path.name != "20.txt"])
                    self.assertEqual(checked, [(path, False) for path in expected])
                    self.assertEqual(offered, [True] * (n-1))
                    self.assertEqual(point.x(),packet["x"])
                    self.assertEqual(point.y(),packet["y"])
                    checked.clear()
                    offered.clear()
                    for row in packet["files"]:
                        refs.pending.pop(row["ref"], None)
        finally:
            self.js("sjDesktop.importFiles=originalImport")

    def test_cancel_and_stale_target(self):
        view = self.window.view
        refs = self.store.references
        for action in ("window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))", "selectP(1)"):
            entered, release = Event(), Event()
            def inspect(path):
                if path.name == "16.txt":
                    entered.set()
                    release.wait(5)
                return LocalFile(path, 1, path.name, 1)
            with patch.object(LocalFile, "inspect", side_effect=inspect):
                try:
                    view._send([Path(f"{i}.txt") for i in range(32)])
                    self.until(entered.is_set)
                    self.assertEqual(len(refs.pending), 16)
                    self.js(action)
                finally:
                    release.set()
                self.until(lambda: view.batch.active is None)
                self.assertEqual(len(refs.pending),0,action)
                self.assertTrue(self.js("return !quickActive && !items.length && !el('#sjFileProgress')"))
