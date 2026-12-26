"""A small, non-activating preview outside the main WebEngine crop.

Only the current list selection is rendered. There are no file, network or
clipboard lookups. A preview cannot resize or reposition the main window.
"""
import base64
import binascii
import json
import logging
from PySide6.QtCore import (QAbstractAnimation, QEasingCurve, QPoint, QPropertyAnimation,
                            QRect, QSize, Qt, QTimer)
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from .docking import place

log = logging.getLogger(__name__)

STYLE = """
QWidget {background: transparent; color: #183b40; font-family: 'Microsoft YaHei UI';}
#card {background: #fafffd; border: 1px solid #bcd8d0; border-radius: 21px}
#cap {color:#476b6e; font-size:14px}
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
    if (len(raw) < 24 or not raw.startswith(b"\x89PNG\r\n\x1a\n")
            or max(int.from_bytes(raw[16:20],"big"), int.from_bytes(raw[20:24],"big")) > 768):
        return image
    image.loadFromData(raw,"PNG")
    return image


def _text(data, key, limit):
    value = data.get(key)
    if not isinstance(value, str):
        return ""
    return value[:limit] + ("…" if len(value) > limit else "")


def preview_rect(owner, anchor, size, area):
    """Use a free side first, keeping the source row available on small screens."""
    gap = 11
    left = owner.left()-area.left()
    right = area.right()-owner.right()
    x = owner.left()-size.width()-gap if left >= right else owner.right()+gap
    y = anchor.center().y()-size.height()//2
    if max(left,right) < size.width()+gap:
        x = anchor.right()+1-size.width()
        above = anchor.top()-area.top()
        below = area.bottom()-anchor.bottom()
        y = anchor.bottom()+gap if below >= above else anchor.top()-gap-size.height()
    return place(QRect(QPoint(x,y),size),area)


def _label(parent, name):
    label = QLabel(parent)
    label.setObjectName(name)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setMouseTracking(True)
    return label


class Peek(QWidget):
    def __init__(self, owner):
        super().__init__(owner, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.owner = owner
        self.active_id = None
        self.is_project = False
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
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(7)
        card = QFrame()
        card.setObjectName("card")
        layout.addWidget(card)
        main = QVBoxLayout(card)
        main.setContentsMargins(17,11,14,18)
        head = QHBoxLayout()
        main.addLayout(head)
        self.caption = _label(card,"cap")
        self.caption.setCursor(Qt.OpenHandCursor)
        self.caption.setAttribute(Qt.WA_TransparentForMouseEvents)
        head.addWidget(self.caption,1)
        self.pin = QPushButton("固定")
        self.pin.setCheckable(True)
        self.pin.toggled.connect(self._pin)
        head.addWidget(self.pin)
        dismiss = QPushButton("×")
        dismiss.setAccessibleName("关闭预览")
        dismiss.clicked.connect(self.dismiss)
        head.addWidget(dismiss)
        self.picture = QLabel()
        self.picture.setAlignment(Qt.AlignCenter)
        main.addWidget(self.picture)
        self.summary = _label(card,"content")
        main.addWidget(self.summary)
        self.tools = QFrame()
        self.tools.setObjectName("tools")
        actions = QHBoxLayout(self.tools)
        actions.setContentsMargins(7,4,7,4)
        actions.setSpacing(1)
        self.buttons = {}
        for cmd, text in (("open","查看详情"),("todo","转待办"),("star","☆ 收藏")):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, key=cmd: self._send(key))
            self.buttons[cmd] = button
            actions.addWidget(button)
        layout.addWidget(self.tools,0,Qt.AlignHCenter)

    def _pin(self, on):
        self.pin.setText("取消固定" if on else "固定")
        if on:
            self.expire.stop()

    def _send(self, cmd):
        if self.active_id is None or self.owner.importing or self.owner.exit_started is not None:
            return
        uid, project = self.active_id, self.is_project
        self.dismiss()
        self.owner.bridge.previewAction.emit(uid, "project" if project else cmd)

    def _contents(self, data, width):
        self.caption.setText(_text(data,"caption",30))
        content = _text(data,"text",310)
        if content.count("\n") > 9:
            content = "\n".join(content.splitlines()[:9])+"…"
        font = QFont(self.summary.font())
        font.setPixelSize({"standard":15,"comfort":17,"large":19}[self.owner.dock.reading])
        self.summary.setFont(font)
        self.summary.setMaximumHeight(font.pixelSize()*14)
        self.summary.setText(content)
        image = _decoded_thumbnail(data.get("thumbnail"))
        self.picture.setHidden(image.isNull())
        if not image.isNull():
            self.picture.setPixmap(image.scaled(QSize(width-36,208), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.picture.clear()
        self.buttons["open"].setText("打开项目" if self.is_project else "查看详情")
        self.buttons["todo"].setHidden(self.is_project)
        self.buttons["star"].setHidden(self.is_project)
        self.buttons["todo"].setText("转为资料" if data.get("todo") else "转待办")
        self.buttons["star"].setText("★ 已收藏" if data.get("star") else "☆ 收藏")

    def _available(self):
        return (not self.pin.isChecked() and not self.owner.importing and self.owner.isVisible()
                and not self.owner.dock.moving and self.owner.exit_started is None)

    def present(self, raw):
        if not self._available() or len(raw) > 400000:
            return
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            return
        if not isinstance(data,dict) or type(data.get("id")) is not int or not 0 <= data["id"] < 2**31:
            return
        box = data.get("row")
        if not isinstance(box,list) or len(box)!=4 or not all(type(n) is int and abs(n)<10000 for n in box):
            return
        frame = QRect(self.owner.actual_pos, self.owner.panel_size)
        anchor = QRect(*box).translated(frame.topLeft())
        if not anchor.intersects(frame):
            return
        self.expire.stop()
        self.active_id = data["id"]
        self.is_project = data.get("project") is True
        area = (QApplication.screenAt(frame.center()) or self.owner.screen()).availableGeometry()
        space = max(frame.left()-area.left(), area.right()-frame.right())-14
        width = min(402,max(316,space),area.width())
        self.setFixedWidth(width)
        self._contents(data,width)
        self.layout().activate()
        self.adjustSize()
        dest = preview_rect(frame,anchor,self.size(),area).topLeft()
        self.animation.stop()
        if not self.isVisible() and not self.owner.smoke:
            start = dest+QPoint(10 if dest.x()<frame.center().x() else -10, 4)
            self.move(start)
            self.animation.setStartValue(start)
            self.animation.setEndValue(dest)
            self.animation.start()
        else:
            self.move(dest)
        self.show()
        self.owner.bridge.previewVisible.emit(True)
        self.raise_()
        log.debug("preview.shown project=%s image=%s",self.is_project,not self.picture.isHidden())

    def defer(self):
        if self.isVisible() and not self.pin.isChecked():
            self.expire.start()

    def _timeout(self):
        if not self.underMouse() and not self.pin.isChecked():
            self.dismiss()

    def dismiss(self):
        if self.animation.state()!=QAbstractAnimation.Stopped:
            self.animation.stop()
        self.expire.stop()
        self.pin.setChecked(False)
        if self.active_id is not None:
            self.owner.bridge.previewVisible.emit(False)
        self.active_id = self.drag_start = None
        self.hide()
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
        if event.button()==Qt.LeftButton and event.position().y()<52:
            self.animation.stop()
            self.drag_start=event.globalPosition().toPoint()-self.pos()
            self.pin.setChecked(True)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_start is not None and event.buttons()&Qt.LeftButton:
            pos=event.globalPosition().toPoint()-self.drag_start
            screen=QApplication.screenAt(event.globalPosition().toPoint()) or self.screen()
            self.move(place(QRect(pos,self.size()),screen.availableGeometry()).topLeft())

    def mouseReleaseEvent(self, event):
        self.drag_start = None
