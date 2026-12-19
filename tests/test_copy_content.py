"""Small-copy boundary tests using only synthetic in-memory content."""
import base64
import struct
import unittest
from unittest.mock import patch
import zlib

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from shanji.storage.references import COPY_LIMIT, copy_content_ok


def encoded_image(fmt):
    image = QImage(4, 3, QImage.Format_RGB32)
    image.fill(0)
    stream = QBuffer()
    stream.open(QIODevice.WriteOnly)
    if not image.save(stream, fmt):
        raise RuntimeError("Missing image encoder")
    return bytes(stream.data())


class CopyContent(unittest.TestCase):
    def test_chinese_text_and_limit(self):
        for encoding in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
            with self.subTest(encoding=encoding):
                data = "项目\t电压\r\n北辰\t12V".encode(encoding)
                self.assertTrue(copy_content_ok("模拟.TSV", data))
        self.assertTrue(copy_content_ok("空白.txt", b""))
        self.assertTrue(copy_content_ok("边界.md", bytearray(b"a" * COPY_LIMIT)))
        self.assertFalse(copy_content_ok("超限.txt", b"a" * (COPY_LIMIT + 1)))

    def test_binary_and_extension_mismatch(self):
        for content in (b"MZ\x90", b"\x00", b"\x1c\x1f", b"\x7fELF", b"PK\x03\x04",
                        b"\xd0\xcf\x11\xe0", b"\xef\xbb\xbf  %PDF-1.7", b"\xff\xfe\x00",
                        encoded_image("png")):
            with self.subTest(prefix=content[:6]):
                self.assertFalse(copy_content_ok("模拟.txt", content))
        for suffix in ("exe", "lnk", "docx", "pdf", "svg", "zip", "bin"):
            self.assertFalse(copy_content_ok("样例.txt." + suffix, b"plain text"))

    def test_small_real_image_encodings_and_truncation(self):
        gif = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
        for fmt in ("png", "jpg", "jpeg", "gif", "bmp", "webp"):
            with self.subTest(fmt=fmt):
                data = gif if fmt == "gif" else encoded_image(fmt)
                self.assertTrue(copy_content_ok("图." + fmt, bytearray(data)))
                self.assertFalse(copy_content_ok("截断." + fmt, data[:-1]))
                wrong = "jpg" if fmt == "png" else "png"
                self.assertFalse(copy_content_ok("伪装." + wrong, data))

    def test_signature_and_size_alone_are_insufficient(self):
        for fmt, data in (("bmp", b"BMnot a bmp"), ("gif", b"GIF89a;"),
                          ("png", b"\x89PNG\r\n\x1a\nnot a png"),
                          ("webp", b"RIFF\x04\x00\x00\x00WEBP")):
            self.assertFalse(copy_content_ok("假图." + fmt, data))
        png = bytearray(encoded_image("png"))
        self.assertFalse(copy_content_ok("无像素数据.png", png[:33] + png[-12:]))

    def test_dimensions_checked_before_decoding(self):
        for width, height in [(8193, 1), (4096, 4097)]:
            png = bytearray(encoded_image("png"))
            png[16:24] = struct.pack(">II", width, height)
            png[29:33] = struct.pack(">I", zlib.crc32(png[12:29]))
            with patch("shanji.storage.references.QImageReader.read") as read:
                self.assertFalse(copy_content_ok("超大画布.png", png))
                read.assert_not_called()
