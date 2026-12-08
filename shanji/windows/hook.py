"""Keep low-level mouse callbacks short. No disk access in the mouse handler."""
import ctypes as c
from ctypes import wintypes as w
import logging
import os
import threading

from PySide6.QtCore import QObject, Signal
from .native import at, chain, install, kernel, key, module, owner, proc_type, remove, user

log = logging.getLogger(__name__)

class HotClick(QObject):
    clicked = Signal(int, int)
    tested = Signal(int)
    probe = None
    failed = Signal(int)
    modifier = "Alt"
    enabled = True
    thread_id = 0
    swallowed = False

    def start(self):
        self.thread = threading.Thread(target=self.listen, name='MouseHook', daemon=True)
        self.thread.start()

    def listen(self):
        self.thread_id = kernel.GetCurrentThreadId()
        callback = proc_type(self.mouse)
        handle = install(14, callback, module(None), 0)
        if not handle:
            self.thread_id = 0
            self.failed.emit(c.get_last_error())
            return
        log.info("hook.installed")
        msg = w.MSG()
        try:
            while user.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                user.TranslateMessage(c.byref(msg))
                user.DispatchMessageW(c.byref(msg))
        finally:
            remove(handle)
            self.thread_id = 0
            log.info("hook.removed")

    def stop(self):
        if self.thread_id:
            user.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
            self.thread.join(.5)

    def mouse(self, code, message, addr):
        if code == 0 and message == 0x202 and self.swallowed:
            self.swallowed = False
            return 1
        if code == 0 and message == 0x201 and self.enabled:
            mods = {"Alt": 18, "Control": 17, "Shift": 16}
            probe = self.probe
            wanted = mods[probe[1] if probe else self.modifier]
            if key(wanted) & 0x8000 and not any(key(v) & 0x8000 for v in (16,17,18,91,92) if v != wanted):
                pt = c.cast(addr, c.POINTER(w.POINT)).contents
                pid = w.DWORD()
                owner(at(pt), c.byref(pid))
                if pid.value != os.getpid():
                    self.swallowed = True
                    if probe:
                        self.tested.emit(probe[0])
                    else:
                        self.clicked.emit(pt.x, pt.y)
                    return 1
        return chain(None, code, message, addr)
