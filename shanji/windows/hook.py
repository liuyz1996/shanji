"""Keep low-level mouse callbacks short. No disk access in the mouse handler."""
import ctypes as c
from ctypes import wintypes as w
import logging
import os
import threading

from PySide6.QtCore import QObject, Signal
from .native import at, bind, chain, install, kernel, key, module, owner, proc_type, remove, user
from .press import KEYS, MODES, Press

log = logging.getLogger(__name__)

MOVE = 0x200
LEFT, RIGHT, MIDDLE = 0x201, 0x204, 0x207
RELEASE = {LEFT: 0x202, RIGHT: 0x205, MIDDLE: 0x208}
MODIFIERS = KEYS
MODIFIER_KEYS = (16, 17, 18, 91, 92)  # Shift, Ctrl, Alt and both Windows keys
KEY_DOWN = 0x8000
DRAG_THRESHOLD = 4
BUTTONS = (1, 2, 4, 5, 6)
# Extra modifiers (including AltGr) and mouse chords are not shortcuts.
OTHER_BUTTONS = (1, 4, 5, 6)  # VK_LBUTTON, VK_MBUTTON, VK_XBUTTON1, VK_XBUTTON2
WM_INPUT = 0xFF
RID_INPUT = 0x10000003
RIDEV_INPUTSINK, RIDEV_REMOVE = 0x100, 1
RIM_TYPEKEYBOARD = 1
RI_KEY_BREAK, RI_KEY_E0 = 1, 2
HWND_MESSAGE = -3


class _Device(c.Structure):
    _fields_ = [("page", w.USHORT), ("usage", w.USHORT), ("flags", w.DWORD), ("target", w.HWND)]


class _Header(c.Structure):
    _fields_ = [("kind", w.DWORD), ("size", w.DWORD), ("device", w.HANDLE), ("param", w.WPARAM)]


class _Keyboard(c.Structure):
    _fields_ = [("header", _Header), ("make", w.USHORT), ("flags", w.USHORT),
                ("reserved", w.USHORT), ("vk", w.USHORT), ("message", w.UINT), ("extra", w.ULONG)]


_create = bind(user, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
               c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p)
_destroy = bind(user, "DestroyWindow", w.BOOL, w.HWND)
_register = bind(user, "RegisterRawInputDevices", w.BOOL, c.POINTER(_Device), w.UINT, w.UINT)
_raw = bind(user, "GetRawInputData", w.UINT, w.HANDLE, w.UINT, c.c_void_p,
            c.POINTER(w.UINT), w.UINT)
_foreground = bind(user, "GetForegroundWindow", w.HWND)
_dispatch = bind(user, "DispatchMessageW", c.c_ssize_t, c.POINTER(w.MSG))


def _open_keyboard():
    # The message-only window belongs to the existing handler thread. Never
    # inhibit standard input, install a keyboard hook, or route data to the UI.
    hwnd = _create(0, "STATIC", "", 0, 0, 0, 0, 0, HWND_MESSAGE, None, module(None), None)
    if not hwnd:
        raise c.WinError(c.get_last_error())
    device = _Device(1, 6, RIDEV_INPUTSINK, hwnd)
    if not _register(c.byref(device), 1, c.sizeof(device)):
        error = c.get_last_error()
        _destroy(hwnd)
        raise c.WinError(error)
    return hwnd


def _close_keyboard(hwnd):
    device = _Device(1, 6, RIDEV_REMOVE, None)
    _register(c.byref(device), 1, c.sizeof(device))
    _destroy(hwnd)


def _side(packet, wanted):
    # Modifier keys typically arrive with a generic virtual key. Also accept
    # explicit left/right variants, and never translate a scan code to text.
    if packet.vk == wanted:
        right = packet.make == 0x36 if wanted == 16 else packet.flags & RI_KEY_E0
        return 2 if right else 1
    if wanted in (16, 17, 18):
        left = 0xA0 + (wanted - 16) * 2
        if packet.vk in (left, left + 1):
            return 1 if packet.vk == left else 2
    return 0


def _matches_modifier(wanted):
    return bool(key(wanted) & KEY_DOWN) and not any(
        key(v) & KEY_DOWN for v in MODIFIER_KEYS + OTHER_BUTTONS if v != wanted
    )


def external(point):
    hwnd = at(point)
    if not hwnd:
        return False
    pid = w.DWORD()
    owner(hwnd, c.byref(pid))
    return bool(pid.value and pid.value != os.getpid())


class HotClick(QObject):
    clicked = Signal(int, int)
    clipboard_requested = Signal()
    keyboard_failed = Signal(int)
    keyboard_available = False
    outside_pressed = Signal()
    outside_clicked = Signal()
    tested = Signal(int)
    failed = Signal(int)
    thread_id = 0

    def __init__(self):
        super().__init__()
        self._held_mask = 0
        self._gesture = Press()
        self._stopped = threading.Event()
        self._modifier, self._mode = "Alt", "double"
        self._enabled, self._probe = True, None
        self._settings = False
        self._await_release = False
        self._swallow_right_up = False
        self._watch_picker = False
        self._press = None

    @property
    def modifier(self):
        return self._modifier

    @modifier.setter
    def modifier(self, name):
        if name in KEYS and name != self._modifier:
            self._modifier = name
            self._reset_action()

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, mode):
        if mode in MODES and mode != self._mode:
            self._mode = mode
            self._reset_action()

    @property
    def enabled(self):
        return self._enabled

    @enabled.setter
    def enabled(self, value):
        self._enabled = bool(value)
        self._reset_action()

    @property
    def probe(self):
        return self._probe

    @probe.setter
    def probe(self, value):
        self._probe = value
        self._reset_action()

    def settings_visible(self, visible):
        self._settings = bool(visible)
        self._reset_action()

    def watch_picker(self, active):
        self._watch_picker = active
        self._reset_action()
        if not active:
            self._press = None

    def start(self):
        self._stopped.clear()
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
        hwnd = None
        try:
            try:
                hwnd = _open_keyboard()
                self.keyboard_available = True
                self._reset_action()
            except OSError as error:
                self.keyboard_failed.emit(error.winerror or 0)
            log.info("hook.installed keyboard_available=%s", self.keyboard_available)
            msg = w.MSG()
            while not self._stopped.is_set() and user.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                if hwnd and msg.hWnd == hwnd and msg.message == WM_INPUT:
                    try:
                        self._keyboard(msg.lParam, msg.time)
                    finally:
                        _dispatch(c.byref(msg))  # Default processing releases native input resources.
                    continue
                user.TranslateMessage(c.byref(msg))
                user.DispatchMessageW(c.byref(msg))
        finally:
            self.keyboard_available = False
            self._gesture = Press()
            if hwnd:
                _close_keyboard(hwnd)
            remove(handle)
            self.thread_id = 0
            log.info("hook.removed")

    def stop(self):
        self._stopped.set()
        self.enabled = False
        if self.thread_id:
            user.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
            self.thread.join(.5)

    def _can_collect(self):
        return (self.enabled and self.keyboard_available and not self._watch_picker
                and not self._settings and not self.probe)

    def _reset_action(self):
        # Events during pause/probe/picker mode are not inspected. If the key
        # remains held on re-entry, ignore repeats until it is released.
        self._await_release = self._can_collect() and bool(key(KEYS[self.modifier]) & KEY_DOWN)
        self._gesture = Press()
        self._held_mask = 0

    def _keyboard(self, source, now):
        if not self._can_collect():
            return
        gesture = self._gesture
        packet = _Keyboard()
        size = w.UINT(c.sizeof(packet))
        length = _raw(source, RID_INPUT, c.byref(packet), c.byref(size), c.sizeof(_Header))
        if length != c.sizeof(packet) or packet.header.kind != RIM_TYPEKEYBOARD:
            gesture.cancel()
            return
        released = bool(packet.flags & RI_KEY_BREAK)
        wanted = KEYS[self.modifier]
        side = _side(packet, wanted)
        if not side:
            # Current chord only; no history, text, timestamps or key codes leave this handler.
            # Repeated keydown and duplicated release events must be idempotent.
            if packet.vk not in (0, 255) and packet.vk < 256:
                bit = 1 << packet.vk
                self._held_mask = self._held_mask & ~bit if released else self._held_mask | bit
            gesture.unrelated(not self._held_mask)
            return
        if self._await_release:
            if released:
                self._await_release = False
            return
        disallowed = any(key(v) & KEY_DOWN for v in BUTTONS + MODIFIER_KEYS if v != wanted)
        valid = self._can_collect() and not disallowed
        accepted = gesture.event(side, released, now, _foreground() if valid else None, self.mode, valid)
        if accepted and gesture is self._gesture and self._can_collect():
            self.clipboard_requested.emit()

    def mouse(self, code, message, addr):
        if code != 0:
            return chain(None, code, message, addr)
        if message != MOVE:
            self._gesture.cancel()
        if message == RIGHT:
            # An earlier pair may have lost its up event. Start a fresh pair.
            self._swallow_right_up = False
        elif message == RELEASE[RIGHT] and self._swallow_right_up:
            # The key or the settings can change between down and up.
            self._swallow_right_up = False
            return 1
        if message in RELEASE:
            if self._handle_press(message, addr):
                return 1
        elif (press := self._press) and message in (MOVE, press[0]):
            self._track_click(press, message, addr)
        return chain(None, code, message, addr)

    def _handle_press(self, message, addr):
        """Consume only a valid external shortcut press and its paired release."""
        self._press = None
        probe = self.probe
        wanted = MODIFIERS[probe[1] if probe else self.modifier]
        shortcut = (self.enabled and (not self._settings or probe is not None)
                    and message == RIGHT and _matches_modifier(wanted))
        if not shortcut and not self._watch_picker:
            return False
        pt = c.cast(addr, c.POINTER(w.POINT)).contents
        if not external(pt):
            return False
        if not shortcut:
            # A press in Explorer can be the start of dragging a file into the picker.
            self._press = (RELEASE[message], pt.x, pt.y)
            self.outside_pressed.emit()
            return False
        self._swallow_right_up = True
        if probe:
            self.tested.emit(probe[0])
        else:
            self.watch_picker(True)
            self.clicked.emit(pt.x, pt.y)
        return True

    def _track_click(self, press, message, addr):
        release, x, y = press
        pt = c.cast(addr, c.POINTER(w.POINT)).contents
        if max(abs(pt.x - x), abs(pt.y - y)) >= DRAG_THRESHOLD:
            self._press = None
        elif message == release:
            self._press = None
            if self._watch_picker and external(pt):
                self.outside_clicked.emit()
