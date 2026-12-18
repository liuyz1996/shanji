"""Only expose workspace-specific operations to the local page."""
import logging
from dataclasses import dataclass
from time import monotonic

from PySide6.QtCore import QObject, Slot, QUrl
from PySide6.QtGui import QDesktopServices

from ..diagnostics import operation

log = logging.getLogger(__name__)


@dataclass
class _Transfer:
    index: int
    started: float
    chunks: int = 0


class StorageBridge(QObject):
    def __init__(self, store, parent, events=None):
        super().__init__(parent)
        self.store = store
        self._events = events
        self._last_ui = None
        self._batch = None
        self._failed = None
        self._file_index = 0
        self._transfers = {}

    @Slot()
    def startBatch(self):
        with operation("save") as batch:
            self._batch = batch
            self._file_index = 0
            if self._failed is not None:
                log.info("workspace.retry after=save-%d", self._failed)
                self._failed = None
            # A write can cover several actions. This is a chronological link,
            # not a claim that the last click caused the entire batch.
            recent = self._events.last_activity if self._events else None
            if recent is not None and recent != self._last_ui:
                self._last_ui = recent
                log.info("workspace.batch_start last_ui=ui-%d", recent)
            else:
                log.debug("workspace.batch_start")

    @Slot()
    def failBatch(self):
        self._failed = self._batch
        with operation("save", self._batch):
            log.warning("workspace.retry_pending")

    @Slot(result=str)
    def load(self):
        with operation("load"):
            started = monotonic()
            try:
                state = self.store.initial()
                log.info("workspace.read_ready elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return state
            except Exception:
                log.exception("workspace.read_failed elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return ""

    @Slot(str, result=bool)
    def save(self, body):
        with operation("save", self._batch):
            started = monotonic()
            try:
                self.store.save(body)
                return True
            except Exception:
                log.exception("workspace.save_failed elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return False

    @Slot(str, result=str)
    def begin(self, name):
        with operation("save", self._batch):
            self._file_index += 1
            log.info("attachment.begin file_no=%d", self._file_index)
            try:
                transfer = _Transfer(self._file_index, monotonic())
                token = self.store.start_file(name)
                self._transfers[token] = transfer
                return token
            except Exception:
                log.exception("attachment.begin_failed file_no=%d", self._file_index)
                return ""

    @Slot(str, str, bool, result=bool)
    def write(self, token, data, final):
        with operation("save", self._batch):
            transfer = self._transfers.get(token)
            try:
                self.store.append(token, data, final)
            except Exception:
                log.exception("attachment.write_failed file_no=%d chunk=%d final=%s",
                              transfer.index if transfer else 0,
                              transfer.chunks + 1 if transfer else 0, final)
                return False
            if transfer:
                transfer.chunks += 1
                if final:
                    self._finish(token, "ok")
            return True

    def _finish(self, token, status):
        transfer = self._transfers.pop(token, None)
        if transfer:
            log.info("attachment.end file_no=%d status=%s chunks=%d elapsed_ms=%.2f",
                     transfer.index, status, transfer.chunks, (monotonic() - transfer.started) * 1000)

    @Slot(str)
    def abort(self, token):
        with operation("save", self._batch):
            self.store.abort(token)
            self._finish(token, "aborted")

    @Slot(str, result=bool)
    def locate(self, token):
        with operation("attachment"):
            try:
                file = self.store.resolve(token)
                opened = bool(file and QDesktopServices.openUrl(QUrl.fromLocalFile(str(file.parent))))
                log.info("attachment.locate found=%s opened=%s", bool(file), opened)
                return opened
            except Exception:
                log.exception("attachment.locate_failed")
                return False
