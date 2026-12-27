"""Use the same file-backed sample thumbnails as a reopened Windows workspace."""

from tempfile import TemporaryDirectory
from pathlib import Path

from PySide6.QtTest import QSignalSpy, QTest

from qa.benchmark_switch import seed
from qa.surface import SurfaceHarness
from shanji.desktop.window import Desktop
from shanji.storage.workspace import Workspace


class ReloadedPictures(SurfaceHarness):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        path = Path(root.name) / "带空格的 演练库"
        original = Workspace(path)
        try:
            seed(original, counts=(8, 120, 500))
        finally:
            original.close()
        cls.store = Workspace(path)
        cls.addClassCleanup(cls.store.close)
        cls.window = Desktop(smoke=True, store=cls.store)
        cls.addClassCleanup(cls.window.hide)
        ready = QSignalSpy(cls.window.loaded)
        assert ready.wait(16000)
        QTest.qWait(370)

    def setUp(self):
        self.window.peek.dismiss()
        self.js("""
          popup.hidden=true;
          if (!document.body.classList.contains('library-mode')) click('#sjSwitch');
          selectP(1);go(0);
          if(el('#sjTogglePeek').getAttribute('aria-pressed')==='true') click('#sjTogglePeek');
        """)
        self.wait_js("el('article[data-id=\"11\"] img.photo')?.naturalWidth>0")

    def tearDown(self):
        self.window.peek.dismiss()

    def wait_js(self, expr):
        for _ in range(140):
            if self.js("return !!(" + expr + ")"):
                return
            QTest.qWait(24)
        self.fail(expr)

    def test_saved_preview_after_restart_and_zoom(self):
        self.assertTrue(
            self.js(
                """return el('article[data-id="11"] img.photo').src.startsWith('file:')"""
            )
        )
        self.js("""click('article[data-id="11"] .sj-eye')""")
        QTest.qWait(380)
        self.assertTrue(self.window.peek.isVisible())
        self.assertTrue(self.window.peek.picture.isVisible())
        self.assertFalse(self.window.peek.picture.pixmap().isNull())
        self.window.peek.dispatch(11, "expand")
        self.wait_js(
            "!popup.hidden && !!el('.sj-peek-image') && el('.sj-zoom img')?.naturalWidth>0"
        )

    def test_unregistered_source_not_exported_to_preview(self):
        self.assertFalse(
            self.js("""
          const v=items.find(x=>x.id===11);
          const src=el('article[data-id="11"] img.photo').src;
          return sjStoredImage({...v,attachment:'unknown'},src) ||
            sjStoredImage(v,src+'?changed') || sjStoredImage({...v,k:'file'},src);
        """)
        )
