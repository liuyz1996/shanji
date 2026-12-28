"""Explicit folder selection, bounded background search and link-only navigation."""
from functools import partial
import json
import logging
import sqlite3
from pathlib import Path

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog

from ..storage.references import list_folders, LocalFile

_SCOPE_FAILURE = "目录读取失败，请稍后重试"

log = logging.getLogger(__name__)


def offers_for(references, paths):
    entries = []
    for path in paths:
        try:
            entries.append(references.offer(LocalFile.inspect(path)))
        except (OSError, ValueError, sqlite3.Error):
            continue
    return {"files": entries, "skipped": len(paths) - len(entries)}


class CollectionBridge(QObject):
    listed = Signal(int, str)
    _ready = Signal(int, object, bool)

    def __init__(self, window, references):
        super().__init__(window)
        self.refs = references
        self.sequence = 0
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._ready.connect(self._complete, Qt.QueuedConnection)
        self.choosing = False

    def _choose(self, directory):
        if self.choosing:
            return ""
        self.choosing = True
        parent = self.parent()
        parent.picker_watch.emit(False)
        try:
            if directory:
                return QFileDialog.getExistingDirectory(
                    parent, "选择要搜索的项目目录（包括子目录）", "",
                    QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks)
            return QFileDialog.getOpenFileName(parent, "选择要关联的原件")[0]
        finally:
            self.choosing = False
            if parent.importing:
                parent.picker_watch.emit(True)

    @Slot(result=str)
    def browseFile(self):
        value = self._choose(False)
        if not value:
            return ""
        return json.dumps(offers_for(self.refs, [value]))

    @Slot(result=str)
    def browseRoot(self):
        path = self._choose(True)
        if not path:
            return ""
        try:
            self.refs.add_root(Path(path))
            log.info("collection.root_added")
            return "ok"
        except sqlite3.Error:
            log.warning("collection.root_failed")
            return _SCOPE_FAILURE
        except (OSError, ValueError):
            return "请选择本地磁盘上的普通文件夹，不能选择整个盘符、联接点或网络位置"

    @Slot(str, result=bool)
    def forgetRoot(self, key):
        try:
            self.refs.forget_root(key)
        except sqlite3.Error:
            log.warning("collection.forget_failed")
            return False
        self.sequence += 1
        log.info("collection.root_forgotten")
        return True

    @Slot(str, result=bool)
    def confirmOffers(self, raw):
        try:
            keys = json.loads(raw)
            if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
                return False
            self.refs.verify_offers(set(keys))
            return True
        except (ValueError, RecursionError):
            log.warning("collection.original_unavailable")
            return False

    def _failed(self):
        log.warning("collection.scan_failed")
        self.listed.emit(self.request, json.dumps(dict(rows=[], roots=[], error=_SCOPE_FAILURE)))

    @Slot(int)
    def scan(self, request):
        self.sequence += 1
        generation = self.sequence
        self.request = request
        self.pool.clear()
        try:
            roots = list(self.refs.roots().values())
            self.pool.start(partial(self._scan, generation, roots))
        except (sqlite3.Error, ValueError, OSError, RuntimeError):
            self._failed()

    def _scan(self, generation, roots):
        try:
            records, partial_result = list_folders(roots)
        except Exception:
            # QRunnable has no exception channel. Always finish the active request.
            records, partial_result = None, False
        self._ready.emit(generation, records, partial_result)

    @Slot(int, object, bool)
    def _complete(self, generation, records, partial_result):
        if self.sequence != generation:
            return
        if records is None:
            self._failed()
            return
        try:
            roots = [{"key": key, "path": str(value[0])} for key, value in self.refs.roots().items()]
            self.refs.folders.clear()
            rows = [self.refs.directory(path, tag) for path, tag in records]
        except (sqlite3.Error, ValueError, OSError, RuntimeError):
            self._failed()
            return
        self.listed.emit(self.request, json.dumps(dict(rows=rows, roots=roots, partial=partial_result)))
        log.info("collection.index count=%d partial=%s", len(rows), partial_result)

    @Slot(str, str, result=str)
    def selectFolder(self, token, child):
        try:
            entry = self.refs.choose(token, child or None)
            log.info("collection.folder_selected created=%s", bool(child))
            return json.dumps(entry)
        except FileExistsError:
            return json.dumps({"error": "已有同名项目或文件，请刷新或修改名称"})
        except (ValueError, KeyError, OSError):
            return json.dumps({"error": "目录已变更、无权限或名称无效，请刷新后重试"})

    @Slot(str, result=str)
    def sourceInfo(self, token):
        try:
            file = self.refs.source(token)
        except sqlite3.Error:
            log.warning("collection.source_check_failed")
            return ""
        return str(file) if file else ""

    @Slot(str, result=bool)
    def locateSource(self, token):
        path = self.sourceInfo(token)
        return bool(path and QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent))))
