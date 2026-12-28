"""Supply small, local application icons without accepting paths from the UI."""
import base64
from functools import partial
import logging
import sqlite3

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot

from ..storage.workspace import valid_token
from ..windows.file_icons import icon_png

log = logging.getLogger(__name__)


class IconBridge(QObject):
    ready = Signal(str, str)

    def __init__(self, store, parent):
        super().__init__(parent)
        self.store = store
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)

    @Slot(str)
    def request(self, token):
        if not valid_token(token):
            return
        # Only allow icons for committed file cards, never arbitrary paths
        # or an unfinished transfer. SQLite stays on the GUI thread.
        rows = self.store.data.get("items", ()) if self.store.data else ()
        if token in self.store.pending or not any(
                v.get("attachment") == token and v.get("k") == "file" for v in rows):
            self.ready.emit(token, "")
            return
        try:
            resolve = self.store.attachments.resolver(token)
        except sqlite3.Error:
            log.warning("icon.manifest_unavailable")
            self.ready.emit(token, "")
            return
        self.pool.start(partial(self._read, token, resolve))

    def _read(self, token, resolve):
        encoded = ""
        try:
            path = resolve()
            if path and path.suffix.lower() in {".lnk", ".exe", ".ico"}:
                data = icon_png(path)
                if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) <= 128 * 1024:
                    encoded = base64.b64encode(data).decode("ascii")
        except (OSError, ValueError):
            log.debug("icon.unavailable")
        finally:
            self.ready.emit(token, encoded)
