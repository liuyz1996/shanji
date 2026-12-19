"""Only access the control under the click during an explicit import."""
import ctypes as c
from ctypes import wintypes as w
import logging

from ..diagnostics import trace_call
from .native import at, send, user

log = logging.getLogger(__name__)


@trace_call
def edit_selection(hwnd):
    # Classic Win32 EDIT controls sometimes expose no UIA TextPattern.
    if not hwnd or user.GetWindowLongW(hwnd, -16) & 0x20:
        return ""
    first, last, result = w.DWORD(), w.DWORD(), c.c_size_t()
    if not send(hwnd, 0xB0, c.addressof(first), c.addressof(last), 2, 80, c.byref(result)):
        return ""
    if not first.value < last.value <= 65535:
        return ""
    buf = c.create_unicode_buffer(last.value + 1)
    if send(hwnd, 13, len(buf), c.addressof(buf), 2, 80, c.byref(result)):
        return buf[first.value:last.value].strip()[:8000]
    return ""


@trace_call
def read_point(x, y):
    target = at(w.POINT(x, y))
    import comtypes
    import comtypes.client as client
    comtypes.CoInitialize()
    try:
        from .shell_hit import capture_shell

        u = client.GetModule("UIAutomationCore.dll")
        api = client.CreateObject(u.CUIAutomation, interface=u.IUIAutomation)
        point = u.tagPOINT(x, y)
        el = api.ElementFromPoint(point)
        if not el or el.CurrentIsPassword or at(w.POINT(x, y)) != target:
            log.debug("selection.skip reason=unavailable")
            return ""
        hit = capture_shell(target, api, u, point, el)
        if hit is not None:
            return hit
        kind = el.CurrentControlType
        if kind in (u.UIA_EditControlTypeId, u.UIA_DocumentControlTypeId):
            raw = el.GetCurrentPattern(u.UIA_TextPatternId)
            if not raw and el.CurrentClassName.lower() == "edit":
                log.debug("selection.route method=edit_fallback")
                return edit_selection(el.CurrentNativeWindowHandle)
            if not raw:
                log.debug("selection.skip reason=no_text_pattern")
                return ""
            pattern = raw.QueryInterface(u.IUIAutomationTextPattern)
            ranges = pattern.GetSelection()
            if ranges and ranges.Length:
                text = ranges.GetElement(0).GetText(8000).strip()
                if text:
                    log.debug("selection.route method=selection")
                    return text
            log.debug("selection.route method=line")
            line = pattern.RangeFromPoint(point)
            line.ExpandToEnclosingUnit(u.TextUnit_Line)
            return line.GetText(2000).strip()
        if kind in (u.UIA_TextControlTypeId, u.UIA_ListItemControlTypeId,
                    u.UIA_HyperlinkControlTypeId, u.UIA_DataItemControlTypeId):
            log.debug("selection.route method=control_label")
            return (el.CurrentName or "").strip()[:8000]
        log.debug("selection.skip reason=unsupported")
        return ""
    finally:
        comtypes.CoUninitialize()
