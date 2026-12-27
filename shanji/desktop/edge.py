"""Compact, non-activating project tabs anchored to the selected screen edge.

The web view supplies a bounded snapshot only when the edge is shown. Its
ticket expires on hide, including when a quick import interrupts a preview.
"""

import json
import re

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

FALLBACK = "#107e73"
DELAYS = (120, 210, 420)


def project_color(data):
    value = data.get("accent")
    return value if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value) else FALLBACK


def project_list(raw):
    if not isinstance(raw, str) or len(raw) > 50000:
        return []
    try:
        values = json.loads(raw)
    except (ValueError, RecursionError):
        return []
    if not isinstance(values, list):
        return []
    results = {}
    for data in values[:3]:
        if not isinstance(data, dict) or data.get("project") is not True:
            continue
        uid = data.get("id")
        if type(uid) is not int or not 0 <= uid < 2**31:
            continue
        label = data.get("caption")
        if isinstance(label, str) and label.strip():
            results[uid] = data
    return list(results.values())


def _tags(projects):
    """Prefer a customer shorthand, then the subproject or a unique ordinal."""
    parts = [[s.strip() for s in re.split(r"[/›＞>]", p["caption"]) if s.strip()] for p in projects]
    paths = [path or ["项目"] for path in parts]
    names = [path[0][:2] for path in paths]
    labels = [
        path[-1][:2] if names.count(name) > 1 else name for name, path in zip(names, paths, strict=True)
    ]
    resolved = []
    for name in labels:
        if labels.count(name) > 1:
            name = next(
                f"{name[:1]}{suffix}"
                for suffix in range(1, 10)
                if f"{name[:1]}{suffix}" not in labels + resolved
            )
        resolved.append(name)
    return resolved


def _style(accent, side):
    color = QColor(accent)
    if color.lightnessF() > 0.58:
        color = color.darker(114)
    corners = {
        "right": ("top-left", "bottom-left"),
        "left": ("top-right", "bottom-right"),
        "top": ("bottom-left", "bottom-right"),
        "bottom": ("top-left", "top-right"),
    }
    rounded = "".join(f"border-{edge}-radius:16px;" for edge in corners[side])
    return (
        "QPushButton{font:600 15px 'Microsoft YaHei UI';border:none;color:white;"
        f"background:{color.name()};{rounded}}}"
        f"QPushButton:hover{{background:{color.darker(117).name()}}}"
    )


class ProjectTag(QPushButton):
    def __init__(self, edge, data):
        super().__init__(edge)
        self.edge = edge
        self.data = data
        self.setProperty("projectId", data["id"])
        self.setAccessibleName(data["caption"][:150])
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: self.edge.activate(data["id"], "project"))

    def enterEvent(self, event):
        self.edge.schedule(self)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.edge.cancel(self)
        super().leaveEvent(event)


class EdgeTab(QWidget):
    def __init__(self, owner, place):
        super().__init__(
            owner, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )
        self.owner = owner
        self._place = place
        self.setWindowTitle("闪记 · 常用项目")
        self.setAccessibleName("常用项目边签")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        if getattr(owner, "smoke", False):
            self.setWindowOpacity(0)
            self.setWindowFlag(Qt.WindowTransparentForInput)
        self.buttons = []
        self.side = "right"
        self.center = owner.screen().availableGeometry().center()
        self.ticket = 0
        self.loaded = False
        self.pending = None
        self.all_button = QPushButton(self)
        self.all_button.setCursor(Qt.PointingHandCursor)
        self.all_button.clicked.connect(self._open)
        self.hover = QTimer(self, singleShot=True)
        self.hover.timeout.connect(self._preview_current)
        self.reveal = QTimer(self, singleShot=True, interval=100)
        self.reveal.timeout.connect(owner.reopen)
        self._arrange()

    def anchor_to(self, side, center):
        self.side = side
        self.center = QPoint(center)
        self._arrange()

    def _arrange(self):
        area = (QApplication.screenAt(self.center) or self.owner.screen()).availableGeometry()
        vertical = self.side in ("left", "right")
        count = len(self.buttons)
        length = area.height() if vertical else area.width()
        space = min(64, max(28, (length - 38) // max(count, 1) - 4))
        offset = 0
        for button, name in zip(self.buttons, _tags([b.data for b in self.buttons]), strict=True):
            button.setText(("\n" if vertical else "").join(name).replace("&", "&&"))
            button.setStyleSheet(_style(project_color(button.data), self.side))
            button.setGeometry(self._box(vertical, offset, space))
            button.show()
            offset += space + 4
        self.all_button.setText("···" if count else ("闪\n记" if vertical else "闪记"))
        self.all_button.setAccessibleName("全部项目" if count else "展开闪记")
        self.all_button.setStyleSheet(_style("#245555" if count else FALLBACK, self.side))
        self.all_button.setGeometry(self._box(vertical, offset, 34 if count else 64))
        total = offset + (34 if count else 64)
        size = QSize(40, total) if vertical else QSize(total, 40)
        rect = QRect(QPoint(), size)
        rect.moveCenter(self.center)
        self.setGeometry(self._place(rect, area, self.side))

    @staticmethod
    def _box(vertical, offset, length):
        return QRect(0, offset, 40, length) if vertical else QRect(offset, 0, length, 40)

    def receive(self, ticket, raw):
        if not self.isVisible() or ticket != self.ticket:
            return
        self._clear()
        self.buttons = [ProjectTag(self, data) for data in project_list(raw)]
        self.loaded = True
        self._arrange()
        if not self.buttons and self.underMouse() and self.owner.dock.previews:
            self.reveal.start()

    def _clear(self):
        self.hover.stop()
        self.loaded = False
        self.pending = None
        for button in self.buttons:
            button.hide()
            button.deleteLater()
        self.buttons.clear()

    def schedule(self, button):
        if self.owner.dock.previews and button in self.buttons:
            self.pending = button
            self.hover.start(self.owner.dock.preview_delay)

    def cancel(self, button):
        if self.pending is button:
            self.pending = None
            self.hover.stop()
        if self.owner.peek.from_edge:
            self.owner.peek.defer()

    def _preview_current(self):
        if self.pending in self.buttons:
            self.preview(self.buttons.index(self.pending))

    def preview(self, index):
        if not self.isVisible() or not self.owner.dock.previews or not 0 <= index < len(self.buttons):
            return
        button = self.buttons[index]
        anchor = button.geometry().translated(self.pos())
        self.owner.peek.present_edge(button.data, self.geometry(), anchor)

    def _open(self):
        if not self.isVisible() or self.owner.importing or self.owner.exit_started is not None:
            return
        if self.buttons:
            self.activate(0, "all")
        else:
            self.owner.reopen()

    def activate(self, uid, command):
        if not self.isVisible() or self.owner.importing or self.owner.exit_started is not None:
            return
        self.owner.reopen()
        self.owner.bridge.previewAction.emit(uid, command)

    def enterEvent(self, event):
        if self.loaded and not self.buttons and self.owner.dock.previews:
            self.reveal.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.reveal.stop()
        super().leaveEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.ticket += 1
        self.owner.bridge.edgeRequested.emit(self.ticket)

    def hideEvent(self, event):
        self.ticket += 1
        self.reveal.stop()
        self._clear()
        if getattr(self.owner, "peek", None) and self.owner.peek.from_edge:
            self.owner.peek.dismiss()
        super().hideEvent(event)
