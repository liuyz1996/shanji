"""Report long gaps in the Qt event loop without polling a window or user input."""
import logging
import os
import threading
from time import monotonic, process_time

from PySide6.QtCore import QTimer

from ..diagnostics import thread_location

log = logging.getLogger(__name__)


class UsageWindow:
    """Describe this process only, without recording pointer position or user data."""

    def __init__(self, window):
        self.window = window
        self.cpus = os.cpu_count() or 1
        self.mode = None
        self.last = 0.0
        self.started = None

    def _state(self):
        if not self.window.isVisible():
            return "hidden"
        if self.window.importing:
            return "picker"
        return "library" if self.window.dock.mode == "library" else "floating"

    def sample(self, now):
        if not log.isEnabledFor(logging.DEBUG):
            self.started = None
            return
        state = self._state()
        if self.started is None or state != self.mode or now - self.last > 10:
            self.mode = state
            self.started = now
            self.cpu = process_time()
            self.activity = self.window.bridge.last_activity
            self.paints = self.window.view.paint_count
            self.writing = False
        self.last = now
        self.writing |= self.window.storage.writer.active is not None
        elapsed = now - self.started
        if elapsed < 60:
            return
        used = process_time() - self.cpu
        log.debug(
            "ui.process_sample mode=%s seconds=%.2f cpu_seconds=%.3f logical_cpus=%d "
            "machine_pct=%.2f paints=%d command_changed=%s writer_observed=%s",
            self.mode, elapsed, used, self.cpus, used * 100 / (elapsed * self.cpus),
            self.window.view.paint_count - self.paints,
            self.activity != self.window.bridge.last_activity, self.writing,
        )
        self.started = None


class UiWatchdog:
    def __init__(self, app, *, interval_ms=1000, threshold=4.0, window=None):
        self.usage = UsageWindow(window) if window is not None else None
        self.main_thread = threading.get_ident()
        self.interval = interval_ms / 1000
        self.threshold = threshold
        self.last_beat = monotonic()
        self.stopped = threading.Event()
        self.timer = QTimer(app, interval=interval_ms)
        self.timer.timeout.connect(self.beat)
        self.worker = threading.Thread(target=self.watch, name="UIWatchdog", daemon=True)

    def start(self):
        self.last_beat = monotonic()
        self.timer.start()
        try:
            self.worker.start()
        except RuntimeError:
            self.timer.stop()
            log.exception("ui.watch_unavailable")

    def stop(self):
        self.timer.stop()
        self.stopped.set()
        if self.worker.is_alive():
            self.worker.join(.5)

    def beat(self):
        self.last_beat = monotonic()
        if self.usage:
            self.usage.sample(self.last_beat)

    def watch(self):
        reported = None
        checked = monotonic()
        while not self.stopped.wait(self.interval):
            now, beat = monotonic(), self.last_beat
            # Sleep/resume or the whole process being paused also stops this
            # thread. Give the event loop a chance to run before diagnosing it.
            if now - checked >= self.threshold:
                checked = now
                continue
            checked = now
            if reported is not None:
                if beat == reported:
                    continue
                log.info("ui.heartbeat_resumed gap_ms=%d", (beat - reported) * 1000)
                reported = None
            if now - beat >= self.threshold:
                reported = beat
                log.warning("ui.heartbeat_late gap_ms=%d main_stack=%s",
                            (now - beat) * 1000, thread_location(self.main_thread))
