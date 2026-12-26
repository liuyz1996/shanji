"""Route synthetic low-level mouse messages to an isolated, transparent picker."""
import ctypes
import os
import threading
from ctypes import wintypes
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.surface import SurfaceHarness
from shanji.app import Controller
from shanji.services.capture import CaptureService
from shanji.windows.hook import HotClick


LEFT, RIGHT, MOVE = 0x201, 0x204, 0x200
CHAIN_RESULT = 72


class PickerDismiss(SurfaceHarness):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch("shanji.windows.hook.install", side_effect=AssertionError))
        cls.enterClassContext(patch.object(HotClick, "start", side_effect=AssertionError))
        cls.cursor = cls.enterClassContext(patch("shanji.app.QCursor.pos", return_value=QPoint(80, 90)))
        cls.enterClassContext(patch("shanji.desktop.window.Desktop.focus_import", new=lambda self: None))
        super().setUpClass()
        # Construct after loaded so no regular app or tray startup can run.
        cls.hook = HotClick()
        cls.controller = Controller(cls.window, cls.hook, CaptureService(lambda x, y: "模拟选区"),
                                    cls.store.folder)

    def setUp(self):
        self.enterContext(patch.object(self.window, "smoke", False))
        self.keys = self.enterContext(patch("shanji.windows.hook.key", return_value=0))
        self.enterContext(patch("shanji.windows.hook.at", return_value=123))
        self.owner = self.enterContext(patch("shanji.windows.hook.owner"))
        self.chain = self.enterContext(patch("shanji.windows.hook.chain", return_value=CHAIN_RESULT))
        self.window.wake()
        super().setUp()
        self.assertTrue(self.flush())
        self.assertTrue(self.window.isVisible())

    def wait_for(self, predicate, message):
        for _ in range(100):
            QTest.qWait(15)
            if predicate():
                return
        self.fail(message)

    def mouse(self, message, *, alt=False, inside=False, pos=None, consumed=False):
        def get_owner(hwnd, pid):
            pid._obj.value = os.getpid() if inside else os.getpid() + 1
        self.owner.side_effect = get_owner
        self.keys.side_effect = lambda k: 0x8000 if alt and k == 18 else 0
        if pos is None:
            pos = self.window.geometry().center() if inside else QPoint(80, 90)
        self.cursor.return_value = pos
        point = wintypes.POINT(pos.x(), pos.y())
        address = ctypes.addressof(point)
        self.chain.reset_mock()
        result = self.hook.mouse(0, message, address)
        if consumed:
            self.assertEqual(result, 1)
            self.chain.assert_not_called()
        else:
            self.chain.assert_called_once_with(None, 0, message, address)
            self.assertEqual(result, CHAIN_RESULT)

    def open_picker(self):
        self.mouse(RIGHT, alt=True, consumed=True)
        self.mouse(RIGHT + 1, consumed=True)
        self.wait_for(lambda: self.window.importing and self.window.isVisible(), "picker did not open")
        QTest.qWait(130)
        self.assertEqual(self.js("return [quickActive,!drop.hidden,selected?.t]"),
                         [True, True, "模拟选区"])

    def dismiss(self, button, visible):
        self.mouse(button)
        self.mouse(button + 1)
        self.wait_for(lambda: not self.window.importing and self.window.isVisible() == visible,
                      "outside click did not restore the previous visibility")
        self.assertEqual(self.js("return [quickActive,drop.hidden,items.length,history.length]"),
                         [False, True, 0, 0])
        self.assertTrue(self.flush())
        self.assertEqual(self.store.data["items"], [])
        self.assertEqual(self.store.data["history"], [])

    def test_modified_left_click_does_not_intercept_or_import(self):
        with patch.object(self.controller.capture, "request") as request:
            self.mouse(LEFT, alt=True)
            self.mouse(LEFT + 1, alt=True)
            QTest.qWait(100)
            request.assert_not_called()
        self.assertFalse(self.window.importing)

    def test_outside_click_restores_hidden_panel_and_can_reopen(self):
        self.js("click('#hide')")
        self.wait_for(lambda: not self.window.isVisible(), "main panel did not hide")
        self.open_picker()
        self.dismiss(LEFT, False)
        self.open_picker()
        self.js("""
          click('#drop .sj-purpose [data-purpose="1"]');
          click('#drop [data-to="1"][data-mode="0"]');
        """)
        self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["p"], 1)
        self.assertTrue(self.store.data["items"][0]["todo"])

    def test_right_shortcut_then_plain_right_click_restores_visible_panel(self):
        home = self.window.geometry()
        self.open_picker()
        with patch.object(self.window, "raise_") as raised, \
             patch.object(self.window, "activateWindow") as activated:
            self.dismiss(RIGHT, True)
            raised.assert_not_called()
            activated.assert_not_called()
        self.assertEqual(self.window.geometry(), home)

    def test_outside_click_restores_collapsed_edge(self):
        tab = self.window.dock.tab
        tab.setWindowOpacity(0)
        tab.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.addCleanup(tab.hide)
        with patch.object(self.window.dock, "side", "left"):
            self.window.hide()
            tab.show()
            self.assertTrue(tab.isVisible())
            self.open_picker()
            self.assertFalse(tab.isVisible())
            self.dismiss(LEFT, False)
            self.assertTrue(tab.isVisible())
            self.assertFalse(self.window.closed_to_tray)
            self.assertEqual(self.window.dock.side, "left")

    def test_outside_click_abandons_new_project_and_restores_task_draft(self):
        self.js("""
          go(1); click('#list [data-new="0"]');
          input('#titleTask','未提交的待办'); input('#ed','明天 14:00');
        """)
        self.open_picker()
        self.js("""
          click('#drop [data-cmd="new"]');
          click('#projectName'); input('#projectName','未创建的项目');
        """)
        self.assertEqual(self.js("return [quickActive,!popup.hidden,el('#projectName').value]"),
                         [True, True, "未创建的项目"])
        self.dismiss(LEFT, True)
        self.assertEqual(self.js("return [!popup.hidden,el('#titleTask').value,el('#ed').value,projects.length]"),
                         [True, "未提交的待办", "明天 14:00", 50])
        self.js("click('#saveT')")
        self.wait_items(1)
        self.assertEqual(self.store.data["items"][0]["t"], "未提交的待办")

    def test_blank_click_cancels_pending_second_selection(self):
        self.open_picker()
        started, release = threading.Event(), threading.Event()

        def read(x, y):
            started.set()
            release.wait(2)
            return "追加文字"

        with patch.object(self.controller.capture, "reader", read):
            self.mouse(RIGHT, alt=True, consumed=True)
            self.mouse(RIGHT + 1, consumed=True)
            try:
                self.wait_for(started.is_set, "second capture did not start")
                self.assertEqual(self.blank_margin(click=True)[2], "shelf")
                self.wait_for(lambda: not self.window.importing, "blank click did not dismiss")
            finally:
                release.set()
            QTest.qWait(550)
        self.assertEqual(self.js("return [quickActive,drop.hidden,items.length]"), [False, True, 0])

    def test_immediate_new_shortcut_survives_previous_close_reply(self):
        self.js("click('#hide')")
        self.wait_for(lambda: not self.window.isVisible(), "main panel did not hide")
        self.open_picker()
        # Hold only the browser's response so that both callback orderings are
        # deterministic even on a fast system.
        original_js = self.window.js
        for early in (False, True):
            with self.subTest(early=early):
                with patch.object(self.window, "js") as scripts, \
                     patch.object(self.controller.capture, "request") as request:
                    self.mouse(LEFT)
                    self.mouse(LEFT + 1)
                    self.mouse(RIGHT, alt=True, consumed=True)
                    self.mouse(RIGHT + 1, consumed=True)
                    self.wait_for(lambda: request.called, "second shortcut was lost")
                    service = self.controller.capture
                    service.active = (42, QPoint(120, 130), 0)
                    if early:
                        service.finish(42, "新一轮", "ok")
                    scripts.assert_called_once_with("sjDesktop.dismissPicker()")
                original_js("sjDesktop.dismissPicker()")
                if not early:
                    self.wait_for(lambda: not self.window.importing, "close never finished")
                    service.finish(42, "新一轮", "ok")
                self.wait_for(lambda: self.window.importing and self.window.isVisible()
                              and self.js("return selected?.t") == "新一轮", "new picker was cancelled")
                self.assertEqual(self.js("return [items.length,history.length]"), [0, 0])
        self.dismiss(LEFT, False)

    def test_outside_press_while_capture_pending_does_not_take_focus(self):
        with patch.object(self.controller.capture, "request") as request, \
             patch.object(self.window, "focus_import") as focus:
            self.mouse(RIGHT, alt=True, consumed=True)
            self.mouse(RIGHT + 1, consumed=True)
            self.wait_for(lambda: request.called, "shortcut not delivered")
            self.mouse(LEFT)
            QTest.qWait(40)
            self.controller.capture.ready.emit("已开始拖动", QPoint(80, 90))
            self.wait_for(lambda: self.window.importing, "picker did not open")
            QTest.qWait(150)
            self.mouse(MOVE, inside=True)
            self.mouse(LEFT + 1, inside=True)
            focus.assert_not_called()
            self.assertTrue(self.window.importing)
        self.dismiss(LEFT, True)

    def test_rapid_shortcuts_keep_active_selection_and_report_skipped_click(self):
        self.open_picker()
        started, release = threading.Event(), threading.Event()

        def read(x, y):
            started.set()
            release.wait(2)
            return "仍在取词的内容"

        with patch.object(self.controller.capture, "reader", read), \
             self.assertLogs("shanji.services.capture", "WARNING") as messages:
            self.mouse(RIGHT, alt=True, consumed=True)
            self.mouse(RIGHT + 1, consumed=True)
            try:
                self.wait_for(started.is_set, "selection not requested")
                self.mouse(RIGHT, alt=True, consumed=True)
                self.mouse(RIGHT + 1, consumed=True)
                self.wait_for(lambda: self.controller.capture.overlap, "overlap not detected")
            finally:
                release.set()
            self.wait_for(lambda: self.js("return !el('#toast').hidden"), "missing busy notice")
        self.assertIn("capture.skipped", messages.output[0])
        self.assertEqual(self.js("""return [quickActive,queued.map(row => row.t),
            el('#toast').textContent.includes('重新点选')]"""),
            [True, ["模拟选区", "仍在取词的内容"], True])
        self.dismiss(LEFT, True)

    def blank_margin(self, *, click=False):
        """Hit the real left margin between the picker and its native crop."""
        return self.js("""
          const frame=shelf.getBoundingClientRect(),inner=drop.getBoundingClientRect();
          const x=Math.round((frame.left+inner.left)/2),y=Math.round(inner.top+inner.height/2);
          if(!(x>frame.left && x<inner.left))throw Error('Missing picker margin');
          const target=document.elementFromPoint(x,y);
          if(target!==shelf)throw Error('Picker margin is covered');
          if(%s)target.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:x,clientY:y}));
          return [x,y,target.id];
        """ % ("true" if click else "false"))

    def test_picker_search_keeps_open_but_blank_padding_dismisses(self):
        self.open_picker()
        self.assertTrue(self.js("""
          click('#drop .fsearch input');
          input('#drop .fsearch input','客户');
          return quickActive && !drop.hidden;
        """))
        # Hit test the actual picker padding, avoiding buttons and input fields.
        self.assertEqual(self.blank_margin(click=True)[2], "shelf")
        self.wait_for(lambda: not self.window.importing, "blank padding did not close picker")
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.js("return [drop.hidden,items.length,history.length]"), [True,0,0])

    def test_qt_click_blank_returns_to_tray(self):
        self.js("click('#hide')")
        self.wait_for(lambda: not self.window.isVisible(), "main panel did not hide")
        self.open_picker()
        view = self.window.view
        target = view.focusProxy()

        def click_at(x, y):
            # Exercise the actual native crop and Chromium hit test without
            # moving the system cursor or sending input to other windows.
            screen = view.mapToGlobal(QPoint(x, y))
            for kind, held in ((QEvent.MouseButtonPress, Qt.LeftButton),
                               (QEvent.MouseButtonRelease, Qt.NoButton)):
                event = QMouseEvent(kind, QPointF(target.mapFromGlobal(screen)), QPointF(screen),
                                    Qt.LeftButton, held, Qt.NoModifier)
                QApplication.sendEvent(target, event)
                QTest.qWait(50)

        click_at(*self.js("""
          const r = el('#drop .fsearch input').getBoundingClientRect();
          return [Math.round(r.left + 12), Math.round(r.top + r.height / 2)];
        """))
        self.assertTrue(self.js("return quickActive && document.activeElement===el('#drop .fsearch input')"))
        x, y, hit = self.blank_margin()
        self.assertEqual(hit, "shelf")
        self.assertTrue(self.window.rect().contains(self.window.mapFromGlobal(view.mapToGlobal(QPoint(x, y)))))
        click_at(x, y)
        self.wait_for(lambda: not self.window.importing and not self.window.isVisible(),
                      "Qt blank click did not restore tray state")
        self.assertEqual(self.js("return [quickActive,drop.hidden,items.length,history.length]"),
                         [False, True, 0, 0])

    def test_outside_click_during_capture_discards_late_reply(self):
        started = threading.Event()
        resume = threading.Event()

        def read(x, y):
            started.set()
            resume.wait(2)
            return "迟到的模拟结果"

        with patch.object(self.controller.capture, "reader", read):
            self.mouse(RIGHT, alt=True, consumed=True)
            self.mouse(RIGHT + 1, consumed=True)
            try:
                self.wait_for(started.is_set, "capture did not start")
                self.mouse(LEFT)
                self.mouse(LEFT + 1)
                QTest.qWait(50)
            finally:
                resume.set()
            QTest.qWait(550)
        self.assertTrue(self.window.isVisible())
        self.assertFalse(self.window.importing)
        self.assertEqual(self.js("return [quickActive,drop.hidden,items.length]"), [False,True,0])

    def test_inside_click_and_external_drag_do_not_dismiss(self):
        self.open_picker()
        self.mouse(LEFT, inside=True)
        self.mouse(LEFT + 1, inside=True)
        self.js("input('#drop .fsearch input','客户')")
        self.mouse(LEFT)
        self.mouse(MOVE, pos=QPoint(140, 145))
        self.mouse(MOVE, inside=True)
        QTest.qWait(150)
        self.mouse(LEFT + 1, inside=True)
        QTest.qWait(150)
        self.assertEqual(self.js("return [quickActive,el('#drop .fsearch input').value]"),
                         [True, "客户"])
        self.mouse(LEFT)
        self.mouse(MOVE, pos=QPoint(160, 150))
        self.mouse(MOVE, pos=QPoint(80, 90))
        self.mouse(LEFT + 1)
        QTest.qWait(150)
        self.assertTrue(self.window.importing)
        self.dismiss(LEFT, True)

    def test_drag_into_picker_keeps_selection_until_explicit_choice(self):
        self.open_picker()
        self.mouse(LEFT)
        self.mouse(MOVE, pos=QPoint(140, 150))
        self.mouse(MOVE, inside=True)
        QTest.qWait(120)
        self.mouse(LEFT + 1, inside=True)
        self.js("""
          const transfer = new DataTransfer();
          transfer.items.add(new File(['example'], '模拟附件.txt'));
          el('#drop .lead').dispatchEvent(new DragEvent('drop',
            {dataTransfer:transfer, bubbles:true, cancelable:true}));
        """)
        QTest.qWait(150)
        self.assertEqual(self.js("return [quickActive,selected?.t,selected?.captureNote,items.length]"),
                         [True, "模拟附件.txt", "模拟选区", 0])
        self.js("""click('#drop [data-to="0"][data-mode="0"]')""")
        self.wait_items(1)
        item, = self.store.data["items"]
        self.assertEqual(item["captureNote"], "模拟选区")
        self.assertEqual(self.store.resolve(item["attachment"]).read_bytes(), b"example")
