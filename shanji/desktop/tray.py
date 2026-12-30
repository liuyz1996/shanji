import logging
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import QMenu, QStyle, QSystemTrayIcon

from .. import __version__
from ..diagnostics import LOG

log = logging.getLogger(__name__)


class Tray(QSystemTrayIcon):
    def __init__(self, window, log_dir, toggle):
        icon = window.windowIcon()
        if icon.isNull():
            icon = window.style().standardIcon(QStyle.SP_FileDialogDetailedView)
        super().__init__(icon, window)
        self.setToolTip(f"闪记 v{__version__}")
        self.menu = QMenu(window)
        self.floating = self.menu.addAction("打开悬浮窗口", lambda: self.open_view("floating"))
        self.library = self.menu.addAction("资料管理", lambda: self.open_view("library"))
        self.paste = self.menu.addAction("收取剪贴板")
        # The controller owns the on/off state. The visible action describes
        # what the next click will do, without an ambiguous check mark.
        self.switch = QAction(self)
        self.switch.setCheckable(True)
        self.switch.setChecked(True)
        self.switch.toggled.connect(toggle)
        self.pause = self.menu.addAction("暂停收取", self.switch.toggle)
        self.switch.changed.connect(self.sync_switch)
        self.preferences = self.menu.addAction("偏好设置", lambda: self.open_view("preferences"))
        self.menu.addAction("打开数据目录", window.open_data)
        self.menu.addSeparator()
        self.detail = self.menu.addAction("详细运行日志")
        self.detail.setCheckable(True)
        self.detail.setChecked(window.controls.detailed())
        self.detail.toggled.connect(window.controls.setDetail)
        window.controls.detailChanged.connect(self.detail.setChecked)
        self.menu.addAction("查看本次日志", self.open_current)
        self.menu.addAction("打开日志目录", lambda: self.open_logs(log_dir))
        self.menu.addSeparator()
        self.menu.addAction("保存并重启", window.request_restart)
        self.menu.addAction("退出闪记", window.request_exit)
        self.setContextMenu(self.menu)
        self.activated.connect(lambda why: window.reopen()
                               if why == QSystemTrayIcon.ActivationReason.Trigger else None)

    def sync_switch(self):
        self.pause.setEnabled(self.switch.isEnabled())
        self.pause.setText("暂停收取" if self.switch.isChecked() else "恢复收取")

    def open_view(self, mode):
        window = self.parent()
        if mode not in {"floating", "library", "preferences"} or window.exit_started is not None:
            return
        window.reopen()
        if not window.renderer_failed and not window.importing:
            log.info("tray.open_view mode=%s", mode)
            window.js(f"window.sjDesktop?.openView?.('{mode}')")

    def open_current(self):
        for handler in LOG.handlers:
            if isinstance(handler, logging.FileHandler):
                log.info("log.open 查看本次日志")
                self.open_logs(Path(handler.baseFilename))
                break

    def open_logs(self, directory):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            log.warning("logs.open_failed")
            self.showMessage("闪记日志", str(directory))

    def keyboard_failed(self, code):
        log.warning("hook.keyboard_failed winerror=%d", code)
        self.showMessage("闪记", "键盘收藏不可用。可按住收取键右击，或从托盘选择「收下剪贴板」。")

    def failed(self, code):
        log.error("hook.failed winerror=%d", code)
        self.switch.setChecked(False)
        self.switch.setEnabled(False)
        self.showMessage("闪记", f"快捷导入启动失败 ({code})，请查看日志。")
