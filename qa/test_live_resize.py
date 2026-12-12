"""Check actual WebEngine content and native geometry during one continuous resize."""
from itertools import groupby

from PySide6.QtCore import QEvent, QPoint, QRect
from PySide6.QtTest import QTest

from qa import test_resize
from qa.surface import SurfaceHarness, Watch
from shanji.desktop.web import SHADOW


class LiveResize(SurfaceHarness):
    handle = test_resize.Resize.handle
    send = test_resize.Resize.send
    assert_rect = test_resize.Resize.assert_rect

    def visible_panel(self):
        panel, footer = self.js("""
          const bounds = node => {
            const r=node.getBoundingClientRect();
            return [r.x,r.y,r.width,r.height].map(Math.round);
          };
          return [bounds(shelf),bounds(el('#quick'))];
        """)
        view = self.window.view
        local = QRect(*panel)
        input_rect = QRect(*footer)
        self.assertTrue(input_rect.isValid() and local.contains(input_rect), (panel, footer))
        self.assertTrue(view.rect().contains(local.marginsAdded(SHADOW)))
        screen = local.translated(view.mapToGlobal(QPoint()))
        frame = self.window.geometry().adjusted(-1, -1, 1, 1)
        self.assertTrue(frame.contains(screen.marginsAdded(SHADOW)), (frame, screen))
        return screen, (local.right() - input_rect.right(), local.bottom() - input_rect.bottom())

    def assert_native_changes(self, traces, limit):
        # One setGeometry may deliver both Move and Resize for the same rect.
        for widget, trace in traces.items():
            changes = [rect for rect, _ in groupby(trace.changes)]
            self.assertLessEqual(len(changes), limit, (type(widget).__name__, changes))

    def test_continuous_southwest_resize_keeps_native_surfaces_still(self):
        self.window.dock.pinned = True
        self.js("""
          for (let i=0;i<12;i++) add(asText('模拟记录 '+i+' 桌面浮窗换行内容'.repeat(8)),0,true);
          render();
        """)
        QTest.qWait(120)
        start, inset = self.visible_panel()
        cursor = self.handle("sw")
        traces = {}
        for widget in (self.window, self.window.view):
            trace = traces[widget] = Watch()
            widget.installEventFilter(trace)
            self.addCleanup(widget.removeEventFilter, trace)
        self.send(QEvent.MouseButtonPress, cursor)
        position = cursor
        try:
            for peak in (8, 1, 10, 2, 9, 3):
                end = cursor + QPoint(-16 * peak, 8 * peak)
                previous = position
                for step in range(1, 9):
                    position = previous + (end - previous) * step / 8
                    self.send(QEvent.MouseMove, position, wait=7)
                QTest.qWait(75)
                panel, margins = self.visible_panel()
                expected = start.adjusted(-16 * peak, 0, 0, 8 * peak)
                self.assert_rect(panel, expected)
                self.assertEqual(margins, inset)
                self.assertTrue(self.window.updatesEnabled())
            self.assert_native_changes(traces, 1)
        finally:
            self.send(QEvent.MouseButtonRelease, position)
        compact = expected.marginsAdded(SHADOW)
        for _ in range(40):
            if self.window.updatesEnabled() and self.window.geometry() == compact:
                break
            QTest.qWait(15)
        self.assertTrue(self.window.updatesEnabled())
        self.assertFalse(self.window.dock.moving)
        self.assert_rect(self.window.geometry(), compact)
        self.assert_rect(self.visible_panel()[0], expected)
        self.assert_native_changes(traces, 2)
        cursor = self.handle("sw")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor + QPoint(48, -24))
        self.send(QEvent.MouseButtonRelease, cursor + QPoint(48, -24))
        QTest.qWait(220)
        self.assert_rect(self.visible_panel()[0], start)
        self.assert_rect(self.window.geometry(), start.marginsAdded(SHADOW))
