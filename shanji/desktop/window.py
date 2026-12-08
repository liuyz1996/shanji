"""Qt surface and position management. No Windows capture logic here."""
import json
import logging
from PySide6.QtCore import QFile, QIODevice, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QWidget
from .web import Bridge, LocalPage, UI, URL

log = logging.getLogger(__name__)


class Desktop(QWidget):
    loaded = Signal()
    test_requested = Signal(str)

    def __init__(self, smoke=False):
        self.smoke = smoke
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("闪记 · 开发预览")
        self.anchor = QApplication.primaryScreen().availableGeometry().center()
        self.panel_anchor = self.anchor
        self.importing = False
        self.view = QWebEngineView(self)
        self.view.resize(1320, 820)
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        self.profile = QWebEngineProfile(self)
        self.page = LocalPage(self.profile, self.view)
        self.view.setPage(self.page)
        self.page.setBackgroundColor(Qt.transparent)
        self.channel = QWebChannel(self.page)
        self.bridge = Bridge(self)
        self.channel.registerObject("host", self.bridge)
        self.page.setWebChannel(self.channel)
        self.page.loadFinished.connect(self.inject)
        self.page.renderProcessTerminated.connect(
            lambda status, code: log.error("web.terminated reason=%s code=%d", status.name, code)
        )
        self.resize(380,600)
        self.setWindowOpacity(0)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowFlag(Qt.WindowTransparentForInput, self.smoke)
        self.show()
        self.page.load(URL)

    def inject(self, ok):
        if not ok:
            log.error("web.load_failed")
            QApplication.exit(2)
            return
        lib = QFile(":/qtwebchannel/qwebchannel.js")
        if not lib.open(QIODevice.ReadOnly):
            log.error("bridge.library_missing")
            QApplication.exit(3)
            return
        self.js(bytes(lib.readAll()).decode() + "\n;" + (UI / "desktop.js").read_text("utf-8"))

    def js(self, script):
        self.page.runJavaScript(script)

    def on_ready(self):
        log.info("web.ready")
        if not self.smoke:
            QTimer.singleShot(160, lambda: self.setWindowOpacity(1))
        self.loaded.emit()

    def reopen(self):
        self.importing = False
        self.anchor = self.panel_anchor
        self.js("sjDesktop.showPanel()")
        self.raise_()
        self.activateWindow()

    def demo(self):
        self.import_text("再把舞台背景图发到会务群吧。")

    def import_text(self, text, pt=None):
        log.info("picker.open mode=%s", "preview" if text else "manual")
        pt = pt or QCursor.pos()
        screen = QApplication.screenAt(pt) or self.screen()
        area = screen.availableGeometry()
        x = pt.x()+12 if pt.x()+384 <= area.right() else pt.x()-384
        y = pt.y()+12 if pt.y()+448 <= area.bottom() else pt.y()-448
        self.importing = True
        self.anchor = QPoint(x+186, y+218)
        self.js("sjDesktop.importText(" + json.dumps(text) + ")")
        if not self.smoke:
            QTimer.singleShot(75, self.focus_import)

    def focus_import(self):
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            self.view.setFocus()

    def fit(self, region):
        if region.isEmpty():
            self.hide()
            return
        box = region.boundingRect()
        log.debug("window.fit width=%d height=%d", box.width(), box.height())
        # Position the centered panel independently of the toast at the bottom.
        area = (QApplication.screenAt(self.anchor) or self.screen()).availableGeometry()
        dest = QRect(self.anchor + box.topLeft() - QPoint(660,410), box.size())
        dest.moveLeft(max(area.left(), min(dest.left(), area.right()-dest.width()+1)))
        dest.moveTop(max(area.top(), min(dest.top(), area.bottom()-dest.height()+1)))
        self.view_offset = box.topLeft()
        self.setGeometry(dest)
        self.view.move(-box.topLeft())
        self.setMask(region.translated(-box.topLeft()))
        if not self.smoke:
            self.show()

    def moveEvent(self, event):
        if self.isVisible() and self.height() > 300 and hasattr(self, "view_offset"):
            self.anchor = event.pos() - self.view_offset + QPoint(660,410)
            if not self.importing:
                self.panel_anchor = self.anchor
        super().moveEvent(event)
