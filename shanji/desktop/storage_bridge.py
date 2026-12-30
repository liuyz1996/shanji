"""Only expose workspace-specific operations to the local page."""
import base64
from bisect import bisect_left
import json
import logging
from dataclasses import dataclass, field
from time import monotonic

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot

from ..diagnostics import operation
from ..windows.reveal import reveal_file
from ..storage.segments import Edit
from ..storage.writer import ContentWriter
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
    saveFinished = Signal(int, bool)
    locateFailed = Signal()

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
        self.writer = ContentWriter(self)
        self._imports = []
        self._commit_no = 0

    @Slot(int, int)
    def trackImport(self, first, end):
        """Link an import to its allocated range, without logging customer identifiers."""
        command = self._events.last_import if self._events else None
        if not command or not 0 < first < end:
            return
        self._events.last_import = None
        if len(self._imports) >= 256:
            log.warning("workspace.import_trace_limit")
            return
        self._imports.append((command, first, end))

    def _report_imports(self):
        # A newer import may arrive before the previous transaction acknowledges.
        # Only a snapshot whose next id covers the whole range can confirm it.
        self._commit_no += 1
        if not self._imports:
            return
        data = self.store.data
        ready = [entry for entry in self._imports if entry[2] <= data["serial"]]
        if not ready:
            return
        low, high = min(x[1] for x in ready), max(x[2] for x in ready)
        ids = sorted(row["id"] for row in data["items"] if low <= row["id"] < high)
        for command, first, end in ready:
            added = bisect_left(ids, end) - bisect_left(ids, first)
            log.info("workspace.import_result command=ui-%d added=%d submitted=%d commit_no=%d",
                     command, added, end - first, self._commit_no)
        self._imports = [entry for entry in self._imports if entry[2] > data["serial"]]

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
        if self.writer.active is not None:
            log.warning("workspace.load_while_writing")
            return ""
        with operation("load"):
            started = monotonic()
            try:
                state = self.store.initial(segmented=True)
                log.info("workspace.read_ready elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return state
            except Exception:
                log.exception("workspace.read_failed elapsed_ms=%.2f", (monotonic() - started) * 1000)
                return ""

    @Slot(result=str)
    def rejectedOffers(self):
        return json.dumps(self._rejected)

    def _current(self, base):
        # A reused page request number is not a storage revision. Reloading
        # the page or crossing the size threshold never resets this value.
        if base is not None and base != self.store.generation:
            log.error("workspace.stale_base")
            return False
        return True

    @Slot(str, int, result=bool)
    def saveView(self, raw, base=None):
        if self.writer.active is not None or not self._current(base):
            return False
        with operation("save", self._batch):
            try:
                self.store.save_view(raw)
                return True
            except Exception:
                log.exception("workspace.view_write_failed")
                return False

    @Slot(int, int, str)
    def saveSegments(self, ticket, base, body):
        self._rejected = []
        if ticket <= 0 or not self._current(base):
            self.saveFinished.emit(ticket, False)
            return
        log.debug("workspace.segment_request generation=%d chars=%d", base, len(body))
        edit = Edit(self.store.segments, body)
        if not self.writer.submit(ticket, self._batch, edit):
            self.saveFinished.emit(ticket, False)

    @Slot(int, str, int)
    def saveDeferred(self, ticket, body, base=None):
        self._rejected = []
        if not self._current(base) or not self.writer.submit(ticket, self._batch, body):
            self.saveFinished.emit(ticket, False)

    def finish_deferred(self, ticket, success, rejected):
        self._rejected = rejected
        if success:
            with operation("save", self._batch):
                self._report_imports()
        self.saveFinished.emit(ticket, success)

    @Slot(str, int, result=bool)
    def save(self, body, base=None):
        if not self._current(base):
            return False
        if self.writer.active is not None:
            log.error("workspace.conflicting_write")
            return False
        self._rejected = []
        with operation("save", self._batch):
            started = monotonic()
            try:
                self.store.save(body)
                self._report_imports()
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

    @Slot(str, result=str)
    def parentHints(self, raw):
        """Only return enough parent names to distinguish same-name live offers."""
        try:
            tokens = json.loads(raw)
            if not isinstance(tokens, list) or not 1 < len(tokens) <= 4096:
                return "[]"
            if not all(isinstance(k, str) and k in self.store.references.pending for k in tokens):
                return "[]"
            paths = [self.store.references.pending[k].path for k in tokens]
            if len({p.name.casefold() for p in paths}) != 1:
                return "[]"
            parents = {p.parent for p in paths}
            by_path = self._short_parents(parents)
            return json.dumps([by_path[p.parent] for p in paths])
        except (TypeError, ValueError, RecursionError, KeyError):
            return "[]"

    @staticmethod
    def _short_parents(parents):
        # Compare suffixes in memory, never inspect or log directory contents.
        if len(parents) <= 1:
            return {p: p.name for p in parents}
        labels = {}
        for depth in range(1, min(max(len(p.parts) for p in parents), 9)):
            counts = {}
            for p in parents:
                tail = tuple(part.casefold() for part in p.parts[1:][-depth:])
                counts[tail] = counts.get(tail, 0) + 1
            for p in parents - labels.keys():
                parts = p.parts[1:][-depth:]
                if counts[tuple(part.casefold() for part in parts)] == 1:
                    labels[p] = " › ".join(parts) or p.drive
            if len(labels) == len(parents):
                break
        for index, p in enumerate(sorted(parents - labels.keys()), 1):
            labels[p] = f"{p.drive} … {p.name} ({index})"
        return labels

    @Slot(str)
    def releaseOffer(self, key):
        self.store.references.pending.pop(key, None)

    @Slot(str, result=bool)
    def locate(self, token):
        with operation("attachment"):
            try:
                file = self.store.resolve(token)
                queued = bool(file and reveal_file(file, QThreadPool.globalInstance(), self.locateFailed))
                log.info("attachment.locate found=%s queued=%s", bool(file), queued)
                return queued
            except Exception:
                log.exception("attachment.locate_failed")
                return False
