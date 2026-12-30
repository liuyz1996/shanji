"""Desktop settings and explicitly requested, local-only log management."""
from functools import partial
import json
import logging
import os
from pathlib import Path

from PySide6.QtCore import QFile, QObject, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from ..diagnostics import LOG, set_debug
from ..services.log_archive import LogArchive

log = logging.getLogger(__name__)


class MenuBridge(QObject):
    detailChanged = Signal(bool)
    logResult = Signal(int, str)
    notice = Signal(str)

    def __init__(self, window, log_dir):
        super().__init__(window)
        self.archive = None
        if log_dir is not None:
            current = next((Path(h.baseFilename) for h in LOG.handlers
                            if isinstance(h, logging.FileHandler)
                            and Path(h.baseFilename).parent == Path(log_dir)), None)
            self.archive = LogArchive(log_dir, current)
        # A large directory or a search across rotated files must not block Qt.
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)

    @Slot(result=bool)
    def detailed(self):
        return LOG.isEnabledFor(logging.DEBUG)

    @Slot(bool)
    def setDetail(self, enabled):
        if enabled != self.detailed():
            set_debug(enabled)
            self.detailChanged.emit(enabled)

    @Slot(int)
    def setTransparency(self, value):
        if 0 <= value <= 80:
            dock = self.parent().dock
            if dock.transparency == value:
                return
            dock.transparency = value
            dock.save()
            log.info("window.transparency percent=%d", value)

    @Slot(bool)
    def quitApp(self, discard):
        self.parent().request_exit(discard=discard)

    @Slot(int, result=bool)
    def confirmDiscard(self, request):
        window = self.parent()
        if not window.active_exit(request):
            return False
        # Time spent waiting for the user's decision is not a hung save.
        window.exit_guard.stop()
        if not window.isVisible():
            window.reopen()
        action = "重启" if getattr(window, "restart_requested", False) else "退出"
        reply = QMessageBox.question(
            window, "还有未提交的内容",
            f"仍有未提交的输入、编辑或导入内容。放弃这些内容并{action}闪记？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if not window.active_exit(request):
            return False
        if reply == QMessageBox.Yes:
            window.exit_guard.start()
            return True
        window.cancel_exit()
        log.info("app.quit_cancelled reason=unsaved")
        return False

    @Slot(int, str, str, str, int, bool)
    def requestLogs(self, request, session, level, query, offset, refresh):
        if len(session) > 96 or len(query) > 256 or not 0 <= offset <= 1000000:
            self.logResult.emit(request, '{"error":"invalid"}')
            return
        self.pool.clear()
        self.pool.start(partial(self._read, request, session, level, query, offset, refresh))

    def _read(self, request, session, level, query, offset, refresh):
        result = dict(rows=[], more=False, session=session)
        try:
            if refresh or not session:
                choices = self.archive.sessions() if self.archive else []
                result["sessions"] = choices
                if not any(item["id"] == session for item in choices):
                    session = choices[0]["id"] if choices else ""
                    result["session"] = session
                    offset = 0
            if self.archive and session:
                result.update(self.archive.entries(session, level, query, offset, refresh=refresh))
        except (ValueError, OSError):
            result["error"] = "unavailable"
        self.logResult.emit(request, json.dumps(result, ensure_ascii=False))

    @Slot(str, result=bool)
    def openLog(self, session):
        if self.archive is None:
            return False
        try:
            if session:
                target = self.archive.path(session)
            else:
                target = self.archive.directory()
            return QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
        except (ValueError, OSError):
            return False

    @Slot()
    def cleanOldLogs(self):
        """Require native consent and recheck the file identities after the prompt."""
        if not self.archive or not self.archive.current:
            self.notice.emit("无法确认本次日志，已保留所有文件")
            return
        try:
            candidates = {p: p.lstat() for p in self.archive.old_files(30)}
            if not candidates:
                self.notice.emit("没有超过 30 天的历史日志")
                return
            answer = QMessageBox.question(
                self.parent(), "清理历史日志",
                f"将 30 天前的 {len(candidates)} 个闪记日志文件移到回收站？\n本次运行和最近 30 天的日志都会保留。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            eligible = set(self.archive.old_files(30))
            moved = 0
            for path, info in candidates.items():
                if path in eligible and os.path.samestat(info, path.lstat()):
                    if QFile(str(path)).moveToTrash():
                        moved += 1
            log.info("logs.cleanup eligible=%d moved=%d", len(candidates), moved)
            message = f"已移到回收站 {moved} 个日志文件"
            if moved != len(candidates):
                message += f"，另有 {len(candidates) - moved} 个已跳过"
            self.notice.emit(message)
        except OSError:
            self.notice.emit("部分日志不可用，请刷新后重试")
