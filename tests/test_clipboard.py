"""Explicit collection only, with generated in-memory payloads."""
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import QBuffer, QIODevice, QMimeData, QPoint, QUrl
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from shanji.services.capture import CaptureService
from shanji.services.clipboard import Clip, MAX_FILES, prepare, snapshot
from shanji.services.log_titles import log_title
from shanji.storage.references import COPY_LIMIT
from shanji.storage.workspace import Workspace, validate

app = QApplication.instance() or QApplication([])


def fixture():
    img = QImage(180, 100, QImage.Format_RGB32)
    img.fill(0xff2285a1)
    return img


def png(value):
    stream = QBuffer()
    stream.open(QIODevice.WriteOnly)
    assert value.save(stream, "PNG")
    return bytes(stream.data())


class TestSnapshot(TestCase):
    def test_no_files_can_be_created_by_a_snapshot(self):
        with TemporaryDirectory() as directory, patch("pathlib.Path.open",side_effect=AssertionError):
            mime = QMimeData()
            mime.setImageData(fixture())
            value = snapshot(mime)
            mime.setImageData(QImage())
            offered = prepare(value)
            self.assertEqual(offered.kind, "image")
            data = base64.b64decode(offered.value["data"],validate=True)
            self.assertEqual(QImage.fromData(data).size(),fixture().size())
            self.assertNotIn(offered.value["data"], repr(offered))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_encoded_image_remains_intact(self):
        mime = QMimeData()
        data = png(fixture())
        mime.setData("image/png",data)
        result = prepare(snapshot(mime))
        self.assertEqual(result.value["mime"],"image/png")
        self.assertEqual(base64.b64decode(result.value["data"]),data)

    def test_oversized_or_invalid_never_becomes_text(self):
        mime = QMimeData()
        mime.setText("IGNORE_ME")
        mime.setData("image/png", b"0"*(COPY_LIMIT+1))
        self.assertEqual(prepare(snapshot(mime)), Clip("error","large"))
        mime.setData("image/png", b"bad header")
        self.assertEqual(prepare(snapshot(mime)),Clip("error","invalid"))
        mime = QMimeData()
        mime.setImageData(QImage(8193,1,QImage.Format_RGB32))
        self.assertEqual(prepare(snapshot(mime)),Clip("error","large"))

    def test_log_categories_never_include_clipboard_payloads(self):
        secret = "private material"
        for clip, code in [(Clip('text', secret), 'text'), (Clip('error', secret), 'unknown'),
                           (Clip('error', 'large'), 'error_large'), (Clip(secret), 'unknown')]:
            self.assertEqual(clip.diagnostic_kind(), code)
            self.assertNotIn(secret, log_title("capture.clipboard kind=" + code))
        self.assertEqual(log_title("capture.clipboard kind=error_large"), "图片超出大小或尺寸限制")
        self.assertEqual(log_title("capture.end status=ok origin=clipboard"), "剪贴板处理完成")
        self.assertEqual(log_title("capture.end status=ok"), "取词成功")

    def test_text_limit_uses_bytes(self):
        self.assertEqual(snapshot(None),Clip("error","empty"))
        mime = QMimeData()
        mime.setText("内"*333333+"x")
        self.assertEqual(snapshot(mime).kind,"text")
        mime.setText("内"*333334)
        self.assertEqual(snapshot(mime),Clip("error","textLimit"))
        mime.setText("   ")
        self.assertEqual(snapshot(mime),Clip("error","empty"))

    def test_file_paths_win_over_images_never_duplicate_the_original(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/"源文件.dat"
            path.write_bytes(b"source")
            mime=QMimeData()
            mime.setImageData(fixture())
            mime.setUrls([QUrl.fromLocalFile(str(path)), QUrl.fromLocalFile(folder)])
            offer=prepare(snapshot(mime))
            self.assertEqual((offer.kind,len(offer.value),offer.skipped),("files",1,1))
            self.assertEqual(offer.value[0].path,path)
            self.assertEqual(path.read_bytes(),b"source")
            self.assertEqual(list(Path(folder).iterdir()),[path])
            mime.setUrls([QUrl.fromLocalFile(str(path))]*(MAX_FILES+1))
            self.assertEqual(snapshot(mime).skipped,1)

    def test_no_re_read_after_cancel(self):
        service=CaptureService(lambda *args:self.fail("must not inspect selection"))
        ready=QSignalSpy(service.ready)
        complete=QSignalSpy(service.completed)
        service.request_clipboard(Clip("pixels",fixture()),QPoint(1,1))
        service.cancel()
        for _ in range(150):
            if complete.count():
                break
            QTest.qWait(20)
        self.assertEqual(complete.count(),1)
        app.processEvents()
        self.assertFalse(ready.count())

    def test_mode_and_function_keys_survive_old_and_new_workspaces(self):
        data=dict(version=1,items=[],history=[],projects=[],usedIds=[],pinnedIds=[],
                  serial=1,project=-1,tab=0,mod="Alt")
        validate(data)
        with TemporaryDirectory() as directory:
            store=Workspace(directory)
            data.update(collectionKey="F8",captureMode="hold")
            store.save(json.dumps(data))
            store.close()
            store=Workspace(directory)
            self.assertEqual(store.data['captureMode'],'hold')
            self.assertEqual(store.data['collectionKey'],'F8')
            self.assertEqual(store.data['mod'],'Alt')
            store.close()
        for invalid in ({"collectionKey":"F5"},{"mod":"F5"},{"mod":{}},{"captureMode":"single"},{"captureMode":None}):
            with self.assertRaises(ValueError):
                validate({**data,**invalid})
