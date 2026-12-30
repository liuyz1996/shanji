"""Wire concrete dependencies at startup, on the GUI thread."""
import hashlib
import logging
import os
from pathlib import Path
import sys
import subprocess

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import QObject, QPoint, QTimer, Slot, Qt, QLockFile, qVersion
from PySide6.QtGui import QCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView

from .desktop.health import UiWatchdog
from .desktop.layouts import logical_point
from .desktop.tray import Tray
from .desktop.web import REFERENCE_URL
from .desktop.window import Desktop
from .diagnostics import current_number, operation, trace_call
from .services.capture import CaptureService
from .services.clipboard import Clip, read_clipboard
from .services.shortcuts import ShortcutCheck
from .storage.workspace import Workspace

log = logging.getLogger(__name__)


class Controller(QObject):
    def __init__(self, window, hook, capture, log_dir, clipboard_reader=read_clipboard):
        super().__init__(window)
        self.hook = hook
        self.capture = capture
        self._read_clip = clipboard_reader
        self._settings = False
        self._dismissing = False
        self._deferred = []
        self._focus_on_ready = True
        self.tray = Tray(window, log_dir, self.toggle)
        self.hook.failed.connect(self.tray.failed)
        self.hook.keyboard_failed.connect(self.tray.keyboard_failed)
        self.hook.clipboard_requested.connect(self.collect_clipboard, Qt.QueuedConnection)
        self.tray.paste.triggered.connect(self.collect_clipboard)
        window.collect_requested.connect(self.collect_clipboard, Qt.QueuedConnection)
        window.settings_visible.connect(self.settings_visible)
        window.mode_requested.connect(self.set_mode)
        self.hook.clicked.connect(self.clicked, Qt.QueuedConnection)
        self.hook.outside_pressed.connect(self.outside_pressed, Qt.QueuedConnection)
        self.hook.outside_clicked.connect(self.dismiss_picker, Qt.QueuedConnection)
        window.picker_watch.connect(self.watch_picker)
        window.exit_pending.connect(self.pause_import)
        self.capture.ready.connect(self.import_ready)
        self.capture.skipped.connect(window.selection_skipped)
        self.check = ShortcutCheck(hook, self)
        window.test_requested.connect(self.check.begin)
        self.check.feedback.connect(self.feedback)
        window.loaded.connect(self.start)
        QApplication.instance().aboutToQuit.connect(self.hook.stop)
        self.started = False

    @trace_call
    def start(self):
        if not self.started:
            self.started = True
            self.toggle(self.tray.switch.isChecked())
            self.tray.show()
            self.hook.start()
            log.info("app.ready tray=%s hook=requested", self.tray.isVisible())

    @Slot(bool)
    def settings_visible(self, visible):
        self._settings = bool(visible)
        self.hook.settings_visible(visible)

    @Slot(str)
    def set_mode(self, mode):
        self.hook.mode = mode
        log.info("shortcut.mode_changed")

    def toggle(self, enabled):
        window = self.parent()
        self.hook.enabled = enabled and window.exit_started is None and not window.renderer_failed
        self.tray.paste.setEnabled(self.hook.enabled)
        window.js(f"sjDesktop.setCollectionEnabled({str(self.hook.enabled).lower()})")
        if not enabled:
            self.check.cancel()
            self.capture.cancel()
            self._deferred.clear()
            if not self.parent().importing:
                self.hook.watch_picker(False)
        log.info("hook.enabled value=%s", enabled)

    @Slot(bool)
    def pause_import(self, pending):
        self.toggle(not pending and self.tray.switch.isChecked())
        if pending:
            self.hook.watch_picker(False)
        elif self.parent().importing and self.parent().isVisible():
            self.hook.watch_picker(True)

    def feedback(self, status, name):
        import json
        self.parent().js(f"sjDesktop.shortcutResult({json.dumps(status)}, {json.dumps(name)})")

    @Slot()
    @trace_call
    def collect_clipboard(self):
        window = self.parent()
        if (not self.hook.enabled or self.hook.probe or self._settings or self._dismissing
                or window.importing or window.exit_started is not None or self.capture.active):
            return
        log.info("shortcut.clipboard explicit=True")
        self._focus_on_ready = True
        self.hook.watch_picker(True)
        point = QCursor.pos()
        try:
            payload = self._read_clip()
        except Exception:
            log.warning("clipboard.unavailable")
            payload = Clip("error", "busy")
        self.capture.request_clipboard(payload, point)

    @Slot(int, int)
    @trace_call
    def clicked(self, x, y):
        # This slot runs on the GUI thread. The mouse hook only posts a signal.
        if self.parent().exit_started is not None or not self.hook.enabled or self._settings:
            return
        log.info("shortcut.trigger picker=%s closing=%s", self.parent().importing, self._dismissing)
        self._focus_on_ready = True
        self.hook.watch_picker(True)
        point = logical_point(x, y, QApplication.screens(), QCursor.pos())
        self.capture.request(x, y, point)

    @Slot()
    def outside_pressed(self):
        log.debug("picker.outside_press focus_suppressed=True")
        self._focus_on_ready = False
        self.parent().stop_picker_focus()

    @Slot(object, QPoint)
    def import_ready(self, text, point):
        if self._dismissing:
            # The prior picker is still returning to its original position.
            self._deferred.append((text, point, current_number("capture")))
            log.info("picker.deferred count=%d", len(self._deferred))
            return
        log.debug("picker.deliver request_focus=%s", self._focus_on_ready)
        self.parent().import_text(text, point, focus=self._focus_on_ready)

    @Slot(bool)
    def watch_picker(self, active):
        if self._dismissing:
            # An outside click already cancelled that request. Its delayed
            # close acknowledgement must not cancel a newer shortcut.
            if not active:
                self._dismissing = False
                deferred, self._deferred = self._deferred, []
                for text, point, number in deferred:
                    with operation("capture", number):
                        log.info("picker.resume")
                        self.import_ready(text, point)
            return
        self.hook.watch_picker(active)
        if not active:
            # Closing from inside the picker must also invalidate a second
            # shortcut still waiting for its background selection.
            self.capture.cancel()

    @Slot()
    @trace_call
    def dismiss_picker(self):
        log.debug("picker.outside_click pending=%s deferred=%d",
                  self.capture.active is not None, len(self._deferred))
        self.capture.cancel()
        self.hook.watch_picker(False)
        self._deferred.clear()
        if not self._dismissing:
            self._dismissing = self.parent().dismiss_picker()


def _forward_command(server_name, command, error):
    if error == QLockFile.LockFailedError:
        client = QLocalSocket()
        client.connectToServer(server_name)
        if client.waitForConnected(700):
            packet = command + b"\n"
            if client.write(packet) != len(packet) or (client.bytesToWrite() and not client.waitForBytesWritten(1000)):
                log.error("app.command_failed")
                return 1
            if not client.canReadLine():
                client.waitForReadyRead(3000)
            reply = bytes(client.readLine(32)).strip()
            client.disconnectFromServer()
            if reply in (b"queued", b"accepted"):
                log.info("app.command_sent command=%s status=%s", command.decode(), reply.decode())
                return 0
            # Older servers understand the same line but close without an ACK.
            # Never replay a command with an unknown outcome.
            log.warning("app.command_unconfirmed busy=%s", reply == b"busy")
            return 1
    log.warning("app.lock_failed reason=%s", error.name)
    message = ("闪记正在运行，请从系统托盘打开。为避免快捷键冲突，本次不再启动。"
               if error == QLockFile.LockFailedError else "无法创建运行锁，请检查日志目录权限。")
    QMessageBox.information(None, "闪记", message)
    return 1


def _listen_for_commands(app, window, server_name):
    # Qt owns the server for the entire event loop, including startup.
    server = QLocalServer(app)
    server.setSocketOptions(QLocalServer.UserAccessOption)

    actions = {b"restart": window.request_restart, b"quit": window.request_exit, b"show": window.reopen}
    queued = None

    def dispatch(action):
        nonlocal queued
        if action not in actions:
            return b"invalid"
        if window.renderer_failed or window.exit_started is not None or window.exit_approved:
            return b"busy"
        if not window.controller.started:
            # An exit supersedes show. The first exit wins conflicts, duplicates coalesce.
            if queued not in (None, b"show", action):
                return b"busy"
            queued = action
            return b"queued"
        actions[action]()
        return b"accepted"

    def ready():
        nonlocal queued
        if queued is not None:
            command, queued = queued, None
            log.info("app.command_dequeued status=%s", dispatch(command).decode())

    window.loaded.connect(ready)

    def receive(client):
        if not client.canReadLine():
            if client.bytesAvailable() >= 32:
                client.close()
            return
        action = bytes(client.readLine(32)).strip()
        status = dispatch(action)
        log.info("app.command_received status=%s", status.decode())
        client.write(status + b"\n")
        client.disconnectFromServer()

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
    return server


def _feature_check(app):
    if "--media" in sys.argv:
        from .smoke_media import check
    else:
        from .smoke_collection import check
    return check(app)


def _release_workspace(storage, lock):
    # Renderer failure bypasses the ordinary flush acknowledgement. Do not let
    # the next instance open the workspace while an older transaction can win.
    storage.writer.drain()
    storage.store.close()
    lock.unlock()


def run(mode, log_dir):
    app = QApplication(sys.argv[:1])
    log.info("runtime.ready platform=%s qt=%s pyside=%s screens=%d scale=%.2f",
             sys.platform, qVersion(), pyside_version, len(app.screens()),
             app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 0)
    if mode == "smoke" and {"--media", "--collection"}.intersection(sys.argv):
        return _feature_check(app)
    if mode == "desktop":
        folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Shanji"
        folder.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(folder / "desktop.lock"))
        lock.setStaleLockTime(0)
        server_name = "Shanji-" + hashlib.sha256(str(folder).encode()).hexdigest()[:20]
        command = (b"quit" if "--quit" in sys.argv else
                   b"restart" if "--restart" in sys.argv else b"show")
        if not lock.tryLock(0):
            return _forward_command(server_name, command, lock.error())
        if command == b"quit":
            log.info("app.command_skipped command=quit reason=not_running")
            return 0
        try:
            store = Workspace(folder)
        except Exception:
            log.exception("workspace.open_failed")
            QMessageBox.critical(None, "闪记", "本地数据无法读取。已保留原文件，请查看日志。")
            return 6
    if mode == "reference":
        window = QWebEngineView()
        window.resize(1320, 820)
        window.load(REFERENCE_URL)
        window.show()
    else:
        app.setQuitOnLastWindowClosed(False)
        window = Desktop(smoke=mode == "smoke", store=store if mode == "desktop" else None,
                         log_dir=log_dir if mode == "desktop" else None)
        if mode == "smoke":
            from .smoke import check
            window.loaded.connect(lambda: check(window))
            QTimer.singleShot(20000, lambda: app.exit(5))
        else:
            from .windows.hook import HotClick
            from .windows.selection import read_point
            hook = HotClick()
            if store.data:
                hook.modifier = store.data.get("collectionKey", store.data["mod"])
                hook.mode = store.data.get("captureMode", "double")
            window.controller = Controller(window, hook, CaptureService(read_point, timeout_ms=1200), log_dir)
            window.command_server = _listen_for_commands(app, window, server_name)
            watchdog = UiWatchdog(app, window=window)
            watchdog.start()
            app.aboutToQuit.connect(watchdog.stop)
    log.debug("app.event_loop_start")
    code = app.exec()
    log.debug("app.event_loop_end code=%d", code)
    if mode == "desktop":
        _release_workspace(window.storage, lock)
        if code == 0 and getattr(window, "restart_requested", False):
            log.info("app.restart recovery=%s", window.renderer_failed)
            args = [sys.executable]
            if not getattr(sys, "frozen", False):
                args.append(str(Path(sys.argv[0]).resolve()))
            subprocess.Popen(args, close_fds=True)
    return code
