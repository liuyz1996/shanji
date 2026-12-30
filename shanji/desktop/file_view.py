"""Translate native local URL drops into opaque offers before Chromium reads data."""
from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from .file_batch import FileBatch


class FileView(QWebEngineView):
    native_drag = False
    paint_count = 0

    def watch_paste(self):
        if self.focusProxy() is not None:
            self.focusProxy().installEventFilter(self)

    def _files(self, mime):
        if not hasattr(self.parent(), "storage") or not mime or not mime.hasUrls():
            return []
        return [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]

    def _send(self, paths, point=None):
        if not hasattr(self, "batch"):
            self.batch = FileBatch(self)
            self.loadStarted.connect(self.cancel_batch)
            self.renderProcessTerminated.connect(self.cancel_batch)
        self.batch.start(paths, point)

    def cancel_batch(self):
        if hasattr(self, "batch"):
            self.batch.cancel()

    def hideEvent(self, event):
        self.cancel_batch()
        super().hideEvent(event)

    def changeEvent(self, event):
        if event.type() == QEvent.EnabledChange and not self.isEnabled():
            self.cancel_batch()
        super().changeEvent(event)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Paint:
            self.paint_count += 1
        if (event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape
                and hasattr(self, "batch") and self.batch.active):
            self.cancel_batch()
            return True
        if (event.type() == QEvent.KeyPress and event.spontaneous()
                and not self.parent().smoke and event.matches(QKeySequence.Paste)):
            paths = self._files(QApplication.clipboard().mimeData())
            if paths:
                self._send(paths)
                return True
        return super().eventFilter(obj, event)

    def _over(self, event, action):
        if not self._accept_file(event):
            return
        self.native_drag = True
        p = event.position()
        self.parent().js(f"sjDesktop.fileHover('{action}',{p.x()},{p.y()})")

    def dragEnterEvent(self, event):
        if self._files(event.mimeData()):
            self._over(event, "dragenter")
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if self.native_drag:
            self._over(event, "dragover")
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        if self.native_drag:
            self.native_drag = False
            self.parent().js("sjDesktop.fileHover('dragleave',0,0)")
            event.accept()
        else:
            super().dragLeaveEvent(event)

    @staticmethod
    def _accept_file(event):
        for action in (Qt.LinkAction, Qt.CopyAction):
            if event.possibleActions() & action:
                event.setDropAction(action)
                event.accept()
                return True
        event.ignore()
        return False

    def dropEvent(self, event):
        paths = self._files(event.mimeData())
        self.native_drag = False
        if not paths:
            super().dropEvent(event)
            return
        if self._accept_file(event):
            self._send(paths, event.position())
