"""Exercise a hidden desktop window using simulated hook input and Qt file-drop events."""
import ctypes
import tempfile
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.surface import SurfaceHarness
from shanji.app import Controller
from shanji.services.capture import CaptureService
from shanji.windows.hook import HotClick


class ShortcutDrop(SurfaceHarness):
    def wait_for(self, predicate, message):
        for _ in range(150):
            QTest.qWait(20)
            if predicate():
                return
        self.fail(message)

    def test_hidden_window_shortcut_then_drop(self):
        note = "核对模拟附件中的交付日期"
        hook = HotClick()
        # The page is already ready. No global hook or tray icon is started.
        self.controller = Controller(self.window, hook, CaptureService(lambda x, y: note),
                                     self.store.folder)
        point = wintypes.POINT(45, 90)
        with tempfile.TemporaryDirectory() as folder, patch.object(self.window, "smoke", False), \
             patch.object(self.window, "focus_import", self.window.view.setFocus), \
             patch("shanji.windows.hook.key", side_effect=lambda k: 0x8000 if k == 18 else 0), \
             patch("shanji.windows.hook.external", return_value=True), \
             patch("shanji.windows.hook.chain", return_value=17), \
             patch("shanji.app.QCursor.pos", return_value=QPoint(point.x, point.y)):
            payload = b"sample for a Windows Qt drop"
            source = Path(folder) / "模拟交付.txt"
            source.write_bytes(payload)
            self.js("click('#hide')")
            self.wait_for(lambda: not self.window.isVisible(), "panel did not hide")
            home = self.window.actual_pos

            self.assertEqual(hook.mouse(0, 0x204, ctypes.addressof(point)), 1)
            self.assertEqual(hook.mouse(0, 0x205, ctypes.addressof(point)), 1)
            self.wait_for(lambda: self.window.importing and self.window.isVisible(),
                          "shortcut did not wake the hidden window")
            self.assertEqual(self.js("return el('#drop .lead').querySelector('b').textContent"), note)
            coordinates = self.js("""
              click('#drop .sj-purpose [data-purpose="1"]');
              const button = el('#drop [data-to="0"][data-mode="0"]');
              const rect = button.getBoundingClientRect();
              if (!button.contains(document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)))
                throw Error('Covered project destination');
              return [Math.floor(rect.x+rect.width/2), Math.floor(rect.y+rect.height/2)];
            """)
            position = QPointF(*coordinates)
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(source))])
            args = (position, Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
            for event in (QDragEnterEvent(*args), QDragMoveEvent(*args), QDropEvent(*args)):
                QApplication.sendEvent(self.window.view, event)
                QTest.qWait(120)

            self.wait_items(1)
            self.wait_for(lambda: not self.window.importing and self.window.isVisible(),
                          "main panel did not return after drop")
            self.assertEqual(self.window.actual_pos, home)
            item, = self.store.data["items"]
            self.assertTrue(item.get("todo"))
            self.assertEqual(item["p"], 0)
            self.assertNotIn("attachment", item)
            self.assertEqual(self.store.references.source(item["sourceRef"]), source)
            self.assertEqual(source.read_bytes(), payload)
            self.assertEqual(item.get("captureNote"), note)
