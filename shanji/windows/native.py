"""Shared Win32 signatures for 64-bit Windows."""
import ctypes as c
from ctypes import wintypes as w

user = c.WinDLL("user32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
proc_type = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, w.WPARAM, w.LPARAM)


def bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = args, result
    return fn


install = bind(user, "SetWindowsHookExW", w.HANDLE, c.c_int, proc_type, w.HMODULE, w.DWORD)
chain = bind(user, "CallNextHookEx", c.c_ssize_t, w.HANDLE, c.c_int, w.WPARAM, w.LPARAM)
remove = bind(user, "UnhookWindowsHookEx", w.BOOL, w.HANDLE)
key = bind(user, "GetAsyncKeyState", c.c_short, c.c_int)
at = bind(user, "WindowFromPoint", w.HWND, w.POINT)
owner = bind(user, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))
module = bind(kernel, "GetModuleHandleW", w.HMODULE, w.LPCWSTR)
send = bind(user, "SendMessageTimeoutW", w.LPARAM, w.HWND, w.UINT, w.WPARAM,
            w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t))
