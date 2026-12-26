"""Resolve only the explicit point in a matching Explorer or desktop folder view."""
import ctypes as c
from ctypes import wintypes as w
from dataclasses import dataclass
import logging

from comtypes import COMError, IUnknown
from comtypes.automation import VARIANT

from ..storage.references import LocalFile
from .native import at, bind, owner, user
from .shell_view import item_index, resolve_item

log = logging.getLogger(__name__)
_MAX_WINDOW_DEPTH = 20
_MAX_ELEMENT_DEPTH = 7
_MAX_INDEX = 0x7fffffff
_ROW_PADDING_PX = 6
_FAILURES = (COMError, OSError, ValueError, TypeError, AttributeError, c.ArgumentError)
_parent = bind(user, "GetAncestor", w.HWND, w.HWND, w.UINT)
_class_name = bind(user, "GetClassNameW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
_accessibility = c.WinDLL("oleacc")
_accessible_at = bind(_accessibility, "AccessibleObjectFromPoint", c.c_long,
                      w.POINT, c.POINTER(c.POINTER(IUnknown)), c.POINTER(VARIANT))
_accessible_window = bind(_accessibility, "WindowFromAccessibleObject", c.c_long,
                          c.POINTER(IUnknown), c.POINTER(w.HWND))


@dataclass(frozen=True)
class View:
    hwnd: int
    process: int
    desktop: bool
    list_hwnd: int | None


def _class(hwnd):
    name = c.create_unicode_buffer(128)
    if not _class_name(hwnd, name, len(name)):
        return ""
    return name.value


def _process(hwnd):
    pid = w.DWORD()
    owner(hwnd, c.byref(pid))
    return pid.value


def _view(target):
    """Check native ancestry before allowing a UIA item's name to identify a file."""
    hwnd, view, list_hwnd = target, None, None
    for _ in range(_MAX_WINDOW_DEPTH):
        if not hwnd:
            return None
        name = _class(hwnd)
        if name == "SysListView32" and not view:
            list_hwnd = hwnd
        elif name == "SHELLDLL_DefView":
            view = hwnd
        elif view and name in ("CabinetWClass", "ExploreWClass", "Progman", "WorkerW"):
            pid = _process(view)
            if pid and pid == _process(target):
                return View(view, pid, name in ("Progman", "WorkerW"), list_hwnd)
            return None
        hwnd = _parent(hwnd, 1)  # GA_PARENT never follows an owner to a different top-level window.
    return None


def _classic_id(hwnd, point):
    """MSAA simple children of the classic list control use one-based child IDs."""
    obj = c.POINTER(IUnknown)()
    child = VARIANT()
    if _accessible_at(point, c.byref(obj), c.byref(child)) != 0 or not obj:
        return None
    origin = w.HWND()
    if _accessible_window(obj, c.byref(origin)) != 0 or origin.value != hwnd:
        return None
    return child.value if child.vt == 3 else None  # VT_I4; never use a dispatch object as an ID.


def _near_selection(listing, uia, point, view):
    """Some Shell views expose row padding as the list, not its item.

    Only accept a unique visible selection belonging to this specific list.
    Stay within the item's vertical extent. Never fall back to an arbitrary
    selected file elsewhere in the window, or search neighboring controls.
    """
    bounds = listing.CurrentBoundingRectangle
    if not (bounds.left <= point.x < bounds.right and bounds.top <= point.y < bounds.bottom):
        return None
    raw = listing.GetCurrentPattern(uia.UIA_SelectionPatternId)
    if not raw:
        return None
    selected = raw.QueryInterface(uia.IUIAutomationSelectionPattern).GetCurrentSelection()
    if not selected or selected.Length != 1:
        return None
    item = selected.GetElement(0)
    if (not item or item.CurrentIsPassword or item.CurrentIsOffscreen
            or item.CurrentProcessId != view.process or item.CurrentControlType not in
            (uia.UIA_ListItemControlTypeId, uia.UIA_DataItemControlTypeId)):
        return None
    box = item.CurrentBoundingRectangle
    if (box.left < box.right and box.top <= point.y < box.bottom
            and box.left - _ROW_PADDING_PX <= point.x < box.right + _ROW_PADDING_PX):
        return item
    return None


def _item_at(api, uia, element, point, view):
    for depth in range(_MAX_ELEMENT_DEPTH):
        if not element or element.CurrentIsPassword or element.CurrentProcessId != view.process:
            return None
        kind = element.CurrentControlType
        if depth == 0 and kind == uia.UIA_ListControlTypeId:
            return _near_selection(element, uia, point, view)
        if kind in (uia.UIA_ListItemControlTypeId, uia.UIA_DataItemControlTypeId):
            box = element.CurrentBoundingRectangle
            if box.left <= point.x < box.right and box.top <= point.y < box.bottom:
                return element
            return None
        if kind in (uia.UIA_EditControlTypeId, uia.UIA_ListControlTypeId,
                    uia.UIA_WindowControlTypeId, uia.UIA_DocumentControlTypeId):
            return None
        element = api.RawViewWalker.GetParentElement(element)
    return None


def _index(item, uia, view, point):
    index = item_index(item)
    if index is not None or not view.list_hwnd:
        return index
    # Never use group-relative PositionInSet or a selection offset as an index.
    child = item.GetCurrentPropertyValue(uia.UIA_LegacyIAccessibleChildIdPropertyId)
    if type(child) is not int or child <= 0:
        child = _classic_id(view.list_hwnd, point)
    if type(child) is int and 0 < child <= _MAX_INDEX:
        return child - 1
    return None


def _resolve(api, uia, point, view, element):
    native_point = w.POINT(point.x, point.y)
    item = _item_at(api, uia, element, native_point, view)
    if not item:
        return ""
    index = _index(item, uia, view, native_point)
    if index is None:
        return ""
    name = item.CurrentName
    path = resolve_item(view.hwnd, index, name, desktop=view.desktop)
    if not path:
        return ""
    # A view can be sorted or a tab can be switched during a cross-process COM call.
    check = _item_at(api, uia, api.ElementFromPoint(point), native_point, view)
    if (not check or not api.CompareElements(item, check) or check.CurrentName != name
            or _index(check, uia, view, native_point) != index):
        return ""
    return LocalFile.inspect(path)


def capture_shell(target, api, uia, point, element):
    """Return None outside a Shell view, or an offer / manual fallback inside one."""
    try:
        view = _view(target)
        if not view:
            return None
        result = _resolve(api, uia, point, view, element)
        if result and at(w.POINT(point.x, point.y)) == target and _view(target) == view:
            log.debug("selection.route method=shell_item")
            return result
    except _FAILURES:
        log.debug("selection.skip reason=shell_unavailable")
        return ""
    log.debug("selection.skip reason=shell_unverified")
    return ""
