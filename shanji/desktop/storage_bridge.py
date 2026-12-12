"""Only expose workspace-specific operations to the local page."""
import logging
from PySide6.QtCore import QObject, Slot, QUrl
from PySide6.QtGui import QDesktopServices

log = logging.getLogger(__name__)


class StorageBridge(QObject):
    def __init__(self, store, parent):
        super().__init__(parent)
        self.store = store

    @Slot(result=str)
    def load(self):
        try:
            return self.store.initial()
        except Exception:
            log.exception("workspace.read_failed")
            return ""

    @Slot(str, result=bool)
    def save(self, body):
        try:
            self.store.save(body)
            return True
        except Exception:
            log.exception("workspace.save_failed")
            return False

    @Slot(str, result=str)
    def begin(self, name):
        try:
            return self.store.start_file(name)
        except Exception:
            log.exception("attachment.begin_failed")
            return ""

    @Slot(str, str, bool, result=bool)
    def write(self, token, data, final):
        try:
            self.store.append(token, data, final)
            return True
        except Exception:
            log.exception("attachment.write_failed")
            return False

    @Slot(str)
    def abort(self, token):
        self.store.abort(token)

    @Slot(str, result=bool)
    def locate(self, token):
        file = self.store.resolve(token)
        return bool(file and QDesktopServices.openUrl(QUrl.fromLocalFile(str(file.parent))))
