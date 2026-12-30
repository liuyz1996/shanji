"""Local UI and bounded JavaScript bridge."""
import json
import logging
import re
from pathlib import Path

from PySide6.QtCore import QMargins, QObject, QPoint, QRect, QSize, QUrl, Signal, Slot
from PySide6.QtWebEngineCore import QWebEnginePage

from ..diagnostics import operation
from ..windows.press import KEYS, MODES
from .edge import DELAYS

log = logging.getLogger(__name__)
UI = Path(__file__).resolve().parents[2] / "ui"
URL = QUrl.fromLocalFile(str(UI / "shell.html"))
REFERENCE_URL = QUrl.fromLocalFile(str(UI / "reference.html"))
SHELL_SCRIPTS = frozenset(f"core/{name}.js" for name in (
    "glyphs", "state", "projects", "records", "views", "drop", "events"
))
SHELL_STYLES = frozenset(("core/base.css", "core/panel.css"))
SCRIPT_PREFIX = "shanji:///"
SHARED_SEARCH = {
    "pinyin.js": UI / "shared/vendor/pinyin-pro.min.js",
    "matcher.js": UI / "shared/search.js",
}
DESKTOP_SCRIPTS = (*SHARED_SEARCH, "suggestions.js", "floating.js", "symbols.js", "icons.js", "folderstars.js", "viewport.js", "segments.js", "workspace.js", "review.js", "discovery.js",
                   "folders.js", "importing.js", "navigation.js", "dates.js", "logs.js", "menu.js",
                   "bindings.js", "media.js", "compose.js", "workbench.js", "peek.js", "picker.js", "changes.js", "intake.js", "editor.js", "editguard.js", "motion.js", "filebatch.js", "desktop.js")
SCRIPTS = {"qwebchannel.js", "config.js", *DESKTOP_SCRIPTS}
FALLBACK_STYLES = frozenset({
    "menu.css", "icons.css", "flows.css", "media.css", "bindings.css",
    "workbench.css", "picker.css", "editguard.css", "symbols.css",
    "peek.css", "editor.css", "motion.css",
})
ERROR_TYPES = {"Error", "ReferenceError", "SyntaxError", "TypeError", "RangeError",
               "URIError", "EvalError", "AggregateError", "DOMException"}
WARNING_TYPES = {"TypographyStyleError", "TypographyFontError"}
SHADOW = QMargins(12, 10, 12, 18)
MIN_PANEL = QSize(336, 320)
MIN_PICKER = QSize(336, 276)
MAX_PANEL = QSize(920, 820)
# At rest a minimum-sized panel has room to grow to its maximum in *either*
# direction. The canvas stays bounded even on large and multi-monitor desktops.
PANEL_ORIGIN = QPoint(MAX_PANEL.width() - MIN_PANEL.width() + SHADOW.left(),
                      MAX_PANEL.height() - MIN_PANEL.height() + SHADOW.top())
VIEWPORT = QSize(PANEL_ORIGIN.x() + MAX_PANEL.width() + SHADOW.right(),
                 PANEL_ORIGIN.y() + MAX_PANEL.height() + SHADOW.bottom())


def valid_panel(x, y, width, height, *, quick=False):
    minimum = MIN_PICKER if quick else MIN_PANEL
    return (minimum.width() <= width <= MAX_PANEL.width()
            and minimum.height() <= height <= MAX_PANEL.height()
            and SHADOW.left() <= x <= VIEWPORT.width() - width - SHADOW.right()
            and SHADOW.top() <= y <= VIEWPORT.height() - height - SHADOW.bottom())


class LocalPage(QWebEnginePage):
    def inject_scripts(self, scripts):
        # Direct evaluation mutes runtime ErrorEvents in Qt WebEngine. Execute
        # the same trusted scripts in order, with file-relative V8 locations.
        sources = []
        for name, code in scripts:
            if name not in SCRIPTS:
                raise ValueError("Unknown desktop script")
            sources.append(f"{code}\n//# sourceURL={SCRIPT_PREFIX}{name}")
        self.runJavaScript("for (const source of " + json.dumps(sources) + """) {
            const script = document.createElement('script');
            script.textContent = source;
            document.head.append(script);
            script.remove();
        }""")

    def acceptNavigationRequest(self, url, kind, main):
        return main and url == URL

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == self.JavaScriptConsoleMessageLevel.InfoMessageLevel:
            return
        if message.startswith("SJERR|") and len(message) <= 512:
            self._script_error(message)
            return
        category = message[:64].split(":", 1)[0].removeprefix("Uncaught ").removeprefix("(in promise) ")
        safe = category if category in ERROR_TYPES or category in WARNING_TYPES else "other"
        file = "unknown"
        if source.startswith(SCRIPT_PREFIX) and source[len(SCRIPT_PREFIX):] in SCRIPTS:
            file = source[len(SCRIPT_PREFIX):]
        elif source in (URL.toString(), URL.toString(QUrl.FullyEncoded)):
            file = "shell.html"
        elif source.startswith("file:"):
            path = Path(QUrl(source).toLocalFile())
            if path.parent == UI / "core" and "core/" + path.name in SHELL_SCRIPTS:
                file = "core/" + path.name
        severity = logging.ERROR if level == self.JavaScriptConsoleMessageLevel.ErrorMessageLevel else logging.WARNING
        log.log(severity, "web.console line=%d category=%s file=%s", line, safe, file)

    @staticmethod
    def _script_error(message):
        # Treat even the diagnostic channel as untrusted. Never forward a URL,
        # function name, arbitrary exception name or original console text.
        parts = message.split("|", 3)
        if len(parts) != 4 or parts[1] not in {"runtime", "promise", "workspace"}:
            log.error("web.exception kind=unknown category=other")
            return
        _, kind, category, stack = parts
        frames = []
        for frame in stack.split(",")[:6]:
            match = re.fullmatch(r"((?:core/)?[a-z]+\.(?:js|html)):[0-9]{1,6}:[0-9]{1,6}", frame)
            if match and match[1] in SCRIPTS | SHELL_SCRIPTS | {"shell.html"}:
                frames.append(frame)
        log.error("web.exception kind=%s category=%s stack=%s", kind,
                  category if category in ERROR_TYPES else "other", " <- ".join(frames) or "unknown")


class Bridge(QObject):
    """Expose only typed desktop commands to the trusted local shell."""
    last_activity = None
    last_import = None
    previewAction = Signal(int, str)
    previewVisible = Signal(bool)
    previewPinned = Signal(bool)
    edgeRequested = Signal(int)
    pickerArea = Signal(int, int)

    @Slot(str)
    def showPreview(self, data):
        if self.parent().dock.previews:
            self.parent().peek.present(data)

    @Slot(str)
    def manualPreview(self, data):
        self.parent().peek.present(data, manual=True)

    @Slot(int, bool)
    def previewPreferences(self, delay, follow):
        if delay not in DELAYS:
            return
        dock = self.parent().dock
        dock.preview_delay = delay
        dock.preview_follow = follow
        dock.save()
        log.debug("preview.preferences delay_ms=%d follow=%s", delay, follow)

    @Slot(int, bool, int, int)
    def followPreview(self, uid, project, dx, dy):
        self.parent().peek.follow(uid, project, dx, dy)

    @Slot(int, str)
    def edgeProjects(self, ticket, data):
        self.parent().dock.tab.receive(ticket, data)

    @Slot(bool)
    def hidePreview(self, immediate):
        peek = self.parent().peek
        if immediate:
            peek.dismiss()
        else:
            peek.defer()

    @Slot(bool)
    def allowPreview(self, enabled):
        parent = self.parent()
        parent.dock.previews = enabled
        parent.dock.save()
        log.debug("preview.enabled value=%s", enabled)
        if not enabled:
            parent.peek.dismiss()

    @Slot()
    def ready(self):
        self.parent().on_ready()

    @Slot()
    def loadFailed(self):
        self.parent().load_failed()

    @Slot(int, bool)
    def flushed(self, request, success):
        if self.parent().active_exit(request):
            self.parent().finish_exit(success)
        else:
            log.info("app.stale_flush ignored=True")

    @Slot(str)
    def testShortcut(self, name):
        if name in KEYS or not name:
            self.parent().test_requested.emit(name)

    @Slot(str)
    def setCaptureMode(self, mode):
        if mode in MODES:
            self.parent().mode_requested.emit(mode)

    @Slot(bool)
    def shortcutSettings(self, visible):
        self.parent().settings_visible.emit(visible)

    @Slot(str, result=str)
    def changeView(self, mode):
        return self.parent().change_view(mode)

    @Slot(str, result=str)
    def changeReading(self, level):
        return self.parent().change_reading(level)

    @Slot()
    def collectClipboard(self):
        self.parent().collect_requested.emit()

    @Slot()
    def foldPanel(self):
        self.parent().fold_panel()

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

    @Slot(str, result=str)
    def recoverStyle(self, name):
        """Only the fixed, bundled sheets can be restored if a link fails."""
        if name not in FALLBACK_STYLES | SHELL_STYLES:
            return ""
        file = UI / name
        try:
            if file.is_symlink() or file.resolve() != file or file.stat().st_size > 512_000:
                raise ValueError("Invalid asset")
            source = file.read_text(encoding="utf-8")
            if not source.strip():
                raise ValueError("Empty stylesheet")
        except (OSError, UnicodeError, ValueError):
            log.error("web.style_missing file=%s", name)
            return ""
        log.warning("web.style_recovered file=%s", name)
        return source

    @Slot()
    def styleUnavailable(self):
        self.parent().renderer_failure(assets=True)

    @Slot(str, bool)
    def controlState(self, control, enabled):
        if control in {"menu", "folderStar", "fileStar", "recordStar"}:
            log.debug("web.control name=%s enabled=%s", control, enabled)

    @Slot(str)
    def activity(self, event):
        if event in EVENTS:
            capture = getattr(self.parent(), "picker_capture", None)
            with operation("ui") as self.last_activity:
                if event in {"import0", "import1", "import2"}:
                    self.last_import = self.last_activity
                log.info("web.activity event=%s 操作 %s picker=%s", event, EVENTS[event],
                         f"capture-{capture}" if capture is not None else "-")

    @Slot(int, int, int, int, bool, bool, bool)
    def setBounds(self, x, y, width, height, quick, busy, passive):
        if x == y == width == height == 0:
            self.parent().fit(QRect(), False, False)
        elif valid_panel(x, y, width, height, quick=quick):
            self.parent().fit(QRect(x, y, width, height), quick, busy, passive)


EVENTS = dict(switchView="切换管理视图", collect="主动收取", reading="调整字号", preview="分离预览",
              newProject="新建项目", libraryDrop="项目拖放", showProjects="浏览项目", open="展开面板", hide="收起面板", cancel="取消导入", saveT="保存待办",
              delT="删除待办", check="切换待办完成状态", star="切换收藏", find="搜索",
              searchAllProjects="搜索全部项目",
              pin="打开或关闭设置", pickP="切换项目", create="新建项目", new="新建项目",
              project="移动项目", purpose="更改用途", remove="删除卡片", update="编辑卡片",
              quick="提交快速记录", import0="导入资料", import1="导入待办", import2="导入收藏",
              tab0="查看资料", tab1="查看待办", tab2="查看收藏", tab3="查看记忆",
              projectPin="调整置顶项目", copy="复制", paste="粘贴", drop="拖入内容",
              undo="撤销", retry="重试保存", edit="编辑", projectForm="创建项目并导入", select="选择项目",
              detail="查看卡片", notes="打开随手写", collectNote="收进闪记", write="放入随手写",
              save="提交更改", options="更多操作",
              checkShortcut="检测快捷键", previewImage="放大图片", collapseImage="收起图片",
              switchKey="检测快捷键", locate="定位附件", shortcut="按键导入",
              openLogs="打开日志管理", quitApp="请求退出闪记", resetTransparency="恢复默认透明度",
              undoMove="撤销上次移动", saveAndQuit="保存并退出", keepEditing="继续编辑",
              reviewRemove="移出本次清单", reviewUndo="撤销移出清单",
              noteHit="查看匹配备注", inboxEntry="打开待整理", assignProject="分配未分类记录",
              folderPick="选择文件夹", folderLink="确认文件夹关联", chooseFile="选择原件",
              folderScope="管理搜索目录", locateOriginal="定位原件", setDueDate="设置截止时间", makeTask="附件转为待办",
              discardAndQuit="放弃未提交内容并退出")
EVENTS.update({"folderStar": "切换文件夹收藏", "showStarredFolders": "查看收藏文件夹",
               "recordStar": "编辑收藏状态", "openStarredFolder": "打开已收藏的文件夹",
               "sjPeekSettings": "切换预览选项", "draft-save":"保存草稿", "draft-continue":"继续编辑", "draft-discard":"放弃修改",
               "view-saved":"查看刚收记录", "correct":"改归属", "sjSwitch":"切换管理窗口",
               "quickTarget":"选择本次保存位置", "removeSource":"移除来源筛选", "clearFilters":"清除筛选和搜索",
               "undo-favorite":"撤销星标操作", "sjCollect":"收取剪贴板", "sjAttach":"关联本地文件"})
