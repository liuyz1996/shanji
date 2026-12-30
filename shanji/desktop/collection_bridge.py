"""Explicit folder selection, bounded background search and link-only navigation."""
from functools import partial
import json
import logging
import sqlite3
from pathlib import Path
from threading import Event

from PySide6.QtCore import QObject, QThreadPool, QTimer, Signal, Slot, Qt
from PySide6.QtWidgets import QFileDialog

from ..storage import references as sources
from ..storage.references import list_folders, LocalFile
from ..windows.reveal import reveal_file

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


def _retire_pool(pool, *_):
    # A QObject child pool would synchronously join a Python worker while
    # destroying the bridge. Keep the pool alive until the worker has exited.
    try:
        pool.clear()
        if pool.activeThreadCount():
            QTimer.singleShot(25, partial(_retire_pool, pool))
        else:
            pool.deleteLater()
    except RuntimeError:
        # QApplication may have already destroyed the pool at process exit.
        return


def _inspect_offers(check, ready, closed):
    _, cancelled, files = check
    try:
        ok = all(not closed.is_set() and not cancelled.is_set() and sources._same_file(file)
                 for file in files.values())
    except Exception:
        log.warning("collection.check_failed")
        ok = False
    if not cancelled.is_set() and not closed.is_set():
        try:
            ready.emit(check, ok)
        except RuntimeError:
            # The window was destroyed during a filesystem call.
            return


class CollectionBridge(QObject):
    listed = Signal(int, str)
    offersChecked = Signal(int, bool)
    locateFailed = Signal()
    _checked = Signal(object, bool)
    _ready = Signal(int, object, bool)

    def __init__(self, window, references):
        super().__init__(window)
        self.refs = references
        self.sequence = 0
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._ready.connect(self._complete, Qt.QueuedConnection)
        self.choosing = False
        self._closed = Event()
        self.destroyed.connect(self._closed.set)
        self.check_pool = QThreadPool()
        self.destroyed.connect(partial(_retire_pool, self.check_pool))
        self.check_pool.setMaxThreadCount(1)
        self._check = None
        self._checked.connect(self._finish_check, Qt.QueuedConnection)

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

    @Slot(int)
    def cancelCheck(self, request):
        if self._check and self._check[0] == request:
            self._check[1].set()
            self._check = None
            self.check_pool.clear()

    @Slot(int, str)
    def confirmOffers(self, request, raw):
        """Only snapshot immutable offers here. Never send SQLite handles to workers."""
        if self._check:
            self.cancelCheck(self._check[0])
        try:
            keys = json.loads(raw)
            if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
                raise ValueError("Invalid selection")
            files = {key: self.refs.pending[key] for key in keys}
            check = (request, Event(), files)
            self._check = check
            self.check_pool.start(partial(_inspect_offers, check, self._checked, self._closed))
        except (KeyError, ValueError, RecursionError, RuntimeError):
            self._check = None
            self.offersChecked.emit(request, False)

    @Slot(object, bool)
    def _finish_check(self, check, ok):
        if check is not self._check:
            return
        self._check = None
        request, _, files = check
        ok = ok and all(self.refs.pending.get(key) is file for key, file in files.items())
        if not ok:
            log.warning("collection.original_unavailable")
        self.offersChecked.emit(request, ok)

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
        return bool(path and reveal_file(Path(path), QThreadPool.globalInstance(), self.locateFailed))
