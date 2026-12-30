"""Qt surface and position management. No Windows capture logic here."""
import json
import logging
from contextlib import nullcontext
from time import monotonic

from PySide6.QtCore import QFile, QIODevice, QPoint, QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCursor, QDesktopServices, QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineProfile
from PySide6.QtWidgets import QApplication, QWidget, QMessageBox

from ..diagnostics import current_number, operation, trace_call
from ..storage.references import LocalFile
from .collection_bridge import CollectionBridge
from .file_view import FileView
from .peek import Peek
from .preview_bridge import PreviewBridge
from ..services.clipboard import Clip
from .docking import Dock, EDGES, nearest, place
from .icon_bridge import IconBridge
from .layouts import MODES, READING_SIZES, default_size, home_position, picker_area, picker_position
from .menu_bridge import MenuBridge
from .storage_bridge import StorageBridge
from .web import (DESKTOP_SCRIPTS, SHELL_SCRIPTS, MAX_PANEL, MIN_PANEL, PANEL_ORIGIN, SHADOW, SHARED_SEARCH, UI,
                  MIN_PICKER, URL, VIEWPORT, Bridge, LocalPage)

log = logging.getLogger(__name__)


class Desktop(QWidget):
    loaded = Signal()
    collect_requested = Signal()
    test_requested = Signal(str)
    mode_requested = Signal(str)
    settings_visible = Signal(bool)
    picker_watch = Signal(bool)
    exit_pending = Signal(bool)

    def __init__(self, smoke=False, store=None, log_dir=None):
        self.smoke = smoke
        self.started_at = monotonic()
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("闪记")
        self.setWindowIcon(QIcon(str(UI / "shanji.svg")))
        self.dock = Dock(self, store.folder if store else None)
        self.picker_pos = None
        self.picker_anchor = None
        self.panel_size = default_size(self.dock.mode, self.dock.reading)
        self.region = QRect()
        self.closed_to_tray = False
        self.drag_edge = ""
        self.importing = False
        self.picker_return = None
        self.picker_capture = None
        self.picker_started = None
        self.exit_started = None
        self.exit_approved = False
        self.exit_sequence = 0
        self.exit_guard = QTimer(self, singleShot=True, interval=60000)
        self.exit_guard.timeout.connect(self.exit_timed_out)
        self.focus_epoch = 0
        self.focus_requested = False
        self.focus_timer = QTimer(self, singleShot=True, interval=30)
        self.focus_timer.timeout.connect(lambda: self.focus_import())
        self.focus_probe = QTimer(self, singleShot=True, interval=35)
        self.focus_probe.timeout.connect(self._check_picker_focus)
        self.frame_guard = QTimer(self, singleShot=True, interval=200)
        self.frame_guard.timeout.connect(lambda: self.hold_frame(False))
        self.compact_timer = QTimer(self, singleShot=True, interval=80)
        self.compact_timer.timeout.connect(self.layout_region)
        self.view = FileView(self)
        self.view.resize(VIEWPORT)
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        self.profile = QWebEngineProfile(self)
        self.page = LocalPage(self.profile, self.view)
        self.view.setPage(self.page)
        self.page.setBackgroundColor(Qt.transparent)
        self.channel = QWebChannel(self.page)
        self.bridge = Bridge(self)
        self.peek = Peek(self)
        self.channel.registerObject("host", self.bridge)
        self.controls = MenuBridge(self, log_dir)
        self.channel.registerObject("controls", self.controls)
        if store is not None:
            self.storage = StorageBridge(store, self.channel, self.bridge)
            self.channel.registerObject("workspace", self.storage)
            self.collection = CollectionBridge(self, store.references)
            self.channel.registerObject("collection", self.collection)
            self.icons = IconBridge(store, self.channel)
            self.channel.registerObject("fileIcons", self.icons)
            self.previews = PreviewBridge(self, store.references)
            self.channel.registerObject("previews", self.previews)
        self.page.setWebChannel(self.channel)
        self.page.loadFinished.connect(self.inject)
        self.page.renderProcessTerminated.connect(self.render_terminated)
        self.resize(380,600)
        self.setWindowOpacity(0)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowFlag(Qt.WindowTransparentForInput, self.smoke)
        self.show()
        log.info("web.load_start mode=%s scale=%.2f", "smoke" if smoke else "desktop",
                 self.devicePixelRatioF())
        self.renderer_failed = False
        self.recovery_dialog = None
        self.ready_guard = QTimer(self, singleShot=True, interval=30000)
        self.ready_guard.timeout.connect(self.renderer_failure)
        if not smoke:
            self.ready_guard.start()
        self.page.load(URL)

    @trace_call
    def inject(self, ok):
        if self.renderer_failed or self.exit_approved:
            return
        if not ok:
            log.error("web.load_failed")
            if self.smoke:
                QApplication.exit(2)
            else:
                self.renderer_failure()
            return
        if any(not (UI / name).is_file() for name in SHELL_SCRIPTS):
            log.error("web.core_script_missing")
            self.renderer_failure(assets=True)
            return
        lib = QFile(":/qtwebchannel/qwebchannel.js")
        if not lib.open(QIODevice.ReadOnly):
            log.error("bridge.library_missing")
            self.renderer_failure(assets=True)
            return
        config = dict(**self.layout_config(), pinned=self.dock.pinned,
                      previewDelay=self.dock.preview_delay, previewFollow=self.dock.preview_follow,
                      transparency=self.dock.transparency,
                      x=PANEL_ORIGIN.x(), y=PANEL_ORIGIN.y(),
                      left=SHADOW.left(), top=SHADOW.top(), right=SHADOW.right(), bottom=SHADOW.bottom(),
                      maxWidth=MAX_PANEL.width(), maxHeight=MAX_PANEL.height())
        scripts = [("qwebchannel.js", bytes(lib.readAll()).decode()),
                   ("config.js", "window.sjWindowConfig=" + json.dumps(config))]
        for name in DESKTOP_SCRIPTS:
            try:
                scripts.append((name, SHARED_SEARCH.get(name, UI / name).read_text("utf-8")))
            except (OSError, UnicodeError):
                log.exception("web.script_load_failed file=%s", name)
                self.renderer_failure(assets=True)
                return
        self.page.inject_scripts(scripts)
        log.debug("web.scripts_dispatched count=%d", len(scripts))

    def layout_config(self):
        screen = QApplication.screenAt(self.dock.pos) or self.screen()
        available = screen.availableGeometry()
        requested = self.dock.size
        if requested.isEmpty():
            requested = default_size(self.dock.mode, self.dock.reading)
        minimum = QSize(656,440) if self.dock.mode == "library" else MIN_PANEL
        minimum = minimum.boundedTo(available.size()).expandedTo(MIN_PANEL)
        size = requested.boundedTo(MAX_PANEL).boundedTo(available.size()).expandedTo(minimum)
        safe = picker_area(available, SHADOW, MIN_PICKER)
        return dict(width=size.width(), height=size.height(), mode=self.dock.mode, reading=self.dock.reading,
                    previews=self.dock.previews, minWidth=minimum.width(), minHeight=minimum.height(),
                    workWidth=safe.width(), workHeight=safe.height())

    def change_view(self, mode):
        if (mode in MODES and not self.importing and not self.dock.moving
                and self.exit_started is None and mode != self.dock.mode):
            self.compact_timer.stop()
            self.peek.dismiss()
            self.dock.switch(mode, self.screen().availableGeometry())
            log.info("window.mode value=%s", mode)
        return json.dumps(self.layout_config())

    def change_reading(self, level):
        if level in READING_SIZES and self.exit_started is None:
            self.dock.reading = level
            self.dock.save()
            log.info("window.reading level=%s", level)
        return json.dumps(self.layout_config())

    def fold_panel(self):
        if self.importing or self.dock.moving or self.exit_started is not None or self.region.isEmpty():
            return
        self.dock.save()
        area = self.screen().availableGeometry()
        side = "left" if self.geometry().center().x() < area.center().x() else "right"
        self.peek.dismiss()
        self.dock.show_tab(side)

    def load_failed(self):
        log.error("workspace.load_failed")
        if not self.smoke:
            QMessageBox.critical(None, "闪记", "无法读取本地数据，已停止启动。请查看日志。")
        QApplication.exit(6)

    def request_restart(self):
        if self.renderer_failed:
            self.show_recovery()
            return
        if self.exit_started is not None:
            return
        self.restart_requested = True
        self.request_exit()

    def request_exit(self, *, discard=False):
        if self.renderer_failed:
            self.show_recovery()
            return
        if self.exit_started is not None:
            return
        self.exit_approved = False
        self.exit_sequence += 1
        self.exit_started = monotonic()
        self.peek.dismiss()
        # Keep the event loop and WebChannel running for the final flush, but
        # do not let a late click or key create another unsaved draft.
        self.view.setEnabled(False)
        self.exit_pending.emit(True)
        self.exit_guard.start()
        log.info("app.quit_requested 退出前保存 restart=%s", getattr(self, "restart_requested", False))
        self.js(f"sjDesktop.exitAfterSave({self.exit_sequence}, {json.dumps(discard)})")

    def active_exit(self, request):
        return (self.exit_started is not None and not self.exit_approved
                and self.exit_sequence == request)

    def cancel_exit(self):
        self.exit_guard.stop()
        self.exit_started = None
        self.exit_approved = False
        self.restart_requested = False
        self.view.setEnabled(True)
        self.exit_pending.emit(False)

    def exit_timed_out(self):
        if self.exit_started is None or self.exit_approved:
            return
        log.warning("app.quit_cancelled reason=timeout request=%d", self.exit_sequence)
        self.cancel_exit()
        self.reopen()
        QMessageBox.warning(self, "已取消退出", "保存等待超时，窗口已恢复。写入可能仍在继续，请稍后重试。")

    def render_terminated(self, status, code):
        log.error("web.terminated reason=%s code=%d", status.name, code)
        self.renderer_failure()

    def renderer_failure(self, *, assets=False):
        if self.renderer_failed or self.exit_approved or QApplication.closingDown():
            return
        log.error("web.renderer_unavailable startup=%s", self.ready_guard.isActive())
        self.renderer_failed = True
        self.assets_missing = assets
        self.ready_guard.stop()
        self.exit_guard.stop()
        self.exit_started = None
        self.restart_requested = False
        self.exit_pending.emit(True)
        self.view.setEnabled(False)
        self.page.setWebChannel(None)
        self.stop_picker_focus()
        self.peek.dismiss()
        self.dock.timer.stop()
        self.dock.poll.stop()
        self.dock.tab.hide()
        self.hide()
        self.show_recovery()

    def show_recovery(self):
        if self.smoke or self.exit_approved:
            return
        if self.recovery_dialog is None:
            # A top-level Qt dialog remains usable even when the panel is hidden
            # and Chromium can no longer answer the normal save handshake.
            box = self.recovery_dialog = QMessageBox()
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("闪记界面无法响应")
            box.setText("已暂停收取。已提交的记录会保留，未保存的草稿或修改可能丢失。")
            if getattr(self, "assets_missing", False):
                box.setInformativeText("界面资源不完整，请重新完整解压程序，再重新启动闪记。")
            else:
                box.setInformativeText("可重新启动闪记，读取上次保存的内容，或直接退出。")
            retry = box.addButton("重新启动闪记", QMessageBox.AcceptRole)
            leave = box.addButton("退出闪记", QMessageBox.RejectRole)
            box.setEscapeButton(leave)
            box.finished.connect(lambda _: self.resolve_failure(box.clickedButton() is retry))
            box.open()
        else:
            self.recovery_dialog.raise_()
            self.recovery_dialog.activateWindow()

    def resolve_failure(self, restart):
        if not self.renderer_failed or self.exit_approved:
            return
        self.restart_requested = bool(restart)
        self.exit_approved = True
        log.warning("app.recovery_exit restart=%s", self.restart_requested)
        QApplication.quit()

    def finish_exit(self, success):
        if self.exit_started is None or self.exit_approved:
            return
        self.exit_guard.stop()
        elapsed = (monotonic() - self.exit_started) * 1000
        log.info("app.exit_flush success=%s elapsed_ms=%d", success, elapsed)
        if success:
            # Qt can send a final QCloseEvent to the visible panel during
            # quit. Ignoring it turns an explicit exit into a tray hide.
            self.exit_approved = True
            QApplication.quit()
        else:
            self.cancel_exit()
            log.warning("workspace.exit_cancelled")
            self.reopen()
            QMessageBox.warning(self, "闪记", "有内容尚未保存，已取消退出。请检查磁盘空间后重试。")

    def closeEvent(self, event):
        self.peek.dismiss()
        if self.exit_approved:
            log.info("window.close reason=%s", "recovery" if self.renderer_failed else "saved_exit")
            event.accept()
            return
        log.info("window.hide source=native picker=%s", self.importing)
        event.ignore()
        self.stop_picker_focus()
        self.closed_to_tray = True
        self.picker_watch.emit(False)
        self.settings_visible.emit(False)
        self.test_requested.emit("")
        self.js("window.sjDesktop?.finishGesture(); document.querySelector('#panelMenu').hidden=true;")
        self.hide()

    def js(self, script):
        if not self.renderer_failed:
            self.page.runJavaScript(script)

    def on_ready(self):
        if self.renderer_failed or self.exit_approved:
            return
        self.ready_guard.stop()
        self.view.watch_paste()
        log.info("web.ready elapsed_ms=%d", (monotonic() - self.started_at) * 1000)
        if not self.smoke:
            QTimer.singleShot(160, lambda: self.setWindowOpacity(1))
        self.loaded.emit()

    @trace_call
    def wake(self):
        self.closed_to_tray = False
        self.dock.tab.hide()
        self.dock.timer.stop()
        if not self.smoke and not self.isVisible():
            # Chromium throttles hidden pages. Resume it before sending the JS command.
            self.resume_opacity = self.windowOpacity()
            self.setWindowOpacity(0)
            self.show()

    @trace_call
    def reopen(self):
        if self.renderer_failed:
            self.show_recovery()
            return
        log.info("window.reopen 展开主面板")
        self.wake()
        if self.importing:
            self.picker_watch.emit(True)
        self.js("sjDesktop.showPanel()")
        self.raise_()
        self.activateWindow()

    def open_data(self):
        if hasattr(self, "storage"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.storage.store.folder)))

    @trace_call
    def import_text(self, text, pt=None, *, focus=True):
        self.picker_capture = current_number("capture")
        self.picker_started = monotonic()
        pt = pt if pt is not None else QCursor.pos()
        self.peek.dismiss()
        self.picker_anchor = QPoint(pt)
        screen = QApplication.screenAt(pt) or self.screen()
        work = picker_area(screen.availableGeometry(), SHADOW, MIN_PICKER)
        self.bridge.pickerArea.emit(work.width(), work.height())
        if self.picker_return is None or not self.isVisible():
            self.picker_return = ("edge" if self.dock.tab.isVisible() else
                                  "panel" if self.isVisible() else "tray")
        kind = text.kind if isinstance(text, Clip) else self._input_kind(text)
        log.info("picker.open mode=%s from=%s append=%s focus=%s scale=%.2f",
                 kind,
                 self.picker_return, self.importing, focus,
                 screen.devicePixelRatio())
        self.wake()
        self.picker_pos = None
        self.stop_picker_focus()
        self.focus_requested = bool(focus and not self.smoke)
        self._deliver(text)
        # A second capture can append without changing the WebChannel bounds.
        if self.importing and self.focus_requested:
            self.focus_timer.start()

    @staticmethod
    def _input_kind(text):
        return "file" if isinstance(text, LocalFile) else "preview" if text else "manual"

    def _deliver(self, value):
        if isinstance(value, LocalFile):
            value = Clip("files", (value,))
        if isinstance(value, Clip):
            if value.kind == "files":
                refs = self.storage.store.references
                packet = {"files": [refs.offer(f) for f in value.value],
                          "shortcut": True, "skipped": value.skipped, "omissions": value.omissions}
                self.js("sjDesktop.importFiles(" + json.dumps(packet) + ")")
                return
            if value.kind in ("image", "error"):
                self.js("sjDesktop.importClipboard(" + json.dumps({
                    "kind": value.kind, "value": value.value, "omissions": value.omissions
                }) + ")")
                return
            value = value.value if value.kind == "text" else ""
        self.js("sjDesktop.importText(" + json.dumps(value) + ")")

    def stop_picker_focus(self):
        self.focus_epoch += 1
        self.focus_requested = False
        self.focus_timer.stop()
        self.focus_probe.stop()

    def selection_skipped(self):
        self.js("if (quickActive) msg('取词时又收到点选，请重新点选遗漏的内容')")

    @trace_call
    def dismiss_picker(self):
        self.stop_picker_focus()
        if self.closed_to_tray or not self.isVisible() or not (self.importing or self.picker_return):
            return False
        self.js("sjDesktop.dismissPicker()")
        return True

    @trace_call
    def focus_import(self):
        if self.focus_requested and self.isVisible() and self.importing and self.exit_started is None:
            self.focus_requested = False
            self.raise_()
            self.activateWindow()
            self.view.setFocus(Qt.ShortcutFocusReason)
            self.focus_probe.start()

    def _picker_has_window(self):
        return (self.isVisible() and self.importing and self.isActiveWindow()
                and not self.closed_to_tray and self.exit_started is None)

    def _check_picker_focus(self):
        if not self._picker_has_window():
            return
        epoch = self.focus_epoch
        self.page.runJavaScript(
            "window.sjDesktop?.checkPickerFocus()",
            0, lambda stale: self._repair_picker_focus(epoch, stale))

    def _repair_picker_focus(self, epoch, stale):
        # On Windows the focus proxy can already own Qt focus while Chromium
        # still treats the document as inactive. Re-focus just this web view.
        if not stale or epoch != self.focus_epoch or not self._picker_has_window():
            return
        log.info("picker.focus_repair")
        self.view.clearFocus()
        self.view.setFocus(Qt.ShortcutFocusReason)

    def picker_context(self):
        # A manual picker may be opened entirely by the page, with no capture.
        return operation("capture", self.picker_capture) if self.picker_capture else nullcontext()

    def pin_panel(self, pinned):
        self.dock.pinned = pinned
        self.dock.timer.stop()
        self.dock.save()
        self.update_topmost()
        log.info("window.pin 固定窗口=%s", pinned)

    def update_topmost(self):
        top = bool(self.dock.mode == "floating" or self.dock.pinned or self.dock.side or self.importing)
        handle = self.windowHandle()
        if handle and bool(handle.flags() & Qt.WindowStaysOnTopHint) != top:
            handle.setFlag(Qt.WindowStaysOnTopHint, top)

    def reset_panel(self):
        self.compact_timer.stop()
        self.dock.size = QSize()
        self.dock.side = ""
        self.dock.pos = home_position(self.screen().availableGeometry(),
                                      default_size(self.dock.mode, self.dock.reading), self.dock.mode)
        self.dock.save()
        self.update_topmost()
        self.layout_region()
        log.info("window.reset 恢复初始大小与位置")

    def hold_frame(self, hold):
        # Repositioning the crop between two gestures must not present the
        # previous Chromium frame at the new offset. A hidden page can suspend
        # animation frames, so never rely on its callback alone.
        if hold:
            self.frame_guard.start()
        else:
            self.frame_guard.stop()
        self.setUpdatesEnabled(not hold)

    def begin_drag(self, edge):
        if self.importing or self.dock.moving or self.region.isEmpty():
            log.debug("window.drag_ignored picker=%s moving=%s empty=%s",
                      self.importing, self.dock.moving, self.region.isEmpty())
            return
        self.peek.dismiss()
        self.drag_started = monotonic()
        with operation("drag") as self.drag_number:
            log.info("window.drag_start edge=%s size=%dx%d scale=%.2f", edge or "move",
                     self.panel_size.width(), self.panel_size.height(), self.devicePixelRatioF())
        self.compact_timer.stop()
        if self.frame_guard.isActive():
            self.hold_frame(False)
        self.dock.timer.stop()
        self.dock.moving = True
        self.drag_edge = edge
        self.drag_side = self.dock.side
        self.drag_rect = QRect(self.actual_pos, self.panel_size)
        if not edge:
            self.dock.side = ""
        self.dock.pos = self.drag_rect.topLeft()
        if edge:
            self.prepare_resize(edge)
        else:
            self.layout_region()

    @trace_call
    def prepare_resize(self, edge):
        # Give the moving edges all the room they can reach in one gesture.
        # Both native widgets then stay still while Chromium paints complete
        # frames, even when the pointer reverses faster than the compositor.
        rect = QRect(self.drag_rect)
        screen = QApplication.screenAt(rect.center()) or self.screen()
        area = screen.availableGeometry().united(rect)
        if "w" in edge:
            rect.setLeft(max(area.left(), rect.right() + 1 - MAX_PANEL.width()))
        elif "e" in edge:
            rect.setRight(min(area.right(), rect.left() + MAX_PANEL.width() - 1))
        if "n" in edge:
            rect.setTop(max(area.top(), rect.bottom() + 1 - MAX_PANEL.height()))
        elif "s" in edge:
            rect.setBottom(min(area.bottom(), rect.top() + MAX_PANEL.height() - 1))
        self.apply_crop(rect, self.region.topLeft() + (rect.topLeft() - self.drag_rect.topLeft()))

    def move_panel(self, dx, dy):
        if self.dock.moving and not self.drag_edge:
            self.dock.pos = self.drag_rect.topLeft() + QPoint(dx, dy)
            self.layout_region()

    def adjust_size(self, size):
        if "w" in self.drag_edge:
            self.dock.pos.setX(self.drag_rect.right() + 1 - size.width())
        if "n" in self.drag_edge:
            self.dock.pos.setY(self.drag_rect.bottom() + 1 - size.height())
        self.panel_size = size

    def end_drag(self, width, height, cancelled=False):
        if not self.dock.moving:
            return
        resizing = bool(self.drag_edge)
        if cancelled:
            self.dock.pos = self.drag_rect.topLeft()
            self.dock.side = self.drag_side
        elif resizing:
            self.adjust_size(QSize(width, height))
            self.region.translate(self.dock.pos - self.drag_rect.topLeft())
            self.region.setSize(self.panel_size)
            self.dock.size = QSize(self.panel_size)
            # Keep a dock only if its edge is still flush. A resize never snaps
            # a free window or shifts the edge opposite the pointer.
            side = self.dock.side
            if side in EDGES:
                rect = QRect(self.dock.pos, self.panel_size)
                area = self.screen().availableGeometry()
                if abs(getattr(rect, side)() - getattr(area, side)()) > 1:
                    self.dock.side = ""
        else:
            rect = QRect(self.dock.pos, self.panel_size)
            screen = QApplication.screenAt(QCursor.pos()) or self.screen()
            area = screen.availableGeometry()
            self.dock.side = nearest(rect, area)
            self.dock.pos = place(rect, area, self.dock.side).topLeft()
        self.drag_edge = ""
        self.dock.moving = False
        self.dock.save()
        self.update_topmost()
        if resizing:
            # The last pointer sample can arrive before the last web frame.
            # Leave room for it to paint before returning to the compact crop.
            self.actual_pos = QPoint(self.dock.pos)
            self.compact_timer.start()
        else:
            self.layout_region()
        with operation("drag", self.drag_number):
            log.info("window.drag status=%s size=%dx%d side=%s elapsed_ms=%d",
                     "cancelled" if cancelled else "ok", self.panel_size.width(), self.panel_size.height(),
                     self.dock.side if self.dock.side in EDGES else "free",
                     (monotonic() - self.drag_started) * 1000)

    def _update_picker_state(self, quick):
        was_quick = self.importing
        previous = self.picker_return
        self.importing = quick
        if quick and not was_quick:
            self.peek.dismiss()
            if self.picker_anchor is None:
                self.picker_anchor = QCursor.pos()
                self.picker_return = "panel"
            self.picker_watch.emit(not self.closed_to_tray)
        if not quick:
            self.picker_pos = None
            self.picker_anchor = None
            self.stop_picker_focus()
            self.picker_return = None
        return was_quick, previous

    def fit(self, panel, quick, busy, passive=False):
        was_quick, previous = self._update_picker_state(quick)
        returning = was_quick and not quick
        ended = not quick and (was_quick or previous is not None)
        self.dock.busy = busy
        if self.drag_edge and not quick and not panel.isEmpty():
            return
        if quick or panel != self.region:
            self.compact_timer.stop()
        self.region = panel
        if panel.isEmpty():
            self.peek.dismiss()
            self.dock.tab.hide()
            self.hide()
            log.info("window.hide 用户收起面板")
            if ended:
                self._finish_picker(passive)
            return
        if not quick:
            self.adjust_size(panel.size())
        if returning:
            self._restore_after_picker(previous, passive)
        self._present_region()
        if returning and not passive:
            self.raise_()
        if quick and (not was_quick or self.picker_started is not None):
            self._report_picker_shown()
        if ended:
            self._finish_picker(passive)

    def _restore_after_picker(self, previous, passive):
        self.dock.timer.stop()
        if not passive or previous not in ("tray", "edge"):
            return
        self.hide()
        if previous == "edge":
            self.dock.tab.show()
            self.dock.tab.raise_()
        else:
            self.closed_to_tray = True

    def _present_region(self):
        self.update_topmost()
        self.layout_region()
        if not (self.smoke or self.closed_to_tray or self.dock.tab.isVisible() or self.isVisible()):
            self.show()
        if hasattr(self, "resume_opacity"):
            self.setWindowOpacity(self.resume_opacity)
            del self.resume_opacity

    def _report_picker_shown(self):
        if self.focus_requested:
            self.focus_timer.start()
        with self.picker_context():
            start = self.picker_started
            elapsed = (monotonic() - start) * 1000 if start is not None else 0
            log.info("picker.shown visible=%s elapsed_ms=%d", self.isVisible(), elapsed)
        self.picker_started = None

    def _finish_picker(self, passive):
        if not self.region.isEmpty():
            with self.picker_context():
                target = "edge" if self.dock.tab.isVisible() else "panel" if self.isVisible() else "tray"
                log.info("%s target=%s", "picker.dismiss" if passive else "picker.restore", target)
        # The receiver may immediately start another capture.
        self.picker_capture = self.picker_started = None
        self.picker_watch.emit(False)

    def layout_region(self):
        if self.region.isEmpty() or self.drag_edge or self.compact_timer.isActive():
            return
        if self.importing and self.picker_anchor is not None:
            screen = QApplication.screenAt(self.picker_anchor) or self.screen()
            safe = picker_area(screen.availableGeometry(), SHADOW, MIN_PICKER)
            self.picker_pos = picker_position(self.picker_anchor, self.region.size(), safe, self.picker_pos)
        pos = self.picker_pos if self.importing else self.dock.pos
        rect = QRect(pos, self.region.size())
        if not self.dock.moving and not self.importing:
            screen = QApplication.screenAt(rect.center()) or QApplication.screenAt(pos) or self.screen()
            rect = place(rect, screen.availableGeometry(), self.dock.side)
        self.actual_pos = rect.topLeft()
        self.apply_crop(rect, self.region.topLeft())

    def apply_crop(self, rect, origin):
        # Keep the web viewport at the same screen origin when changing crops.
        dest = rect.marginsAdded(SHADOW)
        if self.geometry().size() != dest.size():
            log.debug("window.fit width=%d height=%d", dest.width(), dest.height())
        if self.geometry() != dest:
            self.setGeometry(dest)
        offset = QPoint(SHADOW.left(), SHADOW.top()) - origin
        if self.view.pos() != offset:
            self.view.move(offset)
