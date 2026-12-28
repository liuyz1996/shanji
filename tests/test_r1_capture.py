"""PY-03 and PY-04: no actual desktop, hooks or clipboard calls."""

import ctypes as c
from ctypes import wintypes as wt
from contextlib import ExitStack
import sys
from types import ModuleType, SimpleNamespace as NS
import unittest
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy

from shanji.services.clipboard import Clip
from shanji.windows import hook, selection
from shanji.windows.press import HOLD_MS


def selected_text(source, body, prefix=0, *, actual=None, count=1):
    """Send a synthetic control through the production selection routing logic."""
    span = NS(
        GetText=lambda limit: body[:limit],
        ExpandToEnclosingUnit=lambda unit: None,
        GetBoundingRectangles=lambda: [0, 0, 8, 8],
    )
    ranges = NS(Length=0 if source == "line" else count, GetElement=lambda i: span)
    pattern = NS(GetSelection=lambda: ranges, RangeFromPoint=lambda pt: span)
    raw = (
        NS(QueryInterface=lambda _: pattern)
        if source not in ("edit", "label")
        else None
    )
    uia = NS(
        tagPOINT=wt.POINT,
        UIA_EditControlTypeId=1,
        UIA_DocumentControlTypeId=2,
        UIA_TextControlTypeId=3,
        UIA_HyperlinkControlTypeId=4,
        UIA_ListItemControlTypeId=5,
        UIA_DataItemControlTypeId=6,
        UIA_TextPatternId=7,
        TextUnit_Line=8,
        IUIAutomationTextPattern=object(),
        CUIAutomation=object(),
        IUIAutomation=object(),
    )
    kind = {"edit": 1, "uia": 1, "excerpt": 3, "line": 2, "label": 3}[source]
    target = NS(
        CurrentControlType=kind,
        CurrentClassName="Edit",
        CurrentName=body,
        CurrentIsPassword=False,
        CurrentNativeWindowHandle=1,
        CurrentProcessId=2,
        GetCurrentPattern=lambda _: raw,
    )
    api = NS(
        ElementFromPoint=lambda _: target,
        RawViewWalker=NS(GetParentElement=lambda _: None),
        CompareElements=lambda x, y: x is y,
    )
    com = ModuleType("comtypes")
    com.CoInitialize = com.CoUninitialize = lambda: None
    com.client = ModuleType("comtypes.client")
    com.client.GetModule = lambda _: uia
    com.client.CreateObject = lambda *args, **kw: api

    def send(hwnd, kind, a, b, flags, ms, result):
        if kind == 0xB0:
            wt.DWORD.from_address(a).value = prefix
            wt.DWORD.from_address(b).value = prefix + len(body.encode("utf-16-le")) // 2
        elif kind == 13:
            output = body if actual is None else actual
            text = ("x" * prefix + output).encode("utf-16-le")
            size = min(len(text), (a - 1) * 2)
            c.memmove(b, text, size)
            result._obj.value = size // 2
        else:
            raise AssertionError(kind)
        return 1

    with ExitStack() as stack:
        stack.enter_context(
            patch.dict(
                sys.modules,
                {
                    "comtypes": com,
                    "comtypes.client": com.client,
                    "shanji.windows.shell_hit": NS(capture_shell=lambda *args: None),
                },
            )
        )
        stack.enter_context(
            patch.object(selection, "user", NS(GetWindowLongW=lambda *args: 0))
        )
        stack.enter_context(patch.object(selection, "at", return_value=1))
        stack.enter_context(patch.object(selection, "send", send))
        return selection.read_point(1, 1)


class SelectionIntegrity(unittest.TestCase):
    def test_selection_and_line_boundaries(self):
        for route in ("edit", "uia", "excerpt", "label", "line"):
            for size in (1999, 2000, 2001, 7999, 8000, 8001, 64001):
                with self.subTest(route=route, size=size):
                    body = "甲" * (size - 1) + "末"
                    self.assertTrue(
                        selected_text(route, body) == body, "unchanged tail required"
                    )

    def test_edit_high_offsets_and_surrogate_pairs(self):
        for prefix in (0, 7, 65536):
            with self.subTest(prefix=prefix):
                self.assertEqual(selected_text("edit", "🙂样件", prefix), "🙂样件")

    def test_edit_short_read_is_rejected(self):
        self.assertEqual(
            selected_text("edit", "ABCD", 3, actual="AB"),
            Clip("error", "selectionIncomplete"),
        )

    def test_multiple_ranges_are_not_silently_reduced_to_one(self):
        for route in ("uia", "excerpt"):
            with self.subTest(route=route):
                self.assertEqual(
                    selected_text(route, "模拟", count=2),
                    Clip("error", "selectionIncomplete"),
                )

    def test_limit_checked_in_utf8_bytes_including_tail(self):
        body = "甲" * 333333 + "A"
        for route in ("edit", "uia", "excerpt", "label", "line"):
            with self.subTest(route=route):
                self.assertTrue(selected_text(route, body) == body)
                self.assertTrue(
                    selected_text(route, body + "B") == Clip("error", "textLimit")
                )
        self.assertTrue(
            selected_text("uia", "A" * 1000001) == Clip("error", "textLimit")
        )


class ChordOverlap(unittest.TestCase):
    def setUp(self):
        self.listener = hook.HotClick()
        self.listener.keyboard_available = True
        self.calls = QSignalSpy(self.listener.clipboard_requested)
        self.enterContext(patch.object(hook, "key", return_value=0))
        self.enterContext(patch.object(hook, "_foreground", return_value=1))
        self.enterContext(patch.object(hook, "_raw", side_effect=self.fake_read))
        self.now = 1

    @staticmethod
    def fake_read(source, command, output, size, header_size):
        c.memmove(output, source, c.sizeof(hook._Keyboard))
        return c.sizeof(hook._Keyboard)

    def key(self, vk, release=False):
        packet = hook._Keyboard()
        packet.header.kind = hook.RIM_TYPEKEYBOARD
        packet.vk = vk
        packet.flags = int(release)
        self.listener._keyboard(c.byref(packet), self.now)
        self.now += 25

    def double(self):
        for _ in range(2):
            self.key(18)
            self.key(18, True)

    def test_ordinary_key_overlaps_not_rearmed_by_intermediate_releases(self):
        self.key(65)
        self.key(66)
        self.key(67)
        self.key(67, True)
        self.double()
        self.key(66, True)
        self.double()
        self.assertEqual(self.calls.count(), 0)
        self.key(65, True)
        self.double()
        self.assertEqual(self.calls.count(), 1)

    def test_repeats_do_not_leave_gesture_blocked(self):
        for _ in range(5):
            self.key(65)
        self.key(65, True)
        self.double()
        self.assertEqual(self.calls.count(), 1)

    def test_hold_never_collects_inside_chord(self):
        self.listener.mode = "hold"
        self.key(65)
        self.key(66)
        self.key(65, True)
        self.key(18)
        self.now += HOLD_MS
        self.key(18, True)
        self.assertEqual(self.calls.count(), 0)
        self.key(66, True)
        self.key(18)
        self.now += HOLD_MS
        self.key(18, True)
        self.assertEqual(self.calls.count(), 1)
