"""Screen-relative docking. Only explicit user drags change the saved position."""
import logging
from PySide6.QtCore import QPoint, QRect, QSize, QSettings, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication

from .edge import DELAYS, EdgeTab
from .layouts import MODES, READING_SIZES, default_size, home_position
from .web import MAX_PANEL, MIN_PANEL

log = logging.getLogger(__name__)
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


class Dock:
    def __init__(self, window, folder):
        self.window = window
        self.settings = QSettings(str(folder / "window.ini"), QSettings.IniFormat) if folder else None
        self.mode = "floating"
        self._layouts = {}
        self.reading = self.get("reading", "comfort")
        if self.reading not in READING_SIZES:
            self.reading = "comfort"
        self.pinned = self.get("pinned", False)
        self.previews = self.get("previews", True)
        delay = self.get("previewDelay", 210)
        self.preview_delay = delay if delay in DELAYS else 210
        self.preview_follow = self.get("previewFollow", True)
        self.transparency = self.get("transparency", 4)
        if not 0 <= self.transparency <= 80:
            self.transparency = 4
        self._load_position(QApplication.primaryScreen().availableGeometry())
        self.tab = EdgeTab(window, place)
        self.busy = False
        self.moving = False
        self.timer = QTimer(window, singleShot=True, interval=700)
        self.timer.timeout.connect(self.collapse)
        self.poll = QTimer(window, interval=100)
        self.poll.timeout.connect(self.watch)
        self.poll.start()

    def get(self, key, default):
        return self.settings.value(key, default, type=type(default)) if self.settings else default

    def _load_position(self, area):
        prefix = "" if self.mode == "floating" else "library/"
        if self.mode in self._layouts:
            self.pos, self.size, self.side = self._layouts[self.mode]
            return
        side = self.get(prefix + "side", "")
        self.side = side if side in EDGES else ""
        self.size = self.get(prefix + "size", QSize())
        if not isinstance(self.size, QSize) or (self.size != QSize() and (
                self.size.boundedTo(MAX_PANEL) != self.size or self.size.expandedTo(MIN_PANEL) != self.size)):
            log.warning("window.layout_fallback mode=%s field=size", self.mode)
            self.size = QSize()
        home = home_position(area, default_size(self.mode, self.reading), self.mode)
        self.pos = self.get(prefix + "position", home)
        if not isinstance(self.pos, QPoint) or (not area.contains(self.pos) and
                not any(screen.geometry().contains(self.pos) for screen in QApplication.screens())):
            log.warning("window.layout_fallback mode=%s field=position", self.mode)
            self.pos = home

    def switch(self, mode, area):
        if mode not in MODES or mode == self.mode:
            return
        self.timer.stop()
        self.save()
        self.mode = mode
        self._load_position(area)

    def save(self):
        self._layouts[self.mode] = (QPoint(self.pos), QSize(self.size), self.side)
        if self.settings:
            # status() retains the first error for the object's entire lifetime.
            if self.settings.status() != QSettings.NoError:
                self.settings = QSettings(self.settings.fileName(), QSettings.IniFormat)
            prefix = "" if self.mode == "floating" else "library/"
            for key, value in ((prefix+"position", self.pos), (prefix+"size", self.size),
                               (prefix+"side", self.side), ("pinned", self.pinned),
                               ("reading", self.reading), ("previews", self.previews),
                               ("previewDelay", self.preview_delay), ("previewFollow", self.preview_follow),
                               ("transparency", self.transparency)):
                self.settings.setValue(key, value)
            self.settings.sync()
            status = self.settings.status()
            if status != QSettings.NoError:
                log.warning("window.preferences_failed reason=%s", status.name)
                self.window.js("msg('窗口偏好保存失败，更改仅本次有效。请检查磁盘空间和目录权限。')")

    def can_fold(self):
        return bool(self.side in EDGES and not self.pinned and not self.busy and not self.moving
                    and not self.window.importing and self.window.isVisible()
                    and not self.tab.isVisible() and not QApplication.mouseButtons()
                    and not self.window.peek.isVisible()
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
        self.show_tab(self.side)

    def show_tab(self, side):
        if side not in EDGES:
            return
        self.timer.stop()
        self.tab.anchor_to(side, self.window.geometry().center())
        logging.getLogger(__name__).info("window.fold 贴边收起 side=%s", side)
        self.window.hide()
        self.tab.show()
        self.tab.raise_()
