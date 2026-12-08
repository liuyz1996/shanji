"""Local UI and bounded JavaScript bridge."""
import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QSize, QUrl, Slot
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

    @Slot(bool)
    def pinPanel(self, pinned):
        self.parent().pin_panel(pinned)

    @Slot()
    def resetPanel(self):
        self.parent().reset_panel()

    @Slot(str)
    def beginDrag(self, edge):
        if edge in ("", "n", "s", "e", "w", "nw", "sw", "ne", "se"):
            self.parent().begin_drag(edge)

    @Slot(int, int)
    def movePanel(self, dx, dy):
        self.parent().move_panel(dx, dy)

    @Slot(int, int)
    def endDrag(self, width, height):
        self.parent().end_drag(width, height)

    @Slot(str)
    def activity(self, event):
        if event in EVENTS:
            log.info("操作 %s", EVENTS[event])

    @Slot(str, bool, bool)
    def setBounds(self, data, quick, busy):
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
        size = None
        if boxes:
            x, y, right, bottom = boxes[0]
            if (x, y) == (240, 26):
                size = QSize(right - x, bottom - y)
        self.parent().fit(region, quick, busy, size)


EVENTS = dict(open="展开面板", hide="收起面板", cancel="取消导入", saveT="保存待办",
              delT="删除待办", check="切换待办完成状态", star="切换收藏", find="搜索",
              pin="打开或关闭设置", pickP="切换项目", create="新建项目", new="新建项目",
              project="移动项目", purpose="更改用途", remove="删除卡片", update="编辑卡片",
              quick="提交快速记录", import0="导入资料", import1="导入待办", import2="导入收藏",
              tab0="查看资料", tab1="查看待办", tab2="查看收藏", tab3="查看记忆",
              projectPin="调整置顶项目", copy="复制", paste="粘贴", drop="拖入内容",
              undo="撤销", edit="编辑", projectForm="创建项目并导入", select="选择项目",
              detail="查看卡片", notes="随手写", save="提交更改", options="更多操作",
              switchKey="检测快捷键", locate="定位附件", shortcut="按键导入")
