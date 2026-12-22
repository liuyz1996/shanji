"""Only generated transitions and fake Win32 messages. No external input."""
import ctypes as c
from ctypes import wintypes as w
import unittest
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy

from shanji.windows import hook
from shanji.windows.press import KEYS, Press


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.press = Press()

    def tap(self, at, length=30, side=1, mode="double", focus=12):
        self.assertFalse(self.press.event(side, False, at, focus, mode))
        return self.press.event(side, True, at + length, focus, mode)

    def test_tap_and_delay_boundaries(self):
        for duration in (299, 300, 301):
            for gap in (359, 360, 361):
                for second in (299, 300, 301):
                    with self.subTest(first=duration, gap=gap, second=second):
                        self.press = Press()
                        self.assertFalse(self.tap(100, duration))
                        self.assertEqual(self.tap(100 + duration + gap, second),
                                         duration <= 300 and gap <= 360 and second <= 300)

    def test_hold_only_on_release(self):
        for duration in (519, 520, 521, 1300):
            self.assertFalse(self.press.event(2, False, 100, 9, "hold"))
            self.assertFalse(self.press.event(2, False, 500, 9, "hold"))
            self.assertEqual(self.press.event(2, True, 100 + duration, 9, "hold"), duration >= 520)
            self.assertFalse(self.press.event(2, True, 100 + duration, 9, "hold"))

    def test_invalidation(self):
        for side, now, window, mode, allowed in (
                (2, 690, 12, "hold", True), (1, 20, 12, "hold", True),
                (1, 690, 13, "hold", True), (1, 690, 0, "hold", True),
                (1, 690, 12, "double", True), (1, 690, 12, "hold", False)):
            self.press = Press()
            self.press.event(1, False, 100, 12, "hold")
            self.assertFalse(self.press.event(side, True, now, window, mode, allowed))
        self.press = Press()
        self.assertFalse(self.tap(0))
        self.assertFalse(self.tap(80, side=2))
        self.assertFalse(self.tap(160, side=2, focus=20))
        self.assertTrue(self.tap(240, side=2, focus=20))
        self.assertFalse(self.tap(320, side=2, focus=20))

    def test_no_chord_or_repeat_after_consumption(self):
        for other in (True, False):
            self.press = Press()
            self.press.event(1, False, 200, 12, "hold")
            if other:
                self.press.unrelated(False)
                self.press.unrelated(True)
            else:
                self.press.cancel()
            self.press.event(1, False, 800, 12, "hold")
            self.assertFalse(self.press.event(1, True, 1600, 12, "hold"))
        self.press.unrelated(False)
        self.assertFalse(self.tap(1700, 700, mode="hold"))
        self.press.unrelated(True)
        self.assertTrue(self.tap(2500, 700, mode="hold"))

    def test_overlap(self):
        self.press.event(1, False, 0, 1, "hold")
        self.press.event(2, False, 10, 1, "hold")
        self.assertFalse(self.press.event(2, True, 600, 1, "hold"))
        self.assertFalse(self.press.event(1, True, 700, 1, "hold"))


class InputTests(unittest.TestCase):
    def setUp(self):
        self.listener = hook.HotClick()
        self.listener.keyboard_available = True
        self.calls = QSignalSpy(self.listener.clipboard_requested)
        self.key = self.enterContext(patch.object(hook, "key", return_value=0))
        self.focus = self.enterContext(patch.object(hook, "_foreground", return_value=1))
        self.enterContext(patch.object(hook, "chain", return_value=19))
        self.enterContext(patch.object(hook, "external", return_value=True))
        self.enterContext(patch.object(hook, "install", side_effect=AssertionError))
        self.enterContext(patch.object(hook, "_register", side_effect=AssertionError))
        self.enterContext(patch.object(hook, "_create", side_effect=AssertionError))
        self.enterContext(patch.object(hook, "_raw", side_effect=self.fake_read))

    @staticmethod
    def fake_read(source, command, output, size, header_size):
        c.memmove(output, source, c.sizeof(hook._Keyboard))
        return c.sizeof(hook._Keyboard)

    def send(self, at, released=False, vk=18, flags=0):
        packet = hook._Keyboard()
        packet.header.kind = hook.RIM_TYPEKEYBOARD
        packet.flags = flags | int(released)
        packet.vk = vk
        self.listener._keyboard(c.byref(packet), at)

    def test_one_signal_per_two_taps(self):
        for number, (name, key) in enumerate(KEYS.items(), 1):
            self.listener.modifier = name
            for at in (0, 130):
                self.send(at, vk=key)
                self.send(at + 35, True, key)
            self.assertEqual(self.calls.count(), number)

    def test_cancel_by_foreground_change_and_alt_gr(self):
        self.listener.mode = "hold"
        self.send(1)
        self.focus.return_value = 2
        self.send(701, True)
        self.key.side_effect = lambda code: 0x8000 if code == 17 else 0
        self.send(800, flags=2)
        self.send(1500, True, flags=2)
        self.assertEqual(self.calls.count(), 0)

    def test_modifier_and_ordinary_key_never_collect(self):
        self.listener.mode = "hold"
        self.send(1)
        self.send(44, vk=65)
        self.send(63, True, vk=65)
        self.send(800, True)
        self.assertEqual(self.calls.count(), 0)
        self.send(900, vk=165)
        self.send(1800, True, vk=165)
        self.assertEqual(self.calls.count(), 1)

    def test_mouse_consumes_long_press(self):
        point = w.POINT(44, 20)
        self.key.side_effect = lambda code: 0x8000 if code == 18 else 0
        self.listener.mode = "hold"
        clicks = QSignalSpy(self.listener.clicked)
        for button in (hook.LEFT, hook.RIGHT, hook.MIDDLE, 0x020A, 0x020B, 0x020E):
            self.send(10)
            self.listener.mouse(0, button, c.addressof(point))
            self.listener.watch_picker(False)
            self.send(800, True)
            self.assertEqual(self.calls.count(), 0)
        self.assertEqual(clicks.count(), 1)

    def test_pause_and_probe_cancel_pending_taps(self):
        for pause, resume in (
                (lambda: self.listener.watch_picker(True), lambda: self.listener.watch_picker(False)),
                (lambda: setattr(self.listener, "enabled", False), lambda: setattr(self.listener, "enabled", True)),
                (lambda: setattr(self.listener, "probe", (1, "Shift")), lambda: setattr(self.listener, "probe", None))):
            self.send(10)
            self.send(60, True)
            pause()
            self.send(100)
            self.send(160, True)
            resume()
            self.send(180)
            self.send(240, True)
            self.assertEqual(self.calls.count(), 0)
            self.listener.watch_picker(False)

    def test_disabled_input_is_not_decoded_and_repeat_is_disarmed(self):
        self.listener.mode = "hold"
        self.listener.enabled = False
        with patch.object(hook, "_raw", side_effect=AssertionError):
            self.send(100)
            self.key.return_value = 0x8000
            self.listener.enabled = True
        self.key.return_value = 0
        self.send(200)
        self.send(1000, True)
        self.assertEqual(self.calls.count(), 0)
        self.send(1100)
        self.send(1700, True)
        self.assertEqual(self.calls.count(), 1)
        with patch.object(hook, "_raw", side_effect=AssertionError):
            self.listener.watch_picker(True)
            self.send(1800)
            self.listener.watch_picker(False)
            self.listener.probe = (2, "Control")
            self.send(2000)

    def test_synthetic_device_registration(self):
        registrations = []

        def register(ptr, count, size):
            device = ptr._obj
            self.assertEqual((count, size), (1, c.sizeof(hook._Device)))
            registrations.append((device.page, device.usage, device.flags, device.target))
            return True

        with patch.object(hook, "_create", return_value=54), patch.object(hook, "_destroy") as destroy, \
             patch.object(hook, "_register", side_effect=register):
            target = hook._open_keyboard()
            hook._close_keyboard(target)
            self.assertEqual(registrations, [(1, 6, 0x100, 54), (1, 6, 1, None)])
            destroy.assert_called_once_with(54)

    def test_native_setup_and_cleanup(self):
        def next_message(ptr, *_):
            msg = ptr._obj
            msg.hWnd = 88
            msg.message = hook.WM_INPUT
            msg.lParam = 15
            msg.time = 146
            return 1

        for fail in (False, True):
            error = QSignalSpy(self.listener.keyboard_failed)
            with patch.object(hook, "install", return_value=123), patch.object(hook, "remove"), \
                 patch.object(hook, "_open_keyboard", side_effect=c.WinError(5) if fail else None,
                              return_value=88), patch.object(hook, "_close_keyboard") as close, \
                 patch.object(hook, "_dispatch") as dispatch, patch.object(self.listener, "_keyboard") as read, \
                 patch.object(hook.user, "GetMessageW", side_effect=[0] if fail else [1, 0]) as receive:
                if not fail:
                    receive.side_effect = lambda ptr, *_: next_message(ptr) if receive.call_count == 1 else 0
                self.listener.listen()
                self.assertFalse(self.listener.keyboard_available)
                if fail:
                    self.assertEqual(error.at(0), [5])
                    close.assert_not_called()
                else:
                    read.assert_called_once_with(15, 146)
                    dispatch.assert_called_once()
                    close.assert_called_once_with(88)
