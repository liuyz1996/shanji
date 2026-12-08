"""Local UI and bounded JavaScript bridge."""
import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QUrl, Slot
from PySide6.QtGui import QRegion
from PySide6.QtWebEngineCore import QWebEnginePage

log = logging.getLogger(__name__)
UI = Path(__file__).resolve().parents[2] / "ui"
URL = QUrl.fromLocalFile(str(UI / "reference.html"))


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        return main and url == URL

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level != self.JavaScriptConsoleMessageLevel.InfoMessageLevel:
            category = message.split(":", 1)[0].removeprefix("Uncaught ")
            safe = {"ReferenceError", "SyntaxError", "TypeError", "RangeError"}
            severity = logging.ERROR if level == self.JavaScriptConsoleMessageLevel.ErrorMessageLevel else logging.WARNING
            log.log(severity, "web.console line=%d category=%s", line,
                    category if category in safe else "other")


class Bridge(QObject):
    """This prototype never exposes a filesystem or generic command API."""
    @Slot()
    def ready(self):
        self.parent().on_ready()

    @Slot()
    def loadFailed(self):
        self.parent().load_failed()

    @Slot(bool)
    def flushed(self, success):
        self.parent().finish_exit(success)

    @Slot(str)
    def testShortcut(self, name):
        if name in ("Alt", "Control", "Shift", ""):
            self.parent().test_requested.emit(name)

    @Slot()
    def moveWindow(self):
        self.parent().windowHandle().startSystemMove()

    @Slot(str)
    def setBounds(self, data):
        try:
            boxes = json.loads(data)
        except ValueError:
            log.warning("bridge.invalid_json")
            return
        if not isinstance(boxes, list) or len(boxes) > 3:
            return
        region = QRegion()
        for box in boxes:
            if not isinstance(box, list) or len(box) != 4 or not all(type(x) is int for x in box):
                return
            x, y, r, b = box
            if 0 <= x < r <= 1320 and 0 <= y < b <= 820:
                region |= QRegion(QRect(x, y, r-x, b-y).adjusted(-12,-10,12,18))
        self.parent().fit(region)
