"""Coordinate overlapping clicks, timeouts and delivery to the Qt UI thread."""
import logging
import threading
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal, Slot, Qt, QPoint

from ..diagnostics import operation

log = logging.getLogger(__name__)


class CaptureService(QObject):
    ready = Signal(object, QPoint)
    skipped = Signal()
    completed = Signal(int, object, str)

    def __init__(self, reader, timeout_ms=500):
        super().__init__()
        self.reader = reader
        self.timeout_ms = timeout_ms
        self.lock = threading.Lock()
        self.sequence = 0
        self.active = None
        self.overlap = False
        self.completed.connect(self.finish, Qt.QueuedConnection)

    def request(self, x, y, point):
        if self.active is not None:
            # Do not replace an in-flight selection with an empty "busy" reply,
            # or read from these coordinates later when another app may be there.
            self.overlap = True
            with operation("capture", self.active[0]):
                log.warning("capture.skipped active=%d status=busy", self.active[0])
            return
        self.sequence += 1
        ticket = self.sequence
        self.active = (ticket, point, monotonic())
        with operation("capture", ticket):
            log.info("capture.start id=%d timeout_ms=%d", ticket, self.timeout_ms)
            if not self.lock.acquire(False):
                self.finish(ticket, "", "busy")
                return
            QTimer.singleShot(self.timeout_ms, lambda: self.finish(ticket, "", "timeout"))
            try:
                threading.Thread(target=self._read, args=(ticket, x, y),
                                 name="UIAutomation", daemon=True).start()
            except RuntimeError:
                self.lock.release()
                log.exception("capture.worker_start_failed")
                self.finish(ticket, "", "error")

    def cancel(self):
        # The worker may already be reading. Discard its reply and timeout so
        # neither can reopen a picker the user has just dismissed.
        self.overlap = False
        if self.active:
            ticket, _, start = self.active
            self.active = None
            with operation("capture", ticket):
                log.info("capture.end id=%d status=cancelled elapsed_ms=%d",
                         ticket, (monotonic() - start) * 1000)

    def _read(self, ticket, x, y):
        with operation("capture", ticket):
            started = monotonic()
            try:
                log.debug("capture.read_start")
                text = self.reader(x, y)
                status = "ok" if text else "empty"
            except Exception:
                log.exception("capture.error id=%d", ticket)
                text, status = "", "error"
            finally:
                self.lock.release()
            elapsed = (monotonic() - started) * 1000
            # Queue the reply before any disk I/O can delay its delivery past
            # the timeout. Logs from the GUI and reader can interleave.
            self.completed.emit(ticket, text, status)
            log.info("capture.read_end status=%s elapsed_ms=%.2f", status, elapsed)

    @Slot(int, object, str)
    def finish(self, ticket, text, status):
        with operation("capture", ticket):
            if self.active is None or self.active[0] != ticket:
                if status != "timeout":  # Completed requests also have an idle timeout callback.
                    log.info("capture.late_result ignored=True")
                return
            _, point, start = self.active
            self.active = None
            level = logging.INFO if status in ("ok", "empty") else logging.WARNING
            log.log(level, "capture.end id=%d status=%s elapsed_ms=%d",
                    ticket, status, (monotonic() - start) * 1000)
            skipped, self.overlap = self.overlap, False
            self.ready.emit(text, point)
            if skipped:
                self.skipped.emit()
