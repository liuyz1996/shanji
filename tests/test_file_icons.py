"""Only synthetic local resources. No real shortcuts, targets or shell launches."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import stat
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtGui import QImage

from shanji.windows import file_icons as icons


def shortcut(target=None, location=None, index=0, wide=True):
    """Minimal MS-SHLLINK header, local LinkInfo, and optional StringData."""
    header = bytearray(76)
    header[:20] = bytes.fromhex("4c000000 01140200 00000000 c0000000 00000046")
    flags = 0x80 if wide else 0
    payload = b""
    if target:
        flags |= 2
        encoded = str(target).encode("utf-16-le" if wide else "mbcs")
        encoded += bytes(2 if wide else 1)
        size = 36 if wide else 28
        offsets = (size, size + len(encoded)) if wide else ()
        payload = struct.pack("<" + ("I" * (size // 4)), size + len(encoded) + 2,
                              size, 1, 0, size, 0, size + len(encoded), *offsets)
        payload += encoded + bytes(2)
    if location:
        flags |= 1 | 4 | 8 | 16 | 32 | 64
        payload = b"\x02\x00\x00\x00" + payload
        for value in ("test", "relative", "work", "arguments", str(location)):
            encoded = value.encode("utf-16-le" if wide else "mbcs")
            payload += struct.pack("<H", len(encoded) // (2 if wide else 1)) + encoded
    struct.pack_into("<I", header, 20, flags)
    struct.pack_into("<i", header, 56, index)
    return header + payload + bytes(4)


class FileIcons(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp)
        self.exe = self.root / "合成图标.exe"
        self.link = self.root / "测试快捷方式.LNK"
        shutil.copyfile(sys.executable, self.exe)

    def test_executable_and_link_use_the_same_icon_in_workers(self):
        self.link.write_bytes(shortcut(target=self.exe))
        with ThreadPoolExecutor(2) as pool:
            direct, linked = pool.map(icons.icon_png, [self.exe, self.link])
        self.assertEqual(direct, linked)
        self.assertTrue(direct.startswith(b"\x89PNG"))
        self.assertLessEqual(len(direct), 128 * 1024)
        image = QImage.fromData(direct)
        self.assertEqual((image.width(), image.height()), (64, 64))
        self.assertTrue(image.hasAlphaChannel())

    def test_custom_ico_and_missing_icon_fallback(self):
        image = QImage(64, 64, QImage.Format_ARGB32)
        image.fill(0xFF1249AD)
        ico = self.root / "custom.ico"
        self.assertTrue(image.save(str(ico), "ICO"))
        custom = icons.icon_png(ico)
        self.assertTrue(custom)
        self.link.write_bytes(shortcut(target=self.exe, location=ico))
        self.assertEqual(icons.icon_png(self.link), custom)
        self.link.write_bytes(shortcut(target=self.exe, location=self.root / "missing.ico"))
        self.assertEqual(icons.icon_png(self.link), icons.icon_png(self.exe))

    def test_counted_ansi_strings_and_resource_index(self):
        self.link.write_bytes(shortcut(location="D:\\Example App\\test.dll", index=-101, wide=False))
        with patch.object(icons, "_local", return_value=True), patch.object(icons, "_png") as png:
            icons.icon_png(self.link)
            png.assert_called_once_with(Path("D:\\Example App\\test.dll"), -101)

    def test_untrusted_hints_do_not_reach_the_resource_reader(self):
        with patch.object(icons, "_png", side_effect=AssertionError):
            for location in (r"\\server\share\file.exe", r"\\?\C:\dir\file.ico",
                             r"\Windows\test.dll", r"C:relative.exe", r"C:\..\path\file.ico",
                             r"C:\app.exe:stream.ico", r"%TEMP%\test.exe", r"file:///D:/app.exe",
                             r"D:\app.lnk", str(self.root / "anything.txt")):
                self.link.write_bytes(shortcut(location=location))
                self.assertEqual(icons.icon_png(self.link), b"")
            self.assertEqual(icons.icon_png(self.root / "plain.txt"), b"")
            self.assertEqual(icons.icon_png(self.root / "missing.ico"), b"")

    def test_network_drive_and_reparse_point_are_rejected_before_traversal(self):
        def mapped(drive, buffer, count):
            buffer.value = r"\Device\Mup\server\share"
            return 1

        with patch.object(icons, "_device", mapped), patch.object(Path, "lstat", side_effect=AssertionError):
            self.assertFalse(icons._local(self.exe))
        stub = SimpleNamespace(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, "lstat", return_value=stub) as probe:
            self.assertFalse(icons._local(self.exe))
            probe.assert_called_once()

    def test_malformed_and_oversized_links_use_fallback(self):
        raw = shortcut(target=self.exe)
        with patch.object(icons, "_png", side_effect=AssertionError):
            for data in (b"", b"not a link", raw[:32], raw[:-9], raw[:76] + b"\xff"*42,
                         raw + bytes(icons._MAX_LINK)):
                self.link.write_bytes(data)
                self.assertEqual(icons.icon_png(self.link), b"")

    def test_native_handle_is_freed_on_image_failure(self):
        with patch.object(icons, "QImage") as image, patch.object(icons, "_destroy", wraps=icons._destroy) as destroy:
            image.fromHICON.return_value.isNull.return_value = True
            self.assertEqual(icons.icon_png(self.exe), b"")
            destroy.assert_called_once()
