"""Render local visual specimens, including the HTML print book. Requires PySide6."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QMarginsF, QSizeF, Qt, QUrl
from PySide6.QtGui import QPageLayout, QPageSize
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
SIZE = (1440, 1080)
TITLES = ("主浮窗", "快捷弹窗", "更多菜单", "移除菜单", "撤销提示", "待办", "设置", "日志",
          "A · 雾蓝玻璃", "B · 暖杏纸色", "C · 墨灰青绿", "D · 淡紫云母",
          "E · 瓷白亮蓝", "F · 青瓷松绿", "中文与图标", "色号一览", "材质与字阶", "视觉参考")
BOOK = "闪记-六版配色与视觉样张.pdf"


class LocalPage(QWebEnginePage):
    """The preview never opens external URLs."""
    def __init__(self, profile, view):
        super().__init__(profile, view)
        self.errors = []

    def javaScriptConsoleMessage(self, level, message, line, source):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append(f"{Path(source).name}:{line} {message[:200]}")


class Stage:
    """A transparent, non-interactive web view of files owned by this project."""
    def __init__(self, path: Path, width=1440, height=1080, *, offscreen=False):
        self.view = QWebEngineView()
        profile = QWebEngineProfile(self.view)
        self.page = LocalPage(profile, self.view)
        self.view.setPage(self.page)
        for setting, enabled in (
            (QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False),
            (QWebEngineSettings.WebAttribute.PrintElementBackgrounds, True),
            (QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, False),
        ):
            self.page.settings().setAttribute(setting, enabled)
        # Geometry tests can exceed the physical display at 200% scaling.
        if offscreen:
            self.view.setAttribute(Qt.WA_DontShowOnScreen)
            self.view.setWindowFlag(Qt.FramelessWindowHint, True)
        self.view.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowOpacity(0)
        self.view.resize(width, height)
        signal = QSignalSpy(self.view.loadFinished)
        self.view.show()
        self.view.load(QUrl.fromLocalFile(str(path.resolve())))
        if not signal.wait(20000) or not signal.at(0)[0]:
            raise RuntimeError(f"Cannot open {path.name}")
        self.ready(width, height)

    def assert_clean(self):
        if self.page.errors:
            raise RuntimeError(self.page.errors[:4])

    def js(self, code):
        self.assert_clean()
        result = []
        self.page.runJavaScript(
            "JSON.stringify((()=>{try {return {value:(()=>{" + code +
            "})()}}catch(error){return {error:error.stack||String(error)}}})())", 0, result.append)
        end = monotonic()+12
        while not result and monotonic() < end:
            QTest.qWait(10)
        if not result or not result[0]:
            raise RuntimeError("No reply from the local rendering engine")
        answer = json.loads(result[0])
        if answer.get("error"):
            raise RuntimeError(answer["error"])
        return answer.get("value")

    def ready(self, width, height):
        self.view.resize(width, height)
        self.js("window.__renderReady=false; document.fonts.ready.then(()=>requestAnimationFrame("
                "()=>requestAnimationFrame(()=>{window.__renderReady=true})))")
        end = monotonic()+12
        while monotonic()<end:
            w, h, ready = self.js("return [innerWidth,innerHeight,window.__renderReady]")
            if ready and abs(w-width)<=1 and abs(h-height)<=1:
                return
            QTest.qWait(30)
        raise RuntimeError(f"Viewport mismatch: {w}x{h}, expected {width}x{height}")

    def capture(self, path):
        self.assert_clean()
        # Allow the composited layer and the web content to reach the same frame.
        QTest.qWait(680)
        if not self.view.grab().save(str(path)):
            raise RuntimeError("PNG export failed")

    def pdf(self, path):
        # The landscape 15 x 11.25 in CSS page maps to 1080 x 810 pt.
        size = QPageSize(QSizeF(810, 1080), QPageSize.Unit.Point, "Shanji 4 by 3",
                         QPageSize.SizeMatchPolicy.ExactMatch)
        layout = QPageLayout(size, QPageLayout.Orientation.Landscape, QMarginsF(),
                             QPageLayout.Unit.Point)
        printed = []
        self.page.printToPdf(printed.append, layout)
        deadline = monotonic() + 120
        while not printed and monotonic() < deadline:
            QTest.qWait(35)
        self.assert_clean()
        if not printed or not bytes(printed[0]).startswith(b"%PDF-"):
            raise RuntimeError("PDF export returned no document")
        path.write_bytes(bytes(printed[0]))

    def close(self):
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()


def render(dest: Path, plates: list[int], pdf=True):
    dest.mkdir(parents=True, exist_ok=True)
    stage = Stage(HERE / "atlas.html", *SIZE)
    try:
        titles = stage.js("return Array.from(document.querySelectorAll('.plate h1'),n=>n.textContent)")
        if titles != list(TITLES):
            raise RuntimeError(f"Unexpected page order: {titles}")
        if pdf:
            path = dest / BOOK
            stage.pdf(path)
            print(path.name, path.stat().st_size, "bytes", flush=True)
        for n in plates:
            if n<1 or n>len(TITLES):
                raise ValueError("Invalid poster number")
            stage.js(f"renderEdition({n-1})")
            stage.ready(*SIZE)
            heading=stage.js("return document.querySelector('.plate h1').textContent")
            if heading!=TITLES[n-1]:
                raise RuntimeError(f"Wrong poster {heading}")
            path=dest / f"{n:02d}-{heading}.png"
            stage.capture(path)
            print(path.name, path.stat().st_size, "bytes", flush=True)
    finally:
        stage.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--posters", nargs="*", type=int, default=[1,2,3,4,5,15,16])
    parser.add_argument("--no-pdf", action="store_true")
    args=parser.parse_args()
    with TemporaryDirectory(prefix="Shanji-Visual-") as folder:
        os.environ.update(LOCALAPPDATA=folder, APPDATA=folder)
        app=QApplication([])
        render(args.output, args.posters, not args.no_pdf)
        app.processEvents()


if __name__=="__main__":
    main()
