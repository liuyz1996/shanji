"""Select one verified file in its containing Explorer folder without opening it."""

import ctypes as c
import logging
from ctypes import wintypes as w
from functools import partial

from ..file_policy import LocalFile
from .native import bind

log = logging.getLogger(__name__)
_STA = 2  # COINIT_APARTMENTTHREADED
_ole = c.WinDLL("ole32")
_shell = c.WinDLL("shell32")
_initialize = bind(_ole, "CoInitializeEx", c.c_long, c.c_void_p, w.DWORD)
_uninitialize = bind(_ole, "CoUninitialize", None)
_free = bind(_ole, "CoTaskMemFree", None, c.c_void_p)
_parse = bind(
    _shell,
    "SHParseDisplayName",
    c.c_long,
    w.LPCWSTR,
    c.c_void_p,
    c.POINTER(c.c_void_p),
    w.DWORD,
    c.POINTER(w.DWORD),
)
_select = bind(
    _shell,
    "SHOpenFolderAndSelectItems",
    c.c_long,
    c.c_void_p,
    w.UINT,
    c.POINTER(c.c_void_p),
    w.DWORD,
)


def _select_file(file):
    """Run the Shell parser on a worker. No command line or file activation."""
    if _initialize(None, _STA) not in (0, 1):
        return False
    try:
        if LocalFile.inspect(file.path) != file:
            return False
        item = c.c_void_p()
        try:
            if _parse(str(file.path), None, c.byref(item), 0, None) != 0 or not item:
                return False
            if LocalFile.inspect(file.path) != file:
                return False
            # Zero children means the absolute PIDL itself is the item to select.
            return _select(item, 0, None, 0) == 0
        finally:
            if item:
                _free(item)
    finally:
        # Both S_OK and S_FALSE must be balanced on this thread.
        _uninitialize()


def _run(file, failed):
    try:
        if _select_file(file):
            log.debug("reveal.selection_requested")
            return
    except (OSError, ValueError, c.ArgumentError):
        pass
    log.warning("reveal.selection_failed")
    try:
        failed.emit()
    except RuntimeError:
        # A pending Shell operation may outlive its originating window.
        return


def reveal_file(path, pool, failed):
    """Input comes only from the host's validated lookup. Return queue acceptance."""
    try:
        file = LocalFile.inspect(path)
        pool.start(partial(_run, file, failed))
        return True
    except (OSError, ValueError, RuntimeError):
        log.warning("reveal.request_rejected")
        return False
