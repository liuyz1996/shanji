"""A single in-flight, worker-owned connection for large material changes."""

from contextlib import closing
from functools import partial
import logging
import sqlite3
from time import monotonic

from PySide6.QtCore import QObject, QThreadPool, Qt, Signal, Slot

from ..diagnostics import operation
from .attachments import AttachmentIndex
from .references import References, StaleOfferError
from .workspace import commit_snapshot

log = logging.getLogger(__name__)


def _write(ticket, batch, folder, offers, body, finished):
    """Do not pass the UI connection or mutable GUI-owned records to this worker."""
    result = None
    rejected = []
    with operation("save", batch):
        start = monotonic()
        try:
            with closing(sqlite3.connect(folder / "shanji.sqlite3", timeout=1)) as db:
                refs = References(db)
                refs.pending.update(offers)
                files = AttachmentIndex(db, folder / "attachments")
                result = commit_snapshot(db, refs, files, body)
        except StaleOfferError as error:
            rejected = error.tokens
            log.warning("workspace.offers_changed count=%d", len(rejected))
        except Exception:
            log.exception("workspace.save_failed worker=True")
        log.debug(
            "workspace.worker_done success=%s elapsed_ms=%.2f",
            result is not None,
            (monotonic() - start) * 1000,
        )
    finished.emit(ticket, result, rejected)


class ContentWriter(QObject):
    """The page coalesces pending edits. New calls wait for the preceding ACK."""

    finished = Signal(int, object, object)

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.active = None
        self.finished.connect(self._apply, Qt.QueuedConnection)

    def submit(self, ticket, batch, body):
        if self.active is not None:
            return False
        self.active = ticket
        store = self.owner.store
        try:
            self.pool.start(
                partial(
                    _write,
                    ticket,
                    batch,
                    store.folder,
                    dict(store.references.pending),
                    body,
                    self.finished,
                )
            )
            return True
        except RuntimeError:
            log.exception("workspace.worker_unavailable")
            self.active = None
            return False

    def drain(self):
        """At shutdown only, finish disk I/O without waiting for a queued Qt ACK."""
        if self.active is not None:
            log.info("workspace.worker_draining")
        self.pool.waitForDone()

    @Slot(int, object, object)
    def _apply(self, ticket, result, rejected):
        if ticket != self.active:
            return
        self.active = None
        if result is not None:
            self.owner.store.accept_commit(result)
        self.owner.finish_deferred(ticket, result is not None, rejected)
