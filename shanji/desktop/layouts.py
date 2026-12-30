"""Window geometry in logical pixels. No access to user documents or input devices."""
from PySide6.QtCore import QMargins, QPoint, QRect, QSize

READING_SIZES = {
    "standard": ((384, 504), (850, 665)),
    "comfort": ((410, 548), (865, 701)),
    "large": ((438, 584), (904, 747)),
}
MODES = ("floating", "library")


def default_size(mode, reading):
    return QSize(*READING_SIZES[reading][MODES.index(mode)])


def home_position(area, size, mode):
    if mode == "library":
        return area.center() - QPoint(size.width() // 2, size.height() // 2)
    gap = max(16, min(64, round(area.width() * .03)))
    return QPoint(max(area.left(), area.right() + 1 - size.width() - gap),
                  max(area.top(), area.top() + (area.height() - size.height()) // 2))


def picker_area(work: QRect, shadow: QMargins, minimum: QSize) -> QRect:
    """Fit the native crop, including one pixel for fractional DPI rounding."""
    # If a display is too small for the shadow, prioritize usable content
    # on that axis only. The other axis still needs its own safe inset.
    x = work.width() - shadow.left() - shadow.right() - minimum.width()
    y = work.height() - shadow.top() - shadow.bottom() - minimum.height()
    dx = int(x >= 2)
    dy = int(y >= 2)
    return work.adjusted(shadow.left() + dx if x >= 0 else 0,
                         shadow.top() + dy if y >= 0 else 0,
                         -shadow.right() - dx if x >= 0 else 0,
                         -shadow.bottom() - dy if y >= 0 else 0)


def picker_position(point: QPoint, size: QSize, area: QRect, previous: QPoint | None = None) -> QPoint:
    """Use the trigger once. Keep the top left stable across search and paging."""
    if previous is not None and area.contains(QRect(previous, size)):
        return QPoint(previous)
    gap = 14
    right = point.x() + gap
    left = point.x() - gap - size.width()
    x = right if right + size.width() <= area.right() + 1 or (
        left < area.left() and point.x() < area.center().x()) else left
    y = point.y() - min(100, size.height() // 3)
    return QPoint(max(area.left(), min(x, area.right() + 1 - size.width())),
                  max(area.top(), min(y, area.bottom() + 1 - size.height())))


def logical_point(x, y, screens, fallback):
    """Windows low-level mouse events are physical. Qt preserves monitor origins."""
    for screen in screens:
        bounds = screen.geometry()
        scale = screen.devicePixelRatio()
        if scale <= 0:
            continue
        width = round(bounds.width() * scale)
        height = round(bounds.height() * scale)
        if QRect(bounds.left(), bounds.top(), width, height).contains(x, y):
            return QPoint(bounds.left() + min(bounds.width() - 1, round((x - bounds.left()) / scale)),
                          bounds.top() + min(bounds.height() - 1, round((y - bounds.top()) / scale)))
    return fallback
