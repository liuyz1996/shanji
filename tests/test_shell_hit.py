"""Local fake UIA/Shell objects. Never enumerate a real desktop or install a hook."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from shanji.storage.references import LocalFile
from shanji.windows import selection, shell_hit as hit, shell_view as shell


class FileHit(unittest.TestCase):
    def setUp(self):
        self.file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "模拟.xlsx"
        self.file.write_bytes(b"test")
        self.uia = SimpleNamespace(UIA_ListItemControlTypeId=50007, UIA_DataItemControlTypeId=50029,
                                   UIA_EditControlTypeId=50004, UIA_ListControlTypeId=50008,
                                   UIA_WindowControlTypeId=50032, UIA_DocumentControlTypeId=50030,
                                   UIA_LegacyIAccessibleChildIdPropertyId=30091, UIA_TextControlTypeId=50020,
                                   UIA_HyperlinkControlTypeId=50005, CUIAutomation=None, IUIAutomation=None,
                                   UIA_SelectionPatternId=10001, IUIAutomationSelectionPattern=None,
                                   UIA_TextPatternId=10014, IUIAutomationTextPattern=None,
                                   tagPOINT=w.POINT)
        self.api = Mock()
        self.item = self.make_element(50007)
        self.item.CurrentName = self.file.name
        self.item.GetCurrentPropertyValue.return_value = 3
        self.element = self.make_element(50006)  # File icon inside ListItem.
        self.api.RawViewWalker.GetParentElement.return_value = self.item
        self.api.CompareElements.return_value = True
        self.api.ElementFromPoint.return_value = self.element
        self.classes = {100: 'DirectUIHWND', 101: 'SHELLDLL_DefView', 102: 'CabinetWClass'}
        self.enterContext(patch.object(hit, "_class", side_effect=self.classes.get))
        self.enterContext(patch.object(hit, "_parent", side_effect=lambda h, flag: h + 1 if h < 102 else 0))
        self.enterContext(patch.object(hit, "_process", return_value=7))
        self.enterContext(patch.object(shell, "_property_id", return_value=50500))
        self.enterContext(patch.object(hit, "at", return_value=100))
        self.resolve = self.enterContext(patch.object(hit, "resolve_item", return_value=self.file))
        self.classic = self.enterContext(patch.object(hit, "_classic_id", return_value=6))

    @staticmethod
    def make_element(kind):
        return Mock(CurrentControlType=kind, CurrentProcessId=7, CurrentIsPassword=False,
                    CurrentBoundingRectangle=w.RECT(0, 0, 120, 120))

    def read(self):
        return hit.capture_shell(100, self.api, self.uia, w.POINT(12, 9), self.element)

    def test_icon_or_label_uses_parent_item_and_preserves_file(self):
        for kind in (50006, 50020):
            self.element.CurrentControlType = kind
            with self.assertLogs(hit.log, "DEBUG") as events, patch.object(Path, "open", side_effect=AssertionError):
                offer = self.read()
            self.assertEqual(offer, LocalFile.inspect(self.file))
            self.resolve.assert_called_with(101, 2, self.file.name, desktop=False)
            self.assertNotIn(self.file.name, str(events.output))
        self.classic.assert_not_called()
        self.assertEqual(self.file.read_bytes(), b"test")

    def selected_item_in_list(self):
        self.element.CurrentControlType = self.uia.UIA_ListControlTypeId
        self.item.CurrentBoundingRectangle = w.RECT(15, 4, 95, 30)
        self.item.CurrentIsOffscreen = False
        pattern = self.element.GetCurrentPattern.return_value.QueryInterface.return_value
        selected = pattern.GetCurrentSelection.return_value
        selected.Length = 1
        selected.GetElement.return_value = self.item
        return selected

    def test_background_next_to_one_selected_file_requires_second_match(self):
        selected = self.selected_item_in_list()
        with patch.object(Path, "open", side_effect=AssertionError):
            self.assertEqual(self.read(), LocalFile.inspect(self.file))
        self.assertEqual(selected.GetElement.call_count, 2)
        self.resolve.assert_called_once_with(101, 2, self.file.name, desktop=False)
        self.api.CompareElements.return_value = False
        self.assertEqual(self.read(), "")
        self.api.CompareElements.return_value = True
        selected.GetElement.side_effect = [self.item, None]
        self.assertEqual(self.read(), "")

    def test_distant_ambiguous_and_inaccessible_selection_not_used(self):
        selected = self.selected_item_in_list()
        for count in (0, 2, 18):
            selected.Length = count
            self.assertEqual(self.read(), "")
        selected.GetElement.assert_not_called()
        selected.Length = 1
        for prop, value in (
                ("CurrentIsOffscreen", True), ("CurrentIsPassword", True),
                ("CurrentProcessId", 55), ("CurrentControlType", 50004),
                ("CurrentBoundingRectangle", w.RECT(105, 0, 118, 32)),
                ("CurrentBoundingRectangle", w.RECT(0, 10, 95, 30)),
                ("CurrentBoundingRectangle", w.RECT(14, 0, 14, 32))):
            with self.subTest(prop=prop), patch.object(self.item, prop, value):
                self.assertEqual(self.read(), "")
        with patch.object(self.element, "CurrentBoundingRectangle", w.RECT(14, 0, 100, 32)):
            self.assertEqual(self.read(), "")
        self.resolve.assert_not_called()

    def test_direct_item_wins_over_selection_even_within_the_same_view(self):
        self.api.RawViewWalker.GetParentElement.return_value = self.item
        self.item.GetCurrentPattern.side_effect = AssertionError
        self.assertEqual(self.read(), LocalFile.inspect(self.file))
        self.resolve.assert_called_once_with(101, 2, self.file.name, desktop=False)
        self.element.GetCurrentPattern.assert_not_called()

    def test_read_point_keeps_text_path_outside_shell(self):
        self.element.CurrentControlType = 50020
        self.element.CurrentName = '模拟文字'
        with patch.object(selection, 'at', return_value=100), \
                patch("comtypes.client.GetModule", return_value=self.uia), \
                patch("comtypes.client.CreateObject", return_value=self.api):
            self.assertEqual(selection.read_point(12, 9), LocalFile.inspect(self.file))
            self.classes[101] = "NotShell"
            self.assertEqual(selection.read_point(12, 9), "模拟文字")
            self.element.CurrentIsPassword = True
            self.assertEqual(selection.read_point(12, 9), "")

    def text_document(self):
        self.classes[101] = "NotShell"
        self.element.CurrentControlType = 50020
        self.element.CurrentName = "请将电源改为 12V，并更新报价"
        parent = self.make_element(50030)
        self.api.RawViewWalker.GetParentElement.return_value = parent
        ranges = parent.GetCurrentPattern.return_value.QueryInterface.return_value.GetSelection.return_value
        ranges.Length = 1
        selected = ranges.GetElement.return_value
        selected.GetBoundingRectangles.return_value = (70, 20, 15, 15, 5, 7, 17, 8)
        selected.GetText.return_value = "12V"
        self.enterContext(patch.object(selection, "at", return_value=100))
        self.enterContext(patch("comtypes.client.GetModule", return_value=self.uia))
        self.enterContext(patch("comtypes.client.CreateObject", return_value=self.api))
        return parent, selected

    def test_label_under_cursor_prefers_only_the_selected_excerpt(self):
        parent, selected = self.text_document()
        for kind in (self.uia.UIA_TextControlTypeId, self.uia.UIA_HyperlinkControlTypeId):
            self.element.CurrentControlType = kind
            with self.assertLogs(selection.log, "DEBUG") as events:
                self.assertEqual(selection.read_point(12, 9), "12V")
            self.assertNotIn("12V", str(events.output))
        selected.GetText.assert_called_with(8000)
        parent.GetCurrentPattern.assert_called_with(self.uia.UIA_TextPatternId)

    def test_unrelated_selection_never_supplies_the_excerpt(self):
        parent, selected = self.text_document()
        selected.GetBoundingRectangles.return_value = (60, 55, 15, 15)
        self.assertEqual(selection.read_point(12, 9), self.element.CurrentName)
        parent.CurrentProcessId = 99
        selected.GetBoundingRectangles.return_value = (0, 0, 100, 100)
        self.assertEqual(selection.read_point(12, 9), self.element.CurrentName)
        selected.GetText.assert_not_called()

    def test_protected_parent_and_changed_hit_abort_excerpt(self):
        parent, selected = self.text_document()
        with patch.object(parent, "CurrentIsPassword", True):
            self.assertEqual(selection.read_point(12, 9), "")
            parent.GetCurrentPattern.assert_not_called()
        self.api.CompareElements.return_value = False
        self.assertEqual(selection.read_point(12, 9), "")
        selected.GetText.assert_not_called()

    def test_desktop_legacy_and_msaa_fallback(self):
        self.classes.update({100: "SysListView32", 102: "WorkerW"})
        self.item.GetCurrentPropertyValue.side_effect = lambda key: 4 if key == 30091 else None
        self.assertIsInstance(self.read(), LocalFile)
        self.resolve.assert_called_with(101, 3, self.file.name, desktop=True)
        self.classic.assert_not_called()
        self.item.GetCurrentPropertyValue.side_effect = lambda key: 0
        self.assertIsInstance(self.read(), LocalFile)
        self.resolve.assert_called_with(101, 5, self.file.name, desktop=True)
        self.classic.return_value = None
        self.assertEqual(self.read(), "")

    def test_ambiguous_hits_and_unsupported_indexes_are_rejected(self):
        for bad in (None, 0, -1, True, 1.0, '1', 2**35):
            self.item.GetCurrentPropertyValue.return_value = bad
            self.assertEqual(self.read(), "")
        self.item.GetCurrentPropertyValue.return_value = 2
        for key, bad in (("CurrentIsPassword", True), ("CurrentProcessId", 99),
                         ("CurrentBoundingRectangle", w.RECT(80, 80, 140, 140)),
                         ("CurrentControlType", 50004), ("CurrentControlType", 50008)):
            with patch.object(self.item, key, bad):
                self.assertEqual(self.read(), "")
        self.classic.assert_not_called()
        self.resolve.assert_not_called()

    def test_switch_or_reorder_while_resolving_is_ignored(self):
        self.api.CompareElements.return_value = False
        self.assertEqual(self.read(), "")
        self.api.CompareElements.return_value = True
        self.item.GetCurrentPropertyValue.side_effect = [1, 2]
        self.assertEqual(self.read(), "")
        self.item.GetCurrentPropertyValue.side_effect = None
        with patch.object(hit, "at", return_value=19):
            self.assertEqual(self.read(), "")
        self.resolve.side_effect = OSError("simulated")
        self.assertEqual(self.read(), "")

    def test_missing_file_directory_and_unc_are_not_offered(self):
        for value in (self.file.parent, self.file.with_name("missing.txt"), Path(r"\\example\private\a.txt")):
            self.resolve.return_value = value
            self.assertEqual(self.read(), "")


class ShellInterfaces(unittest.TestCase):
    def test_native_shell_item_for_one_synthetic_path(self):
        # No Explorer UI, desktop hit testing, selected items or shell enumeration.
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "模拟样稿.txt"
        path.write_bytes(b"synthetic")
        create = c.WinDLL("shell32").SHCreateItemFromParsingName
        create.argtypes = (c.c_wchar_p, c.c_void_p, c.POINTER(shell.GUID),
                           c.POINTER(c.POINTER(shell._ShellItem)))
        create.restype = c.c_long
        item = c.POINTER(shell._ShellItem)()
        self.assertEqual(create(str(path), None, c.byref(shell._ShellItem._iid_), c.byref(item)), 0)
        self.assertTrue(item)
        self.assertIn(shell._display_name(item, shell._SIGDN_NORMALDISPLAY), {path.name, path.stem})
        self.assertEqual(Path(shell._display_name(item, shell._SIGDN_FILESYSPATH)), path)

    def test_property_registration_is_cached_on_this_host(self):
        self.assertGreater(shell._property_id(), 0)
        self.assertIs(type(shell._property_id()), int)

    def test_only_matching_view_may_read_one_item(self):
        windows = Mock()
        first = Mock()
        second = Mock()
        windows.WindowCount.return_value = 2
        windows.Item.side_effect = [first, second]
        browser = first.QueryInterface.return_value.QueryService.return_value
        browser.QueryActiveShellView.return_value.GetWindow.return_value = 303
        view = second.QueryInterface.return_value.QueryService.return_value.QueryActiveShellView.return_value
        view.GetWindow.return_value = 102
        with patch.object(shell, "CoCreateInstance", return_value=windows), \
                patch.object(shell, "path_from_view", return_value=None) as one:
            self.assertIsNone(shell.resolve_item(102, 9, "test", desktop=False))
            one.assert_called_once_with(view, 9, "test")
            one.reset_mock()
            windows.FindWindowSW.return_value = (102, first)
            self.assertIsNone(shell.resolve_item(102, 9, "test", desktop=True))
            one.assert_not_called()

    def test_hidden_extension_shell_name_and_real_path_are_distinct(self):
        view = Mock()
        folder = view.QueryInterface.return_value
        with patch.object(shell, "_display_name", side_effect=["示例", r"D:\samples\示例.docx"]):
            self.assertEqual(shell.path_from_view(view, 3, "示例"), Path(r"D:\samples\示例.docx"))
        folder.GetItem.assert_called_once()
        self.assertEqual(folder.GetItem.call_args.args[0], 3)
        with patch.object(shell, "_display_name", return_value="other") as display:
            self.assertIsNone(shell.path_from_view(view, 3, "示例"))
            display.assert_called_once()

    def test_string_released_even_if_conversion_fails(self):
        item = Mock()
        item.GetDisplayName.return_value = 12
        with patch.object(c, "wstring_at", side_effect=ValueError), patch.object(shell, "_free") as free:
            with self.assertRaises(ValueError):
                shell._display_name(item, 0)
            free.assert_called_once_with(12)
