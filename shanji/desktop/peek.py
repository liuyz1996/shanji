"""A small, non-activating preview outside the main WebEngine crop.

Only the current list selection is rendered. There are no file, network or
clipboard lookups. A preview cannot resize or reposition the main window.
"""

import base64
import binascii
import json
import logging
from functools import lru_cache

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .docking import place
from .edge import project_color
from .web import UI

log = logging.getLogger(__name__)

STYLE = """
QWidget {background: transparent; color: #183b40; font-family: 'Microsoft YaHei UI';}
#card {background: #fafffd; border: 1px solid #bcd8d0; border-radius: 21px}
#cap {color:#476b6e; font-size:15px; font-weight:600}
#projectName {color:#16353c; font-size:18px; font-weight:600}
#projectCounts, #previewTime {color:#547476; font-size:13px}
#section {color:#557679; font-size:14px;font-weight:600; padding-top:9px}
#previewTitle {color:#183b40; font-size:16px}
#previewRow {padding:0; border-radius:10px;min-height:40px}
#previewRow:hover {background:#e1f3ed}
QPushButton {border: none; border-radius: 12px; min-height: 32px;
             padding: 1px 9px; font-size:14px}
QPushButton:hover, QPushButton:checked {background: #daf2eb; color:#006456}
#tools {background:#123a40; border-radius: 20px}
#tools QPushButton {color:white; font-size:14px; padding:1px 11px}
#tools QPushButton:hover {color:#bcffea;background:#25645f}
#tools QPushButton:checked {color:#ffda84}
"""


def _decoded_thumbnail(data):
    """Only accept bounded thumbnails from already-rendered in-memory images."""
    image = QPixmap()
    if not isinstance(data, str) or not data or len(data) > 390000:
        return image
    try:
        raw = base64.b64decode(data, validate=True)
    except (ValueError, binascii.Error):
        return image
    if (
        len(raw) < 24
        or not raw.startswith(b"\x89PNG\r\n\x1a\n")
        or max(int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")) > 768
    ):
        return image
    image.loadFromData(raw, "PNG")
    return image


def _text(data, key, limit):
    value = data.get(key)
    if not isinstance(value, str):
        return ""
    return value[:limit] + ("…" if len(value) > limit else "")


def preview_rect(owner, anchor, size, area):
    """Use a free side first, keeping the source row available on small screens."""
    gap = 11
    left = owner.left() - area.left()
    right = area.right() - owner.right()
    x = owner.left() - size.width() - gap if left >= right else owner.right() + gap
    y = anchor.center().y() - size.height() // 2
    if max(left, right) < size.width() + gap:
        x = anchor.right() + 1 - size.width()
        above = anchor.top() - area.top()
        below = area.bottom() - anchor.bottom()
        y = anchor.bottom() + gap if below >= above else anchor.top() - gap - size.height()
    return place(QRect(QPoint(x, y), size), area)


def _label(parent, name):
    label = QLabel(parent)
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setMouseTracking(True)
    return label


def _uid(value):
    return type(value) is int and 0 <= value < 2**31


def _fit(label, text, width):
    label.setText(label.fontMetrics().elidedText(text, Qt.ElideRight, max(1, width)))


@lru_cache(maxsize=2)
def _ribbon(width):
    """Share the desktop's bundled SVG. Render each of the two sizes only once."""
    return QIcon(str(UI / "bookmark.svg")).pixmap(width, round(width * 1.2))


def _marked(image, side):
    """Compose on a fresh square, leaving the original thumbnail untouched."""
    size = side * 2
    canvas = QPixmap(size, size)
    canvas.fill(Qt.transparent)
    base = image.scaled(QSize(size, size), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    base.setDevicePixelRatio(1)
    tag = _ribbon(round(size * 0.43))
    with QPainter(canvas) as painter:
        painter.drawPixmap((size - base.width()) // 2, (size - base.height()) // 2, base)
        painter.drawPixmap(size - tag.width(), 0, tag)
    canvas.setDevicePixelRatio(2)
    return canvas


def _folder(color, saved=False):
    """Small scalable folder mark, rendered in memory without shell lookups."""
    pix = QPixmap(88, 88)
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(2)
    with QPainter(pix) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        ink = QColor(color)
        tint = QColor(color)
        tint.setAlpha(27)
        painter.setBrush(tint)
        painter.drawRoundedRect(0, 0, 44, 44, 14, 14)
        painter.setBrush(ink)
        painter.drawRoundedRect(8, 11, 13, 9, 3, 3)
        painter.drawRoundedRect(8, 14, 27, 19, 4, 4)
        painter.setBrush(Qt.white)
        painter.drawRoundedRect(11, 17, 22, 13, 2, 2)
        painter.setBrush(ink)
        painter.drawRoundedRect(9, 20, 28, 13, 3, 3)
    return _marked(pix, 44) if saved else pix


@lru_cache(maxsize=64)
def _document(accent, suffix, saved):
    """Compact companion to the file chip. The WebEngine registry supplies its type."""
    pix = QPixmap(58, 58)
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(2)
    with QPainter(pix) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        ink = QColor(accent)
        paper = QColor(ink)
        if not saved:
            paper.setAlpha(34)
        painter.setPen(Qt.NoPen)
        painter.setBrush(paper)
        painter.drawRoundedRect(3, 1, 22, 27, 4, 4)
        painter.setPen(QPen(Qt.white if saved else ink, 1.4))
        painter.drawLine(7, 7, 16, 7)
        painter.drawLine(7, 11, 13, 11)
        painter.setBrush(Qt.white if saved else ink)
        painter.setPen(QPen(ink, 0.7))
        box = QRect(1, 15, 26, 12)
        painter.drawRoundedRect(box, 3, 3)
        font = QFont("Segoe UI")
        font.setPixelSize(8 if len(suffix) == 4 else 9)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(ink.darker(115) if saved else Qt.white)
        painter.drawText(box, Qt.AlignCenter, suffix)
    return pix


def _badge(source, task):
    """Small local source marks. Never request a Windows icon on pointer motion."""
    pix = QPixmap(58, 58)
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(2)
    with QPainter(pix) as painter:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#edf4fa"))
        painter.drawRoundedRect(0, 0, 29, 29, 8, 8)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor("#058368" if task else "#396bbb"), 1.5))
        if task:
            painter.drawEllipse(7, 7, 15, 15)
            painter.drawLine(11, 15, 13, 17)
            painter.drawLine(13, 17, 18, 12)
        elif source == "微信":
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#13a869"))
            painter.drawEllipse(5, 7, 14, 12)
            painter.setPen(QPen(QColor("#edf4fa"), 1))
            painter.drawEllipse(12, 12, 12, 11)
            painter.setBrush(Qt.white)
            for x, y in ((9, 11), (14, 11), (16, 16), (20, 16)):
                painter.drawEllipse(x, y, 1, 1)
        elif source == "邮件":
            painter.drawRoundedRect(6, 8, 17, 13, 2, 2)
            painter.drawLine(7, 10, 14, 15)
            painter.drawLine(14, 15, 22, 10)
        else:
            painter.drawRoundedRect(8, 6, 13, 17, 2, 2)
            for y in (11, 15, 19):
                painter.drawLine(11, y, 18, y)
    return pix


class ProjectLine(QPushButton):
    """A whole clickable row. Native text labels are always plain text."""

    def __init__(self, preview):
        super().__init__()
        self.setObjectName("previewRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 1, 5, 1)
        layout.setSpacing(9)
        self.icon = QLabel()
        self.icon.setFixedSize(29, 29)
        self.icon.setAlignment(Qt.AlignCenter)
        self.title = _label(self, "previewTitle")
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.time = _label(self, "previewTime")
        for label in (self.icon, self.title, self.time):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            label.setWordWrap(False)
        layout.addWidget(self.icon)
        layout.addWidget(self.title, 1)
        layout.addWidget(self.time)
        self.clicked.connect(lambda: preview.dispatch(self.property("entryId"), "open"))

    def fill(self, entry, width, task):
        self.setProperty("entryId", entry["id"])
        text = _text(entry, "text", 110).replace("\n", " ")
        self.setAccessibleName(text)
        _fit(self.time, _text(entry, "time", 8), 64)
        _fit(self.title, text, width - 91 - self.time.sizeHint().width())
        saved = entry.get("star") is True
        image = _decoded_thumbnail(entry.get("thumbnail"))
        cue = entry.get("fileCue")
        suffix = cue.get("suffix") if isinstance(cue, dict) else None
        if not image.isNull():
            if not saved:
                image = image.scaled(QSize(29, 29), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        elif isinstance(suffix, str) and len(suffix) <= 4 and suffix.isascii() and suffix.isalnum():
            image = _document(project_color(cue), suffix.upper(), saved)
        else:
            image = _badge(_text(entry, "source", 8), task)
        self.setAccessibleDescription("已收藏" if saved else "")
        self.icon.setPixmap(_marked(image, 29) if saved else image)
        self.show()

    def clear(self):
        self.setProperty("entryId", None)
        self.setAccessibleName("")
        self.setAccessibleDescription("")
        self.hide()
        for label in (self.icon, self.title, self.time):
            label.clear()


class Picture(QLabel):
    def __init__(self, preview):
        super().__init__()
        self.preview = preview
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("放大图片")

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.preview.dispatch(self.preview.active_id, "expand")
            event.accept()


class Peek(QWidget):
    def __init__(self, owner):
        super().__init__(
            owner, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )
        self.owner = owner
        self.active_id = None
        self.is_project = False
        self.is_task = self.from_edge = False
        self.drag_start = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        if owner.smoke:
            self.setWindowOpacity(0)
            self.setWindowFlag(Qt.WindowTransparentForInput)
        self.setStyleSheet(STYLE)
        self.expire = QTimer(self, singleShot=True, interval=340)
        self.expire.timeout.connect(self._timeout)
        self.animation = QPropertyAnimation(self, b"pos", self)
        self.animation.setDuration(155)
        self.animation.setEasingCurve(QEasingCurve.OutCubic)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        card = QFrame()
        card.setObjectName("card")
        layout.addWidget(card)
        main = QVBoxLayout(card)
        main.setContentsMargins(17, 11, 14, 18)
        head = QHBoxLayout()
        main.addLayout(head)
        self.caption = _label(card, "cap")
        self.caption.setCursor(Qt.OpenHandCursor)
        self.caption.setAttribute(Qt.WA_TransparentForMouseEvents)
        head.addWidget(self.caption, 1)
        self.pin = QPushButton("固定")
        self.pin.setCheckable(True)
        self.pin.toggled.connect(self._pin)
        head.addWidget(self.pin)
        dismiss = QPushButton("×")
        dismiss.setAccessibleName("关闭预览")
        dismiss.clicked.connect(self.dismiss)
        head.addWidget(dismiss)
        self._project_body(main)
        self.picture = Picture(self)
        main.addWidget(self.picture)
        self.summary = _label(card, "content")
        main.addWidget(self.summary)
        self.tools = QFrame()
        self.tools.setObjectName("tools")
        self.tools.setFixedHeight(44)
        actions = QHBoxLayout(self.tools)
        actions.setContentsMargins(7, 4, 7, 4)
        actions.setSpacing(1)
        self.buttons = {}
        for cmd, text in (("open", "查看详情"), ("todo", "转待办"), ("star", "☆ 收藏"), ("all", "全部项目")):
            button = QPushButton(text)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda checked=False, key=cmd: self._send(key))
            self.buttons[cmd] = button
            actions.addWidget(button)
        layout.addWidget(self.tools, 0, Qt.AlignHCenter)

    def _project_body(self, main):
        self.projects = QWidget()
        main.addWidget(self.projects)
        body = QVBoxLayout(self.projects)
        body.setContentsMargins(0, 6, 0, 0)
        body.setSpacing(4)
        self.tile = QFrame()
        self.tile.setObjectName("projectTile")
        head = QHBoxLayout(self.tile)
        head.setContentsMargins(10, 11, 10, 11)
        head.setSpacing(11)
        self.folder = QLabel()
        self.folder.setFixedSize(44, 44)
        head.addWidget(self.folder)
        words = QVBoxLayout()
        words.setSpacing(3)
        self.name = _label(self.projects, "projectName")
        self.counts = _label(self.projects, "projectCounts")
        words.addWidget(self.name)
        words.addWidget(self.counts)
        head.addLayout(words, 1)
        body.addWidget(self.tile)
        self.sections = []
        self.rows = []
        for title in ("最近收取", "待办"):
            label = _label(self.projects, "section")
            label.setText(title)
            self.sections.append(label)
            body.addWidget(label)
            for _ in range(2):
                button = ProjectLine(self)
                self.rows.append(button)
                body.addWidget(button)

    def _project_data(self, data, width):
        color = QColor(project_color(data))
        self.tile.setStyleSheet(
            "#projectTile {border-radius:15px;background:rgba("
            f"{color.red()},{color.green()},{color.blue()},24)}}"
        )
        self.folder.setPixmap(_folder(color, data.get("star") is True))
        _fit(self.name, _text(data, "caption", 120).replace(" / ", " › "), width - 119)
        counts = []
        for index, section in enumerate(("recent", "tasks")):
            entries = data.get(section)
            entries = entries[:2] if isinstance(entries, list) else []
            valid = [r for r in entries if isinstance(r, dict) and _uid(r.get("id"))]
            total = data.get(section + "Count")
            counts.append(total if _uid(total) else len(valid))
            self.sections[index].setVisible(bool(valid))
            for offset in (0, 1):
                button = self.rows[index * 2 + offset]
                if offset < len(valid):
                    button.fill(valid[offset], width, bool(index))
                else:
                    button.clear()
        self.counts.setText(
            f"{counts[0]} 份资料   ·   {counts[1]} 个未完成待办" if any(counts) else "这里还没有资料或待办"
        )

    def _pin(self, on):
        self.owner.bridge.previewPinned.emit(on)
        self.pin.setText("取消固定" if on else "固定")
        if on:
            self.expire.stop()

    def _send(self, cmd):
        if self.is_project:
            cmd = {"open": "project", "todo": "tasks", "all": "all"}.get(cmd)
        elif cmd == "todo" and self.is_task:
            cmd = "done"
        if cmd:
            self.dispatch(self.active_id, cmd)

    def dispatch(self, uid, command):
        if (
            not _uid(uid)
            or self.active_id is None
            or self.owner.importing
            or self.owner.exit_started is not None
            or not self.isVisible()
        ):
            return
        edge = self.from_edge
        log.info("preview.action command=%s edge=%s", command, edge)
        self.dismiss()
        if edge:
            self.owner.dock.tab.activate(uid, command)
        else:
            self.owner.bridge.previewAction.emit(uid, command)

    def _contents(self, data, width):
        self.is_task = data.get("todo") is True
        self.projects.setVisible(self.is_project)
        self.summary.setHidden(self.is_project)
        self.buttons["all"].setVisible(self.from_edge)
        self.buttons["star"].setHidden(self.is_project)
        self.buttons["star"].setText("★ 已收藏" if data.get("star") else "☆ 收藏")
        self.picture.clear()
        self.picture.hide()
        if self.is_project:
            self.caption.setText("项目预览")
            self.summary.clear()
            self._project_data(data, width)
            self.buttons["open"].setText("进入项目")
            self.buttons["todo"].setText("查看待办")
            return
        self.buttons["open"].setText("任务详情" if self.is_task else "查看详情")
        self.buttons["todo"].setText(
            ("恢复待办" if data.get("done") else "完成") if self.is_task else "转待办"
        )
        _fit(self.caption, _text(data, "caption", 30), width - 174)
        content = _text(data, "text", 310)
        if content.count("\n") > 9:
            content = "\n".join(content.splitlines()[:9]) + "…"
        font = QFont(self.summary.font())
        font.setPixelSize({"standard": 15, "comfort": 17, "large": 19}[self.owner.dock.reading])
        self.summary.setFont(font)
        self.summary.setMaximumHeight(font.pixelSize() * 14)
        self.summary.setText(content)
        image = _decoded_thumbnail(data.get("thumbnail"))
        if not image.isNull():
            self.picture.setPixmap(
                image.scaled(QSize(width - 36, 208), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
            self.picture.show()

    def _available(self, edge=False, manual=False):
        visible = self.owner.dock.tab.isVisible() if edge else self.owner.isVisible()
        return (
            visible
            and (manual or not self.pin.isChecked())
            and not self.owner.importing
            and not self.owner.dock.moving
            and self.owner.exit_started is None
        )

    def present(self, raw, manual=False):
        if not self._available(manual=manual) or not isinstance(raw, str) or len(raw) > 400000:
            return
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if not isinstance(data, dict) or not _uid(data.get("id")):
            return
        box = data.get("row")
        if (
            not isinstance(box, list)
            or len(box) != 4
            or not all(type(n) is int and abs(n) < 10000 for n in box)
        ):
            return
        frame = QRect(self.owner.actual_pos, self.owner.panel_size)
        anchor = QRect(*box).translated(frame.topLeft())
        if not anchor.intersects(frame):
            return
        self._display(data, frame, anchor, manual=manual)

    def present_edge(self, data, frame, anchor):
        if self._available(edge=True) and self.owner.dock.previews:
            self._display(data, frame, anchor, edge=True)

    def _display(self, data, frame, anchor, *, edge=False, manual=False):
        self.expire.stop()
        self.active_id = data["id"]
        self.is_project = data.get("project") is True
        self.from_edge = edge
        self.pin.setChecked(manual)
        self.area = (QApplication.screenAt(frame.center()) or self.owner.screen()).availableGeometry()
        space = max(frame.left() - self.area.left(), self.area.right() - frame.right()) - 14
        width = min(404, max(330, space), self.area.width())
        self.setMinimumHeight(0)
        self.setFixedWidth(width)
        self._contents(data, width)
        # Qt can retain the previous hidden card's height until its child
        # widgets are shown. Measure at zero opacity and position before paint.
        first = not self.isVisible()
        opacity = self.windowOpacity()
        if first:
            self.setWindowOpacity(0)
            self.show()
        self.layout().activate()
        self.resize(width, self.heightForWidth(width))
        self.home = preview_rect(frame, anchor, self.size(), self.area).topLeft()
        self.animation.stop()
        if first and not self.owner.smoke:
            origin = self.home + QPoint(10 if self.home.x() < frame.center().x() else -10, 4)
            self.move(origin)
            self.animation.setStartValue(origin)
            self.animation.setEndValue(self.home)
            self.animation.start()
        else:
            self.move(self.home)
        if first:
            self.setWindowOpacity(opacity)
        self.owner.bridge.previewVisible.emit(True)
        self.raise_()
        log.debug(
            "preview.shown project=%s image=%s edge=%s pinned=%s",
            self.is_project,
            not self.picture.isHidden(),
            edge,
            manual,
        )

    def follow(self, uid, project, dx, dy):
        # Only a small displacement relative to the original row is allowed.
        # JS samples the pointer inside this app, never other windows.
        if (
            not self.owner.dock.preview_follow
            or self.active_id != uid
            or self.is_project != project
            or self.from_edge
            or self.pin.isChecked()
            or not self.isVisible()
            or self.animation.state() != QAbstractAnimation.Stopped
        ):
            return
        delta = QPoint(max(-4, min(4, dx)), max(-8, min(8, dy)))
        self.move(place(QRect(self.home + delta, self.size()), self.area).topLeft())

    def defer(self):
        if self.isVisible() and not self.pin.isChecked():
            self.expire.start()

    def _timeout(self):
        if not self.underMouse() and not self.pin.isChecked():
            self.dismiss()

    def dismiss(self):
        if self.animation.state() != QAbstractAnimation.Stopped:
            self.animation.stop()
        self.expire.stop()
        self.pin.setChecked(False)
        if self.active_id is not None:
            self.owner.bridge.previewVisible.emit(False)
        self.active_id = self.drag_start = None
        self.is_project = self.from_edge = self.is_task = False
        self.hide()
        for row in self.rows:
            row.clear()
        self.name.clear()
        self.counts.clear()
        self.summary.clear()
        self.caption.clear()
        self.picture.clear()

    def enterEvent(self, event):
        self.expire.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.defer()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 52:
            self.animation.stop()
            self.drag_start = event.globalPosition().toPoint() - self.pos()
            self.pin.setChecked(True)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_start is not None and event.buttons() & Qt.LeftButton:
            pos = event.globalPosition().toPoint() - self.drag_start
            screen = QApplication.screenAt(event.globalPosition().toPoint()) or self.screen()
            self.move(place(QRect(pos, self.size()), screen.availableGeometry()).topLeft())

    def mouseReleaseEvent(self, event):
        self.drag_start = None
