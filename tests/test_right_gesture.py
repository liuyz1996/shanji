"""Pure, synthetic mouse-hook scenarios. No OS input or clipboard reads."""
import ctypes as c
from ctypes import wintypes as w
import unittest
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy

from shanji.windows import hook
from shanji.windows.press import KEYS


class WindowIdentity(unittest.TestCase):
    def test_unavailable_window_or_unknown_owner_is_not_an_external_hit(self):
        point = w.POINT(-24, 76)
        with patch.object(hook, "at", return_value=None) as at, patch.object(hook, "owner") as owner:
            self.assertFalse(hook.external(point))
            owner.assert_not_called()
            at.return_value = 12
            self.assertFalse(hook.external(point))
            owner.assert_called_once()


class RightGesture(unittest.TestCase):
    CHAIN = 19

    def setUp(self):
        self.down = set()
        self.enterContext(patch.object(hook, "install", side_effect=AssertionError))
        self.enterContext(patch.object(hook, "_register", side_effect=AssertionError))
        self.enterContext(patch.object(hook, "key", side_effect=lambda k: 0x8000 if k in self.down else 0))
        self.external = self.enterContext(patch.object(hook, "external", return_value=True))
        self.chain = self.enterContext(patch.object(hook, "chain", return_value=self.CHAIN))
        self.listener = hook.HotClick()
        self.imports = QSignalSpy(self.listener.clicked)
        self.probes = QSignalSpy(self.listener.tested)
        self.presses = QSignalSpy(self.listener.outside_pressed)
        self.releases = QSignalSpy(self.listener.outside_clicked)
        self.clipboard = QSignalSpy(self.listener.clipboard_requested)

    def send(self, event, consumed=False, x=-78, y=43):
        point = w.POINT(x, y)
        address = c.addressof(point)
        self.chain.reset_mock()
        result = self.listener.mouse(0, event, address)
        if consumed:
            self.assertEqual(result, 1)
            self.chain.assert_not_called()
        else:
            self.assertEqual(result, self.CHAIN)
            self.chain.assert_called_once_with(None, 0, event, address)

    def test_all_bindings_use_the_secondary_button_even_without_raw_input(self):
        for count, (name, vk) in enumerate(KEYS.items(), start=1):
            with self.subTest(key=name):
                self.listener.modifier = name
                self.down = {vk}
                for msg in (0x201, 0x202, 0x207, 0x208):
                    self.send(msg)
                self.send(0x204, consumed=True)
                self.down.clear()
                self.send(0x205, consumed=True)
                self.send(0x205)
                self.assertEqual(self.imports.count(), count)
                self.assertEqual(self.imports.at(count - 1), [-78, 43])
                self.listener.watch_picker(False)
        self.assertEqual(self.clipboard.count(), 0)

    def test_only_single_bound_key_outside_the_app_may_trigger(self):
        for keys in (set(), {17}, {17, 18}, {16, 18}, {91, 18}, {18, 1}, {18, 4}):
            with self.subTest(keys=keys):
                self.down = keys
                self.send(0x204)
                self.send(0x205)
        self.external.assert_not_called()
        self.down = {18}
        self.external.return_value = False
        self.send(0x204)
        self.send(0x205)
        self.external.return_value = True
        self.listener.enabled = False
        self.send(0x204)
        self.send(0x205)
        self.listener.enabled = True
        self.listener.settings_visible(True)
        self.send(0x204)
        self.send(0x205)
        self.assertEqual(self.imports.count(), 0)

    def test_external_conflict_probe_is_not_an_import(self):
        self.listener.settings_visible(True)
        self.listener.probe = (13, "F8")
        self.down = {18}
        self.send(0x204)
        self.send(0x205)
        self.down = {KEYS["F8"]}
        self.send(0x201)
        self.send(0x202)
        self.assertEqual(self.probes.count(), 0)
        self.send(0x204, consumed=True)
        self.listener.probe = None
        self.listener.settings_visible(False)
        self.send(0x205, consumed=True)
        self.assertEqual(self.probes.count(), 1)
        self.assertEqual(self.probes.at(0), [13])
        self.assertEqual(self.imports.count(), 0)

    def test_paired_up_survives_disable_but_never_eats_a_later_click(self):
        self.down = {18}
        self.send(0x204, consumed=True)
        self.listener.enabled = False
        self.listener.watch_picker(False)
        self.send(0x202)
        self.send(0x205, consumed=True)
        self.listener.enabled = True
        self.send(0x204, consumed=True)
        # A lost release followed by a new right-down starts a new pair.
        self.down.clear()
        self.listener.watch_picker(False)
        self.send(0x204)
        self.send(0x205)
        self.assertEqual(self.imports.count(), 2)

    def test_plain_click_dismisses_but_drag_and_import_release_do_not(self):
        self.down = {18}
        self.send(0x204, consumed=True)
        self.down.clear()
        self.send(0x205, consumed=True)
        self.assertEqual((self.presses.count(), self.releases.count()), (0, 0))
        self.send(0x201)
        self.send(0x200, x=90)
        self.send(0x202, x=90)
        self.assertEqual((self.presses.count(), self.releases.count()), (1, 0))
        for down in (0x201, 0x204, 0x207):
            self.send(down)
            self.send(down + 1)
        self.assertEqual((self.presses.count(), self.releases.count()), (4, 3))
        self.assertEqual(self.imports.count(), 1)
