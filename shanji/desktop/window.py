"""Qt surface and position management. No Windows capture logic here."""
import json
import logging
from PySide6.QtCore import QFile, QIODevice, QPoint, QRect, QSize, Qt, QTimer, Signal
from .docking import Dock, nearest, place
from PySide6.QtGui import QCursor, QDesktopServices, QRegion
from PySide6.QtCore import QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QWidget, QMessageBox
from .storage_bridge import StorageBridge
from .web import Bridge, LocalPage, UI, URL

log = logging.getLogger(__name__)


class Desktop(QWidget):
    loaded = Signal()
    test_requested = Signal(str)

    def __init__(self, smoke=False, store=None):
        self.smoke = smoke
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("闪记")
        self.dock = Dock(self, store.folder if store else None)
        self.picker_pos = self.dock.pos
        self.panel_size = QSize(356, 572)
        self.region = QRegion()
        self.drag_edge = ""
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
        if store is not None:
            self.storage = StorageBridge(store, self.channel)
            self.channel.registerObject("workspace", self.storage)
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
        config = dict(width=self.dock.size.width(), height=self.dock.size.height(), pinned=self.dock.pinned)
        scripts = [bytes(lib.readAll()).decode(), "window.sjWindowConfig=" + json.dumps(config),
                   (UI / "floating.js").read_text("utf-8"), (UI / "workspace.js").read_text("utf-8"),
                   (UI / "desktop.js").read_text("utf-8")]
        self.js("\n;".join(scripts))

    def load_failed(self):
        log.error("workspace.load_failed")
        if not self.smoke:
            QMessageBox.critical(None, "闪记", "无法读取本地数据，已停止启动。请查看日志。")
        QApplication.exit(6)

    def request_restart(self):
        self.restart_requested = True
        self.request_exit()

    def request_exit(self):
        log.info("app.quit_requested 退出前保存")
        self.js("sjDesktop.exitAfterSave()")

    def finish_exit(self, success):
        if success:
            QApplication.quit()
        else:
            self.restart_requested = False
            log.warning("workspace.exit_cancelled")
            self.reopen()
            QMessageBox.warning(self, "闪记", "有内容尚未保存，已取消退出。请检查磁盘空间后重试。")

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def js(self, script):
        self.page.runJavaScript(script)

    def on_ready(self):
        log.info("web.ready")
        if not self.smoke:
            QTimer.singleShot(160, lambda: self.setWindowOpacity(1))
        self.loaded.emit()

    def wake(self):
        self.dock.tab.hide()
        self.dock.timer.stop()
        if not self.smoke and not self.isVisible():
            # Chromium throttles hidden pages. Resume it before sending the JS command.
            self.resume_opacity = self.windowOpacity()
            self.setWindowOpacity(0)
            self.show()

    def reopen(self):
        log.info("window.reopen 展开主面板")
        self.wake()
        self.js("sjDesktop.showPanel()")
        self.raise_()
        self.activateWindow()

    def open_data(self):
        if hasattr(self, "storage"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.storage.store.folder)))

    def import_text(self, text, pt=None):
        log.info("picker.open mode=%s", "preview" if text else "manual")
        pt = pt or QCursor.pos()
        screen = QApplication.screenAt(pt) or self.screen()
        area = screen.availableGeometry()
        x = pt.x()+12 if pt.x()+384 <= area.right() else pt.x()-384
        y = pt.y()+12 if pt.y()+448 <= area.bottom() else pt.y()-448
        self.wake()
        self.picker_pos = QPoint(x, y)
        self.js("sjDesktop.importText(" + json.dumps(text) + ")")
        if not self.smoke:
            QTimer.singleShot(75, self.focus_import)

    def focus_import(self):
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            self.view.setFocus()

    def pin_panel(self, pinned):
        self.dock.pinned = pinned
        self.dock.timer.stop()
        self.dock.save()
        self.update_topmost()
        log.info("window.pin 固定窗口=%s", pinned)

    def update_topmost(self):
        top = bool(self.dock.pinned or self.dock.side or self.importing)
        handle = self.windowHandle()
        if handle and bool(handle.flags() & Qt.WindowStaysOnTopHint) != top:
            handle.setFlag(Qt.WindowStaysOnTopHint, top)

    def reset_panel(self):
        self.dock.size = QSize()
        self.dock.side = ""
        self.dock.pos = self.screen().availableGeometry().center() - QPoint(178, 286)
        self.dock.save()
        self.update_topmost()
        self.layout_region()
        log.info("window.reset 恢复初始大小与位置")

    def begin_drag(self, edge):
        if self.importing:
            return
        self.dock.timer.stop()
        self.dock.moving = True
        self.drag_edge = edge
        self.drag_rect = QRect(self.actual_pos, self.panel_size)
        if not edge:
            self.dock.side = ""
        self.dock.pos = self.drag_rect.topLeft()

    def move_panel(self, dx, dy):
        if self.dock.moving and not self.drag_edge:
            self.dock.pos = self.drag_rect.topLeft() + QPoint(dx, dy)
            self.layout_region()

    def adjust_size(self, size):
        if "w" in self.drag_edge:
            self.dock.pos.setX(self.drag_rect.right() + 1 - size.width())
        if "n" in self.drag_edge:
            self.dock.pos.setY(self.drag_rect.bottom() + 1 - size.height())
        self.panel_size = size

    def end_drag(self, width, height):
        if not self.dock.moving:
            return
        if self.drag_edge:
            self.dock.size = QSize(max(336, min(width, 860)), max(320, min(height, 764)))
            self.adjust_size(self.dock.size)
        rect = QRect(self.dock.pos, self.panel_size)
        screen = QApplication.screenAt(QCursor.pos()) or self.screen()
        area = screen.availableGeometry()
        self.dock.side = nearest(rect, area)
        self.dock.pos = place(rect, area, self.dock.side).topLeft()
        self.drag_edge = ""
        self.dock.moving = False
        self.dock.save()
        self.update_topmost()
        self.layout_region()
        log.info("window.drag 移动或缩放完成 size=%dx%d side=%s", width, height, self.dock.side or "free")

    def fit(self, region, quick, busy, size=None):
        was_quick = self.importing
        self.importing = quick
        self.dock.busy = busy
        if not quick and size and size.isValid():
            self.adjust_size(size)
        self.region = region
        if region.isEmpty():
            self.dock.tab.hide()
            self.hide()
            log.info("window.hide 用户收起面板")
            return
        if was_quick and not quick:
            self.dock.timer.stop()
            log.info("picker.restore 已返回主面板")
        self.update_topmost()
        self.layout_region()
        if not self.smoke and not self.dock.tab.isVisible() and not self.isVisible():
            self.show()
        if hasattr(self, "resume_opacity"):
            self.setWindowOpacity(self.resume_opacity)
            del self.resume_opacity
        if was_quick and not quick:
            self.raise_()

    def layout_region(self):
        if self.region.isEmpty():
            return
        box = self.region.boundingRect()
        pos = self.picker_pos if self.importing else self.dock.pos
        size = QSize(372, 436) if self.importing else self.panel_size
        screen = QApplication.screenAt(pos + QPoint(size.width()//2, size.height()//2))
        area = (screen or self.screen()).availableGeometry()
        edge = "" if self.importing or self.dock.moving else self.dock.side
        rect = QRect(pos, size)
        if not self.dock.moving:
            rect = place(rect, area, edge)
        # Anchor at the panel's top left. Popups and feedback never rewrite it.
        origin = QPoint(240, 26)
        dest = QRect(rect.topLeft() + box.topLeft() - origin, box.size())
        if not self.dock.moving:
            dest = place(dest, area.adjusted(-12, -10, 12, 18))
        self.actual_pos = dest.topLeft() + origin - box.topLeft()
        if self.geometry().size() != dest.size():
            log.debug("window.fit width=%d height=%d", dest.width(), dest.height())
        mask = self.region.translated(-box.topLeft())
        if self.geometry() != dest:
            self.setGeometry(dest)
        if self.view.pos() != -box.topLeft():
            self.view.move(-box.topLeft())
        if self.mask() != mask:
            self.setMask(mask)
