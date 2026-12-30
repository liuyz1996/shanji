"""Move a local test pointer across the actual WebEngine resize handles."""
from unittest.mock import patch

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from qa.surface import SurfaceHarness, Watch


class Resize(SurfaceHarness):
    def setUp(self):
        super().setUp()
        self.window.reset_panel()
        self.window.dock.pinned = True
        QTest.qWait(80)

    def panel_rect(self):
        x, y, width, height = self.js("""
          const r=shelf.getBoundingClientRect();
          return [r.x,r.y,r.width,r.height].map(Math.round);
        """)
        pos = self.window.view.mapToGlobal(QPoint(x, y))
        return QRect(pos.x(), pos.y(), width, height)

    def handle(self, edge):
        x, y, hit = self.js("""
          const grip=el('[data-edge="%s"]'), r=grip.getBoundingClientRect();
          const x=Math.floor(r.x+r.width/2), y=Math.floor(r.y+r.height/2);
          return [x,y,document.elementFromPoint(x,y)===grip];
        """ % edge)
        self.assertTrue(hit, edge)
        return self.window.view.mapToGlobal(QPoint(x, y))

    def send(self, kind, position, wait=75):
        # sendEvent targets only this isolated window. In particular it does not
        # move the desktop cursor. Chromium processes its normal pointer capture.
        target = self.window.view.focusProxy()
        button = Qt.NoButton if kind == QEvent.MouseMove else Qt.LeftButton
        buttons = Qt.NoButton if kind == QEvent.MouseButtonRelease else Qt.LeftButton
        event = QMouseEvent(kind, QPointF(target.mapFromGlobal(position)), QPointF(position),
                            button, buttons, Qt.NoModifier)
        QApplication.sendEvent(target, event)
        if wait:
            QTest.qWait(wait)

    def assert_rect(self, rect, expected):
        for name in ("left", "top", "right", "bottom"):
            self.assertLessEqual(abs(getattr(rect, name)() - getattr(expected, name)()), 1,
                                 (name, rect.getRect(), expected.getRect()))

    def drag(self, edge, distances):
        start = self.panel_rect()
        frame = QRect(self.window.geometry())
        viewport_origin = self.window.view.mapToGlobal(QPoint())
        cursor = self.handle(edge)
        position = cursor
        trace = Watch()
        self.window.installEventFilter(trace)
        self.send(QEvent.MouseButtonPress, cursor)
        try:
            for index, distance in enumerate(distances):
                trace.changes.clear()
                left = -distance if "w" in edge else 0
                right = distance if "e" in edge else 0
                top = -distance if "n" in edge else 0
                bottom = distance if "s" in edge else 0
                position = cursor + QPoint(left + right, top + bottom)
                self.send(QEvent.MouseMove, position)
                self.assert_rect(self.panel_rect(), start.adjusted(left, top, right, bottom))
                expected = frame.adjusted(left, top, right, bottom)
                # During the drag the transparent native surface must contain
                # the current panel, without being moved on each web frame.
                self.assertTrue(self.window.geometry().adjusted(-1,-1,1,1).contains(expected))
                self.assertEqual(self.window.view.mapToGlobal(QPoint()), viewport_origin)
                if index:
                    self.assertEqual(trace.changes, [])
            before = self.panel_rect()
        finally:
            self.send(QEvent.MouseButtonRelease, position)
            self.window.removeEventFilter(trace)
        QTest.qWait(150)
        self.assert_rect(self.panel_rect(), before)
        self.assert_rect(self.window.geometry(), expected)

    def test_edges_and_corners_follow_pointer(self):
        for edge in ("e", "w", "s", "n", "se", "nw", "sw", "ne"):
            with self.subTest(edge=edge):
                self.drag(edge, (8, 16, 26, 12, 0))

    def test_resizing_near_edge_does_not_move_opposite_edge_on_release(self):
        area = self.window.screen().availableGeometry()
        rect = self.panel_rect()
        self.window.dock.pos.setX(area.right() - rect.width() + 1 - 34)
        self.window.layout_region()
        self.drag("e", (8, 16, 24))
        self.assertEqual(self.window.dock.side, "")

    def test_docked_window_keeps_contact_until_its_docked_edge_moves(self):
        self.window.dock.side = "left"
        self.window.dock.pos.setX(self.window.screen().availableGeometry().left())
        self.window.layout_region()
        self.drag("e", (8, 24))
        self.assertEqual(self.window.dock.side, "left")
        self.drag("w", (-8, -16))
        self.assertEqual(self.window.dock.side, "")

    def test_drag_does_not_reapply_full_window_masks(self):
        full_sizes = []
        set_mask = self.window.setMask

        def record(region):
            if region.rectCount() == 1 and region.boundingRect() == self.window.rect():
                full_sizes.append(self.window.size())
            set_mask(region)

        with patch.object(self.window, "setMask", side_effect=record):
            self.drag("se", (6, 12, 18, 24, 30, 36))
        self.assertLessEqual(len(full_sizes), 1, full_sizes)

    def test_drag_past_work_area_limits_only_active_edges(self):
        area = self.window.screen().availableGeometry()
        gap = 24
        for edge in ("nw", "se"):
            with self.subTest(edge=edge):
                rect = self.panel_rect()
                if edge == "nw":
                    pos = area.topLeft() + QPoint(gap, gap)
                    sign = -1
                else:
                    pos = QPoint(area.right() + 1 - rect.width() - gap,
                                 area.bottom() + 1 - rect.height() - gap)
                    sign = 1
                self.window.dock.pos = pos
                self.window.layout_region()
                start = self.panel_rect()
                cursor = self.handle(edge)
                self.send(QEvent.MouseButtonPress, cursor)
                try:
                    for distance in (12, 48, 60):
                        position = cursor + sign * QPoint(distance, distance)
                        self.send(QEvent.MouseMove, position)
                        step = min(gap, distance)
                        expected = (start.adjusted(-step, -step, 0, 0) if edge == "nw"
                                    else start.adjusted(0, 0, step, step))
                        self.assert_rect(self.panel_rect(), expected)
                finally:
                    self.send(QEvent.MouseButtonRelease, position)
                QTest.qWait(120)
                self.assert_rect(self.panel_rect(), expected)
                self.assertEqual(self.window.dock.side, "")

    def test_quick_release_uses_last_pointer_position(self):
        start = self.panel_rect()
        frame = QRect(self.window.geometry())
        cursor = self.handle("nw")
        self.send(QEvent.MouseButtonPress, cursor)
        for distance in (6, 12, 18):
            self.send(QEvent.MouseMove, cursor - QPoint(distance, distance), wait=0)
        self.send(QEvent.MouseButtonRelease, cursor - QPoint(24, 24))
        QTest.qWait(200)
        self.assert_rect(self.panel_rect(), start.adjusted(-24, -24, 0, 0))
        self.assert_rect(self.window.geometry(), frame.adjusted(-24, -24, 0, 0))
        self.assertFalse(self.window.dock.moving)

    def test_escape_cancels_resize_and_releases_pointer(self):
        start = self.panel_rect()
        cursor = self.handle("nw")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor - QPoint(36, 36))
        try:
            self.assertTrue(self.window.dock.moving)
            self.js("""
              document.body.dispatchEvent(new KeyboardEvent('keydown',
                {key:'Escape',bubbles:true,cancelable:true}));
            """)
            QTest.qWait(120)
            self.assertFalse(self.window.dock.moving)
            self.assertTrue(self.window.isVisible())
            self.assertTrue(self.js("return isOpen() && !shelf.classList.contains('resizing')"))
            self.assert_rect(self.panel_rect(), start)
        finally:
            self.send(QEvent.MouseButtonRelease, cursor - QPoint(36, 36))
        self.drag("se", (8, 16))

    def test_shortcut_interrupts_resize_and_returns_to_same_bounds(self):
        cursor = self.handle("nw")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor - QPoint(32, 32))
        before = self.panel_rect()
        try:
            self.window.import_text("模拟快捷内容", QPoint(120, 140))
            QTest.qWait(150)
            self.assertTrue(self.window.importing)
            self.assertFalse(self.window.dock.moving)
            self.js("click('#drop .cancel')")
            QTest.qWait(120)
            self.assert_rect(self.panel_rect(), before)
            self.assertFalse(self.window.importing)
        finally:
            self.send(QEvent.MouseButtonRelease, cursor)
        self.assert_rect(self.panel_rect(), before)

    def test_shortcut_after_switching_edges_preserves_next_resize(self):
        area = self.window.screen().availableGeometry()
        self.window.dock.pos.setX(area.right() - self.panel_rect().width() - 24)
        self.window.layout_region()
        self.drag("w", (300,))
        cursor = self.handle("e")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor - QPoint(300, 0))
        before = self.panel_rect()
        try:
            self.window.import_text("测试中断", area.center())
            QTest.qWait(140)
            self.js("click('#drop .cancel')")
            QTest.qWait(140)
        finally:
            self.send(QEvent.MouseButtonRelease, cursor)
        self.assert_rect(self.panel_rect(), before)
        self.drag("w", (120, 240, 300))

    def test_minimize_with_notice_hides_whole_window(self):
        self.js("msg('模拟提示'); click('#hide')")
        QTest.qWait(150)
        self.assertFalse(self.window.isVisible())
        self.assertTrue(self.window.dock.tab.isVisible())
        self.assertFalse(self.window.region.isEmpty())
        with patch.object(self.window, "smoke", False), patch.object(self.window, "raise_"), \
             patch.object(self.window, "activateWindow"):
            self.window.reopen()
            QTest.qWait(150)
            self.assertFalse(self.window.region.isEmpty())
            self.assertTrue(self.window.isVisible())
            self.assertFalse(hasattr(self.window, "resume_opacity"))

    def test_native_close_stays_hidden_and_tray_reopen_keeps_draft(self):
        with patch.object(self.window, "smoke", False), patch.object(self.window, "raise_"), \
             patch.object(self.window, "activateWindow"):
            self.js("msg('临时提示')")
            QTest.qWait(120)
            self.window.close()
            self.js("el('#toast').hidden=true")
            QTest.qWait(120)
            self.assertFalse(self.window.isVisible())
            self.window.reopen()
            QTest.qWait(120)
            self.js("sjDesktop.importText('模拟草稿'); msg('合成提示')")
            QTest.qWait(120)
            self.window.close()
            self.js("el('#toast').hidden=true; input('#drop .fsearch input','客户')")
            QTest.qWait(120)
            self.assertFalse(self.window.isVisible())
            self.window.reopen()
            QTest.qWait(150)
            self.assertTrue(self.window.isVisible())
            self.assertEqual(self.js("return [quickActive,selected?.t,el('#drop .fsearch input').value]"),
                             [True, "模拟草稿", "客户"])
            self.js("click('#drop .cancel')")

    def corner_marker(self, edge):
        # Check actual pixels in the test widget. The marker sits 20 CSS pixels
        # in from the stationary corner, with the shadow outside the panel.
        horizontal = "left" if "e" in edge else "right"
        vertical = "top" if "s" in edge else "bottom"
        self.js("""
          el('#resize-marker')?.remove();
          const marker=document.createElement('div');
          marker.id='resize-marker';
          marker.style.cssText='position:absolute;%s:10px;%s:10px;width:20px;height:20px;'+
                              'background:#ff00de;pointer-events:none;z-index:99';
          shelf.append(marker);
        """ % (horizontal, vertical))
        self.addCleanup(self.js, "el('#resize-marker')?.remove()")
        QTest.qWait(200)
        dpr = self.window.devicePixelRatioF()

        def has_marker():
            frame = self.window.grab().toImage()
            x = round(32*dpr) if horizontal == 'left' else frame.width()-round(32*dpr)
            y = round(30*dpr) if vertical == 'top' else frame.height()-round(38*dpr)
            color = frame.pixelColor(x, y)
            return color.red() > 230 and color.green() < 70 and color.blue() > 195

        self.assertTrue(has_marker())
        return has_marker

    def assert_fixed_corner(self, edge, offsets):
        has_marker = self.corner_marker(edge)
        cursor = self.handle(edge)
        self.send(QEvent.MouseButtonPress, cursor)
        missed = []
        try:
            for step, offset in enumerate(offsets):
                position = cursor + offset
                self.send(QEvent.MouseMove, position, wait=8)
                if not has_marker():
                    missed.append(step)
        finally:
            self.send(QEvent.MouseButtonRelease, position)
        self.assertFalse(missed, f"Fixed corner disappeared at steps {missed}")
        self.assertTrue(has_marker())

    def test_rendered_opposite_corner_stays_put_during_fast_resize(self):
        self.js("""
          for(let n=0; n<10; n++) add(asText('模拟记录 '+n+'，用于验证拉伸时列表内容自动换行。'.repeat(3)),0,true);
          render();
        """)
        steps = [*range(1, 11), *range(9, -1, -1)]
        for edge, dx, dy in (("nw",-14,-14), ("ne",14,-14), ("sw",-14,14), ("se",14,14)):
            with self.subTest(edge=edge):
                self.assert_fixed_corner(edge, [QPoint(step*dx,step*dy) for step in steps])

    def require_rendered_footer(self):
        # A new WebEngine surface may already report the fixture's DOM bounds
        # while grab() still returns the initial, empty workspace. Require the
        # marker on the actual idle frame *before* sending the first press.
        x, y = self.js("""
          const m=el('#footer-marker').getBoundingClientRect();
          return [Math.round(m.x+m.width/2),Math.round(m.y+m.height/2)];
        """)
        point = self.window.view.mapTo(self.window, QPoint(x,y))
        for _ in range(100):
            image = self.window.grab().toImage()
            dpr = image.devicePixelRatio()
            pixel = QPoint(round(point.x()*dpr),round(point.y()*dpr))
            if image.valid(pixel):
                color = image.pixelColor(pixel)
                if color.red()>230 and color.blue()>195 and color.green()<70:
                    return
            QTest.qWait(20)
        self.fail("Test footer was not rendered on the initial idle frame")

    def test_southwest_fast_reversals_keep_both_moving_edges_and_footer(self):
        # A fixed corner alone does not detect clipping on the *moving* edges.
        # Replay a long outward stroke, a reversal past minimum size, then
        # several shorter strokes without ever releasing the mouse button.
        self.js("""
          add(asText('测试记录')); el('#toast').hidden=true;
          shelf.style.setProperty('--panel-w','390px'); shelf.style.setProperty('--panel-h','402px');
          const dot=document.createElement('div');
          dot.id='footer-marker';
          dot.style.cssText='position:absolute;right:60px;bottom:5px;width:10px;height:10px;'+
                            'background:#ff00de;pointer-events:none;z-index:99';
          el('#quick').style.position='relative';
          el('#quick').append(dot);
        """)
        self.addCleanup(self.js, "el('#footer-marker')?.remove();el('#quick').style.removeProperty('position')")
        QTest.qWait(200)
        self.window.dock.pos.setY(self.window.screen().availableGeometry().top()+90)
        self.window.layout_region()
        QTest.qWait(120)
        start = self.panel_rect()
        dpr = self.window.devicePixelRatioF()
        self.require_rendered_footer()
        marker_x, inset = self.js("""
          const r=shelf.getBoundingClientRect(), m=el('#footer-marker').getBoundingClientRect();
          return [r.right-m.x-m.width/2, r.bottom-m.y-m.height/2];
        """)
        offsets = [
            (6,9), (26,26), (58,55), (106,99), (145,123), (198,159), (241,174), (282,180),
            (244,145), (190,95), (108,16), (42,-31), (-13,-75), (-80,-115), (-110,-122),
            (-94,-104), (-43,-86), (20,-43), (88,38), (113,67), (165,89), (97,63), (21,5),
            (-47,-55), (-60,-71), (-4,-18), (55,42), (134,81), (177,114), (192,127),
            (170,134), (159,110), (99,83), (65,63), (33,31), (8,4),
        ]
        cursor = self.handle("sw")
        self.send(QEvent.MouseButtonPress, cursor)
        errors, bottoms = [], []
        position = cursor
        try:
            for index, (dx, dy) in enumerate(offsets):
                position = cursor + QPoint(-dx, dy)
                self.send(QEvent.MouseMove, position, wait=7)
                frame = self.window.grab().toImage()
                # A stale, oversized page clipped against the native rectangle
                # leaves opaque pixels where only a translucent shadow belongs.
                left = frame.pixelColor(1, round(118*dpr)).alpha()
                x = frame.width()-round(132*dpr)
                bottom = next((y for y in range(frame.height()-1, 0, -1)
                               if frame.pixelColor(x,y).alpha() > 190), 0)
                if left > 190 or bottom >= frame.height()-2:
                    errors.append((index, "clipped"))
                    continue
                bottoms.append(bottom)
                color = frame.pixelColor(frame.width()-round((12+marker_x)*dpr), bottom-round(inset*dpr))
                if color.red() < 230 or color.blue() < 195 or color.green() > 70:
                    errors.append((index, "footer"))
        finally:
            self.send(QEvent.MouseButtonRelease, position, wait=220)
        self.assertFalse(errors, errors)
        self.assertGreater(max(bottoms) - min(bottoms), 100*dpr)
        self.assert_rect(self.panel_rect(), start.adjusted(-8, 0, 0, 4))
        self.assert_rect(self.window.geometry(), self.panel_rect().adjusted(-12, -10, 12, 18))

    def test_rendered_corner_after_alternating_resize_edges(self):
        # Grow west, then shrink east. The panel returns to the same size but
        # has travelled left, using up the original viewport's left margin.
        area = self.window.screen().availableGeometry()
        rect = self.panel_rect()
        self.window.dock.pos.setX(area.right() - rect.width() - 24)
        self.window.layout_region()
        self.drag("w", (440,))
        self.drag("e", (-440,))
        self.assert_fixed_corner("w", [QPoint(-step*14, 0) for step in range(1, 22)])

    def test_release_does_not_present_misaligned_frames_when_crop_moves(self):
        self.drag("w", (120,))
        has_marker = self.corner_marker("e")
        cursor = self.handle("e")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor - QPoint(120, 0), wait=150)
        previous = self.window.view.pos()
        self.send(QEvent.MouseButtonRelease, cursor - QPoint(120, 0), wait=0)
        for _ in range(14):
            QTest.qWait(6)
            # While Qt updates are disabled the previous frame stays on screen.
            # QWidget.grab() only returns a valid render when updates are enabled.
            if self.window.updatesEnabled():
                self.assertTrue(has_marker())
        self.assertNotEqual(self.window.view.pos(), previous)
        self.assertTrue(self.window.updatesEnabled())
        self.assertTrue(has_marker())

    def test_blur_releases_capture_without_reverting_resize(self):
        cursor = self.handle("se")
        self.send(QEvent.MouseButtonPress, cursor)
        self.send(QEvent.MouseMove, cursor + QPoint(32, 32))
        before = self.panel_rect()
        try:
            self.js("window.dispatchEvent(new Event('blur'))")
            QTest.qWait(120)
            self.assertFalse(self.window.dock.moving)
            self.assertTrue(self.js("return !shelf.classList.contains('resizing')"))
        finally:
            self.send(QEvent.MouseButtonRelease, cursor)
        self.assert_rect(self.panel_rect(), before)
