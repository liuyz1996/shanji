"""Report long gaps in the Qt event loop without polling a window or user input."""
import logging
import threading
from time import monotonic

from PySide6.QtCore import QTimer

from ..diagnostics import thread_location

log = logging.getLogger(__name__)


class UiWatchdog:
    def __init__(self, app, *, interval_ms=1000, threshold=4.0):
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
