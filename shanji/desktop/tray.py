import logging

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

log = logging.getLogger(__name__)


class Tray(QSystemTrayIcon):
    def __init__(self, window, log_dir, toggle):
        super().__init__(window.style().standardIcon(QStyle.SP_FileDialogDetailedView), window)
        self.setToolTip("闪记 · 开发预览")
        self.menu = QMenu(window)
        self.menu.addAction("打开闪记", window.reopen)
        self.menu.addAction("演示导入", window.demo)
        self.switch = self.menu.addAction("启用按键点选")
        self.switch.setCheckable(True)
        self.switch.setChecked(True)
        self.switch.toggled.connect(toggle)
        self.menu.addSeparator()
        self.menu.addAction("打开日志目录", lambda: self.open_logs(log_dir))
        self.menu.addAction("退出", QApplication.quit)
        self.setContextMenu(self.menu)
        self.activated.connect(lambda why: window.reopen() if why == self.Trigger else None)

    def open_logs(self, directory):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            log.warning("logs.open_failed")
            self.showMessage("闪记日志", str(directory))

    def failed(self, code):
        log.error("hook.failed winerror=%d", code)
        self.switch.setChecked(False)
        self.switch.setEnabled(False)
        self.showMessage("闪记", f"快捷导入启动失败 ({code})，请查看日志。")
