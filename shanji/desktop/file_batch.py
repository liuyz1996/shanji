"""One in-flight metadata chunk per view. SQLite and WebEngine stay on Qt."""
from dataclasses import dataclass, field
from functools import partial
import json
import logging
from threading import Event

from PySide6.QtCore import QObject, QThreadPool, Qt, Signal, Slot

from ..file_policy import inspect_candidates

log = logging.getLogger(__name__)
CHUNK = 16


@dataclass
class _Batch:
    ticket: int
    paths: tuple
    point: dict
    cancelled: Event = field(default_factory=Event)
    entries: list = field(default_factory=list)
    omissions: dict = field(default_factory=dict)
    cursor: int = 0


def _inspect(batch, ready):
    checked = inspect_candidates(batch.paths[batch.cursor:batch.cursor + CHUNK], batch.cancelled)
    if not batch.cancelled.is_set():
        ready.emit(batch.ticket, checked)


class FileBatch(QObject):
    checked = Signal(int, object)

    def __init__(self, view):
        super().__init__(view)
        self.window = view.parent()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.checked.connect(self._progress, Qt.QueuedConnection)
        self.ticket = 0
        self.active = None

    def start(self, paths, point):
        self.cancel()
        if self.window.exit_started is not None or getattr(self.window, "renderer_failed", False):
            return
        self.ticket += 1
        coords = {} if point is None else dict(x=point.x(), y=point.y())
        self.active = _Batch(self.ticket, tuple(paths), coords)
        self.window.js(f"sjFileBatch.begin({self.ticket},{len(paths)},{json.dumps(coords)})")
        self._next()

    def _next(self):
        self.pool.start(partial(_inspect, self.active, self.checked))

    @Slot()
    def cancel(self):
        batch, self.active = self.active, None
        if batch is None:
            return
        batch.cancelled.set()
        self.pool.clear()
        self._release(batch)
        self.window.js(f"sjFileBatch.cancel({batch.ticket})")

    def _release(self, batch):
        pending = self.window.storage.store.references.pending
        for entry in batch.entries:
            pending.pop(entry["ref"], None)

    @Slot(int, object)
    def _progress(self, ticket, result):
        batch = self.active
        if not batch or batch.ticket != ticket:
            return
        checked, omissions = result
        for reason, count in omissions.items():
            batch.omissions[reason] = batch.omissions.get(reason, 0) + count
        batch.cursor = min(batch.cursor + CHUNK, len(batch.paths))
        self.window.page.runJavaScript(f"sjFileBatch.update({ticket},{batch.cursor})", 0,
                                       partial(self._accept, batch, checked))

    def _accept(self, batch, checked, valid):
        if batch is not self.active:
            return
        if not valid or self.window.exit_started is not None:
            self.cancel()
            return
        refs = self.window.storage.store.references
        try:
            for file in checked:
                try:
                    batch.entries.append(refs.offer(file))
                except (OSError, ValueError):
                    batch.omissions["unavailable"] = batch.omissions.get("unavailable", 0) + 1
        except Exception:
            log.exception("file_batch.offer_failed")
            self.cancel()
            self.window.js("msg('文件检查失败，请重试')")
            return
        if batch.cursor < len(batch.paths):
            self._next()
            return
        packet = dict(files=batch.entries, skipped=len(batch.paths)-len(batch.entries),
                      omissions=batch.omissions, **batch.point)
        # Once dispatched the page owns successful offers, even if another
        # batch starts before Qt delivers the JS acknowledgement.
        self.active = None
        script = f"sjFileBatch.finish({batch.ticket},{json.dumps(packet)})"
        self.window.page.runJavaScript(script, 0, partial(self._ack, batch))

    def _ack(self, batch, accepted):
        if not accepted:
            self._release(batch)
