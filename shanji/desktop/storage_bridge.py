"""Only expose workspace-specific operations to the local page."""
import base64
import json
import logging
from dataclasses import dataclass, field
from time import monotonic

from PySide6.QtCore import QObject, Slot, QUrl
from PySide6.QtGui import QDesktopServices

from ..diagnostics import operation
from ..storage.references import COPY_LIMIT, StaleOfferError, copy_content_ok, eligible

log = logging.getLogger(__name__)


@dataclass
class _Transfer:
    index: int
    started: float
    chunks: int = 0
    data: bytearray = field(default_factory=bytearray)
    refused: bool = False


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
        self._rejected = []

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

    @Slot(result=str)
    def rejectedOffers(self):
        return json.dumps(self._rejected)

    @Slot(str, result=bool)
    def save(self, body):
        self._rejected = []
        with operation("save", self._batch):
            started = monotonic()
            try:
                self.store.save(body)
                return True
            except StaleOfferError as error:
                self._rejected = error.tokens
                log.warning("workspace.offers_changed count=%d", len(self._rejected))
                return False
            except Exception:
                log.exception("workspace.save_failed elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return False

    @Slot(str, result=str)
    def begin(self, name):
        if not eligible(name, 0):
            log.warning("attachment.refused reason=type")
            return ""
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
                if transfer is None or transfer.refused or len(data) > 1_400_000:
                    return False
                chunk = base64.b64decode(data, validate=True)
                if len(transfer.data) + len(chunk) > COPY_LIMIT:
                    transfer.refused = True
                    return False
                transfer.data.extend(chunk)
                if final:
                    dest = self.store.pending[token]
                    if not copy_content_ok(dest.name, transfer.data):
                        transfer.refused = True
                        log.warning("attachment.refused reason=content")
                        return False
                    self.store.append(token, base64.b64encode(transfer.data).decode("ascii"), True)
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
    def refused(self, token):
        transfer = self._transfers.get(token)
        return bool(transfer and transfer.refused)

    @Slot(str, result=str)
    def copyReference(self, key):
        """Only an opaque live offer can request a small, validated copy."""
        try:
            file = self.store.references.pending[key]
            data = file.read_small()
            token = self.begin(file.path.name)
            if token and self.write(token, base64.b64encode(data).decode("ascii"), True):
                return token
            if token:
                self.abort(token)
        except (KeyError, ValueError, OSError):
            log.warning("attachment.refused reason=changed_or_ineligible")
        return ""

    @Slot(str)
    def releaseOffer(self, key):
        self.store.references.pending.pop(key, None)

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
