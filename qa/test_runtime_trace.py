"""Follow an isolated shortcut through the Qt event loop to a real SQLite commit."""
import logging
import re
from unittest.mock import patch

from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness
from qa.test_storage_trace import record
from shanji.app import Controller
from shanji.diagnostics import LOG
from shanji.services.capture import CaptureService
from shanji.windows.hook import HotClick


class RuntimeTrace(SurfaceHarness):
    def test_tray_switch_and_capture_to_save(self):
        self.assertTrue(self.flush())
        hook = HotClick()
        with record(self.store) as path, patch.object(hook, "start", side_effect=AssertionError), \
             patch("shanji.app.QCursor.pos", return_value=QPoint(120, 110)):
            LOG.setLevel(logging.INFO)
            # Desktop has already loaded, so no tray icon or system hook is started.
            controller = Controller(self.window, hook, CaptureService(lambda x, y: "private-selection"),
                                    self.store.folder)
            self.assertFalse(controller.tray.detail.isChecked())
            controller.tray.detail.setChecked(True)
            hook.clicked.emit(120, 110)
            for _ in range(120):
                QTest.qWait(15)
                if self.window.importing:
                    break
            self.assertTrue(self.window.importing)
            self.js("""
              click('#drop .sj-purpose [data-purpose="1"]');
              click('#drop [data-to="1"][data-mode="0"]');
            """)
            self.wait_items(1)
            self.assertTrue(self.flush())
            controller.tray.detail.setChecked(False)
            self.assertFalse(LOG.isEnabledFor(logging.DEBUG))
        text = path.read_text("utf-8")
        self.assertNotIn("private-selection", text)
        self.assertNotIn("项目02", text)
        self.assertNotIn(str(self.store.folder), text)
        self.assertIn("diagnostics.level detail=True", text)
        self.assertIn("diagnostics.level detail=False", text)
        for event in ("capture.start", "capture.read_end", "capture.end", "picker.open",
                      "picker.shown", "picker.restore"):
            self.assertRegex(text, r"op=capture-1 .*" + re.escape(event))
        self.assertRegex(text, r"op=capture-1 .*Desktop.import_text .*call.enter")
        action = re.search(r"op=(ui-\d+) .*web.activity event=import1 .*picker=capture-1", text)
        self.assertIsNotNone(action, text)
        batch = re.search(r"op=(save-\d+) .*workspace.batch_start last_ui=" + action[1], text)
        self.assertIsNotNone(batch, text)
        self.assertRegex(text, r"op=" + batch[1] + r" .*workspace.commit .*sql_ms=")
        self.assertTrue(self.store.data["items"][0]["todo"])
