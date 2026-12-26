"""Build the Windows ICO directly from the application's local vector mark."""
from pathlib import Path
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

UI = Path(__file__).resolve().parents[1] / "ui"


def render(icon, size):
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    icon.render(painter)
    painter.end()
    out = QBuffer()
    out.open(QIODevice.WriteOnly)
    if not image.save(out, "PNG"):
        raise RuntimeError("Icon rasterization failed")
    return bytes(out.data())


def encode(source):
    """Render the app or an alternate SVG using the exact same Windows sizes."""
    icon = QSvgRenderer(str(source))
    if not icon.isValid():
        raise RuntimeError("Cannot read the vector mark")
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    table = bytearray(pack("<HHH", 0, 1, len(sizes)))
    body = bytearray()
    offset = 6 + len(sizes) * 16
    for size in sizes:
        data = render(icon, size)
        table.extend(pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        body.extend(data)
        offset += len(data)
    return bytes(table + body)


def build():
    (UI / "shanji.ico").write_bytes(encode(UI / "shanji.svg"))


if __name__ == "__main__":
    build()
