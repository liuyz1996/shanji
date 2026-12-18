"""Screen-relative docking. Only explicit user drags change the saved position."""
import logging
from PySide6.QtCore import QPoint, QRect, QSize, QSettings, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QPushButton

EDGES = ("left", "right", "top", "bottom")


def nearest(rect, area, threshold=16):
    distances = [rect.left()-area.left(), area.right()-rect.right(),
                 rect.top()-area.top(), area.bottom()-rect.bottom()]
    side = min(range(4), key=distances.__getitem__)
    return EDGES[side] if distances[side] <= threshold else ""


def place(rect, area, side=""):
    r = QRect(rect)
    r.moveLeft(max(area.left(), min(r.left(), area.right()-r.width()+1)))
    r.moveTop(max(area.top(), min(r.top(), area.bottom()-r.height()+1)))
    if side == "left":
        r.moveLeft(area.left())
    elif side == "right":
        r.moveRight(area.right())
    elif side == "top":
        r.moveTop(area.top())
    elif side == "bottom":
        r.moveBottom(area.bottom())
    return r


class EdgeTab(QPushButton):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAccessibleName("展开闪记")
        self.setStyleSheet("QPushButton{background:#4b86f8;border:1px solid #bbd5ff;border-radius:4px;}")
        self.clicked.connect(window.reopen)
        self.reveal = QTimer(self, singleShot=True, interval=100)
        self.reveal.timeout.connect(window.reopen)

    def enterEvent(self, event):
        self.reveal.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.reveal.stop()
        super().leaveEvent(event)

    def hideEvent(self, event):
        self.reveal.stop()
        super().hideEvent(event)


class Dock:
    def __init__(self, window, folder):
        self.window = window
        self.settings = QSettings(str(folder / "window.ini"), QSettings.IniFormat) if folder else None
        side = self.get("side", "")
        self.side = side if side in EDGES else ""
        self.pinned = self.get("pinned", False)
        self.transparency = self.get("transparency", 4)
        if not 0 <= self.transparency <= 80:
            self.transparency = 4
        self.size = self.get("size", QSize())
        self.pos = self.get("position", QApplication.primaryScreen().availableGeometry().center() - QPoint(178,286))
        self.tab = EdgeTab(window)
        self.busy = False
        self.moving = False
        self.timer = QTimer(window, singleShot=True, interval=700)
        self.timer.timeout.connect(self.collapse)
        self.poll = QTimer(window, interval=100)
        self.poll.timeout.connect(self.watch)
        self.poll.start()

    def get(self, key, default):
        return self.settings.value(key, default, type=type(default)) if self.settings else default

    def save(self):
        if self.settings:
            for key, value in (("position", self.pos), ("size", self.size),
                               ("side", self.side), ("pinned", self.pinned),
                               ("transparency", self.transparency)):
                self.settings.setValue(key, value)
            self.settings.sync()

    def can_fold(self):
        return bool(self.side in EDGES and not self.pinned and not self.busy and not self.moving
                    and not self.window.importing and self.window.isVisible()
                    and not self.tab.isVisible() and not QApplication.mouseButtons()
                    and not self.window.geometry().contains(QCursor.pos()))

    def watch(self):
        if self.can_fold():
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()

    def collapse(self):
        if not self.can_fold():
            return
        area = self.window.screen().availableGeometry()
        size = QSize(10, 74) if self.side in ("left", "right") else QSize(74, 10)
        tab = QRect(QPoint(), size)
        tab.moveCenter(self.window.geometry().center())
        self.tab.setGeometry(place(tab, area, self.side))
        logging.getLogger(__name__).info("window.fold 贴边收起 side=%s", self.side)
        self.window.hide()
        self.tab.show()
        self.tab.raise_()
