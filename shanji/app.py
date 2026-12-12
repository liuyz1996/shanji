"""Wire concrete dependencies at startup, on the GUI thread."""
import hashlib
import logging
import os
from pathlib import Path
import sys
import subprocess

from PySide6.QtCore import QObject, QPoint, QTimer, Slot, Qt, QLockFile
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
        self._dismissing = False
        self._deferred = []
        self._focus_on_ready = True
        self.tray = Tray(window, log_dir, self.toggle)
        self.hook.failed.connect(self.tray.failed)
        self.hook.clicked.connect(self.clicked, Qt.QueuedConnection)
        self.hook.outside_pressed.connect(self.outside_pressed, Qt.QueuedConnection)
        self.hook.outside_clicked.connect(self.dismiss_picker, Qt.QueuedConnection)
        window.picker_watch.connect(self.watch_picker)
        self.capture.ready.connect(self.import_ready)
        self.capture.skipped.connect(window.selection_skipped)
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
        self._focus_on_ready = True
        self.hook.watch_picker(True)
        self.capture.request(x, y, QCursor.pos())

    @Slot()
    def outside_pressed(self):
        self._focus_on_ready = False
        self.parent().stop_picker_focus()

    @Slot(str, QPoint)
    def import_ready(self, text, point):
        if self._dismissing:
            # The prior picker is still returning to its original position.
            self._deferred.append((text, point))
            return
        self.parent().import_text(text, point, focus=self._focus_on_ready)

    @Slot(bool)
    def watch_picker(self, active):
        if self._dismissing:
            # An outside click already cancelled that request. Its delayed
            # close acknowledgement must not cancel a newer shortcut.
            if not active:
                self._dismissing = False
                deferred, self._deferred = self._deferred, []
                for text, point in deferred:
                    self.import_ready(text, point)
            return
        self.hook.watch_picker(active)
        if not active:
            # Closing from inside the picker must also invalidate a second
            # shortcut still waiting for its background selection.
            self.capture.cancel()

    @Slot()
    def dismiss_picker(self):
        self.capture.cancel()
        self.hook.watch_picker(False)
        self._deferred.clear()
        if not self._dismissing:
            self._dismissing = self.parent().dismiss_picker()


def run(mode, log_dir):
    app = QApplication(sys.argv[:1])
    if mode == "desktop":
        folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Shanji"
        folder.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(folder / "desktop.lock"))
        lock.setStaleLockTime(0)
        server_name = "Shanji-" + hashlib.sha256(str(folder).encode()).hexdigest()[:20]
        command = b"quit" if "--quit" in sys.argv else b"restart" if "--restart" in sys.argv else b"show"
        if not lock.tryLock(0):
            if lock.error() == QLockFile.LockFailedError:
                client = QLocalSocket()
                client.connectToServer(server_name)
                if client.waitForConnected(700):
                    client.write(command + b"\n")
                    if not client.waitForBytesWritten(1000):
                        log.error("app.command_failed")
                        return 1
                    log.info("app.command_sent command=%s", command.decode())
                    client.disconnectFromServer()
                    return 0
            log.warning("app.lock_failed reason=%s", lock.error().name)
            message = ("闪记正在运行，请从系统托盘打开。为避免快捷键冲突，本次不再启动。"
                       if lock.error() == QLockFile.LockFailedError else "无法创建运行锁，请检查日志目录权限。")
            QMessageBox.information(None, "闪记", message)
            return 1
        if command == b"quit":
            return 0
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

            def receive(client):
                if not client.canReadLine():
                    return
                action = bytes(client.readLine(32)).strip()
                client.close()
                if not window.controller.started:
                    return
                if action == b"restart":
                    window.request_restart()
                elif action == b"quit":
                    window.request_exit()
                elif action == b"show":
                    window.reopen()

            def reactivate():
                while server.hasPendingConnections():
                    client = server.nextPendingConnection()
                    client.setReadBufferSize(32)
                    client.disconnected.connect(client.deleteLater)
                    client.readyRead.connect(lambda c=client: receive(c))
                    receive(client)

            server.newConnection.connect(reactivate)
            if not server.listen(server_name):
                log.warning("app.reactivation_unavailable")
            app.aboutToQuit.connect(server.close)
    code = app.exec()
    if mode == "desktop":
        lock.unlock()
        if code == 0 and getattr(window, "restart_requested", False):
            log.info("app.restart 保存成功，正在重启")
            args = [sys.executable]
            if not getattr(sys, "frozen", False):
                args.append(str(Path(sys.argv[0]).resolve()))
            subprocess.Popen(args, close_fds=True)
    return code
