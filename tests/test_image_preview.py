"""Preview verification using only generated data and an in-memory link table."""
import base64
import json
from pathlib import Path
import random
import sqlite3
import struct
import tempfile
import threading
from time import monotonic
import unittest
from unittest.mock import patch
import zlib

from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from shanji.desktop.preview_bridge import MAX_REQUESTS, PreviewBridge
from shanji.services.image_preview import MAX_SOURCE_BYTES, PREVIEW_EDGE, image_preview
from shanji.storage.references import COPY_LIMIT, LocalFile, References
from tests.test_copy_content import encoded_image

app = QApplication.instance() or QApplication([])


def decoded(result):
    prefix, payload = result["url"].split(",", 1)
    assert prefix == "data:image/png;base64"
    png = base64.b64decode(payload, validate=True)
    assert len(png) <= COPY_LIMIT
    image = QImage.fromData(png, "PNG")
    assert not image.isNull()
    return image


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="ShanjiPreview-")))

    def make(self, data=None, name="模拟图片.png"):
        path = self.folder / name
        path.write_bytes(data if data is not None else encoded_image("png"))
        return LocalFile.inspect(path)

    def test_supported_formats(self):
        gif = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
        for fmt in ("png", "jpg", "jpeg", "gif", "bmp", "webp"):
            with self.subTest(fmt=fmt):
                data = gif if fmt == "gif" else encoded_image(fmt)
                source = self.make(data, "示例." + fmt.upper())
                result = image_preview(source)
                image = decoded(result)
                self.assertEqual((image.width(), image.height()), (result["width"], result["height"]))
                self.assertEqual(image.width(), 1 if fmt == "gif" else 4)
                self.assertEqual(source.path.read_bytes(), data)
                self.assertFalse(image_preview(self.make(data[:-1], "残缺." + fmt)))

    def test_metadata_and_transparency(self):
        path = self.folder / "透明.png"
        image = QImage(1500, 500, QImage.Format_ARGB32)
        image.fill(0x80202020)
        image.setText("Comment", "PRIVATE-PREVIEW-ONLY")
        self.assertTrue(image.save(str(path)))
        data = image_preview(LocalFile.inspect(path))
        self.assertEqual((data["width"], data["height"]), (1500, 500))
        preview = decoded(data)
        self.assertEqual((preview.width(), preview.height()), (PREVIEW_EDGE, PREVIEW_EDGE // 3))
        self.assertEqual(preview.pixelColor(7, 9).alpha(), 128)
        self.assertFalse(preview.textKeys())

    def test_over_one_megabyte_is_only_previewed(self):
        path = self.folder / "随机色.bmp"
        rgb = random.Random(17).randbytes(900 * 700 * 3)
        self.assertTrue(QImage(rgb, 900, 700, 2700, QImage.Format_RGB888).save(str(path)))
        file = LocalFile.inspect(path)
        self.assertGreater(file.size, COPY_LIMIT)
        preview = decoded(image_preview(file))
        self.assertLess(preview.width(), 900)
        self.assertEqual(LocalFile.inspect(path), file)
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_exif_orientation_is_applied_to_pixels_and_dimensions(self):
        original = encoded_image("jpg")
        # JPEG APP1 block, orientation=6 (rotate 90 degrees).
        exif = b"Exif\x00\x00II" + struct.pack("<HIHHHIHHI", 42, 8, 1, 0x112, 3, 1, 6, 0, 0)
        segment = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
        result = image_preview(self.make(original[:2] + segment + original[2:], "方向.jpg"))
        self.assertEqual((result["width"], result["height"]), (3, 4))
        image = decoded(result)
        self.assertEqual((image.width(), image.height()), (3, 4))

    def test_reject_invalid_source(self):
        self.assertFalse(image_preview(self.folder / "invalid.png"))
        image = encoded_image("png")
        for name, data in [("图.svg", image), ("图.jpg", image), ("图.png", b"bad")]:
            self.assertFalse(image_preview(self.make(data, name)))
        old = self.make()
        old.path.rename(self.folder / "保留.png")
        self.make()
        self.assertFalse(image_preview(old))
        forged = LocalFile(Path(r"\\not-a-real-host\example\image.png"), 1, "0:0", 0)
        with patch.object(Path, "open") as opening:
            self.assertFalse(image_preview(forged))
            opening.assert_not_called()

    def test_discard_preview_if_original_replaced_during_decoding(self):
        source = self.make()

        def replace(*_):
            source.path.rename(self.folder / "保留旧图.png")
            self.make()
            return encoded_image("png")

        with patch("shanji.services.image_preview._raster", side_effect=replace):
            self.assertFalse(image_preview(source))

    def test_oversized_header_is_not_decoded(self):
        for width, height in [(8193, 4), (4096, 4097)]:
            data = bytearray(encoded_image("png"))
            data[16:24] = struct.pack(">II", width, height)
            data[29:33] = struct.pack(">I", zlib.crc32(data[12:29]))
            file = self.make(data)
            with patch("shanji.services.image_preview.QImageReader.read") as read:
                self.assertFalse(image_preview(file))
                read.assert_not_called()
        huge = LocalFile(file.path, MAX_SOURCE_BYTES + 1, file.identity, file.modified)
        with patch.object(Path, "open") as opening:
            self.assertFalse(image_preview(huge))
            opening.assert_not_called()


class PreviewBridgeTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="ShanjiPreviewBridge-")))
        self.path = folder / "样机.png"
        self.path.write_bytes(encoded_image("png"))
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.refs = References(self.db)
        self.token = self.refs.offer(LocalFile.inspect(self.path))["ref"]
        self.parent = QObject()
        self.bridge = PreviewBridge(self.parent, self.refs)
        self.events = QSignalSpy(self.bridge.ready)

    def wait(self, count):
        end = monotonic() + 5
        while self.events.count() < count and monotonic() < end:
            QTest.qWait(15)
        self.assertEqual(self.events.count(), count)
        return dict(self.events.at(i) for i in range(count))

    def test_token_only_pending_and_saved(self):
        self.bridge.request("1", str(self.path))
        self.bridge.request("2", "b"*32)
        self.bridge.request("3", self.token)
        rows = self.wait(3)
        self.assertEqual((rows["1"], rows["2"]), ("{}", "{}"))
        self.assertEqual(decoded(json.loads(rows["3"])).width(), 4)
        self.refs.commit({"items": [{"sourceRef": self.token}], "history": []})
        self.refs.pending.clear()
        self.bridge.request("4", self.token)
        self.assertEqual(self.wait(4)["4"], rows["3"])
        self.path.rename(self.path.with_name("保留.png"))
        self.path.write_bytes(encoded_image("png"))
        self.bridge.request("5", self.token)
        self.assertEqual(self.wait(5)["5"], "{}")

    def test_queue_is_bounded_and_released_sources_cannot_deliver(self):
        with patch("shanji.desktop.preview_bridge.image_preview", return_value={"url": "fake"}) as draw:
            for i in range(MAX_REQUESTS + 1):
                self.bridge.request(str(i), self.token)
            self.assertEqual(self.events.count(), 1)
            self.assertEqual(self.events.at(0), [str(MAX_REQUESTS), "{}"])
            self.refs.pending.clear()
            self.assertEqual(set(self.wait(MAX_REQUESTS + 1).values()), {"{}"})
            draw.assert_called_once()

    def test_window_close_drops_queued_work(self):
        gate = threading.Event()
        done = threading.Event()

        def delay(_):
            gate.wait(2)
            done.set()
            return {"url": "fake"}

        with patch("shanji.desktop.preview_bridge.image_preview", side_effect=delay) as draw:
            self.bridge.request("1", self.token)
            self.bridge.request("2", self.token)
            self.parent.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            gate.set()
            self.assertTrue(done.wait(3))
            QTest.qWait(60)
            draw.assert_called_once()
            self.assertEqual(self.events.count(), 0)


if __name__ == "__main__":
    unittest.main()
