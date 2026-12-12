"""Keep low-level mouse callbacks short. No disk access in the mouse handler."""
import ctypes as c
from ctypes import wintypes as w
import logging
import os
import threading

from PySide6.QtCore import QObject, Signal
from .native import at, chain, install, kernel, key, module, owner, proc_type, remove, user

log = logging.getLogger(__name__)

MOVE = 0x200
LEFT, RIGHT, MIDDLE = 0x201, 0x204, 0x207
RELEASE = {LEFT: 0x202, RIGHT: 0x205, MIDDLE: 0x208}
MODIFIERS = {"Alt": 18, "Control": 17, "Shift": 16}


def external(point):
    pid = w.DWORD()
    owner(at(point), c.byref(pid))
    return pid.value != os.getpid()


class HotClick(QObject):
    clicked = Signal(int, int)
    outside_pressed = Signal()
    outside_clicked = Signal()
    tested = Signal(int)
    probe = None
    failed = Signal(int)
    modifier = "Alt"
    enabled = True
    thread_id = 0

    def __init__(self):
        super().__init__()
        self._swallow_left_up = False
        self._watch_picker = False
        self._press = None

    def watch_picker(self, active):
        self._watch_picker = active
        if not active:
            self._press = None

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
        if code != 0:
            return chain(None, code, message, addr)
        if message == RELEASE[LEFT] and self._swallow_left_up:
            self._swallow_left_up = False
            return 1
        if message in RELEASE:
            self._press = None
            probe = self.probe
            wanted = MODIFIERS[probe[1] if probe else self.modifier]
            shortcut = (self.enabled and message == LEFT and key(wanted) & 0x8000
                        and not any(key(v) & 0x8000 for v in (16, 17, 18, 91, 92) if v != wanted))
            if shortcut or self._watch_picker:
                pt = c.cast(addr, c.POINTER(w.POINT)).contents
                if external(pt):
                    if shortcut:
                        self._swallow_left_up = True
                        if probe:
                            self.tested.emit(probe[0])
                        else:
                            self.watch_picker(True)
                            self.clicked.emit(pt.x, pt.y)
                        return 1
                    # A press in Explorer can be the start of dragging a file
                    # into the picker. Wait for a matching click before closing.
                    self._press = (RELEASE[message], pt.x, pt.y)
                    self.outside_pressed.emit()
        elif (press := self._press) and message in (MOVE, press[0]):
            release, x, y = press
            pt = c.cast(addr, c.POINTER(w.POINT)).contents
            if max(abs(pt.x - x), abs(pt.y - y)) >= 4:
                self._press = None
            elif message == release:
                self._press = None
                if self._watch_picker and external(pt):
                    self.outside_clicked.emit()
        return chain(None, code, message, addr)
