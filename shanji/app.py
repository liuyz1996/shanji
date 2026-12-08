"""Wire concrete dependencies at startup, on the GUI thread."""
import hashlib
import logging
import os
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QTimer, Slot, Qt, QLockFile
from PySide6.QtGui import QCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView

from .desktop.tray import Tray
from .desktop.web import URL
from .desktop.window import Desktop
from .services.capture import CaptureService
from .services.shortcuts import ShortcutCheck
from .storage.workspace import Workspace

log = logging.getLogger(__name__)


class Controller(QObject):
    def __init__(self, window, hook, capture, log_dir):
        super().__init__(window)
        self.hook = hook
        self.capture = capture
        self.tray = Tray(window, log_dir, self.toggle)
        self.hook.failed.connect(self.tray.failed)
        self.hook.clicked.connect(self.clicked, Qt.QueuedConnection)
        self.capture.ready.connect(window.import_text)
        self.check = ShortcutCheck(hook, self)
        window.test_requested.connect(self.check.begin)
        self.check.feedback.connect(self.feedback)
        window.loaded.connect(self.start)
        QApplication.instance().aboutToQuit.connect(self.hook.stop)
        self.started = False

    def start(self):
        if not self.started:
            self.started = True
            self.tray.show()
            self.hook.start()

    def toggle(self, enabled):
        self.hook.enabled = enabled
        if not enabled:
            self.check.cancel()
        log.info("hook.enabled value=%s", enabled)

    def feedback(self, status, name):
        import json
        self.parent().js(f"sjDesktop.shortcutResult({json.dumps(status)}, {json.dumps(name)})")

    @Slot(int, int)
    def clicked(self, x, y):
        self.capture.request(x, y, QCursor.pos())


def run(mode, log_dir):
    app = QApplication(sys.argv[:1])
    if mode == "desktop":
        folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Shanji"
        folder.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(folder / "desktop.lock"))
        lock.setStaleLockTime(0)
        server_name = "Shanji-" + hashlib.sha256(str(folder).encode()).hexdigest()[:20]
        if not lock.tryLock(0):
            if lock.error() == QLockFile.LockFailedError:
                client = QLocalSocket()
                client.connectToServer(server_name)
                if client.waitForConnected(700):
                    log.info("app.activated 已唤回正在运行的闪记")
                    client.disconnectFromServer()
                    return 0
            log.warning("app.lock_failed reason=%s", lock.error().name)
            message = ("闪记正在运行，请从系统托盘打开。为避免快捷键冲突，本次不再启动。"
                       if lock.error() == QLockFile.LockFailedError else "无法创建运行锁，请检查日志目录权限。")
            QMessageBox.information(None, "闪记", message)
            return 1
        try:
            store = Workspace(folder)
        except Exception:
            log.exception("workspace.open_failed")
            QMessageBox.critical(None, "闪记", "本地数据无法读取。已保留原文件，请查看日志。")
            return 6
        app.aboutToQuit.connect(store.close)
    if mode == "reference":
        window = QWebEngineView()
        window.resize(1320, 820)
        window.load(URL)
        window.show()
    else:
        app.setQuitOnLastWindowClosed(False)
        window = Desktop(smoke=mode == "smoke", store=store if mode == "desktop" else None)
        if mode == "smoke":
            from .smoke import check
            window.loaded.connect(lambda: check(window))
            QTimer.singleShot(20000, lambda: app.exit(5))
        else:
            from .windows.hook import HotClick
            from .windows.selection import read_point
            hook = HotClick()
            if store.data:
                hook.modifier = store.data["mod"]
            window.controller = Controller(window, hook, CaptureService(read_point), log_dir)
            server = QLocalServer(app)
            server.setSocketOptions(QLocalServer.UserAccessOption)

            def reactivate():
                while server.hasPendingConnections():
                    server.nextPendingConnection().deleteLater()
                if window.controller.started:
                    window.reopen()

            server.newConnection.connect(reactivate)
            if not server.listen(server_name):
                log.warning("app.reactivation_unavailable")
            app.aboutToQuit.connect(server.close)
    return app.exec()
