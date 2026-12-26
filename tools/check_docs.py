"""Check the offline handover pages in an isolated Qt WebEngine profile."""
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import unquote, urlsplit

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication


ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (360, 390, 768, 940, 1280)


class Reader:
    def __init__(self):
        self.view = QWebEngineView()
        self.profile = QWebEngineProfile(self.view)
        self.view.setPage(QWebEnginePage(self.profile, self.view))
        self.view.setWindowFlag(Qt.WindowTransparentForInput, True)
        self.view.setAttribute(Qt.WA_ShowWithoutActivating)
        self.view.setWindowOpacity(0)
        self.view.resize(1280, 816)
        self.view.show()

    def open(self, name):
        path = ROOT / "docs" / name
        spy = QSignalSpy(self.view.loadFinished)
        self.view.load(QUrl.fromLocalFile(str(path)))
        assert spy.wait(15000) and spy.at(0)[0]
        QTest.qWait(450)
        assert self.js("""return [...document.images].every(i=>i.naturalWidth>0) &&
            [...document.fonts].some(f=>f.status==='loaded') &&
            ![...document.querySelectorAll('script[src],img[src],link[rel=stylesheet]')]
              .some(n=>/^https?:/.test(n.src||n.href));""")
        self.validate_links(path)
        for width in WIDTHS:
            self.view.resize(width, 816)
            QTest.qWait(110)
            measured = self.js("return [document.documentElement.scrollWidth,innerWidth]")
            assert measured[0] <= measured[1], (name, width, measured)
        print(name, "offline assets, links and width checks", WIDTHS)

    def js(self, code):
        results = []
        script = "const el=s=>document.querySelector(s),click=s=>el(s).click();" + code
        self.view.page().runJavaScript("JSON.stringify((()=>{" + script + "})())", 0, results.append)
        for _ in range(200):
            if results:
                return json.loads(results[0]) if results[0] else None
            QTest.qWait(10)
        raise TimeoutError("WebEngine did not reply")

    def validate_links(self, page):
        links = self.js("""
          return [...document.links].map(a=>a.getAttribute('href')).filter(p=>p);
        """)
        for href in links:
            url = urlsplit(href)
            if url.scheme == "https":
                continue
            assert not url.scheme and not url.netloc, href
            path = (page.parent / unquote(url.path)).resolve() if url.path else page
            assert path.is_relative_to(ROOT) and path.exists(), href
            if path == page and url.fragment:
                target = json.dumps(unquote(url.fragment))
                if page.name == "compare.html":
                    assert self.js(f"return [...el('#steps').children].some(a=>a.hash==='#'+{target})"), href
                else:
                    assert self.js(f"return !!document.getElementById({target})"), href

    def compare(self):
        self.open("compare.html")
        assert self.js("return el('#steps').children.length") == 7
        for index in range(7):
            self.js(f"el('#steps').children[{index}].click()")
            QTest.qWait(150)
            assert self.js("""
              const step=el('#steps [aria-current]').hash;
              return step===location.hash && [...document.querySelectorAll('.viewer img')]
                .every(img=>img.naturalWidth>0 && img.src.includes(step.slice(1)+'-'));
            """)
        self.js("click('#next')")
        QTest.qWait(100)
        assert self.js("return location.hash") == "#F1"
        self.js("click('#prev');click('#wipe')")
        QTest.qWait(180)
        assert self.js("return location.hash==='#F4' && !el('#composite').hidden && el('#stage').hidden")
        self.drag_compare()
        self.js("click('#two')")
        assert self.js("return !el('#stage').hidden && el('#composite').hidden")
        print("7 scenes, navigation wrap, slide, keyboard adjustment and side-by-side mode passed")

    def drag_compare(self):
        x, y, width = self.js("""
          const b=el('#divide').getBoundingClientRect();
          return [b.x+b.width/2,b.y+b.height/2,b.width].map(Math.round);
        """)
        target = self.view.focusProxy()
        for phase in (QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.MouseButtonRelease):
            pos = QPoint(x if phase == QEvent.MouseButtonPress else x + width // 4, y)
            button = Qt.NoButton if phase == QEvent.MouseMove else Qt.LeftButton
            buttons = Qt.NoButton if phase == QEvent.MouseButtonRelease else Qt.LeftButton
            event = QMouseEvent(phase, QPointF(pos), QPointF(target.mapToGlobal(pos)),
                                button, buttons, Qt.NoModifier)
            QApplication.sendEvent(target, event)
            QTest.qWait(80)
        value = self.js("return +el('#divide').value")
        assert 70 <= value <= 82, value
        self.js("el('#divide').focus()")
        for phase in (QEvent.KeyPress, QEvent.KeyRelease):
            QApplication.sendEvent(target, QKeyEvent(phase, Qt.Key_Left, Qt.NoModifier))
        QTest.qWait(100)
        assert self.js("return +el('#divide').value") == value - 1
        assert self.js("return el('#composite').style.getPropertyValue('--clip')") == f"{value-1}%"

    def handbook(self):
        self.open("index.html")
        assert self.js("""
          return document.querySelectorAll('article').length===29 &&
            document.querySelectorAll('#s-17-desktop img').length>=4 &&
            document.querySelectorAll('#s-18-desktop-tests img').length>=1 &&
            document.querySelectorAll('#s-15-same-key-images img').length>=4 &&
            document.querySelectorAll('#s-16-usability img').length===2 &&
            document.querySelectorAll('.diagram').length===2 &&
            !document.body.textContent.includes('<!-- DOCUMENTS -->');
        """)
        self.view.resize(390, 844)
        QTest.qWait(150)
        self.js("""click('#contents');click('a[href="#s-14-validation"]')""")
        QTest.qWait(200)
        assert self.js("""
          const rect=el('#s-14-validation').getBoundingClientRect();
          return location.hash==='#s-14-validation' && el('#contents').getAttribute('aria-expanded')==='false' &&
            rect.top>=0 && rect.top<155 &&
            [...document.querySelectorAll('#s-14-validation .table-scroll')].every(n=>n.scrollWidth<=n.clientWidth+1);
        """)
        print("29 chapters, 2 diagrams, image collection examples and narrow-screen table of contents passed")


def main():
    with tempfile.TemporaryDirectory() as path:
        os.environ["LOCALAPPDATA"] = path
        app = QApplication([])
        reader = Reader()
        try:
            reader.compare()
            reader.handbook()
        finally:
            reader.view.close()
            app.processEvents()


if __name__ == "__main__":
    main()
