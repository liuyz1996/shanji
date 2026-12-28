"""Change the binding only after the mouse hook sees the candidate chord."""
import logging

from PySide6.QtCore import QObject, Signal, Slot, QTimer, Qt

from ..diagnostics import operation, trace_call
from ..shortcut_policy import KEY_NAMES as KEYS

log = logging.getLogger(__name__)


class ShortcutCheck(QObject):
    feedback = Signal(str, str)

    def __init__(self, hook, parent=None):
        super().__init__(parent)
        self.hook = hook
        self.sequence = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timeout)
        hook.tested.connect(self.confirm, Qt.QueuedConnection)

    @Slot(str)
    @trace_call
    def begin(self, name):
        if not name:
            self.cancel()
            return
        if name not in KEYS:
            return
        self.sequence += 1
        if not self.hook.enabled:
            self.report("disabled", name)
            return
        self.hook.probe = (self.sequence, name)
        self.timer.start(12000)
        self.report("waiting", name)

    @Slot(int)
    @trace_call
    def confirm(self, ticket):
        current = self.hook.probe
        if current and current[0] == ticket and self.hook.enabled:
            self.hook.modifier = current[1]
            self.finish("passed")

    def report(self, status, name):
        with operation("shortcut", self.sequence):
            log.info("shortcut.check status=%s", status)
            self.feedback.emit(status, name)

    def finish(self, status):
        if self.hook.probe:
            _, name = self.hook.probe
            self.hook.probe = None
            self.timer.stop()
            self.report(status, name)

    def cancel(self):
        self.finish("cancelled")

    def timeout(self):
        self.finish("timeout")
