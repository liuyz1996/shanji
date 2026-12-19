"""Resolve one UIA hit in an exact Shell view. The capture worker owns COM."""
import ctypes as c
from functools import lru_cache
from pathlib import Path

from comtypes import (
    CLSCTX_INPROC_SERVER, CLSCTX_LOCAL_SERVER, COMMETHOD, GUID, HRESULT, COMError,
    CoCreateInstance, IServiceProvider, IUnknown,
)
from comtypes.automation import IDispatch, VARIANT


_REGISTRAR = GUID("{6E29FABF-9977-42D1-8D0E-CA7E61AD87E6}")
_ITEM_INDEX = GUID("{92A053DA-2969-4021-BF27-514CFC2E4A69}")
_SHELL_WINDOWS = GUID("{9BA05972-F6A8-11CF-A442-00A0C90A8F39}")
_TOP_LEVEL_BROWSER = GUID("{4C96BE40-915C-11CF-99D3-00AA004AE837}")
_UIA_INT = 1
_SWC_DESKTOP = 8
_SWFO_NEEDDISPATCH = 1
_SIGDN_NORMALDISPLAY = 0
_SIGDN_FILESYSPATH = 0x80058000
_MAX_INDEX = 0x7fffffff
_FAILURES = (COMError, OSError, ValueError, TypeError, AttributeError, c.ArgumentError)
_free = c.WinDLL("ole32").CoTaskMemFree
_free.argtypes = (c.c_void_p,)
_free.restype = None


def _slots(start, stop):
    """Keep the SDK's zero-based vtable offsets without binding unused calls."""
    return [COMMETHOD([], HRESULT, f"_unused_{i}") for i in range(start, stop)]


def _output(data_type):
    return ["out"], c.POINTER(data_type), "result"


class _PropertyInfo(c.Structure):
    _fields_ = [("guid", GUID), ("name", c.c_wchar_p), ("type", c.c_int)]


class _Registrar(IUnknown):
    _iid_ = GUID("{8609C4EC-4A1A-4D88-A357-5A66E060E1CF}")
    _methods_ = [
        COMMETHOD([], HRESULT, "RegisterProperty",
                  (["in"], c.POINTER(_PropertyInfo), "property"), _output(c.c_int)),
    ]


class IShellView(IUnknown):
    """The IOleWindow prefix of IShellView in ShObjIdl_core.h."""
    _iid_ = GUID("{000214E3-0000-0000-C000-000000000046}")
    _methods_ = [COMMETHOD([], HRESULT, "GetWindow", _output(c.c_void_p))]


class _ShellBrowser(IUnknown):
    _iid_ = GUID("{000214E2-0000-0000-C000-000000000046}")
    _methods_ = [
        *_slots(3, 15),
        COMMETHOD([], HRESULT, "QueryActiveShellView", _output(c.POINTER(IShellView))),
    ]


class _ShellWindows(IDispatch):
    _iid_ = GUID("{85CB6900-4D95-11CF-960C-0080C7F4EE85}")
    _methods_ = [
        COMMETHOD([], HRESULT, "WindowCount", _output(c.c_long)),
        COMMETHOD([], HRESULT, "Item", (["in"], VARIANT, "index"), _output(c.POINTER(IDispatch))),
        *_slots(9, 15),
        COMMETHOD([], HRESULT, "FindWindowSW",
                  (["in"], c.POINTER(VARIANT), "location"),
                  (["in"], c.POINTER(VARIANT), "root"),
                  (["in"], c.c_int, "window_class"),
                  (["out"], c.POINTER(c.c_long), "hwnd"),
                  (["in"], c.c_int, "flags"), _output(c.POINTER(IDispatch))),
    ]


class _ShellItem(IUnknown):
    _iid_ = GUID("{43826D1E-E718-42EE-BC55-A1E261C37BFE}")
    _methods_ = [
        *_slots(3, 5),
        # Keep the address, not an auto-converted str. Shell allocates this string.
        COMMETHOD([], HRESULT, "GetDisplayName", (["in"], c.c_uint, "kind"),
                  _output(c.c_void_p)),
    ]


class _FolderView2(IUnknown):
    _iid_ = GUID("{1AF3A467-214F-4298-908E-06B03E0B39F9}")
    _methods_ = [
        *_slots(3, 29),
        COMMETHOD([], HRESULT, "GetItem", (["in"], c.c_int, "index"),
                  (["in"], c.POINTER(GUID), "iid"), _output(c.POINTER(_ShellItem))),
    ]


@lru_cache(maxsize=1)
def _property_id():
    # Only the integer ID is reusable across worker apartments.
    registrar = CoCreateInstance(_REGISTRAR, _Registrar, CLSCTX_INPROC_SERVER)
    info = _PropertyInfo(_ITEM_INDEX, "ItemIndex", _UIA_INT)
    return registrar.RegisterProperty(c.byref(info))


def item_index(element) -> int | None:
    """ItemsView exposes an absolute 1-based ItemIndex, unlike PositionInSet."""
    try:
        prop = _property_id()
        value = element.GetCurrentPropertyValue(prop) if prop else None
        if type(value) is int and 1 <= value <= _MAX_INDEX:
            return value - 1
    except _FAILURES:
        pass
    return None


def _display_name(item, kind):
    address = item.GetDisplayName(kind)
    if not address:
        return ""
    try:
        return c.wstring_at(address)
    finally:
        _free(address)


def _valid_hit(index, expected_name):
    return (type(index) is int and 0 <= index < _MAX_INDEX
            and isinstance(expected_name, str) and bool(expected_name.strip()))


def path_from_view(shell_view, index, expected_name) -> Path | None:
    """Read exactly one Shell item, without parsing or enumerating file names."""
    if not shell_view or not _valid_hit(index, expected_name):
        return None
    try:
        folder = shell_view.QueryInterface(_FolderView2)
        item = folder.GetItem(index, c.byref(_ShellItem._iid_))
        if not item or _display_name(item, _SIGDN_NORMALDISPLAY) != expected_name:
            return None
        raw = _display_name(item, _SIGDN_FILESYSPATH)
        # Lexical guard only. The caller must check local drive and file attributes.
        if (len(raw) > 3 and raw[0].isascii() and raw[0].isalpha()
                and raw[1:3] == ":\\" and ":" not in raw[2:] and "\x00" not in raw):
            path = Path(raw)
            if ".." not in path.parts:
                return path
    except _FAILURES:
        pass
    return None


def _browser_windows(windows, desktop):
    if desktop:
        # The desktop is not returned by normal ShellWindows enumeration.
        _, dispatch = windows.FindWindowSW(
            c.byref(VARIANT(0)), c.byref(VARIANT()), _SWC_DESKTOP, _SWFO_NEEDDISPATCH,
        )
        yield dispatch
        return
    for number in range(windows.WindowCount()):
        try:
            yield windows.Item(VARIANT(number))
        except _FAILURES:
            continue


def _match_view(dispatch, view_hwnd):
    if not dispatch:
        return None
    try:
        provider = dispatch.QueryInterface(IServiceProvider)
        browser = provider.QueryService(_TOP_LEVEL_BROWSER, _ShellBrowser)
        view = browser.QueryActiveShellView()
        if view and view.GetWindow() == view_hwnd:
            return view
    except _FAILURES:
        pass
    return None


def resolve_item(view_hwnd: int, index: int, expected_name: str, *, desktop: bool) -> Path | None:
    """Match the precise SHELLDLL_DefView HWND, not the frame shared by tabs."""
    if type(view_hwnd) is not int or view_hwnd <= 0 or not _valid_hit(index, expected_name):
        return None
    try:
        windows = CoCreateInstance(_SHELL_WINDOWS, _ShellWindows, CLSCTX_LOCAL_SERVER)
        for dispatch in _browser_windows(windows, desktop):
            view = _match_view(dispatch, view_hwnd)
            if view:
                return path_from_view(view, index, expected_name)
    except _FAILURES:
        pass
    return None
