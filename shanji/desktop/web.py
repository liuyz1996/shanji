"""Local UI and bounded JavaScript bridge."""
import logging
from pathlib import Path

from PySide6.QtCore import QMargins, QObject, QPoint, QRect, QSize, QUrl, Slot
from PySide6.QtWebEngineCore import QWebEnginePage

log = logging.getLogger(__name__)
UI = Path(__file__).resolve().parents[2] / "ui"
URL = QUrl.fromLocalFile(str(UI / "reference.html"))
SHADOW = QMargins(12, 10, 12, 18)
MIN_PANEL = QSize(336, 320)
MAX_PANEL = QSize(860, 764)
# At rest a minimum-sized panel has room to grow to its maximum in *either*
# direction. The canvas stays bounded even on large and multi-monitor desktops.
PANEL_ORIGIN = QPoint(MAX_PANEL.width() - MIN_PANEL.width() + SHADOW.left(),
                      MAX_PANEL.height() - MIN_PANEL.height() + SHADOW.top())
VIEWPORT = QSize(PANEL_ORIGIN.x() + MAX_PANEL.width() + SHADOW.right(),
                 PANEL_ORIGIN.y() + MAX_PANEL.height() + SHADOW.bottom())


def valid_panel(x, y, width, height):
    return (MIN_PANEL.width() <= width <= MAX_PANEL.width()
            and MIN_PANEL.height() <= height <= MAX_PANEL.height()
            and SHADOW.left() <= x <= VIEWPORT.width() - width - SHADOW.right()
            and SHADOW.top() <= y <= VIEWPORT.height() - height - SHADOW.bottom())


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

    @Slot(int, int, bool)
    def endDrag(self, width, height, cancelled):
        valid = (MIN_PANEL.width() <= width <= MAX_PANEL.width()
                 and MIN_PANEL.height() <= height <= MAX_PANEL.height())
        self.parent().end_drag(width, height, cancelled or not valid)

    @Slot(bool)
    def holdFrame(self, hold):
        self.parent().hold_frame(hold)

    @Slot(str)
    def activity(self, event):
        if event in EVENTS:
            log.info("操作 %s", EVENTS[event])

    @Slot(int, int, int, int, bool, bool, bool)
    def setBounds(self, x, y, width, height, quick, busy, passive):
        if x == y == width == height == 0:
            self.parent().fit(QRect(), False, False)
        elif valid_panel(x, y, width, height):
            self.parent().fit(QRect(x, y, width, height), quick, busy, passive)


EVENTS = dict(open="展开面板", hide="收起面板", cancel="取消导入", saveT="保存待办",
              delT="删除待办", check="切换待办完成状态", star="切换收藏", find="搜索",
              searchAllProjects="搜索全部项目",
              pin="打开或关闭设置", pickP="切换项目", create="新建项目", new="新建项目",
              project="移动项目", purpose="更改用途", remove="删除卡片", update="编辑卡片",
              quick="提交快速记录", import0="导入资料", import1="导入待办", import2="导入收藏",
              tab0="查看资料", tab1="查看待办", tab2="查看收藏", tab3="查看记忆",
              projectPin="调整置顶项目", copy="复制", paste="粘贴", drop="拖入内容",
              undo="撤销", edit="编辑", projectForm="创建项目并导入", select="选择项目",
              detail="查看卡片", notes="打开随手写", collectNote="收进闪记", write="放入随手写",
              save="提交更改", options="更多操作",
              switchKey="检测快捷键", locate="定位附件", shortcut="按键导入")
