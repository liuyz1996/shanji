"""Only access the control under the click during an explicit import."""
import ctypes as c
from ctypes import wintypes as w
import logging

from comtypes import COMError

from ..diagnostics import trace_call
from ..services.clipboard import Clip
from ..storage.references import COPY_LIMIT
from .native import at, send, user

log = logging.getLogger(__name__)
_PARENT_LIMIT = 5
_SELECTION_PROBE = 8000
_LINE_PROBE = 2000
# WM_GETTEXT only reads from the start. Avoid allocations based on arbitrary offsets.
_MAX_EDIT_UNITS = COPY_LIMIT
_INCOMPLETE = Clip("error", "selectionIncomplete")
_OVERSIZE = Clip("error", "textLimit")


def _bounded(text):
    """Apply the same UTF-8 limit as a clipboard snapshot before trimming."""
    if len(text) > COPY_LIMIT:
        return _OVERSIZE
    try:
        if len(text.encode("utf-8")) > COPY_LIMIT:
            return _OVERSIZE
    except UnicodeEncodeError:
        return _INCOMPLETE
    if "\x00" in text:
        return _INCOMPLETE
    return text.strip()


def _read_range(span, probe=_SELECTION_PROBE):
    """UI Automation limits are UTF-16 units. Retry a full probe, even for emoji."""
    try:
        initial = span.GetText(probe)
    except (COMError, OSError, ValueError):
        return _INCOMPLETE
    if not isinstance(initial, str):
        return _INCOMPLETE
    units = len(initial.encode("utf-16-le", errors="surrogatepass")) // 2
    if units < probe - 1:
        return _bounded(initial)
    prefix = initial[:-1] if initial and 0xD800 <= ord(initial[-1]) <= 0xDBFF else initial
    try:
        value = span.GetText(COPY_LIMIT + 1)
    except (COMError, OSError, ValueError):
        return _INCOMPLETE
    if not isinstance(value, str) or not value.startswith(prefix):
        return _INCOMPLETE
    return _bounded(value)


@trace_call
def edit_selection(hwnd):
    # Classic Win32 EDIT controls sometimes expose no UIA TextPattern.
    if not hwnd or user.GetWindowLongW(hwnd, -16) & 0x20:
        return ""
    first, last, result = w.DWORD(), w.DWORD(), c.c_size_t()
    if not send(hwnd, 0xB0, c.addressof(first), c.addressof(last), 2, 80, c.byref(result)):
        return ""
    if first.value >= last.value:
        return ""
    length = last.value - first.value
    if length > COPY_LIMIT:
        return _OVERSIZE
    if last.value > _MAX_EDIT_UNITS:
        return _INCOMPLETE
    buf = c.create_unicode_buffer(last.value + 1)
    if not send(hwnd, 13, len(buf), c.addressof(buf), 2, 80, c.byref(result)):
        return _INCOMPLETE
    # A changed target may return fewer characters than the earlier selection.
    if result.value < last.value:
        return _INCOMPLETE
    try:
        return _bounded(buf[first.value:last.value])
    except ValueError:
        return _INCOMPLETE


def _selection_owner(api, uia, label):
    """A static text child can belong to the document exposing the selection."""
    process, node = label.CurrentProcessId, label
    for _ in range(_PARENT_LIMIT):
        node = api.RawViewWalker.GetParentElement(node)
        if not node or node.CurrentProcessId != process:
            break
        if node.CurrentIsPassword:
            return None
        kind = node.CurrentControlType
        if kind in (uia.UIA_EditControlTypeId, uia.UIA_DocumentControlTypeId):
            return node
        if kind in (uia.UIA_WindowControlTypeId, uia.UIA_ListControlTypeId):
            break
    return label


def _inside_selection(rectangles, point):
    # UIA returns one (left, top, width, height) tuple per visible run in
    # physical screen coordinates, including negative monitor coordinates.
    if not rectangles or len(rectangles) % 4:
        return False
    for i in range(0, len(rectangles), 4):
        left, top, width, height = rectangles[i:i + 4]
        if left <= point.x < left + width and top <= point.y < top + height:
            return True
    return False


def _label_excerpt(api, uia, label, point):
    """None means no matching selection. Empty text aborts an unsafe hit."""
    node = _selection_owner(api, uia, label)
    if node is None:
        return ""
    raw = node.GetCurrentPattern(uia.UIA_TextPatternId)
    if not raw:
        return None
    ranges = raw.QueryInterface(uia.IUIAutomationTextPattern).GetSelection()
    if not ranges or not isinstance(ranges.Length, int) or not ranges.Length:
        return None
    if ranges.Length != 1:
        return _INCOMPLETE
    selected = ranges.GetElement(0)
    if not selected or not _inside_selection(selected.GetBoundingRectangles(), point):
        return None
    check = api.ElementFromPoint(point)
    if not check or check.CurrentIsPassword or not api.CompareElements(label, check):
        return ""
    log.debug("selection.route method=label_excerpt")
    return _read_range(selected)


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
                if ranges.Length != 1:
                    return _INCOMPLETE
                text = _read_range(ranges.GetElement(0))
                if text:
                    log.debug("selection.route method=selection")
                    return text
            log.debug("selection.route method=line")
            line = pattern.RangeFromPoint(point)
            line.ExpandToEnclosingUnit(u.TextUnit_Line)
            return _read_range(line, _LINE_PROBE)
        if kind in (u.UIA_TextControlTypeId, u.UIA_HyperlinkControlTypeId):
            excerpt = _label_excerpt(api, u, el, point)
            if excerpt is not None:
                return excerpt
        if kind in (u.UIA_TextControlTypeId, u.UIA_ListItemControlTypeId,
                    u.UIA_HyperlinkControlTypeId, u.UIA_DataItemControlTypeId):
            log.debug("selection.route method=control_label")
            return _bounded(el.CurrentName or "")
        log.debug("selection.skip reason=unsupported")
        return ""
    finally:
        comtypes.CoUninitialize()
