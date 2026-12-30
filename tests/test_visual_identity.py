"""Check the shipped artwork in memory, without opening a window or rewriting it."""
import unittest
from hashlib import sha256
from pathlib import Path
from struct import Struct

from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer

from tools.render_icon import render

UI = Path(__file__).resolve().parents[1] / "ui"
CANDIDATES = UI.parent / "docs" / "icons-v0.8.1"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
HEADER = Struct("<HHH")
ENTRY = Struct("<BBBBHHII")
PNG = b"\x89PNG\r\n\x1a\n"


class VisualIdentity(unittest.TestCase):
    def layers(self, path=UI / "shanji.ico"):
        data = path.read_bytes()
        self.assertGreaterEqual(len(data), HEADER.size)
        reserved, kind, count = HEADER.unpack_from(data)
        self.assertEqual((reserved, kind, count), (0, 1, len(SIZES)))
        table_end = HEADER.size + count * ENTRY.size
        self.assertGreaterEqual(len(data), table_end)
        layers = {}
        for i in range(count):
            width, height, _, pad, planes, depth, length, offset = ENTRY.unpack_from(
                data, HEADER.size + i * ENTRY.size)
            # The ICO directory encodes the 256 px dimension as a zero byte.
            size = width or 256
            self.assertEqual((height or 256, pad, planes, depth), (size, 0, 1, 32))
            self.assertNotIn(size, layers, f"Duplicate layer at {size}px")
            self.assertGreaterEqual(offset, table_end)
            self.assertGreater(length, len(PNG))
            self.assertLessEqual(offset + length, len(data))
            layers[size] = data[offset:offset + length]
        self.assertCountEqual(layers, SIZES)
        return layers

    def test_ico_layers_are_visible_transparent_pngs(self):
        for size, payload in self.layers().items():
            with self.subTest(size=size):
                self.assertTrue(payload.startswith(PNG))
                image = QImage.fromData(payload, "PNG")
                self.assertFalse(image.isNull())
                self.assertEqual((image.width(), image.height()), (size, size))
                self.assertTrue(image.hasAlphaChannel())
                for x in (0, size - 1):
                    for y in (0, size - 1):
                        self.assertEqual(image.pixelColor(x, y).alpha(), 0, (x, y))
                rgba = image.convertToFormat(QImage.Format_RGBA8888)
                alpha = rgba.constBits()[3::4]
                # An empty or nearly invisible tile cannot represent the app.
                self.assertGreater(sum(a >= 128 for a in alpha), size * size // 5)

    def test_ten_options_match_windows_sizes(self):
        for index in range(1, 11):
            key = f"{index:02d}"
            mono = QSvgRenderer(str(CANDIDATES / f"{key}-mono.svg"))
            self.assertTrue(mono.isValid(), key)
            source = QSvgRenderer(str(CANDIDATES / f"{key}.svg"))
            self.assertTrue(source.isValid(), key)
            for size, data in self.layers(CANDIDATES / f"{key}.ico").items():
                with self.subTest(candidate=key, size=size):
                    image = QImage.fromData(data, "PNG")
                    self.assertFalse(image.isNull())
                    self.assertEqual((image.width(), image.height()), (size, size))
                    self.assertTrue(image.hasAlphaChannel())
                    self.assertEqual(image, QImage.fromData(render(source, size), "PNG"))

    def test_published_icon_matches_design_031(self):
        # Normalize checkout line endings before matching the approved vector.
        source = UI / "shanji.svg"
        self.assertEqual(
            sha256(source.read_text(encoding="utf-8").encode("utf-8")).hexdigest(),
            "1117133aec270d752839bacf8b4a1c78a214d1c6408e6bcbe2d463277fcab8af",
        )
        # The existing large-size comparison covers the remaining layers.
        reference = QSvgRenderer(str(source))
        self.assertTrue(reference.isValid())
        for size, payload in self.layers().items():
            if size >= 32:
                continue
            with self.subTest(size=size):
                self.assertEqual(
                    QImage.fromData(payload, "PNG"),
                    QImage.fromData(render(reference, size), "PNG"),
                )

    def test_large_layers_match_the_vector_mark(self):
        icon = QSvgRenderer(str(UI / "shanji.svg"))
        self.assertTrue(icon.isValid())
        self.assertFalse(icon.viewBoxF().isEmpty())
        for size, payload in self.layers().items():
            if size < 32:
                continue  # Checked separately with the approved small marks.
            with self.subTest(size=size):
                reference = QImage.fromData(render(icon, size), "PNG")
                self.assertFalse(reference.isNull())
                # Compare pixel content, not compression or PNG metadata.
                self.assertEqual(QImage.fromData(payload, "PNG"), reference)
