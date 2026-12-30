"""Window placement in Qt logical coordinates, including negative monitor offsets."""
import unittest
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QRect, QSize

from shanji.desktop.layouts import default_size, home_position, logical_point, picker_position
from shanji.desktop.peek import preview_rect


class Layouts(unittest.TestCase):
    def test_secondary_monitor_origin_is_not_scaled_twice(self):
        left = SimpleNamespace(geometry=lambda: QRect(-1920, -600, 1280, 960), devicePixelRatio=lambda: 1.5)
        primary = SimpleNamespace(geometry=lambda: QRect(0, 0, 1536, 864), devicePixelRatio=lambda: 1.25)
        fallback = QPoint(818, 550)
        self.assertEqual(logical_point(-1080, -300, (left, primary), fallback), QPoint(-1360, -400))
        self.assertEqual(logical_point(800, 400, (left, primary), fallback), QPoint(640, 320))
        self.assertEqual(logical_point(9000, 500, (left, primary), fallback), fallback)

    def test_import_anchor_can_open_on_either_side_at_all_edges(self):
        screen = QRect(-1536, -157, 1536, 824)
        for size in (QSize(526, 300), QSize(585, 314), QSize(526, 336), QSize(585, 356), QSize(526, 747)):
            for point in (screen.topLeft(),screen.bottomLeft(),screen.center(),
                          screen.topRight(),screen.bottomRight()):
                rect = QRect(picker_position(point,size,screen),size)
                self.assertTrue(screen.contains(rect), rect)
                self.assertTrue(rect.left() == point.x()+14 or rect.right()+1 == point.x()-14)

    def test_window_homes_and_view_sizes(self):
        screen = QRect(0, 0, 1536, 820)
        for mode in ('floating','library'):
            for level in ('standard','comfort','large'):
                size = default_size(mode,level)
                home = home_position(screen,size,mode)
                self.assertTrue(screen.contains(QRect(home,size)))
        self.assertEqual(default_size('floating','comfort'),QSize(410,548))
        self.assertEqual(default_size('library','comfort'),QSize(865,701))

    def test_preview_does_not_cover_owner_when_side_space_is_available(self):
        area = QRect(0,0,1440,900)
        for left in (35,970):
            owner = QRect(left,115,410,548)
            row = QRect(left+13,384,350,62)
            rect = preview_rect(owner,row,QSize(378,298),area)
            self.assertTrue(area.contains(rect))
            self.assertFalse(owner.intersects(rect))
