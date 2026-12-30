"""Logical and rounded physical work areas, including visible taskbars."""

import unittest

from PySide6.QtCore import QPoint, QRect, QSize

from shanji.desktop.layouts import picker_area, picker_position
from shanji.desktop.web import MIN_PICKER, SHADOW


class PickerArea(unittest.TestCase):
    def test_taskbar_insets_do_not_crop_the_native_window(self):
        for work in (
            QRect(0, 0, 2048, 1152),
            QRect(0, 0, 2048, 1112),
            QRect(-1920, -240, 1536, 820),
            QRect(70, 77, 768, 635),
        ):
            safe = picker_area(work, SHADOW, MIN_PICKER)
            for point in (
                work.topLeft(),
                work.topRight(),
                work.bottomLeft(),
                work.bottomRight(),
                work.bottomRight() + QPoint(9, 8),
                work.center(),
            ):
                for requested in (
                    QSize(526, 300),
                    QSize(526, 336),
                    QSize(585, 356),
                    QSize(526, 484),
                    QSize(526, 569),
                    QSize(585, 790),
                ):
                    size = requested.boundedTo(safe.size())
                    pos = picker_position(point, size, safe)
                    native = QRect(pos, size).marginsAdded(SHADOW)
                    self.assertTrue(work.contains(native), (work, point, native))
                    for scale in (1.0, 1.25, 1.5, 1.75, 2.0):
                        self.assertLessEqual(
                            round((native.x() - work.x()) * scale)
                            + round(native.width() * scale),
                            round(work.width() * scale),
                        )
                        self.assertLessEqual(
                            round((native.y() - work.y()) * scale)
                            + round(native.height() * scale),
                            round(work.height() * scale),
                        )

    def test_small_screen_prioritizes_content_only_on_the_constrained_axis(self):
        for work in (
            QRect(0, 0, 358, 480),
            QRect(125, 35, 760, 290),
            QRect(-336, 0, 336, 276),
        ):
            safe = picker_area(work, SHADOW, MIN_PICKER)
            self.assertGreaterEqual(safe.width(), MIN_PICKER.width())
            self.assertGreaterEqual(safe.height(), MIN_PICKER.height())
            self.assertTrue(work.contains(safe))
            self.assertEqual(safe.width() == work.width(), work.width() < 360)
            self.assertEqual(safe.height() == work.height(), work.height() < 304)

    def test_growing_repositions_once_then_keeps_the_accepted_anchor(self):
        work = QRect(-1900, -50, 1536, 864)
        area = picker_area(work, SHADOW, MIN_PICKER)
        point = work.bottomRight()
        short, tall = QSize(526, 300), QSize(526, 484)
        home = picker_position(point, short, area)
        shifted = picker_position(point, tall, area, home)
        self.assertLess(shifted.y(), home.y())
        self.assertTrue(work.contains(QRect(shifted, tall).marginsAdded(SHADOW)))
        self.assertEqual(picker_position(point, short, area, shifted), shifted)
        self.assertEqual(picker_position(point, tall, area, shifted), shifted)
