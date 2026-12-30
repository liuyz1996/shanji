"""Real Qt crop and WebEngine button hit tests. No system mouse or hooks."""

import ctypes
from ctypes import wintypes
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest

from qa.surface import SurfaceHarness, Watch, app
from shanji.app import Controller
from shanji.desktop.web import SHADOW
from shanji.services.capture import CaptureService
from shanji.windows.hook import HotClick


class PickerEdge(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.js("""
          projects.splice(0,6,'青禾电器 / 智能照明','宏达科技 / 商务','恒大电子 / 门锁主板',
            '安澜电器 / 商照 / 电源板 / 认证','帆辰 / 车载 / 电源 / TYPE-C / 样机 / EMC',
            '星野 / 家电 / 风机 / V2 / 安规');
          selectP(4);usedIds=[3,4,5];syncKeys();
        """)
        self.assertTrue(self.flush())
        self.area = self.window.screen().availableGeometry()
        self.home = self.window.geometry()
        self.addCleanup(self.js, "if(quickActive) click('#drop .cancel')")

    def click_in_window(self, relative):
        w = self.window
        target = w.view.focusProxy()
        pt = w.mapToGlobal(relative)
        self.assertTrue(self.area.contains(pt))
        for kind, held in (
            (QEvent.MouseButtonPress, Qt.LeftButton),
            (QEvent.MouseButtonRelease, Qt.NoButton),
        ):
            event = QMouseEvent(
                kind,
                QPointF(target.mapFromGlobal(pt)),
                QPointF(pt),
                Qt.LeftButton,
                held,
                Qt.NoModifier,
            )
            app.sendEvent(target, event)
            QTest.qWait(45)
        QTest.qWait(220)

    def click_button(self, selector):
        x, y = self.js(
            """
            const r=el('#drop %s').getBoundingClientRect();
            return [Math.round(r.x+r.width/2),Math.round(r.y+r.height/2)];
        """
            % selector
        )
        self.click_in_window(self.window.view.mapTo(self.window, QPoint(x, y)))

    def open_at(self, pt):
        self.window.import_text("37-1 安规认证清单", pt, focus=False)
        QTest.qWait(360)
        self.assertTrue(self.window.importing)
        self.assertTrue(self.js("return !!el('#drop [data-cmd=all]')"))

    def test_full_window_inside_work_area_at_edges_and_center(self):
        a = self.area
        for point in [
            a.center(),
            a.topLeft(),
            a.bottomLeft(),
            a.bottomRight(),
            a.topRight(),
        ]:
            with self.subTest(point=point):
                self.open_at(point)
                try:
                    self.assertTrue(
                        a.contains(self.window.geometry()), self.window.geometry()
                    )
                    self.click_button("[data-cmd=all]")
                    self.assertTrue(
                        self.js("return quickActive && !!el('#drop [data-cmd=next]')")
                    )
                    self.assertTrue(a.contains(self.window.geometry()))
                finally:
                    self.js("if(quickActive) click('#drop .cancel')")
                    QTest.qWait(150)
                self.assertEqual(self.home, self.window.geometry())

    def test_reported_hit_after_screen_crop_and_page_changes(self):
        a, w = self.area, self.window
        for i in range(3):
            self.open_at(QPoint(a.center().x() - 70 + i * 112, a.bottom() - 60))
            start = w.geometry()
            visible = start.intersected(a)
            # Simulate the reported screenshot point mapped to the native window.
            # On smaller displays use the actual button center instead.
            if start.width() == 550 and start.height() == 512:
                self.click_in_window(
                    QPoint(111, round(469 * start.height() / visible.height()))
                )
            else:
                self.click_button("[data-cmd=all]")
            self.assertTrue(
                self.js("return quickActive && !!el('#drop [data-cmd=next]')")
            )
            self.assertEqual(start.topLeft(), w.geometry().topLeft())
            self.click_button("[data-cmd=next]")
            self.assertTrue(self.js("return !el('#drop [data-cmd=prev]').disabled"))
            self.click_button("[data-cmd=back]")
            self.assertEqual(start, w.geometry())
            self.assertTrue(
                self.js("return quickActive && selected.t==='37-1 安规认证清单'")
            )
            self.click_in_window(QPoint(SHADOW.left() + 3, w.height() // 2))
            self.assertFalse(w.importing)
            self.assertEqual(self.home, w.geometry())
            self.assertFalse(self.js("return items.length"))

    def test_shrinking_after_direct_button_click_does_not_jump(self):
        w = self.window
        self.open_at(self.area.bottomRight())
        start = w.geometry().topLeft()
        if w.size().toTuple() == (550, 512):
            self.click_in_window(QPoint(111, 469))
        else:
            self.click_button("[data-cmd=all]")
        self.assertTrue(self.js("return quickActive && !!el('#drop [data-cmd=next]')"))
        self.assertEqual(start, w.geometry().topLeft())
        watch = Watch()
        w.installEventFilter(watch)
        try:
            self.click_button("[data-cmd=next]")
            self.assertFalse(watch.changes)
        finally:
            w.removeEventFilter(watch)
            self.js("if(quickActive) click('#drop .cancel')")

    def test_appending_from_another_trigger_uses_the_new_location(self):
        w = self.window
        center = self.area.center()
        self.open_at(center - QPoint(150, 45))
        first = w.geometry().topLeft()
        other = center + QPoint(150, 45)
        w.import_text("第二次模拟点选", other, focus=False)
        QTest.qWait(350)
        self.assertEqual(w.picker_anchor, other)
        self.assertNotEqual(w.geometry().topLeft(), first)
        self.assertTrue(self.area.contains(w.geometry()))
        self.assertEqual(
            self.js("return queued.map(v=>v.t)"),
            ["37-1 安规认证清单", "第二次模拟点选"],
        )
        self.js("click('#drop .cancel')")
        QTest.qWait(180)
        self.assertEqual(self.home, w.geometry())

    def test_synthetic_right_click_preserves_trigger_after_pointer_moves(self):
        w = self.window
        screen = w.screen()
        origin = screen.geometry().topLeft()
        scale = screen.devicePixelRatio()
        hook = HotClick()
        with (
            patch.object(hook, "start", side_effect=AssertionError),
            patch(
                "shanji.windows.hook.key",
                side_effect=lambda k: 0x8000 if k == 18 else 0,
            ),
            patch("shanji.windows.hook.external", return_value=True),
            patch("shanji.app.QCursor.pos", return_value=self.area.center()),
        ):
            controller = Controller(
                w, hook, CaptureService(lambda x, y: "试件"), self.store.folder
            )
            anchors = []
            for pt in [
                self.area.center() - QPoint(100, 50),
                self.area.center() + QPoint(100, 50),
            ]:
                raw = origin + (pt - origin) * scale
                point = wintypes.POINT(raw.x(), raw.y())
                self.assertEqual(hook.mouse(0, 0x204, ctypes.addressof(point)), 1)
                self.assertEqual(hook.mouse(0, 0x205, ctypes.addressof(point)), 1)
                for _ in range(135):
                    QTest.qWait(18)
                    if w.importing:
                        break
                self.assertTrue(w.importing)
                QTest.qWait(230)
                self.assertLessEqual((pt - w.picker_anchor).manhattanLength(), 2)
                self.assertTrue(self.area.contains(w.geometry()))
                anchors.append(w.geometry().topLeft())
                self.js("click('#drop .cancel')")
                QTest.qWait(140)
                self.assertEqual(w.geometry(), self.home)
            self.assertNotEqual(*anchors)
            self.assertFalse(controller.started)
