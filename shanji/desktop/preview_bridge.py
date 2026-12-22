"""Token-only, on-demand previews of pending and committed local files."""
from collections import deque
from functools import partial
import json
import logging
import re
import sqlite3

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot, Qt

from ..services.image_preview import image_preview
from ..storage.references import LocalFile
from ..storage.workspace import valid_token

log = logging.getLogger(__name__)
MAX_REQUESTS = 12


class _Delivery(QObject):
    # Not parented to the window: the current read may finish after the window
    # is gone. Qt explicitly disconnects a destroyed recipient.
    done = Signal(object)


def _render(delivery, source):
    result = {}
    try:
        result = image_preview(source)
    except Exception:
        log.warning("preview.failed")
    delivery.done.emit(result)


class PreviewBridge(QObject):
    ready = Signal(str, str)

    def __init__(self, window, references):
        super().__init__(window)
        self.references = references
        self._queue = deque()
        self._active = None
        self._delivery = _Delivery()
        self._delivery.done.connect(self._complete, Qt.QueuedConnection)

    def _resolve(self, token):
        # The pending dictionary and SQLite connection belong to the GUI thread.
        try:
            source = self.references.pending.get(token)
            if source is not None:
                return source
            path = self.references.source(token)
            return LocalFile.inspect(path) if path is not None else None
        except (OSError, ValueError, sqlite3.Error):
            return None

    @Slot(str, str)
    def request(self, request_id, token):
        if not re.fullmatch(r"[A-Za-z0-9_:-]{1,64}", request_id):
            return
        if not valid_token(token) or len(self._queue) + int(self._active is not None) >= MAX_REQUESTS:
            self.ready.emit(request_id, "{}")
            return
        self._queue.append((request_id, token))
        self._advance()

    def _advance(self):
        # Keep at most one decoder in flight. A queued, cancelled offer cannot
        # start a read, and the worker never gets a window or database reference.
        while self._active is None and self._queue:
            request_id, token = self._queue.popleft()
            source = self._resolve(token)
            if source is None:
                self.ready.emit(request_id, "{}")
                continue
            self._active = (request_id, token, source)
            try:
                QThreadPool.globalInstance().start(partial(_render, self._delivery, source))
            except RuntimeError:
                self._active = None
                self.ready.emit(request_id, "{}")

    @Slot(object)
    def _complete(self, result):
        request_id, token, source = self._active
        self._active = None
        if result and self._resolve(token) != source:
            result = {}
        log.debug("preview.ready success=%s", bool(result))
        self.ready.emit(request_id, json.dumps(result))
        self._advance()
